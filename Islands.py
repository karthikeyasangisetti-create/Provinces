import csv

def dfs(adj_list,start,visited):
    stack=[]
    stack.append(start)
    size=0
    visited.add(start)
    while(stack):
        node =stack.pop()

        size+=1
        for neigh in adj_list[node]:
            if neigh not in visited:
                visited.add(neigh)
                stack.append(neigh)
    return size

def islands(adj_list,islandsizesfile):
    visited = set()
    cnt =0
    with open(islandsizesfile,'w',newline='') as csvfile:
        fd = csv.writer(csvfile)
        fd.writerow(["Island_ID", "Size"])
        for node,neigh in adj_list.items():
            if(node in visited): continue
            cnt+=1
            size =0
            component_size = dfs(adj_list, node, visited)
            
            fd.writerow([f"Island {cnt} size: {component_size}"])
    return cnt