class CacheManager:
    def __init__(self, budget_bytes=64 * 1024 * 1024):
        self.items = {}
        self.budget = budget_bytes

    @property
    def bytes(self):
        return sum(cache.bytes for cache in self.items.values())

    def get(self, identifier):
        return self.items.get(identifier)

    def put(self, identifier, cache):
        old = self.items.get(identifier)
        projected = self.bytes - (old.bytes if old else 0) + cache.bytes
        if projected > self.budget:
            raise MemoryError("KV cache admission budget exceeded")
        self.items[identifier] = cache

    def release(self, identifier):
        self.items.pop(identifier, None)

    def clear(self):
        self.items.clear()
