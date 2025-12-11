import pytest
import networkx as nx
from shapely.geometry import LineString
from collections import defaultdict


@pytest.fixture(scope="session")
def simple_graph():
    G = nx.MultiDiGraph()
    node_a = (20.0, 50.0)
    node_b = (20.1, 50.1)

    G.add_edge(node_a, node_b, key=0, length=0.1414, is_flooded=False)
    G.add_edge(node_b, node_a, key=1, length=0.1414, is_flooded=False)

    return G


@pytest.fixture(scope="session")
def hazardous_graph(simple_graph):
    H = simple_graph.copy()

    node_a = (20.0, 50.0)
    node_b = (20.1, 50.1)
    node_c = (20.0, 50.1)

    H.add_edge(node_a, node_c, key=2, length=0.1, is_flooded=False)
    H.add_edge(node_c, node_b, key=3, length=0.1, is_flooded=False)

    u = node_a
    v = node_b
    if H.has_edge(u, v, key=0):
        H.edges[u, v, 0]['is_flooded'] = True

    if H.has_edge(node_b, node_a, key=1):
        H.edges[node_b, node_a, 1]['is_flooded'] = False

    return H