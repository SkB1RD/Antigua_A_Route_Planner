import osmnx as ox
import networkx as nx
import folium
import webbrowser, os

G = ox.load_graphml("antigua.graphml")

# (lat, lon) - change these to any two places on Antigua
origin = (17.1210, -61.8468)   # St. John's
dest   = (17.0074, -61.7625)   # English Harbour

# Snap each point to the nearest road node (note: x = lon, y = lat)
o = ox.distance.nearest_nodes(G, X=origin[1], Y=origin[0])
d = ox.distance.nearest_nodes(G, X=dest[1],   Y=dest[0])

# Placeholder routing; swap in your own A* later, it just needs to return a list of node ids
route = nx.astar_path(G, o, d, weight="length")
dist_km = nx.path_weight(G, route, weight="length") / 1000
print(f"{len(route)} nodes, {dist_km:.2f} km")

# Build a smooth line using each road's real geometry (not just straight lines between nodes)
coords = []
for u, v in zip(route[:-1], route[1:]):
    edge = min(G[u][v].values(), key=lambda e: e["length"])
    if "geometry" in edge:
        pts = [(lat, lon) for lon, lat in edge["geometry"].coords]
    else:
        pts = [(G.nodes[u]["y"], G.nodes[u]["x"]), (G.nodes[v]["y"], G.nodes[v]["x"])]
    coords.extend(pts)

# Draw the map
m = folium.Map(location=origin, zoom_start=12, tiles="OpenStreetMap")
folium.PolyLine(coords, color="#1a73e8", weight=6, opacity=0.85,
                tooltip=f"{dist_km:.2f} km").add_to(m)
folium.Marker(origin, tooltip="Start", icon=folium.Icon(color="green")).add_to(m)
folium.Marker(dest,   tooltip="End",   icon=folium.Icon(color="red")).add_to(m)
m.fit_bounds(coords)

m.save("route_map.html")
webbrowser.open("file://" + os.path.abspath("route_map.html"))