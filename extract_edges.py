import csv


def extract_edges(filename, edges_filename):
    edges = set()
    vertices = set()
    valid_buses=set()
    current_section = None
    print("starting")
    with open(filename,"r") as lines:
        file_iterator = iter(lines)
        for line in file_iterator:
            line = line.strip()
            

            if not line or line.startswith('@!'):
                continue

            if line.startswith('0 /') or line.startswith('0,'):
                line = line.upper()
                if 'BEGIN BUS DATA' in line:
                    current_section = "BUS"
                elif 'BEGIN BRANCH DATA' in line:
                    current_section = "BRANCH"
                elif 'BEGIN TRANSFORMER DATA' in line:
                    current_section = "TRANSFORMER"
                elif 'BEGIN SYSTEM SWITCHING DEVICE DATA' in line: 
                    current_section = "SWITCH"
                else:
                    current_section = "OTHER"
                continue

            parts = line.split(',')
            if current_section == "BUS":
                if len(parts) >= 4:
                    try:
                        bus_id = int(parts[0].strip())
                        ide = int(parts[3].strip())
                        if ide != 4:
                            valid_buses.add(bus_id)
                    except ValueError:
                        continue
            
            \
            elif current_section in ["BRANCH", "SWITCH"]:
                if len(parts) >= 24:
                    try:
                        u = int(parts[0].strip())
                        v = int(parts[1].strip())
                        
                        status = 1 
                        try:
                            if current_section == "BRANCH":
                                status = int(float(parts[23].strip()))
                        except:
                            pass
                        if status != 0: 
                            edges.add((u,v))
                    except ValueError:
                        continue
                        
            elif current_section == "TRANSFORMER":
                if len(parts) >= 3:
                    try:
                        u = int(parts[0].strip())
                        v = int(parts[1].strip())
                        k_str = parts[2].strip() # Check for 3rd winding
                        
                        is_3_winding = False
                        if k_str.isdigit() and int(k_str) > 0:
                            is_3_winding = True

                        if u in valid_buses and v in valid_buses:
                            edges.add((u,v))
                            
                        # THE SKIP LOGIC
                        lines_to_skip = 4 if is_3_winding else 3
                        for _ in range(lines_to_skip):
                            next(file_iterator, None) # Skip the impedance floats
                            
                    except ValueError:
                        continue


    print(f"found {len(edges)} edges")
    print(f"Found {len(valid_buses)} valid buses")
    with open(edges_filename,'w',newline='') as csvfile:
        fd = csv.writer(csvfile)
        fd.writerow(['source', 'target'])
        for u,v in edges:
            try :
                u = int(u)
                v = int(v) 
                fd.writerow([u,v])
            except ValueError:
                continue
    
    print("edges done!")
    
    # print(f"found {len(vertices)} vertices")
    # with open(vertices_filename,'w',newline='') as csvfile:
    #     fd = csv.writer(csvfile)
    #     for v in vertices:
    #         try :
    #             v = int(v) 
    #             fd.writerow([v])
    #         except ValueError:
    #             continue
    



edges =extract_edges('grid.raw', 'edges.csv')



