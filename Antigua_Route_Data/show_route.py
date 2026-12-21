"""Interactive Antigua road router. Run with: python show_route.py"""

from heapq import heappop, heappush
from itertools import count
from math import cos, radians, sin, sqrt, atan2
from pathlib import Path
from time import perf_counter

import networkx as nx
import osmnx as ox
from flask import Flask, jsonify, render_template, request

HERE = Path(__file__).resolve().parent
GRAPH_PATH = HERE / "antigua.graphml"
app = Flask(__name__)
print(f"Loading road graph from {GRAPH_PATH} ...")
G = ox.load_graphml(GRAPH_PATH)
print(f"Ready: {G.number_of_nodes():,} nodes and {G.number_of_edges():,} directed edges")


def distance_m(a, b, heuristic):
    """Straight-line heuristic in metres, or zero for Dijkstra's baseline."""
    if heuristic == "zero":
        return 0.0
    lat1, lon1 = a
    lat2, lon2 = b
    if heuristic == "euclidean":
        # 3D straight-line chord on a sphere: Euclidean and always <= arc distance.
        p1, p2 = radians(lat1), radians(lat2)
        dl = radians(lon2 - lon1)
        chord_sq = 2 * 6371000**2 * (1 - (sin(p1) * sin(p2) + cos(p1) * cos(p2) * cos(dl)))
        return sqrt(max(0.0, chord_sq))
    p1, p2 = radians(lat1), radians(lat2)
    dp, dl = p2 - p1, radians(lon2 - lon1)
    h = sin(dp / 2) ** 2 + cos(p1) * cos(p2) * sin(dl / 2) ** 2
    return 2 * 6371000 * atan2(sqrt(h), sqrt(max(0.0, 1 - h)))


def Djikstra(start, goal):
    serial = count()
    frontier = [(0.0, next(serial), start)]
    came_from = {}
    cost = {start: 0.0}
    expanded = 0
    settled = set()
    while frontier:
        _, _, node = heappop(frontier)
        if node in settled:
            continue
        if node == goal:
            path = [goal]
            while path[-1] != start:
                path.append(came_from[path[-1]])
            return list(reversed(path)), expanded
        settled.add(node)
        expanded += 1
        for neighbour, edge_bundle in G[node].items():
            edge = min(edge_bundle.values(), key=lambda item: item.get("length", float("inf")))
            new_cost = cost[node] + float(edge.get("length", 0))
            if new_cost < cost.get(neighbour, float("inf")):
                cost[neighbour] = new_cost
                came_from[neighbour] = node
                heappush(frontier, (new_cost, next(serial), neighbour))
    raise nx.NetworkXNoPath("No road route connects these points.")

def astar(start, goal, heuristic):
    goal_xy = (G.nodes[goal]["y"], G.nodes[goal]["x"])
    start_xy = (G.nodes[start]["y"], G.nodes[start]["x"])
    serial = count()
    frontier = [(distance_m(start_xy, goal_xy, heuristic), next(serial), start)]
    came_from = {}
    cost = {start: 0.0}
    expanded = 0
    settled = set()
    while frontier:
        _, _, node = heappop(frontier)
        if node in settled:
            continue
        if node == goal:
            path = [goal]
            while path[-1] != start:
                path.append(came_from[path[-1]])
            return list(reversed(path)), expanded
        settled.add(node)
        expanded += 1
        for neighbour, edge_bundle in G[node].items():
            edge = min(edge_bundle.values(), key=lambda item: item.get("length", float("inf")))
            new_cost = cost[node] + float(edge.get("length", 0))
            if new_cost < cost.get(neighbour, float("inf")):
                cost[neighbour] = new_cost
                came_from[neighbour] = node
                xy = (G.nodes[neighbour]["y"], G.nodes[neighbour]["x"])
                priority = new_cost + distance_m(xy, goal_xy, heuristic)
                heappush(frontier, (priority, next(serial), neighbour))
    raise nx.NetworkXNoPath("No road route connects these points.")


def dijkstra(start, goal):
    """Dijkstra is A* with a zero heuristic."""
    return astar(start, goal, "zero")


@app.get("/")
def index():
    return render_template("map.html")


@app.post("/api/route")
def route():
    data = request.get_json(force=True)
    try:
        # Leaflet calls longitude "lng"; also accept the conventional API key "lon".
        start = (float(data["start"]["lat"]), float(data["start"].get("lon", data["start"].get("lng"))))
        end = (float(data["end"]["lat"]), float(data["end"].get("lon", data["end"].get("lng"))))
    except (KeyError, TypeError, ValueError):
        return jsonify(error="Choose both a start and an end point on the map."), 400
    algorithm = data.get("algorithm", "astar")
    if algorithm not in {"astar", "dijkstra"}:
        return jsonify(error="Choose A* or Dijkstra as the search algorithm."), 400
    heuristic = data.get("heuristic", "haversine")
    if algorithm == "astar" and heuristic not in {"euclidean", "haversine"}:
        return jsonify(error="Choose Euclidean or Haversine."), 400

    try:
        start_node = ox.distance.nearest_nodes(G, X=start[1], Y=start[0])
        end_node = ox.distance.nearest_nodes(G, X=end[1], Y=end[0])
        began = perf_counter()
        if algorithm == "dijkstra":
            nodes, expanded = dijkstra(start_node, end_node)
        else:
            nodes, expanded = astar(start_node, end_node, heuristic)
        elapsed_ms = (perf_counter() - began) * 1000
    except (nx.NetworkXNoPath, ValueError) as exc:
        return jsonify(error=str(exc)), 422

    coords = []
    total_m = 0.0
    for u, v in zip(nodes, nodes[1:]):
        edge = min(G[u][v].values(), key=lambda item: item.get("length", float("inf")))
        total_m += float(edge.get("length", 0))
        if "geometry" in edge:
            segment = [(lat, lon) for lon, lat in edge["geometry"].coords]
        else:
            segment = [(G.nodes[u]["y"], G.nodes[u]["x"]), (G.nodes[v]["y"], G.nodes[v]["x"])]
        if coords and segment and coords[-1] == segment[0]:
            segment = segment[1:]
        coords.extend(segment)
    if not coords:
        coords = [[G.nodes[start_node]["y"], G.nodes[start_node]["x"]]]

    return jsonify(
        coordinates=coords,
        start_snap={"lat": G.nodes[start_node]["y"], "lon": G.nodes[start_node]["x"]},
        end_snap={"lat": G.nodes[end_node]["y"], "lon": G.nodes[end_node]["x"]},
        distance_km=total_m / 1000,
        expanded=expanded,
        elapsed_ms=elapsed_ms,
        algorithm="Dijkstra" if algorithm == "dijkstra" else "A*",
        algorithm_code=algorithm,
        heuristic=heuristic if algorithm == "astar" else None,
        heuristic_label=heuristic.capitalize() if algorithm == "astar" else "Not used (h = 0)",
    )


if __name__ == "__main__":
    print("Open http://127.0.0.1:5000 in your browser (Ctrl+C to stop).")
    app.run(host="127.0.0.1", port=5000, debug=False)
