"""Tests rapides des nouveaux modules AURELIS."""
from datetime import datetime
from session_scheduler import PARIS_TZ, active_session_label, is_in_news_pause
from risk_calculator import xauusd_lot_size, quarter_kelly
from monte_carlo_engine import run_monte_carlo

def test_sessions():
    assert active_session_label(datetime(2026, 12, 23, 1, 30, tzinfo=PARIS_TZ)) == "OVERNIGHT_MORNING"
    assert active_session_label(datetime(2026, 12, 23, 14, 0, tzinfo=PARIS_TZ)) == "US_SESSION"
    assert active_session_label(datetime(2026, 12, 23, 23, 0, tzinfo=PARIS_TZ)) == "ROLLOVER_PAUSE"

def test_news_pause():
    ev = datetime(2026, 12, 23, 14, 30, tzinfo=PARIS_TZ)
    assert is_in_news_pause(datetime(2026, 12, 23, 14, 20, tzinfo=PARIS_TZ), ev) is True
    assert is_in_news_pause(datetime(2026, 12, 23, 15, 10, tzinfo=PARIS_TZ), ev) is False

def test_risk_and_mc():
    assert xauusd_lot_size(10000, 0.3, 5.0) == 0.06
    assert quarter_kelly(0.55, 1.5) > 0
    res = run_monte_carlo(iterations=200)
    assert res["iterations"] == 200
    assert res["p95_equity"] >= res["median_equity"] >= res["p05_equity"]
