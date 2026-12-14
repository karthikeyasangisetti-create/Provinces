from collections import defaultdict


def build_graph(edges_filename):
    adjlist = defaultdict(list)
    with open(edges_filename,"r") as edges:
        for edge in edges:
            u,v = edge.strip().split(',')
            # u = edge[0]
            # v = edge[1]

            adjlist[u].append(v)
            adjlist[v].append(u)
    return adjlist

build_graph("edges.csv")


