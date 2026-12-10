import osmnx as ox
import networkx as nx
from collections import Counter

# Steps 1-3: load filtered XML -> directed graph (bidirectional=False respects oneway tags)
G = ox.graph_from_xml("antigua_drive.osm", bidirectional=False, simplify=True, retain_all=True)
print("Loaded:", type(G).__name__, G.number_of_nodes(), "nodes,", G.number_of_edges(), "edges, directed =", G.is_directed())

comps = sorted(nx.strongly_connected_components(G), key=len, reverse=True)
print("Strongly connected components:", len(comps), "| largest:", len(comps[0]), "| next 5:", [len(c) for c in comps[1:6]])

G.remove_edges_from(list(nx.selfloop_edges(G)))  # drop self-loops (useless for routing)

# Keep the largest strongly connected component so every origin-destination pair is reachable
G = ox.truncate.largest_component(G, strongly=True)
print("After LSCC:", G.number_of_nodes(), "nodes,", G.number_of_edges(), "edges")

# Step 4: edge weight = road length in metres
G = ox.distance.add_edge_lengths(G)

hw = Counter()
for _,_,d in G.edges(data=True):
    h = d.get("highway"); hw[tuple(h) if isinstance(h, list) else h] += 1
print("Highway types:", hw.most_common(10))
n_one = sum(1 for _,_,d in G.edges(data=True) if d.get("oneway") is True or d.get("oneway") == "True")
print("Edges flagged oneway:", n_one)
lens = [d["length"] for _,_,d in G.edges(data=True)]
print(f"Edge length m: min {min(lens):.1f}, mean {sum(lens)/len(lens):.1f}, max {max(lens):.1f}, total {sum(lens)/1000:.0f} km")
ys=[d['y'] for _,d in G.nodes(data=True)]; xs=[d['x'] for _,d in G.nodes(data=True)]
print(f"Bounds lat {min(ys):.3f}..{max(ys):.3f}, lon {min(xs):.3f}..{max(xs):.3f}")

# Verify one-ways really are one-directional: count edges with no reverse counterpart
no_rev = sum(1 for u,v in set((u,v) for u,v,_ in G.edges(keys=True) for _ in [0] ) if not G.has_edge(v,u))
print("Directed edges (u,v) with no (v,u):", no_rev)

ox.save_graphml(G, "antigua.graphml")
print("Saved antigua.graphml")
