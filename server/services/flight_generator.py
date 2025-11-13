import pandas as pd
import random
from datetime import datetime, timedelta
from server.models import FlightSegment  # adjust import path if needed
from server.utils.logging_utils import get_logger

logger = get_logger("flight_generator")
DEBUG = True
def generate_flight_segments_from_airports(csv_path: str, limit_per_airport: int = 3,limit_total:int=5000) -> set[FlightSegment]:
    """
    Parses cleaned airports.csv and generates mock FlightSegment objects between airports.
    Each airport will have a few random destination flights.
    """
    df = pd.read_csv(csv_path)

    # Keep only valid IATA-coded airports
    df = df[df["IATA"].notna() & (df["IATA"] != "\\N") & (df["IATA"].str.len() == 3)]
    airports = df["IATA"].tolist()
    flights = set()

    for i, src in enumerate(airports):
        if  not 0 < limit_total and limit_total > len(flights) :  # optional limit for testing
            break

        destinations = random.sample(airports, min(limit_per_airport, len(airports)-1))
        for dst in destinations:
            if dst == src:
                continue

            dep_time = datetime.now() + timedelta(hours=random.randint(1, 10))
            arr_time = dep_time + timedelta(hours=random.randint(1, 12))
            segment = FlightSegment(
                flight_number=f"MOCK{random.randint(1000,9999)}",
                from_airport=src,
                to_airport=dst,
                departure_time=dep_time,
                arrival_time=arr_time,
            )
            flights.add(segment)
    if DEBUG:
        print("creating mock flights to create path for testing")
        random_airports=random.choices([a for a in airports if a not in ["YQL","TLV"] ], k=5)
        airports_to_tests = ["YQL"] + random_airports + ["TLV"]
        start_time = datetime.now()
        segments = []
        for i in range(len(airports_to_tests)-1):
            src = airports_to_tests[i]
            dst = airports_to_tests[i+1]
            dep_time = start_time + timedelta(hours=random.randint(2,5))
            arr_time = dep_time + timedelta(hours=random.randint(2,5))
            print(f"Creating test flight from {src} to {dst}, dep: {dep_time}, arr: {arr_time}")
            segment = FlightSegment(
                flight_number=f"TEST{random.randint(1000,9999)}",
                from_airport=src,
                to_airport=dst,
                departure_time=dep_time,
                arrival_time=arr_time,
            )
            segments.append(segment)
            start_time=arr_time + timedelta(hours=1)
        flights.update(segments)
        log_info= "->".join([f"{seg.from_airport}({seg.departure_time.strftime('%H:%M')})" for seg in segments] + [f"{segments[-1].to_airport}"])
        print(f"✅ Created test path: {log_info}")
    print(f"✅ Generated {len(flights)} FlightSegment objects from {len(airports)} airports.")
    return flights
