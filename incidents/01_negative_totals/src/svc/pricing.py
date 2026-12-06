def apply_discount(subtotal: float, percent: float) -> float:
    """Return subtotal after a percentage discount (percent is 0-100)."""
    return round(subtotal * (1 - percent), 2)


def order_total(items, percent=0):
    subtotal = sum(i["price"] * i["qty"] for i in items)
    total = apply_discount(subtotal, percent)
    if total < 0:
        raise ValueError(f"negative order total: {total}")
    return total
