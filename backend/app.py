import os
import random
import traceback
import tempfile
from flask import Flask, request, jsonify
from flask_cors import CORS

from grid_viz.parser.psse_parser import parse_raw_file
from grid_viz.engine.graph import from_parse_result
import igraph as ig
import pandapower as pp
from pandapower.converter import from_pti

LATEST_RAW_FILE = None

app = Flask(__name__)
CORS(app)

def apply_layout_and_normalize(graph, algorithm):
    if algorithm == "fr":
        layout_coords = graph.layout_fruchterman_reingold(niter=3000, grid="auto")
    elif algorithm == "kk":
        layout_coords = graph.layout_kamada_kawai()
    elif algorithm == "lgl":
        layout_coords = graph.layout_lgl()
    elif algorithm == "graphopt":
        layout_coords = graph.layout_graphopt()
    elif algorithm == "circle":
        layout_coords = graph.layout_circle()
    elif algorithm == "dh":
        layout_coords = graph.layout_davidson_harel()
    elif algorithm == "random":
        layout_coords = graph.layout_random()
    else:
        layout_coords = graph.layout_fruchterman_reingold(niter=3000, grid="auto")
        
    raw_xs = [c[0] for c in layout_coords]
    raw_ys = [c[1] for c in layout_coords]
    min_x, max_x = min(raw_xs), max(raw_xs)
    min_y, max_y = min(raw_ys), max(raw_ys)
    
    range_x = max(max_x - min_x, 1e-6)
    range_y = max(max_y - min_y, 1e-6)
    
    normalized = []
    for idx in range(len(graph.vs)):
        new_x = ((layout_coords[idx][0] - min_x) / range_x) * 1000.0
        new_y = ((layout_coords[idx][1] - min_y) / range_y) * 1000.0
        normalized.append((new_x, new_y))
    return normalized

@app.route('/api/upload-grid', methods=['POST'])
def upload_grid():
    try:
        if 'file' not in request.files:
            return jsonify({"error": "No file part"}), 400
        
        file = request.files['file']
        if file.filename == '':
            return jsonify({"error": "No selected file"}), 400
            
        file_content = file.read()
        global LATEST_RAW_FILE
        fd, temp_path = tempfile.mkstemp(suffix='.raw')
        with os.fdopen(fd, 'wb') as f:
            f.write(file_content)
        LATEST_RAW_FILE = temp_path
            
        lines = file_content.decode('utf-8').splitlines()
        file_iterator = iter(lines)
        
        from grid_viz.parser.psse_parser import BusRecord, EdgeRecord, ParseResult
        
        current_section = "HEADER"
        header_count = 0
        states = ["HEADER", "BUSES", "LOADS", "FIXED SHUNTS", "GENERATORS", "BRANCHES", "DONE"]
        state_idx = 0
        
        buses = {}
        edges_list = []
        valid_buses = set()
        
        for line in file_iterator:
            line = line.strip()
            
            if current_section == "HEADER":
                header_count += 1
                if header_count >= 3:
                    state_idx += 1
                    current_section = states[state_idx]
                continue
                
            if line.startswith('0 /') or line == '0' or line.startswith('0,'):
                state_idx += 1
                if state_idx < len(states):
                    current_section = states[state_idx]
                if current_section == "DONE":
                    break
                continue
                
            cols = line.split(',')
            
            if current_section == "BUSES":
                if len(cols) >= 4:
                    try:
                        node_id = int(cols[0])
                        name = cols[1].replace("'", "").strip()
                        base_kv = float(cols[2])
                        ide = int(cols[3])
                        valid_buses.add(node_id)
                        buses[node_id] = BusRecord(
                            bus_id=node_id, name=name, base_kv=base_kv,
                            ide=ide, area=0, zone=0, vm=1.0, va=0.0
                        )
                    except ValueError:
                        pass
                        
            elif current_section == "BRANCHES":
                if len(cols) >= 14:
                    try:
                        from_bus = int(cols[0])
                        to_bus = int(cols[1])
                        status = int(cols[13])
                        if status == 1:
                            edges_list.append(EdgeRecord(
                                source=from_bus, target=to_bus, 
                                edge_type='branch', status=status
                            ))
                    except ValueError:
                        pass
                        
        result = ParseResult(buses=buses, edges=edges_list, valid_bus_ids=valid_buses)
        graph = from_parse_result(result)
        
        # Build igraph.Graph for physics layout
        bus_ids = sorted(buses.keys())
        id_to_index = {bid: idx for idx, bid in enumerate(bus_ids)}
        ig_edges = [(id_to_index[e.source], id_to_index[e.target]) for e in edges_list if e.source in id_to_index and e.target in id_to_index]
        
        ig_graph = ig.Graph(n=len(bus_ids), edges=ig_edges, directed=False)
        
        # Kamada-Kawai/Fruchterman-Reingold hybrid
        algorithm = "kk" if len(ig_graph.vs) < 1000 else "fr"
        normalized_positions_list = apply_layout_and_normalize(ig_graph, algorithm)
        
        normalized_positions = {bid: normalized_positions_list[idx] for idx, bid in enumerate(bus_ids)}
        
        total_islands = len(graph.component_sizes)
        
        nodes_json = []
        for b in result.buses.values():
            if b.bus_id in normalized_positions:
                pos = normalized_positions[b.bus_id]
                nodes_json.append({
                    "id": int(b.bus_id),
                    "x": float(pos[0]),
                    "y": float(pos[1]),
                    "type": int(b.ide),
                    "name": str(b.name),
                    "base_kv": float(b.base_kv),
                    "island_id": graph.component_id.get(b.bus_id, 0)
                })
        
        edges_json = []
        for e in result.edges:
            if e.source in normalized_positions and e.target in normalized_positions:
                edges_json.append({
                    "source": int(e.source),
                    "target": int(e.target),
                    "status": int(e.status),
                    "island_id": graph.component_id.get(e.source, 0)
                })
        
        return jsonify({
            "nodes": nodes_json,
            "edges": edges_json,
            "total_islands": total_islands
        })
        
    except Exception as e:
        trace = traceback.format_exc()
        print(trace)
        return jsonify({"error": str(e), "trace": trace}), 500

