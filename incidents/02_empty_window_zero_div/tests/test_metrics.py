from svc.metrics import window_report


def test_empty_window_reports_zero():
    out = window_report({"1m": [1, 2, 3], "5m": []})
    assert out == {"1m": 2.0, "5m": 0.0}
