import pytest
from svc.db import Pool
from svc.repo import run_query


def test_failed_queries_do_not_leak_connections():
    pool = Pool(size=2)
    for _ in range(5):
        with pytest.raises(RuntimeError):
            run_query(pool, "BAD sql")
    assert pool.in_use == 0
