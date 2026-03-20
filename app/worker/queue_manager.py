import queue
import threading
from dataclasses import dataclass, field
from typing import Any


@dataclass(order=True)
class Task:
    priority: int
    action: str = field(compare=False)       # visit, connect, message, accept, scrape
    payload: dict = field(compare=False, default_factory=dict)
    campaign_id: int = field(compare=False, default=None)


# Priority: lower = higher priority
PRIORITY_ACCEPT = 1
PRIORITY_MESSAGE = 2
PRIORITY_CONNECT = 3
PRIORITY_VISIT = 4
PRIORITY_SCRAPE = 5


class TaskQueue:
    def __init__(self):
        self._queue = queue.PriorityQueue()
        self._lock = threading.Lock()

    def put(self, task: Task):
        self._queue.put(task)

    def get(self, timeout=1):
        try:
            return self._queue.get(timeout=timeout)
        except queue.Empty:
            return None

    def task_done(self):
        self._queue.task_done()

    @property
    def size(self):
        return self._queue.qsize()

    @property
    def empty(self):
        return self._queue.empty()


# Singleton
task_queue = TaskQueue()
