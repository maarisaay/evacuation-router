from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
import logging
from typing import List, Tuple, Any, Dict

from app.core.routing_algo import RoutingService

router = APIRouter()
logger = logging.getLogger(__name__)

# global variable to hold initialized routing service
router_service: RoutingService = None

# function to inject  initialized service into the global scope
def set_router_service(service: RoutingService):
    global router_service
    router_service = service

# pydantic dData models for response

# metadata about the calculation
class RouteMetadata(BaseModel):
    distance_units: float
    flooded_segments_on_route: int
    start_node: Tuple[float, float]
    end_node: Tuple[float, float]

# represents the GeoJSON structure for route line
class GeoJsonFeature(BaseModel):
    type: str = "Feature"
    properties: Dict[str, Any]
    geometry: Dict[str, Any]

# full response structure
class EvacuationRouteResponse(BaseModel):
    type: str = "FeatureCollection"
    features: List[GeoJsonFeature]
    metadata: RouteMetadata

# helper Function to convert path to GeoJSON
def _convert_path_to_geojson(path_nodes: List[Tuple[float, float]], metadata: dict) -> GeoJsonFeature:
    coords = list(path_nodes)

    properties = {
        "route_type": "evacuation",
        "total_distance": metadata['total_distance_units'],
        "flooded_segments_used": metadata['flooded_segments_on_route']
    }

    geojson_feature = GeoJsonFeature(
        properties=properties,
        geometry={
            "type": "LineString",
            "coordinates": coords
        }
    )
    return geojson_feature


# generates recommended evacuation route avoiding flood zone
@router.get("/evac/route", response_model=EvacuationRouteResponse)
async def get_evacuation_route(
        start: str = Query(..., description="Start point coordinates (lat,lon)", example="52.2,21.0"),
        end: str = Query(..., description="End point coordinates (lat,lon)", example="52.3,21.1")
):

    global router_service
    if router_service is None:
        logger.error("Routing service not initialized")
        raise HTTPException(status_code=503, detail="Service not ready. Application startup failed.")

    # input validation and parsing
    try:
        # expected input: "lat,lon"
        start_lat, start_lon = map(float, start.split(','))
        end_lat, end_lon = map(float, end.split(','))
        start_point = (start_lat, start_lon)
        end_point = (end_lat, end_lon)

    except ValueError:
        logger.warning(f"Bad request: Invalid lat,lon format in start={start} or end={end}")
        raise HTTPException(status_code=400, detail="Invalid coordinates format. Expected: lat,lon")

    # route calculation
    try:
        # RoutingService expects (lat, lon) input
        path_nodes, metadata = router_service.calculate_route(start_point, end_point)

    except RuntimeError as e:
        logger.warning(f"Route calculation failed: {e}")
        # if no path found we use 404
        raise HTTPException(status_code=404, detail=f"Route calculation failed: {e}")
    except Exception as e:
        logger.error(f"Internal Server Error during routing: {e}")
        raise HTTPException(status_code=500, detail="An unexpected error occurred during route calculation")

    # format output
    route_feature = _convert_path_to_geojson(path_nodes, metadata)

    # create final response metadata object
    response_metadata = RouteMetadata(
        distance_units=metadata['total_distance_units'],
        flooded_segments_on_route=metadata['flooded_segments_on_route'],
        start_node=start_point,
        end_node=end_point
    )

    return EvacuationRouteResponse(
        features=[route_feature],
        metadata=response_metadata
    )