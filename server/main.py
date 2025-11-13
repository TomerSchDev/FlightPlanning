import os
from contextlib import asynccontextmanager
from datetime import datetime
from io import BytesIO

import networkx as nx
from fastapi import FastAPI
from starlette.responses import StreamingResponse

from server.models import FlightResponse, FlightRequest
from server.services.FlightDataService import FlightDataService
from server.services.graph_algorithms import GraphAlgorithms
import dotenv

from server.services.graph_visualizer import plot_graph
from server.utils.config import ConfigSettings,ConfigOptions
from server.utils.logging_utils import setup_global_logger, get_logger

dotenv.load_dotenv()

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Load the ML model
    await startup_event()
    yield
    # Clean up the ML models and release the resources


app = FastAPI(title="Flight Planner API", version="0.1.0", lifespan=lifespan,debug=True)


# Configure the global logger for all modules
setup_global_logger(level="INFO", log_to_file=True)

logger = get_logger("main")
logger.info("🚀 Flight Planner server starting...")

algo = GraphAlgorithms()
config_settings=ConfigSettings.get_instance()
config_settings.set_setting(ConfigOptions.MAX_WORKERS,os.cpu_count() or 4)


async def startup_event():
    global algo

    # Step 1: Load or refresh data
    data_service = FlightDataService(source="DB")
    segments = data_service.load_data(None)

    # Step 2: Build the in-memory graph
    if not await algo.build_graph_sync(segments):
        logger.error("❌ Failed to build the flight graph.")
        return
    print(f"✅ App initialized: {len(algo.G.nodes)} airports, {len(algo.G.edges)} flights")

# --- Routes ---
@app.post("/api/flights/search", response_model=FlightResponse)
async def search_flights(request: FlightRequest):
    # For now, mock data — later we’ll fetch from an API
    global algo
    origin = request.origin
    destination = request.destination
    method = request.method
    date= datetime.fromisoformat(request.date).date()
    path = algo.get_path(origin, destination, method=method,date=date)
    if not path:
        logger.error("No path found")
        return FlightResponse(flights=[])
    return path

@app.get("/api/graph/view")
async def view_graph(origin: str | None = None):
    global algo
    # Create visualization image buffer
    graph = algo.G
    if origin and origin in graph:
        # Get the ego graph (1-hop neighborhood)
        graph = nx.ego_graph(graph, origin, radius=1, undirected=False)
    image_buf: BytesIO = plot_graph(graph)

    return StreamingResponse(image_buf, media_type="image/png")



if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True, log_config=None)
