class PoolExhausted(Exception):
    pass


class Pool:
    def __init__(self, size=5):
        self.size = size
        self.in_use = 0

    def acquire(self):
        if self.in_use >= self.size:
            raise PoolExhausted(f"pool exhausted ({self.in_use}/{self.size} in use)")
        self.in_use += 1
        return object()

    def release(self, conn):
        self.in_use -= 1
