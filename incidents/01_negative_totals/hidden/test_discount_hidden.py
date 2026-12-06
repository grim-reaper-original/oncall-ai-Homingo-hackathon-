from svc.pricing import apply_discount


def test_zero_percent():
    assert apply_discount(99.99, 0) == 99.99


def test_full_discount_is_zero():
    assert apply_discount(50.0, 100) == 0.0
