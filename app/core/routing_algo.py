import networkx as nx
import numpy as np
import logging
from math import radians, sin, cos, sqrt, atan2

from app.core.graph_loader import GraphLoader

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# penalty factor for flooded segments (very large number multiplied by length)
# this forces Dijkstra to find alternative route if one exists
FLOOD_PENALTY_FACTOR = 1_000_000
# radius of the earth in kilometers (used for haversine distance)
EARTH_RADIUS_KM = 6371.0

# implements modified dijkstra algorithm to find the shortest path avoiding flooded segments in road network graph
class RoutingService:
    def __init__(self):
        logging.info("Initializing RoutingService...")
        self.loader = GraphLoader()
        self.graph = self.loader.get_graph()
        logging.info("Routing service ready")

    # calculates the haversine distance between two points (lat, lon) in km
    def _haversine_distance(self, p1: tuple, p2: tuple) -> float:
        lon1, lat1 = p1
        lon2, lat2 = p2

        # convert decimal degrees to radians
        lat1_rad, lon1_rad, lat2_rad, lon2_rad = map(radians, [lat1, lon1, lat2, lon2])

        dlon = lon2_rad - lon1_rad
        dlat = lat2_rad - lat1_rad

        a = sin(dlat / 2) ** 2 + cos(lat1_rad) * cos(lat2_rad) * sin(dlon / 2) ** 2
        c = 2 * atan2(sqrt(a), sqrt(1 - a))

        distance_km = EARTH_RADIUS_KM * c
        return distance_km

    # function iterates over all nodes and uses Haversine distance
    def _find_nearest_node(self, target_point: tuple) -> tuple:
        target_lat, target_lon = target_point

        min_distance = float('inf')
        nearest_node = None

        # iterate over graph nodes which are stored as (lon, lat)
        for node in self.graph.nodes:
            node_lon, node_lat = node

            # haversine takes (lat, lon), so we reorder the target_point
            distance = self._haversine_distance(
                (target_lat, target_lon),
                (node_lat, node_lon)
                # we use the node's (lon, lat) data, but pass it to haversine as (lat, lon) for comparison
            )

            if distance < min_distance:
                min_distance = distance
                nearest_node = node

        if nearest_node is None:
            raise ValueError("No graph nodes found or graph is empty")

        logging.info(f"Nearest node found at distance: {min_distance:.4f} km")
        return nearest_node

    # calculates the cost (weight) of traversing edge (u, v)
    # if the segment is flooded a large penalty is applied
    def _modified_weight_function(self, u, v, data):

        # get the base cost (distance/length)
        base_length = data.get('length')
        if base_length is None:
            # handle error: segment has no length attribute
            logging.error(f"Edge {u} -> {v} missing 'length' attribute. Using default 1.0.")
            base_length = 1.0

            # check for hazard and apply penalty
        if data.get('is_flooded', False):
            # apply severe penalty
            return base_length * FLOOD_PENALTY_FACTOR
        else:
            # normal cost (e.g. length, which can represent time if speeds are uniform)
            return base_length

    # calculates evacuation route between start_point and end_point
    def calculate_route(self, start_point: tuple, end_point: tuple) -> tuple[list, dict]:

        logging.info(f"Calculating route from {start_point} to {end_point}...")

        # find the nearest graph nodes
        try:
            start_node = self._find_nearest_node((start_point[0], start_point[1]))
            end_node = self._find_nearest_node((end_point[0], end_point[1]))
        except ValueError as e:
            raise RuntimeError(f"Could not find nearest graph node: {e}")

        # find the shortest path using the modified weight function
        try:
            path_nodes = nx.shortest_path(
                self.graph,
                source=start_node,
                target=end_node,
                weight=self._modified_weight_function
            )

        except nx.NetworkXNoPath:
            logging.warning("No valid path found even with high-cost flooded segments")
            raise RuntimeError("Route calculation failed: no path available")
        except Exception as e:
            logging.error(f"Error during shortest path calculation: {e}")
            raise RuntimeError("Route calculation failed unexpectedly")

        # cCalculate metadata (total distance, flooded segments avoided, etc.)
        total_distance = 0.0
        flooded_segments_avoided = 0

        # iterate over the resulting path to calculate metrics
        for i in range(len(path_nodes) - 1):
            u = path_nodes[i]
            v = path_nodes[i + 1]

            # need to get the specific edge data (MultiDiGraph allows parallel edges)
            # find the minimum cost edge between u and v
            edge_data = self.graph.get_edge_data(u, v)
            if edge_data:
                # find the edge with the minimal length (assuming shortest path chose it)
                min_edge = min(edge_data.values(), key=lambda x: x['length'])

                total_distance += min_edge.get('length', 0)
                if min_edge.get('is_flooded', False):
                    # if the path use a flooded segment (meaning there was no alternative) count it
                    flooded_segments_avoided -= 1  # should ideally be 0 or positive count of avoided
                    logging.warning(f"Path uses a flooded segment: {u} -> {v}")

        # time calculation would require speed attributes (e.g. maxspeed) which are not currently in the minimal data
        # we will return distance and a simplified 'avoided' metric
        metadata = {
            "total_distance_units": total_distance,  # unit depends on the CRS (e.g. meters if UTM)
            "flooded_segments_on_route": -flooded_segments_avoided  # should be 0 if alternative exists
        }

        logging.info(f"Route calculated. Distance: {total_distance:.2f}")

        # return the path nodes (for GeoJSON conversion) and metadata
        return path_nodes, metadata

# przykładowy test
if __name__ == '__main__':

    start_point_input = (52.2, 21.0)
    end_point_input = (52.3, 21.1)

    try:
        router = RoutingService()
        path, meta = router.calculate_route(start_point_input, end_point_input)

        logging.info("TEST SUCCESS: Route Found")
        logging.info(f"Path Nodes: {path}")
        logging.info(f"Metadata: {meta}")

    except RuntimeError as e:
        logging.critical(f"TEST FAILED: {e}")
    except Exception as e:
        logging.critical(f"TEST FAILED UNEXPECTEDLY: {e}")
