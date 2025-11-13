from functools import wraps
from server.models import FlightResponse, FlightRoute, FlightSegment
import logging

logger = logging.getLogger("decorators")

def to_flight_response(redis_cache):
    """
    Decorator that transforms a function returning a path or dict with 'path'
    into a FlightResponse model.
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):  # ✅ FIXED: accept all args for instance methods
            result = func(*args, **kwargs)
            if not result:
                return FlightResponse(flights=[])

            if isinstance(result, dict) and "path" in result:
                path = result["path"]
                route_type = result.get("type", "connecting")
            elif isinstance(result, list):
                path = result
                route_type = "connecting"
            else:
                logger.warning("Unsupported result format for FlightResponse conversion.")
                return FlightResponse(flights=[])

            # Get the algorithm instance (self)
            algo_instance = args[0]
            G = getattr(algo_instance, "G", None)
            if G is None:
                logger.error("No graph found in algorithm instance.")
                return FlightResponse(flights=[])

            segments: list[FlightSegment] = []

            for i in range(len(path) - 1):
                src, dst = path[i], path[i + 1]
                edge_data = G.get_edge_data(src, dst, default={})

                if edge_data.get("type") == "flight":
                    seg_id = edge_data.get("id")
                    if seg_id:
                        seg = redis_cache.get_segment(seg_id)
                        if seg:
                            segments.append(seg)
                        else:
                            logger.warning(f"Segment {seg_id} not found in Redis.")
                    else:
                        segments.append(
                            FlightSegment(
                                airline=edge_data.get("airline"),
                                flight_number=edge_data.get("flight_number"),
                                from_airport=src[0],
                                to_airport=dst[0],
                                departure_time=src[1],
                                arrival_time=dst[1],
                            )
                        )

            route = FlightRoute(type=route_type, segments=segments)
            return FlightResponse(flights=[route])

        return wrapper
    return decorator