@app.route('/api/update-layout', methods=['POST'])
def update_layout():
    try:
        data = request.json
        nodes = data.get('nodes', [])
        edges = data.get('edges', [])
        algorithm = data.get('algorithm', 'fr')
        
        if not nodes:
            return jsonify({"nodes": nodes})
            
        bus_ids = [n['id'] for n in nodes]
        id_to_index = {bid: idx for idx, bid in enumerate(bus_ids)}
        
        ig_edges = []
        for e in edges:
            if e['source'] in id_to_index and e['target'] in id_to_index:
                ig_edges.append((id_to_index[e['source']], id_to_index[e['target']]))
                
        ig_graph = ig.Graph(n=len(bus_ids), edges=ig_edges, directed=False)
        normalized_positions_list = apply_layout_and_normalize(ig_graph, algorithm)
        
        for idx, node in enumerate(nodes):
            node['x'] = normalized_positions_list[idx][0]
            node['y'] = normalized_positions_list[idx][1]
            
        node_dict = {n['id']: n for n in nodes}
        for edge in edges:
            src = node_dict.get(edge['source'])
            tgt = node_dict.get(edge['target'])
            if src and tgt:
                edge['source_x'] = src['x']
                edge['source_y'] = src['y']
                edge['target_x'] = tgt['x']
                edge['target_y'] = tgt['y']
            
        return jsonify({"nodes": nodes, "edges": edges})
    except Exception as e:
        trace = traceback.format_exc()
        print(trace)
        return jsonify({"error": str(e), "trace": trace}), 500

@app.route('/api/run-power-flow', methods=['POST'])
def run_power_flow():
    try:
        global LATEST_RAW_FILE
        if not LATEST_RAW_FILE or not os.path.exists(LATEST_RAW_FILE):
            return jsonify({"error": "No .raw file found on server. Please upload again."}), 400
            
        data = request.json
        nodes = data.get('nodes', [])
        
        net = from_pti(LATEST_RAW_FILE)
        pp.runpp(net)
        
        for node in nodes:
            bus_id = node['id']
            try:
                node['voltage_pu'] = float(net.res_bus.vm_pu[bus_id])
            except Exception:
                pass
                
        return jsonify({"nodes": nodes})
    except Exception as e:
        trace = traceback.format_exc()
        print(trace)
        return jsonify({"error": str(e), "trace": trace}), 500

@app.route('/api/generate-heatmap', methods=['POST'])
def generate_heatmap():
    try:
        data = request.json
        nodes = data.get('nodes', [])
        for node in nodes:
            # Mock voltage PU perturbations
            node['voltage_pu'] = round(random.uniform(0.85, 1.15), 3)
        return jsonify({"nodes": nodes})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    app.run(port=5000, debug=True)
