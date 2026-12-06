from svc import clients


def test_deadline_is_still_bounded():
    assert clients.INVENTORY_TIMEOUT_S <= 30


def test_deadline_math():
    assert clients.inventory_deadline(100.0) == 100.0 + clients.INVENTORY_TIMEOUT_S
