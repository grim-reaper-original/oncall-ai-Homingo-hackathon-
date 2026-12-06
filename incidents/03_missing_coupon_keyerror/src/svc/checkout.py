def parse_order(payload: dict) -> dict:
    return {
        "user": payload["user_id"],
        "items": payload["items"],
        "coupon": payload["coupon"],
    }
