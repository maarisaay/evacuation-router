import pytest
from app.core.routing_algo import RoutingService, FLOOD_PENALTY_FACTOR
import networkx as nx
from unittest.mock import MagicMock


@pytest.fixture
def mock_routing_service(simple_graph):
    mock_loader = MagicMock()
    mock_loader.get_graph.return_value = simple_graph

    router = RoutingService()
    router.loader = mock_loader
    router.graph = simple_graph

    return router


@pytest.fixture
def mock_hazardous_routing_service(hazardous_graph):
    mock_loader = MagicMock()
    mock_loader.get_graph.return_value = hazardous_graph

    router = RoutingService()
    router.loader = mock_loader
    router.graph = hazardous_graph

    return router


def test_basic_path_finding(mock_routing_service):
    start_point = (50.0, 20.0)
    end_point = (50.1, 20.1)

    path, metadata = mock_routing_service.calculate_route(start_point, end_point)

    assert len(path) == 2
    assert path == [(20.0, 50.0), (20.1, 50.1)]
    assert round(metadata['total_distance_units'], 4) == 0.1414
    assert metadata['flooded_segments_on_route'] == 0


def test_hazard_avoidance(mock_hazardous_routing_service):
    start_point = (50.0, 20.0)
    end_point = (50.1, 20.1)

    G = mock_hazardous_routing_service.graph
    node_a = (20.0, 50.0)
    node_b = (20.1, 50.1)

    if G.has_edge(node_a, node_b, key=0):
        G.remove_edge(node_a, node_b, key=0)

    path, metadata = mock_hazardous_routing_service.calculate_route(start_point, end_point)

    node_c = (20.0, 50.1)
    assert len(path) == 3
    assert path == [node_a, node_c, node_b]

    assert round(metadata['total_distance_units'], 1) == 0.2
    assert metadata['flooded_segments_on_route'] == 0


def test_no_path_found(mock_routing_service):
    G = mock_routing_service.graph
    G.clear_edges()

    start_point = (50.0, 20.0)
    end_point = (50.1, 20.1)

    with pytest.raises(RuntimeError, match="[Nn]o path available"):
        mock_routing_service.calculate_route(start_point, end_point)