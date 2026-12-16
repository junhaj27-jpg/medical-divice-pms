from collections import OrderedDict
from .request import TERMINAL


class SequenceManager:
    def __init__(self, history_limit=256):
        self.requests = OrderedDict()
        self.history_limit = history_limit

    def add(self, request):
        while len(self.requests) >= self.history_limit:
            identifier = next((key for key, row in self.requests.items() if row.state in TERMINAL), None)
            if identifier is None:
                raise RuntimeError("Active request history at capacity")
            self.requests.pop(identifier)
        self.requests[request.identifier] = request
