from svc.metrics import p_avg, window_report


def test_empty_average_is_zero():
    assert p_avg([]) == 0.0


def test_single_sample():
    assert p_avg([4]) == 4.0


def test_no_windows():
    assert window_report({}) == {}
