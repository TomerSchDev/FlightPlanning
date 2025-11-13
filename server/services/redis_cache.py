# services/redis_cache.py
from itertools import batched

import redis
import json
from server.models import FlightSegment
import tqdm
class RedisFlightCache:
    __instance = None
    @staticmethod
    def get_instance():
        if RedisFlightCache.__instance is None:
            RedisFlightCache.__instance = RedisFlightCache()
        return RedisFlightCache.__instance

    def __init__(self, host="localhost", port=6379, db=0):
        self.redis = redis.Redis(host=host, port=port, db=db, decode_responses=True)
        self.index_key = "flights:index"

    def save_segments(self, segments, chunk_size=5000):
        for batch in tqdm.tqdm(batched(segments, chunk_size)):
            pipe = self.redis.pipeline(transaction=False)
            for seg in batch:
                pipe.set(f"flight:{seg.uuid}", seg.model_dump_json())
                pipe.sadd(self.index_key, seg.uuid)
            pipe.execute()


    def load_segments(self) -> list[FlightSegment]:
        ids = self.redis.smembers(self.index_key)
        segments = []
        for sid in ids:
            raw = self.redis.get(f"flight:{sid}")
            if raw:
                segments.append(FlightSegment(**json.loads(raw)))
        return segments

    def get_segment(self, seg_id: str) -> FlightSegment | None:
        raw = self.redis.get(f"flight:{seg_id}")
        return FlightSegment(**json.loads(raw)) if raw else None
