from datetime import datetime
from typing import List, Literal
from server.models import FlightSegment
from server.services.db_service import FlightSegmentDB, SessionLocal
import logging

from server.services.flight_api import fetch_flights
from server.services.flight_generator import generate_flight_segments_from_airports
from server.services.redis_cache import RedisFlightCache

logger = logging.getLogger("flight_data_service")


def _load_from_api(departure_iata=None, arrival_iata=None, limit=100) -> set[FlightSegment]:
    return fetch_flights(departure_iata, arrival_iata, limit)


def _load_from_csv(csv_path: str) -> set[FlightSegment]:
    return generate_flight_segments_from_airports(csv_path, limit_per_airport=50, limit_total=-1)


def _save_to_db(segments: set[FlightSegment]):
    with SessionLocal() as session:
        for seg in segments:
            db_seg = FlightSegmentDB(
                id=seg.uuid,
                from_airport=seg.from_airport,
                to_airport=seg.to_airport,
                flight_number=seg.flight_number,
                departure_time=seg.departure_time.isoformat(),
                arrival_time=seg.arrival_time.isoformat(),
                airline=seg.airline,
            )
            session.merge(db_seg)
        session.commit()
    logger.info(f"💾 Saved {len(segments)} flight segments to DB.")

def load_from_db() -> List[FlightSegment]:
    segments = []
    with SessionLocal() as session:
        db_segments = session.query(FlightSegmentDB).all()
        for db_seg in db_segments:
            seg = FlightSegment(
                uuid=db_seg.id,
                from_airport=db_seg.from_airport,
                to_airport=db_seg.to_airport,
                flight_number=db_seg.flight_number,
                departure_time=datetime.fromisoformat(db_seg.departure_time),
                arrival_time=datetime.fromisoformat(db_seg.arrival_time),
                airline=db_seg.airline,
            )
            segments.append(seg)
    logger.info(f"📥 Loaded {len(segments)} flight segments from DB.")
    _save_to_redis(segments)
    return segments


def _save_to_redis(segments):
    redis_cache = RedisFlightCache.get_instance()
    redis_cache.save_segments(list(segments))
    logger.info(f"🧠 Saved {len(segments)} flight segments to Redis cache.")


class FlightDataService:
    """
    Unified data service for loading and refreshing flight data
    from CSV, API, or any other source.
    """

    def __init__(self, source: Literal["csv", "api","DB"] = "csv"):
        self.source_type = source

    # --------------------------
    # MAIN ENTRY POINT
    # --------------------------
    def load_data(self, source_path_or_url: str | None) -> set[FlightSegment]:
        """
        Load data from the chosen source type (CSV or API).
        Returns a list of FlightSegment objects.
        """
        if self.source_type == "csv":
            segments = _load_from_csv(source_path_or_url)
        elif self.source_type == "api":
            segments = _load_from_api(source_path_or_url)
        elif self.source_type == "DB":
            segments = set(load_from_db())
        else:
            raise ValueError(f"Unsupported data source: {self.source_type}")

        logger.info(f"✅ Loaded {len(segments)} flight segments from {self.source_type.upper()}")
        if self.source_type != "DB":
            _save_to_db(segments)
        _save_to_redis(segments)
        return segments

    # --------------------------
    # LOADERS
    # --------------------------

    # --------------------------
    # DB WRITER
    # --------------------------

