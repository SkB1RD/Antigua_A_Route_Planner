"""Validate A* and Dijkstra on repeatable Antigua routes.

Run from this directory with: python validate_routes.py
Writes validate_routes_results.csv beside this script.
"""

import csv
import statistics
import sys
from pathlib import Path
from time import perf_counter

import networkx as nx
import osmnx as ox

from show_route import G, astar, dijkstra


# Approximate locations are snapped to the nearest graph node, just like the UI.
ROUTES = [
    ("St Johns to English Harbour", (17.1175, -61.8456), (17.0079, -61.7650)),
    ("St Johns to airport", (17.1175, -61.8456), (17.1367, -61.7927)),
    ("Airport to English Harbour", (17.1367, -61.7927), (17.0079, -61.7650)),
]
REPEATS = 3
DISTANCE_TOLERANCE_M = 0.01
OUTPUT = Path(__file__).with_name("validate_routes_results.csv")


def path_length_m(path):
    """Sum the same minimum parallel-edge lengths used by the planner."""
    total = 0.0
    for u, v in zip(path, path[1:]):
        if not G.has_edge(u, v):
            raise ValueError(f"Path contains a missing edge: {u} -> {v}")
        edge = min(G[u][v].values(), key=lambda item: item.get("length", float("inf")))
        total += float(edge.get("length", 0))
    return total


def run_method(start_node, end_node, algorithm, heuristic):
    search = dijkstra if algorithm == "Dijkstra" else lambda s, g: astar(s, g, heuristic)
    times = []
    final_path = None
    final_expanded = None
    for _ in range(REPEATS):
        began = perf_counter()
        path, expanded = search(start_node, end_node)
        times.append((perf_counter() - began) * 1000)
        final_path, final_expanded = path, expanded
    if not final_path or final_path[0] != start_node or final_path[-1] != end_node:
        raise ValueError("Returned path does not connect the selected endpoints.")
    distance = path_length_m(final_path)
    return distance, final_expanded, statistics.median(times)


def main():
    rows = []
    failures = []
    print(f"Validating {len(ROUTES)} routes; {REPEATS} timed runs per method.")
    for route_name, start_xy, end_xy in ROUTES:
        start = ox.distance.nearest_nodes(G, X=start_xy[1], Y=start_xy[0])
        end = ox.distance.nearest_nodes(G, X=end_xy[1], Y=end_xy[0])
        methods = [("Dijkstra", "Not used (h = 0)", None)] + [
            ("A*", heuristic.capitalize(), heuristic)
            for heuristic in ("haversine", "euclidean")
        ]
        baseline_distance = None
        route_results = []
        for algorithm, heuristic_label, heuristic in methods:
            try:
                distance, expanded, median_ms = run_method(start, end, algorithm, heuristic)
                if algorithm == "Dijkstra":
                    baseline_distance = distance
                route_results.append({
                    "route": route_name,
                    "algorithm": algorithm,
                    "heuristic": heuristic_label,
                    "distance_km": distance / 1000,
                    "expanded_nodes": expanded,
                    "median_search_time_ms": median_ms,
                    "path_valid": True,
                    "distance_matches_dijkstra": "Pending",
                })
            except (nx.NetworkXNoPath, ValueError, KeyError) as exc:
                route_results.append({
                    "route": route_name,
                    "algorithm": algorithm,
                    "heuristic": heuristic_label,
                    "distance_km": "",
                    "expanded_nodes": "",
                    "median_search_time_ms": "",
                    "path_valid": False,
                    "distance_matches_dijkstra": False,
                    "error": str(exc),
                })

        for row in route_results:
            if row["path_valid"] and baseline_distance is not None:
                matches = abs(row["distance_km"] * 1000 - baseline_distance) <= DISTANCE_TOLERANCE_M
                row["distance_matches_dijkstra"] = matches
            else:
                row["distance_matches_dijkstra"] = False
            row["result"] = "PASS" if row["path_valid"] and row["distance_matches_dijkstra"] else "FAIL"
            if row["result"] == "FAIL":
                failures.append(f"{route_name}: {row['algorithm']} / {row['heuristic']}")
            rows.append(row)
            print(f"{row['result']:4} | {route_name:30} | {row['algorithm']:8} | {row['heuristic']}")

    fields = [
        "route", "algorithm", "heuristic", "distance_km", "expanded_nodes",
        "median_search_time_ms", "path_valid", "distance_matches_dijkstra", "result", "error",
    ]
    with OUTPUT.open("w", newline="", encoding="utf-8-sig") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nCSV report written to: {OUTPUT}")
    if failures:
        print(f"Validation failed for {len(failures)} method-route combination(s).")
        return 1
    print("All paths were valid and matched the Dijkstra distance within "
          f"{DISTANCE_TOLERANCE_M:g} m.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
