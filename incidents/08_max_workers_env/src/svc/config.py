import os

MAX_WORKERS = os.getenv("MAX_WORKERS", 4)


def worker_ids():
    return list(range(MAX_WORKERS))
