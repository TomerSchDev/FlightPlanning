import asyncio
from concurrent.futures import ProcessPoolExecutor, as_completed
from datetime import timedelta, datetime

import networkx as nx

from server.models import FlightSegment
from server.services.redis_cache import RedisFlightCache
from server.utils.decorators import to_flight_response
from server.utils.logging_utils import get_logger
from server.utils.parallel_manager import worker_manager
from itertools import batched

logger = get_logger("graph_algorithms")
ORIGIN = "ORIGIN"
DESTINATION = "DESTINATION"
MIN_CONNECTION = timedelta(minutes=45)
BATCH_SIZE = 1000

def build_graph_batch(flight_segments:set[FlightSegment], date:datetime = datetime.now().date(), weight_function=None):
    airports={}
    flights={ORIGIN: {},DESTINATION: {}}
    logger.info(f"Building graph for date {date} with {len(flight_segments)} flight segments.")
    edges=[]
    for seg in flight_segments:
        # Ensure mandatory fields exist
        if not seg.from_airport or not seg.to_airport:
            continue
        # Add nodes for airports if not already present
        if seg.from_airport not in airports:
            airports[seg.from_airport]=[]
        if seg.from_airport not in flights[ORIGIN]:
            flights[ORIGIN][seg.from_airport]=[]
        if seg.to_airport not in airports:
            airports[seg.to_airport]=[]
        if seg.to_airport not in flights[DESTINATION]:
            flights[DESTINATION][seg.to_airport]=[]

        airports[seg.from_airport].append(seg.departure_time)
        airports[seg.to_airport].append(seg.arrival_time)

        flights[ORIGIN][seg.from_airport].append(seg.departure_time)
        flights[DESTINATION][seg.to_airport].append(seg.arrival_time)
        duration = (seg.arrival_time - seg.departure_time).total_seconds() / 3600
        edge = {
            "from_node": (seg.from_airport, seg.departure_time),
            "to_node": (seg.to_airport, seg.arrival_time),
            "duration": duration,
            "flight_number": seg.flight_number,
            "airline": seg.airline,
            "weight": duration if weight_function is None else weight_function(seg.from_airport, seg.departure_time, seg.arrival_time),
            "type": "flight"
        }
        edges.append(edge)
    print("Creating wait edges...")
    for airport in airports:
        airports[airport] = set(airports[airport])
    nodes = [(code,time) for code,times in airports.items() for time in times]
    for airport ,times in airports.items():
        for i in range(len(times) - 1):
            dep_time = times[i]
            arr_time = times[i + 1]
            duration = arr_time - dep_time
            if duration >= MIN_CONNECTION:
                weight = duration.total_seconds() / 3600 if weight_function is None else weight_function(airport,dep_time,arr_time)
                edges.append(
                    {
                        "from_node": (airport, dep_time),
                        "to_node": (airport, arr_time),
                        "duration": duration,
                        "flight_number": "Nan",
                        "type": "wait",
                        "airline": "Nan",
                        "weight":weight
                    }
                )
    return nodes, edges, airports, flights


