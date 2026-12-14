"use client";

import React, { useState } from 'react';
import { Sun, Moon } from 'lucide-react';
import GridMap, { Node, Edge } from '../components/GridMap';

export default function Home() {
  const [nodes, setNodes] = useState<Node[]>([]);
  const [edges, setEdges] = useState<Edge[]>([]);
  const [loading, setLoading] = useState(false);
  const [selectedNode, setSelectedNode] = useState<Node | null>(null);
  
  const [searchedNode, setSearchedNode] = useState<Node | null>(null);
  const [searchInput, setSearchInput] = useState('');

  const [layerToggles, setLayerToggles] = useState({
    branches: true,
    labels: true,
    generators: true,
  });

  const [activeTab, setActiveTab] = useState<'properties' | 'analysis' | 'display'>('properties');
  const [isDarkMode, setIsDarkMode] = useState(false);
  
  const [nodeSizeMultiplier, setNodeSizeMultiplier] = useState(1.0);
  const [edgeWidthMultiplier, setEdgeWidthMultiplier] = useState(1.0);
  const [layoutAlgo, setLayoutAlgo] = useState('fr');
  
  const [totalIslands, setTotalIslands] = useState(0);
  const [selectedIsland, setSelectedIsland] = useState<number | 'ALL'>('ALL');

  const handleFileUpload = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;

    setLoading(true);
    const formData = new FormData();
    formData.append('file', file);

    try {
      const response = await fetch('http://127.0.0.1:5000/api/upload-grid', {
        method: 'POST',
        body: formData,
      });
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      const data = await response.json();
      setNodes(data.nodes || []);
      setEdges(data.edges || []);
      setTotalIslands(data.total_islands || 0);
      setSelectedIsland('ALL');
      setSelectedNode(null);
      setSearchedNode(null);
    } catch (error) {
      console.error('Error uploading file:', error);
      alert('Failed to process grid. Check console for details.');
    } finally {
      setLoading(false);
    }
  };

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (!searchInput.trim()) return;
    const found = nodes.find(n => n.id.toString() === searchInput.trim());
    if (found) {
      setSearchedNode(found);
      setSelectedNode(found);
      setActiveTab('properties');
    } else {
      alert(`Bus ID ${searchInput} not found in the grid.`);
    }
  };

  const handleNodeDrag = (draggedNode: Node) => {
    setNodes(prev => prev.map(n => n.id === draggedNode.id ? draggedNode : n));
    if (selectedNode && selectedNode.id === draggedNode.id) {
      setSelectedNode(draggedNode);
    }
  };

  const handlePowerFlow = async () => {
    try {
      const response = await fetch('http://127.0.0.1:5000/api/run-power-flow', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ nodes })
      });
      const data = await response.json();
      if (data.nodes) setNodes(data.nodes);
    } catch (error) {
      console.error(error);
    }
  };

  const handleHeatmap = async () => {
    try {
      const response = await fetch('http://127.0.0.1:5000/api/generate-heatmap', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ nodes }),
      });
      if (response.ok) {
        const data = await response.json();
        setNodes(data.nodes);
      }
    } catch (err) {
      console.error(err);
    }
  };

  const handleLayoutChange = async (e: React.ChangeEvent<HTMLSelectElement>) => {
    const newAlgo = e.target.value;
    setLayoutAlgo(newAlgo);
    
    if (nodes.length === 0) return;
    
    try {
      const response = await fetch('http://127.0.0.1:5000/api/update-layout', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ nodes, edges, algorithm: newAlgo }),
      });
      if (response.ok) {
        const data = await response.json();
        setNodes(data.nodes);
        setEdges(data.edges);
      }
    } catch (err) {
      console.error('Failed to update layout', err);
    }
  };

  const visibleNodes = selectedIsland === 'ALL' ? nodes : nodes.filter(n => n.island_id === selectedIsland);
  const visibleEdges = selectedIsland === 'ALL' ? edges : edges.filter(e => e.island_id === selectedIsland);

  return (
    <div className={isDarkMode ? "dark" : ""}>
      <div className="flex flex-col h-screen bg-gray-50 dark:bg-slate-950 text-gray-900 dark:text-gray-100 overflow-hidden font-sans transition-colors duration-200">
        
        {/* Top Navigation */}
        <header className="flex items-center justify-between px-4 py-2 bg-gray-200 dark:bg-slate-900 border-b border-gray-300 dark:border-slate-800 shadow-sm z-20 shrink-0 transition-colors duration-200">
          <div className="flex items-center gap-4">
            <h1 className="text-lg font-bold tracking-tight text-blue-900 dark:text-blue-400 border-r border-gray-400 dark:border-slate-700 pr-4">PSSE Visualizer</h1>
            
            <form onSubmit={handleSearch} className="flex items-center">
              <input 
                type="text" 
                placeholder="Search Bus ID..." 
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                className="px-2 py-1 text-sm border border-gray-400 dark:border-slate-700 rounded-l focus:outline-none focus:border-blue-500 bg-white dark:bg-slate-800 dark:text-white"
              />
              <button type="submit" className="px-3 py-1 text-sm bg-gray-300 dark:bg-slate-700 border border-l-0 border-gray-400 dark:border-slate-700 rounded-r hover:bg-gray-400 dark:hover:bg-slate-600 transition-colors">
                Find
              </button>
            </form>

            {totalIslands > 0 && (
              <select 
                value={selectedIsland} 
                onChange={(e) => setSelectedIsland(e.target.value === 'ALL' ? 'ALL' : parseInt(e.target.value))}
                className="ml-4 px-2 py-1 text-sm border border-gray-400 dark:border-slate-700 rounded bg-white dark:bg-slate-800 dark:text-white"
              >
                <option value="ALL">All Islands ({totalIslands})</option>
                {[...Array(totalIslands)].map((_, i) => (
                  <option key={i} value={i}>Island {i}</option>
                ))}
              </select>
            )}
          </div>

          <div className="flex items-center gap-4 text-sm font-medium">
            <label className="flex items-center gap-1 cursor-pointer">
              <input type="checkbox" checked={layerToggles.branches} onChange={(e) => setLayerToggles(t => ({...t, branches: e.target.checked}))} />
              Branches
            </label>
            <label className="flex items-center gap-1 cursor-pointer">
              <input type="checkbox" checked={layerToggles.generators} onChange={(e) => setLayerToggles(t => ({...t, generators: e.target.checked}))} />
              Generators
            </label>
            <label className="flex items-center gap-1 cursor-pointer pr-4 border-r border-gray-400 dark:border-slate-700">
              <input type="checkbox" checked={layerToggles.labels} onChange={(e) => setLayerToggles(t => ({...t, labels: e.target.checked}))} />
              Labels
            </label>
            
            <button 
              onClick={() => setIsDarkMode(!isDarkMode)} 
              className="p-1.5 rounded-full hover:bg-gray-300 dark:hover:bg-slate-800 transition-colors"
              title="Toggle Dark Mode"
            >
              {isDarkMode ? <Sun size={18} className="text-yellow-400" /> : <Moon size={18} className="text-slate-700" />}
            </button>
          </div>
        </header>

        <div className="flex flex-1 overflow-hidden relative">
          {/* Sidebar */}
          <div className="w-[350px] flex-shrink-0 border-r border-gray-300 dark:border-slate-800 bg-gray-100 dark:bg-slate-900 flex flex-col z-10 shadow-sm relative transition-colors duration-200">
            
            {/* File Upload Section */}
            <div className="p-4 border-b border-gray-300 dark:border-slate-800 bg-gray-200 dark:bg-slate-900">
              <label className="block text-xs font-semibold uppercase text-gray-600 dark:text-gray-400 mb-2">Network Data (.raw)</label>
              <input 
                type="file" 
                accept=".raw" 
                onChange={handleFileUpload} 
                disabled={loading}
                className="block w-full text-xs text-gray-700 dark:text-gray-300
                  file:mr-2 file:py-1 file:px-2
                  file:rounded file:border file:border-gray-400 dark:file:border-slate-700
                  file:text-xs file:font-medium
                  file:bg-gray-100 dark:file:bg-slate-800 file:text-gray-800 dark:file:text-gray-200
                  hover:file:bg-gray-300 dark:hover:file:bg-slate-700 cursor-pointer bg-white dark:bg-slate-950 border border-gray-300 dark:border-slate-800 rounded p-1"
              />
              {loading && <p className="text-blue-600 dark:text-blue-400 text-xs mt-2 animate-pulse font-medium">Parsing and Laying out 30k+ edges...</p>}
            </div>

            {/* Tabs */}
            <div className="flex border-b border-gray-300 dark:border-slate-800 bg-gray-200 dark:bg-slate-900 text-xs font-semibold">
              <button 
                className={`flex-1 py-2 border-r border-gray-300 dark:border-slate-800 ${activeTab === 'properties' ? 'bg-white dark:bg-slate-950 border-b-0 text-blue-700 dark:text-blue-400' : 'text-gray-600 dark:text-gray-400 hover:bg-gray-300 dark:hover:bg-slate-800'}`}
                onClick={() => setActiveTab('properties')}
              >
                Properties
              </button>
              <button 
                className={`flex-1 py-2 border-r border-gray-300 dark:border-slate-800 ${activeTab === 'analysis' ? 'bg-white dark:bg-slate-950 border-b-0 text-blue-700 dark:text-blue-400' : 'text-gray-600 dark:text-gray-400 hover:bg-gray-300 dark:hover:bg-slate-800'}`}
                onClick={() => setActiveTab('analysis')}
              >
                Analysis
              </button>
              <button 
                className={`flex-1 py-2 ${activeTab === 'display' ? 'bg-white dark:bg-slate-950 border-b-0 text-blue-700 dark:text-blue-400' : 'text-gray-600 dark:text-gray-400 hover:bg-gray-300 dark:hover:bg-slate-800'}`}
                onClick={() => setActiveTab('display')}
              >
                Display
              </button>
            </div>

            {/* Tab Content */}
            <div className="flex-1 overflow-y-auto bg-white dark:bg-slate-950 p-4 transition-colors duration-200">
              {activeTab === 'properties' && (
                selectedNode ? (
                  <div>
                    <h2 className="text-sm font-bold border-b border-gray-300 dark:border-slate-800 pb-1 mb-3 text-gray-800 dark:text-gray-200">Bus {selectedNode.id}</h2>
                    <table className="w-full text-xs text-left border-collapse">
                      <tbody>
                        <tr className="border-b border-gray-100 dark:border-slate-800">
                          <th className="py-1 font-semibold text-gray-600 dark:text-gray-400 w-1/3">Name</th>
                          <td className="py-1 font-mono text-gray-900 dark:text-gray-300">{selectedNode.name || 'N/A'}</td>
                        </tr>
                        <tr className="border-b border-gray-100 dark:border-slate-800 bg-gray-50 dark:bg-slate-900">
                          <th className="py-1 font-semibold text-gray-600 dark:text-gray-400">IDE (Type)</th>
                          <td className="py-1 font-mono text-gray-900 dark:text-gray-300">
                            {selectedNode.type} 
                            {selectedNode.type === 3 && ' (Slack)'}
                            {selectedNode.type === 2 && ' (Gen)'}
                            {selectedNode.type === 1 && ' (Load)'}
                          </td>
                        </tr>
                        <tr className="border-b border-gray-100 dark:border-slate-800">
                          <th className="py-1 font-semibold text-gray-600 dark:text-gray-400">Base kV</th>
                          <td className="py-1 font-mono text-gray-900 dark:text-gray-300">{selectedNode.base_kv}</td>
                        </tr>
                        <tr className="border-b border-gray-100 dark:border-slate-800 bg-gray-50 dark:bg-slate-900">
                          <th className="py-1 font-semibold text-gray-600 dark:text-gray-400">Layout X</th>
                          <td className="py-1 font-mono text-gray-900 dark:text-gray-300">{selectedNode.x.toFixed(2)}</td>
                        </tr>
                        <tr className="border-b border-gray-100 dark:border-slate-800">
                          <th className="py-1 font-semibold text-gray-600 dark:text-gray-400">Layout Y</th>
                          <td className="py-1 font-mono text-gray-900 dark:text-gray-300">{selectedNode.y.toFixed(2)}</td>
                        </tr>
                        {selectedNode.mw !== undefined && (
                          <tr className="border-b border-gray-100 dark:border-slate-800 bg-gray-50 dark:bg-slate-900">
                            <th className="py-1 font-semibold text-gray-600 dark:text-gray-400">MW Injection</th>
                            <td className="py-1 font-mono text-gray-900 dark:text-gray-300">{selectedNode.mw.toFixed(2)}</td>
                          </tr>
                        )}
                        {selectedNode.mvar !== undefined && (
                          <tr className="border-b border-gray-100 dark:border-slate-800">
                            <th className="py-1 font-semibold text-gray-600 dark:text-gray-400">MVAR Injection</th>
                            <td className="py-1 font-mono text-gray-900 dark:text-gray-300">{selectedNode.mvar.toFixed(2)}</td>
                          </tr>
                        )}
                        {selectedNode.voltage_pu !== undefined && (
                          <tr className="border-b border-gray-100 dark:border-slate-800 bg-gray-50 dark:bg-slate-900">
                            <th className="py-1 font-semibold text-gray-600 dark:text-gray-400">Voltage (pu)</th>
                            <td className="py-1 font-mono text-gray-900 dark:text-gray-300">{selectedNode.voltage_pu.toFixed(3)}</td>
                          </tr>
                        )}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <div className="h-full flex items-center justify-center text-gray-400 dark:text-gray-600 text-xs italic text-center p-4">
                    Select a busbar on the diagram or use the search bar to inspect properties.
                  </div>
                )
              )}
              
              {activeTab === 'analysis' && (
                <div className="text-xs text-gray-800 dark:text-gray-300 space-y-4">
                  <div className="border border-gray-300 dark:border-slate-800 rounded bg-gray-50 dark:bg-slate-900 p-3">
                    <h3 className="font-semibold mb-2">AC Power Flow</h3>
                    <p className="text-gray-500 dark:text-gray-400 mb-2">Execute Full Newton-Raphson Load Flow via API</p>
                    <button 
                      onClick={handlePowerFlow}
                      className="w-full py-1.5 bg-blue-600 text-white rounded font-medium hover:bg-blue-700 transition"
                    >
                      Run AC Power Flow
                    </button>
                  </div>
                  
                  <div className="border border-gray-300 dark:border-slate-800 rounded bg-gray-50 dark:bg-slate-900 p-3">
                    <h3 className="font-semibold mb-2">N-1 Contingency Analysis</h3>
                    <label className="block text-gray-600 dark:text-gray-400 mb-1">Select Branch to Trip</label>
                    <select className="w-full border border-gray-300 dark:border-slate-700 rounded px-2 py-1 mb-2 bg-white dark:bg-slate-800">
                      <option>Select Branch...</option>
                      {edges.slice(0, 10).map((e, idx) => (
                        <option key={idx}>Branch {e.source} - {e.target}</option>
                      ))}
                    </select>
                    <button className="w-full py-1.5 bg-red-600 text-white rounded font-medium hover:bg-red-700 transition">Simulate Outage</button>
                  </div>
                </div>
              )}

              {activeTab === 'display' && (
                <div className="text-xs text-gray-800 dark:text-gray-300 space-y-3">
                  <h3 className="font-semibold mb-2 border-b border-gray-200 dark:border-slate-800 pb-1">Visual Settings</h3>
                  
                  <div className="border border-gray-300 dark:border-slate-800 rounded bg-gray-50 dark:bg-slate-900 p-3 mb-3">
                    <h4 className="font-semibold mb-2">Voltage Heatmap</h4>
                    <p className="text-gray-500 dark:text-gray-400 mb-2">Visualize network voltage profile (pu)</p>
                    <button 
                      onClick={handleHeatmap}
                      className="w-full py-1.5 bg-indigo-600 text-white rounded font-medium hover:bg-indigo-700 transition"
                    >
                      Generate Heatmap
                    </button>
                  </div>

                  <div className="border border-gray-300 dark:border-slate-800 rounded bg-gray-50 dark:bg-slate-900 p-3 mb-3 space-y-3">
                    <h4 className="font-semibold border-b border-gray-200 dark:border-slate-700 pb-1">Render Settings</h4>
                    <div>
                      <label className="flex justify-between text-gray-600 dark:text-gray-400 mb-1">
                        <span>Layout Engine</span>
                      </label>
                      <select 
                        value={layoutAlgo}
                        onChange={handleLayoutChange}
                        className="w-full px-2 py-1.5 text-sm border border-gray-400 dark:border-slate-700 rounded bg-white dark:bg-slate-800 text-gray-900 dark:text-white focus:outline-none focus:border-blue-500"
                      >
                        <option value="fr">Fruchterman-Reingold</option>
                        <option value="kk">Kamada-Kawai</option>
                        <option value="dh">Simulated Annealing (Min Crossings)</option>
                        <option value="lgl">Large Graph Layout (LGL)</option>
                        <option value="graphopt">Graphopt</option>
                        <option value="circle">Circular</option>
                        <option value="random">Random</option>
                      </select>
                    </div>
                    <div>
                      <label className="flex justify-between text-gray-600 dark:text-gray-400 mb-1">
                        <span>Node Size</span>
                        <span className="font-mono">{nodeSizeMultiplier.toFixed(1)}x</span>
                      </label>
                      <input 
                        type="range" min="0.2" max="3.0" step="0.1" 
                        value={nodeSizeMultiplier} onChange={(e) => setNodeSizeMultiplier(parseFloat(e.target.value))}
                        className="w-full accent-blue-600"
                      />
                    </div>
                    <div>
                      <label className="flex justify-between text-gray-600 dark:text-gray-400 mb-1">
                        <span>Line Width</span>
                        <span className="font-mono">{edgeWidthMultiplier.toFixed(1)}x</span>
                      </label>
                      <input 
                        type="range" min="0.2" max="3.0" step="0.1" 
                        value={edgeWidthMultiplier} onChange={(e) => setEdgeWidthMultiplier(parseFloat(e.target.value))}
                        className="w-full accent-blue-600"
                      />
                    </div>
                  </div>

                  <label className="flex items-center gap-2 cursor-pointer p-1 hover:bg-gray-50 dark:hover:bg-slate-800 rounded">
                    <input type="checkbox" className="rounded border-gray-300 dark:border-slate-700 text-blue-600 focus:ring-blue-500" />
                    <span>Show Flow Direction (Arrows)</span>
                  </label>
                </div>
              )}
            </div>
          </div>

          {/* Main Canvas */}
          <div className="relative w-full h-[calc(100vh-4rem)] min-h-[600px] bg-slate-50 dark:bg-slate-950">
            <GridMap 
              nodes={visibleNodes} 
              edges={visibleEdges} 
              onNodeSelect={(node) => setSelectedNode(node)} 
              onNodeDrag={handleNodeDrag}
              searchedNode={searchedNode}
              layerToggles={layerToggles}
              nodeSizeMultiplier={nodeSizeMultiplier}
              edgeWidthMultiplier={edgeWidthMultiplier}
            />
            {/* Graph Stats Overlay */}
            {(visibleNodes.length > 0 || visibleEdges.length > 0) && (
              <div className="absolute top-4 left-4 pointer-events-none bg-white/90 dark:bg-slate-800/90 backdrop-blur px-3 py-1.5 rounded border border-gray-300 dark:border-slate-700 shadow-sm text-xs font-mono text-gray-700 dark:text-gray-300">
                <div>Nodes: {visibleNodes.length.toLocaleString()}</div>
                <div>Edges: {visibleEdges.length.toLocaleString()}</div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
