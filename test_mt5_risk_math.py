"""Validation mathématique des paramètres Prop Firm MT5 (GMT+1)."""
from __future__ import annotations

import json
import math
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def calc_lot(risk_usd: float, sl_dist_price: float, tick_size: float = 0.01, tick_value: float = 1.0, step: float = 0.01) -> float:
    loss_per_lot = (sl_dist_price / tick_size) * tick_value
    raw = risk_usd / loss_per_lot
    return round(math.floor(raw / step) * step, 2)


def in_morning_session_gmt1(hour: int, minute: int) -> bool:
    m = hour * 60 + minute
    return (1 * 60 + 30) <= m <= (14 * 60)


class TestMT5RiskMath(unittest.TestCase):
    def test_shared_config(self) -> None:
        cfg = json.loads((ROOT / "config" / "shared_prop_firm_params.json").read_text(encoding="utf-8"))
        self.assertEqual(cfg["risk_per_trade_usd"], 30.0)
        self.assertEqual(cfg["max_daily_loss_usd"], 140.0)
        self.assertEqual(cfg["max_total_drawdown_hwm_usd"], 750.0)
        self.assertEqual(cfg["usd_news_pause_minutes_before"], 30)
        self.assertEqual(cfg["usd_news_pause_minutes_after"], 30)
        self.assertEqual(cfg["server_offset_label"], "GMT+1")

    def test_lot_sizing_gold(self) -> None:
        # Pour XAUUSD (1 lot = 100 oz -> tick_size=0.01, tick_value=1.0)
        # SL de 10.00$ -> perte 1000$/lot -> pour 30$ de risque -> 0.03 lot
        self.assertEqual(calc_lot(30.0, 10.0), 0.03)
        self.assertEqual(calc_lot(30.0, 15.0), 0.02)

    def test_session_window(self) -> None:
        self.assertFalse(in_morning_session_gmt1(1, 29))
        self.assertTrue(in_morning_session_gmt1(1, 30))
        self.assertTrue(in_morning_session_gmt1(14, 0))
        self.assertFalse(in_morning_session_gmt1(14, 1))

    def test_mql5_balanced_braces(self) -> None:
        files = list((ROOT / "Include").glob("*.mqh")) + list((ROOT / "Experts").glob("*.mq5"))
        self.assertGreaterEqual(len(files), 5)
        for f in files:
            txt = f.read_text(encoding="utf-8")
            self.assertEqual(txt.count("{"), txt.count("}"), f"Accolades déséquilibrées dans {f.name}")
            self.assertEqual(txt.count("("), txt.count(")"), f"Parenthèses déséquilibrées dans {f.name}")


if __name__ == "__main__":
    unittest.main()
