from svc.checkout import parse_order


def test_coupon_is_optional():
    out = parse_order({"user_id": 7, "items": [1, 2]})
    assert out["coupon"] is None
    assert out["user"] == 7
