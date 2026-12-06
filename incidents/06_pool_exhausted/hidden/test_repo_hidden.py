import pytest
from svc.db import Pool
from svc.repo import run_query


def test_success_releases_connection():
    pool = Pool(size=1)
    assert run_query(pool, "select 1") == ["select 1"]
    assert pool.in_use == 0


def test_error_still_propagates():
    with pytest.raises(RuntimeError):
        run_query(Pool(size=1), "BAD")
