# Antigua_A_Route_Planner

Interactive A* route planner for Antigua and Barbuda using the project's OpenStreetMap road graph.

## Run the map

Install the Python dependencies, then start the local map server:

powershell
cd Antigua_Route_Data
pip install osmnx networkx flask
python show_route.py


Open http://127.0.0.1:5000 in a browser. Select the start and destination by clicking the map, then choose the A* heuristic and press **Find route**. You can drag either pin to adjust its position; each point is snapped to the nearest road when a route is calculated.

The results panel shows route distance, expanded nodes, and search time. The Euclidean option uses the straight chord between Earth-centered coordinates; Haversine uses spherical great-circle distance. Both guide A* over the same directed road graph and edge-length cost.

Map tiles are provided by OpenStreetMap and require an internet connection.

## Project Group Members
Joshua Langford (500001773)
Che-Oumar Weston (500001890) 
Trevern Lamontagne (500002227)
