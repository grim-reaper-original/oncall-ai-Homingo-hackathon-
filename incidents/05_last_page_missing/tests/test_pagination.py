from svc.pagination import get_page


def test_partial_last_page_is_reachable():
    items = list(range(45))
    assert get_page(items, 3) == [40, 41, 42, 43, 44]
