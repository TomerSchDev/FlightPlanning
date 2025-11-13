# services/graph_visualizer.py
import io
import json
import matplotlib.pyplot as plt
import networkx as nx
from fastapi.responses import StreamingResponse

def plot_graph(G: nx.DiGraph) -> io.BytesIO:

    # create layout
    pos = nx.spring_layout(G, k=0.7, seed=42)

    plt.figure(figsize=(10, 7))
    nx.draw(G, pos, with_labels=True, node_color="skyblue", node_size=1500,
            font_size=10, font_weight="bold", arrowsize=20)
    edge_labels = nx.get_edge_attributes(G, 'label')
    nx.draw_networkx_edge_labels(G, pos, edge_labels=edge_labels, font_color="red")

    buf = io.BytesIO()
    plt.tight_layout()
    plt.savefig(buf, format="png")
    buf.seek(0)
    plt.close()
    return buf
