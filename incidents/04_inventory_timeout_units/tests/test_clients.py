from svc import clients


def test_deadline_allows_normal_latency():
    # inventory p99 is 0.40s in production
    assert clients.INVENTORY_TIMEOUT_S >= 0.45
