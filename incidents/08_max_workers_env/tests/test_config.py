import importlib
from svc import config


def test_max_workers_from_env(monkeypatch):
    monkeypatch.setenv("MAX_WORKERS", "8")
    importlib.reload(config)
    assert config.worker_ids() == list(range(8))
