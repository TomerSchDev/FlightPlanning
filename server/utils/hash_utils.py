# utilss/hash_utils.py
import hashlib
import json

from pydantic import BaseModel


def make_checksum(data) -> str:
    """
    Creates a stable SHA-256 checksum from dict/list/str/BaseModel.
    """
    if isinstance(data, BaseModel):
        # Convert to dict, exclude checksum fields to avoid recursion
        data = data.model_dump(exclude={"checksum"})
    if isinstance(data, (dict, list)):
        serialized = json.dumps(data, sort_keys=True, default=str)
    else:
        serialized = str(data)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def checksum_graph(graph: dict) -> str:
    """
    Generates a single checksum for the entire graph dictionary.
    """
    return make_checksum(graph)
