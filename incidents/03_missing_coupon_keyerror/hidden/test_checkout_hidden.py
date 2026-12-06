import pytest
from svc.checkout import parse_order


def test_coupon_still_passed_through():
    assert parse_order({"user_id": 1, "items": [], "coupon": "SAVE5"})["coupon"] == "SAVE5"


def test_missing_user_is_still_an_error():
    with pytest.raises(KeyError):
        parse_order({"items": []})
