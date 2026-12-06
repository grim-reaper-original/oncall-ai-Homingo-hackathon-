import importlib
from svc import config


def test_default_is_four(monkeypatch):
    monkeypatch.delenv("MAX_WORKERS", raising=False)
    importlib.reload(config)
    assert config.worker_ids() == [0, 1, 2, 3]
