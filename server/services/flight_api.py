# services/flight_api.py
import dotenv
import requests
import os

from server.models import FlightSegment
from server.utils.logging_utils import get_logger
dotenv.load_dotenv()

logger = get_logger("graph_cache")


API_KEY = os.getenv("AVIATIONSTACK_API_KEY", None)
if not API_KEY:

    raise ValueError("❌ AVIATIONSTACK_API_KEY not set in environment variables.")
BASE_URL = "http://api.aviationstack.com/v1/flights"

def fetch_flights(departure_iata=None, arrival_iata=None, limit=100) -> set[FlightSegment]:
    params = {
        "access_key": API_KEY,
        "limit": limit
    }
    if departure_iata:
        params["dep_iata"] = departure_iata
    if arrival_iata:
        params["arr_iata"] = arrival_iata

    response = requests.get(BASE_URL, params=params)
    if response.status_code != 200:
        logger.warning(f"❌ API error: {response.status_code}")
        return set()

    data = response.json()
    if "data" not in data:
        logger.warning("❌ No 'data' field in response.")
        return set()
    flights = set()
    for f in data["data"]:
        dep = f.get("departure", {})
        arr = f.get("arrival", {})
        flight_info = f.get("flight", {})

        # ✅ Skip incomplete flights
        if not (dep.get("iata") and arr.get("iata")):
            continue
        if not (dep.get("scheduled") and arr.get("scheduled")):
            continue
        if not flight_info.get("iata"):
            continue

        flights.add(
            FlightSegment(
            flight_number=flight_info.get("iata"),
            from_airport=dep.get("iata"),
            to_airport=arr.get("iata"),
            departure_time=dep.get("scheduled"),
            arrival_time=arr.get("scheduled")
             )
        )
    logger.info(f"✅ Fetched {len(flights)} flights from API.")
    return flights
