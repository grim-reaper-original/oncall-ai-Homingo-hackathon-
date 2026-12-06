def p_avg(samples):
    return sum(samples) / len(samples)


def window_report(windows):
    """Average per named window; windows may have no samples yet."""
    return {name: round(p_avg(vals), 3) for name, vals in windows.items()}