class GraphAlgorithms:
    """
    Utility class for flight route computations using a NetworkX DiGraph.
    Each node = airport IATA code
    Each edge = flight connection with attributes (weight, flight_number, etc.)
    """
    __instance = None

    @staticmethod
    def get_instance():
        if GraphAlgorithms.__instance is None :
            GraphAlgorithms.__instance = GraphAlgorithms()
        return GraphAlgorithms.__instance

    def __init__(self):
        self.G = nx.DiGraph()
        self.__airports={}
        self.__flights={ORIGIN: {},DESTINATION: {}}

    async def build_graph_sync(self, flight_segments:set[FlightSegment],date:datetime = datetime.now().date(),weight_function=None):
        """Build the directed graph from a list of flight segments."""
        logger.info(f"Building graph for date {date} with {len(flight_segments)} flight segments.")
        print('Starting graph build...')
        batches= batched(flight_segments, BATCH_SIZE)
        jobs = len(flight_segments)//BATCH_SIZE + 1 if len(flight_segments)%BATCH_SIZE !=0 else 0
        if jobs == 0:
            return True
        executor = await worker_manager.acquire_executor(jobs)
        workers_used = executor._max_workers
        try:
            loop = asyncio.get_running_loop()
            results = await asyncio.gather(*[
                loop.run_in_executor(executor, build_graph_batch , batch, date, weight_function)
                for batch in batches
            ])
        finally:
            await worker_manager.release_executor(workers_used)

        results = [r for r in results if r]
        if not results:
            return False
        nodes_all = []
        edges_all = []
        self.__flights={ORIGIN: {},DESTINATION: {}}
        self.__airports={}
        for nodes, edges, batch_airports, batch_flights in results:
            nodes_all.extend(nodes)
            edges_all.extend(edges)
            for airport,times in batch_airports.items():
                if airport not in self.__airports:
                    self.__airports[airport]=set()
                self.__airports[airport].update(times)
            for direction in [ORIGIN,DESTINATION]:
                for airport,times in batch_flights[direction].items():
                    if airport not in self.__flights[direction]:
                        self.__flights[direction][airport]=[]
                    self.__flights[direction][airport].extend(times)
        for airport in self.__airports:
            self.__airports[airport] = sorted(self.__airports[airport])
        for airport in self.__flights[ORIGIN].keys():
            self.__flights[ORIGIN][airport] = sorted(set(self.__flights[ORIGIN][airport]))
        for airport in self.__flights[DESTINATION].keys():
            self.__flights[DESTINATION][airport] = sorted(set(self.__flights[DESTINATION][airport]))
        self.G.add_nodes_from(nodes_all)
        for edge in edges_all:
            self.G.add_edge(
                edge["from_node"],
                edge["to_node"],
                weight=edge["weight"],
                type=edge["type"],
                duration=edge["duration"],
                flight_number=edge["flight_number"],
                airline=edge["airline"]
            )
        print(f"✅ Graph built with {self.G.number_of_nodes()} nodes and {self.G.number_of_edges()} edges.")
        return True

    def _get_all_airport_nodes(self,airport_code:str):
        return [(airport_code,time) for time in self.__airports.get(airport_code, [])]

    def __get_schedule_window(self, airport: str,origin: bool):
        times = self.__flights[ORIGIN if origin else DESTINATION].get(airport, [])
        if not times:
            return None, None
        return min(times), max(times)


    def __clean_options(self,origin_nodes:list[tuple[str,datetime]],destination_nodes:list[tuple[str,datetime]]):
        origin_airport = origin_nodes[0][0] if origin_nodes else None
        destination_airport = destination_nodes[0][0] if destination_nodes else None
        o_min, o_max = self.__get_schedule_window(origin_airport, origin=True)
        if o_min is None or o_max is None:
            logger.warning(f"No schedule window found for origin airport {origin_airport}")
            return None
        d_min, d_max = self.__get_schedule_window(destination_airport, origin=False)
        if d_min is None or d_max is None:
            logger.warning(f"No schedule window found for destination airport {destination_airport}")
            return None

        origin_options=[(a,t) for a,t in origin_nodes if
                        o_min <= t <= o_max]
        destination_options=[]
        for a,t in destination_nodes:
            print(f"Origin option: {a} at {t}")
            if d_min <= t <= d_max:
                destination_options.append((a,t))
        if not origin_options:
            logger.warning(f"No available options found for origin {origin_airport}")
            return None

        if not destination_options:
            logger.warning(f"No available options found for origin {destination_airport}")
            return None
        logger.info(
            f"Filtered {len(origin_nodes)}→{len(origin_options)} origin and "
            f"{len(destination_nodes)}→{len(destination_options)} destination nodes; "
        )

        return [
            {ORIGIN: (o_a, o_t), DESTINATION: (d_a, d_t)}
            for o_a, o_t in origin_options
            for d_a, d_t in destination_options
            if o_t < d_t
        ]

    @to_flight_response(redis_cache=RedisFlightCache.get_instance())
    async def get_path(self,origin,destination,method="shortest_by_stops",date=datetime.now().date()):
        if method not in ["shortest_by_stops","shortest_by_duration"]:
            logger.error(f"Unknown method {method}")
            return None
        origin_times = self._get_all_airport_nodes(origin)
        destination_times = self._get_all_airport_nodes(destination)
        if not origin_times:
            logger.warning(f"No departure times found for origin airport {origin}")
            return None
        if not destination_times:
            logger.warning(f"No arrival times found for destination airport {destination}")
            return None
        options = self.__clean_options(origin_times,destination_times)
        logger.debug(f"Evaluating {len(options)} time combinations for {origin} → {destination}")
        logger.debug(f"Original options were {len(origin_times)} x {len(destination_times)} = {len(origin_times)*len(destination_times)}")
        logger.debug(f"Cleaned options are: {len(options)}")

        jobs = len(options)
        if jobs == 0:
            return None
        executor = await worker_manager.acquire_executor(jobs)
        workers_used = executor._max_workers
        try:
            loop = asyncio.get_running_loop()
            results = await asyncio.gather(*[
                loop.run_in_executor(executor, self.shortest_by_stops if method =="shortest_by_stops" else self.shortest_by_duration , (self,pair))
                for pair in options
            ])
        finally:
            await worker_manager.release_executor(workers_used)

            # Filter best result
        results = [r for r in results if r]
        if not results:
            return None

        return min(results, key=lambda x: x[1])



    # --------------------------------------------
    # 🔹 1. Shortest path by fewest stops (unweighted)
    # --------------------------------------------
    def shortest_by_stops(self, option):
        """Find the route with the fewest number of connections."""
        #first look if the origin and destination exist in the graph
        origin_node = option[ORIGIN]
        destination_node = option[DESTINATION]
        try:
            path = nx.shortest_path(self.G, source=origin_node, target=destination_node)
            return path, len(path) - 1
        except nx.NetworkXNoPath:
            logger.warning(f"No path found between {origin_node} and {destination_node}")
            return None, None



    # --------------------------------------------
    # 🔹 2. Shortest path by duration (weighted Dijkstra)
    # --------------------------------------------
    def shortest_by_duration(self, option):
        """Find the route with the minimum total flight duration (weight = hours)."""
        results = []
        origin_node = option[ORIGIN]
        destination_node = option[DESTINATION]
        # first look if the origin and destination exist in the graph
        try:
            path = nx.shortest_path(self.G, source=origin_node, target=destination_node, weight="weight")
            weight = nx.path_weight(self.G, path, weight="weight")
            return path,weight
        except nx.NetworkXNoPath:
            logger.warning(f"No path found between {origin_node} and {destination_node}")
            return None,None



    # --------------------------------------------
    # 🔹 3. All routes up to N stops
    # --------------------------------------------
    def all_routes(self, origin: str, destination: str, max_stops: int = 2):
        """Return all possible flight routes with up to N stops."""
        routes = []

        def dfs(node, path):
            if len(path) > max_stops + 1:
                return
            if node == destination and len(path) > 1:
                routes.append(list(path))
                return
            for neighbor in self.G.successors(node):
                if neighbor not in path:
                    dfs(neighbor, path + [neighbor])

        dfs(origin, [origin])
        logger.info(f"Found {len(routes)} route(s) from {origin} to {destination}")
        return routes

    # --------------------------------------------
    # 🔹 4. Top connected hubs
    # --------------------------------------------
    def top_hubs(self, n=10):
        """Return airports with the highest number of connections."""
        degree = sorted(self.G.degree, key=lambda x: x[1], reverse=True)
        top = degree[:n]
        logger.info(f"Top {n} hubs: {top}")
        return top

    # --------------------------------------------
    # 🔹 5. Dead-end airports (no outgoing flights)
    # --------------------------------------------
    def dead_ends(self):
        """Return airports with no outgoing connections."""
        ends = [n for n, deg in self.G.out_degree if deg == 0]
        logger.debug(f"Dead-end airports: {ends}")
        return ends

    # --------------------------------------------
    # 🔹 6. Number of hops between two airports
    # --------------------------------------------
    def hops_between(self, origin: str, destination: str):
        """Return the number of hops (edges) between two airports."""
        try:
            hops = nx.shortest_path_length(self.G, origin, destination)
            logger.debug(f"{origin} → {destination}: {hops} hops")
            return hops
        except nx.NetworkXNoPath:
            logger.warning(f"No path found between {origin} and {destination}")
            return None
