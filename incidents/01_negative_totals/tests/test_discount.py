from svc.pricing import apply_discount, order_total


def test_discount_is_a_percentage():
    assert apply_discount(200.0, 15) == 170.0


def test_order_total_with_discount():
    items = [{"price": 50.0, "qty": 2}, {"price": 100.0, "qty": 1}]
    assert order_total(items, 10) == 180.0
