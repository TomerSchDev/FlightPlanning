# --- Request and Response Models ---
import datetime
import uuid
from typing import Any

from pydantic import BaseModel, Field
from typing import List
from server.utils.hash_utils import make_checksum

class BaseFlightDataModel(BaseModel):
    """
        Base model that automatically computes a checksum after initialization.
        Any subclass must define which fields should be included in the checksum,
        using `__checksum_fields__ = [...]`
        """

    checksum: str | None = None
    uuid:str = Field(default_factory=lambda: str(uuid.uuid4()), description="Unique UUID for each entity")
    __checksum_fields__: list[str] | None = None  # override in subclasses

    def model_post_init(self, __context: Any) -> None:
        """
        Automatically compute checksum based on defined fields.
        Subclasses must declare __checksum_fields__.
        """
        if not self.checksum:
            fields = getattr(self, "__checksum_fields__", None)
            if not fields:
                # fallback: use all non-private fields except checksum
                fields = [f for f in self.model_fields if f != "checksum"]

            data = {f: getattr(self, f) for f in fields}
            object.__setattr__(self, "checksum", make_checksum(data))


    def __hash__(self):
        return hash(self.checksum)

    def __eq__(self, other):
        return isinstance(other, FlightSegment) and self.checksum == other.checksum


class FlightSegment(BaseFlightDataModel):
    __checksum_fields__ = [
        "airline",
        "flight_number", "from_airport", "to_airport",
        "departure_time", "arrival_time"
    ]
    airline: str | None = None
    flight_number: str
    from_airport: str
    to_airport: str
    departure_time: datetime.datetime
    arrival_time: datetime.datetime




class FlightRoute(BaseFlightDataModel):
    __checksum_fields__ = ["type", "segments"]
    type: str  # "direct" or "connecting"
    segments: List[FlightSegment]



class FlightRequest(BaseFlightDataModel):
    __checksum_fields__ = ["origin", "destination", "date"]
    origin: str
    destination: str
    date: str  # YYYY-MM-DD
    method:str = "shortest_by_stops"  # or "shortest_by_duration"


class FlightResponse(BaseModel):
    flights: List[FlightRoute]
