import os
import asyncio
from concurrent.futures import ProcessPoolExecutor

from server.utils.config import ConfigSettings, ConfigOptions


class WorkerManager:
    """Manages a global pool of process workers."""
    def __init__(self):
        self.max_cpus = ConfigSettings.get_instance().get_setting(ConfigOptions.MAX_WORKERS, os.cpu_count() or 4)
        self.active_tasks = 0
        self.lock = asyncio.Lock()

    async def acquire_executor(self, requested_jobs: int):
        """Dynamically allocates available workers based on current load."""
        async with self.lock:
            free_capacity = max(1, self.max_cpus - self.active_tasks)
            workers = min(requested_jobs, free_capacity)
            self.active_tasks += workers
            return ProcessPoolExecutor(max_workers=workers)

    async def release_executor(self, workers_used: int):
        async with self.lock:
            self.active_tasks = max(0, self.active_tasks - workers_used)

    def get_active_tasks(self) -> int:
        return self.active_tasks
    def get_max_workers(self) -> int:
        return self.max_cpus
# global singleton
worker_manager = WorkerManager()
