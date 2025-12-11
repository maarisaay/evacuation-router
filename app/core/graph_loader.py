import geopandas as gpd
import networkx as nx
from shapely.geometry import LineString
import logging
from pathlib import Path

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

BASE_DIR = Path(__file__).resolve().parent.parent.parent

DATA_DIR = BASE_DIR / "data"

ROADS_FILEPATH = DATA_DIR / "roads.geojson"
FLOOD_ZONES_FILEPATH = DATA_DIR / "flood_zones.geojson"

# loading road network data and flood hazard zones and creating a networkx graph with appropriate hazard attributes
class GraphLoader:
    def __init__(self):
        logging.info("Initializing GraphLoader...")
        self.road_graph = self._load_and_process_graph()
        logging.info(
            f"Graph loaded. Nodes: {self.road_graph.number_of_nodes()}, Edges: {self.road_graph.number_of_edges()}")

    # loads GeoJSON files into GeoDataFrames
    def _load_dataframes(self):
        try:
            roads_gdf = gpd.read_file(ROADS_FILEPATH)
            flood_gdf = gpd.read_file(FLOOD_ZONES_FILEPATH)

            # check and unify CRS (e.g. to WGS 84, EPSG:4326)
            if roads_gdf.crs != flood_gdf.crs:
                # if CRS is missing assume default WGS84 and warn
                if roads_gdf.crs is None or flood_gdf.crs is None:
                    roads_gdf.set_crs(epsg=4326, inplace=True)
                    flood_gdf.set_crs(epsg=4326, inplace=True)
                    logging.warning("Missing CRS in files. Default EPSG:4326 set.")
                else:
                    # reproject to a common CRS (using roads_gdf CRS as target)
                    flood_gdf = flood_gdf.to_crs(roads_gdf.crs)

            logging.info("Road and flood zone data loaded successfully")
            return roads_gdf, flood_gdf

        except Exception as e:
            logging.error(f"Critical error during data loading: {e}")
            raise RuntimeError("Could not load GeoJSON data")


    # loads data, creates the graph, and marks hazardous edges
    def _load_and_process_graph(self):
        roads_gdf, flood_gdf = self._load_dataframes()

        # convert GeoDataFrame to MultiDiGraph
        G = nx.MultiDiGraph()

        for idx, row in roads_gdf.iterrows():
            geom = row.geometry
            if geom and geom.geom_type == 'LineString':
                # extract coordinates of the start and end nodes
                coords = list(geom.coords)
                u = coords[0]  # start node (X, Y)
                v = coords[-1]  # end node (X, Y)

                # use the tuple (X, Y) as the node id

                # copy road attributes and add geometry (for later use/visualization)
                attributes = row.drop('geometry').to_dict()

                if 'length' in attributes:
                    del attributes['length']

                attributes['geometry'] = geom

                # add the edge (u, v)
                # 'length' attribute is crucial for routing cost calculation
                G.add_edge(u, v, key=idx, length=geom.length, **attributes)

                # optional: add reverse edge if roads are bidirectional (common for OSM data)
                # G.add_edge(v, u, key=f"{idx}_rev", length=geom.length, **attributes)

        # mark hazardous edges
        if not flood_gdf.empty:

            # tymczasowe logi
            logging.info(f"Flood CRS: {flood_gdf.crs}")
            logging.info(f"Road CRS: {roads_gdf.crs}")
            logging.info(f"First Flood Geometry WKT: {flood_gdf.geometry.iloc[0].wkt}")

            # union all flood polygons for faster intersection checks
            flood_polygons = flood_gdf.geometry.union_all()

            flooded_count = 0
            for u, v, key, data in G.edges(keys=True, data=True):
                # check intersection of the edge geometry with the flood polygon
                edge_geom = LineString([u, v])

                is_flooded = False
                # check for intersection only if the geometry exists
                if flood_polygons.intersects(edge_geom):
                    is_flooded = True
                    flooded_count += 1

                # add the 'is_flooded' attribute
                G.edges[u, v, key]['is_flooded'] = is_flooded

            logging.info(f"Marked {flooded_count} road segments as affected by flood zones")
        else:
            logging.warning("No data in the flood zones file")

        return G

    def get_graph(self):
        return self.road_graph


# test
if __name__ == '__main__':

    try:
        loader = GraphLoader()
        G = loader.get_graph()

        logging.info(f"Graph statistics")
        logging.info(f"Nodes: {G.number_of_nodes()}")
        logging.info(f"Edges: {G.number_of_edges()}")

        test_edge = next(iter(G.edges(data=True)), None)
        if test_edge:
            logging.info(f"Sample edge attributes (length check)")
            u, v, data = test_edge
            logging.info(f"Edge {u} -> {v} | Length: {data.get('length', 'N/A')}")

            if 'length' not in data:
                logging.error("ERROR: Edge is missing the 'length' attribute")

        flooded_edges = [
            (u, v, data['key'])
            for u, v, key, data in G.edges(keys=True, data=True)
            if data.get('is_flooded')
        ]

        logging.info(f"Hazard marking verification")
        if flooded_edges:
            logging.info(f"SUCCESS: Found {len(flooded_edges)} flooded segment")
            logging.info(f"Example flooded edge key: {flooded_edges[0]}")
        else:
            logging.warning(
                "WARNING: Did not find any flooded segments")

    except RuntimeError as e:
        logging.critical(f"TEST FAILED due to a critical loading error: {e}")
    except Exception as e:
        logging.critical(f"TEST FAILED unexpectedly: {e}")
