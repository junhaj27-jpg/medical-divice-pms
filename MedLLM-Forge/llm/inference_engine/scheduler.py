"""In-process token scheduler; durable training jobs continue using jobs/Celery."""

from collections import deque


class RequestScheduler:
    def __init__(self, queue_limit=32, max_active=4):
        self.pending = deque()
        self.active = {}
        self.queue_limit, self.max_active = queue_limit, max_active

    def enqueue(self, request):
        from .exceptions import QueueCapacityError

        if len(self.pending) >= self.queue_limit:
            raise QueueCapacityError("Inference queue full; retry after active requests finish")
        self.pending.append(request)

    def admit(self):
        while self.pending and len(self.active) < self.max_active:
            request = self.pending.popleft()
            self.active[request.identifier] = request

    def remove(self, identifier):
        self.active.pop(identifier, None)
