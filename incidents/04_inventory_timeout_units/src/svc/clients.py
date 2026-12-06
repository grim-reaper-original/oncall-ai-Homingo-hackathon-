# Per-call deadline for the inventory service, in seconds.
INVENTORY_TIMEOUT_S = 0.05


def inventory_deadline(started: float) -> float:
    """Absolute deadline (epoch seconds) for an inventory call started at `started`."""
    return started + INVENTORY_TIMEOUT_S
