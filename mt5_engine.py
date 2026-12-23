"""HYBRID AURELIS V6.2.3 — Connecteur MT5 strictement lecture seule + simulation GMT+1."""
from __future__ import annotations

import math
import os
import random
from datetime import datetime, timedelta
from typing import Any, Dict, List
from zoneinfo import ZoneInfo

PARIS_TZ = ZoneInfo("Europe/Paris")

TIMEFRAME_MINUTES = {
    "M1": 1,
    "M5": 5,
    "M15": 15,
    "M30": 30,
    "H1": 60,
    "H4": 240,
    "D1": 1440,
}

BASE_PRICES = {
    "XAUUSD.x": 2642.50,
    "XAUUSD": 2642.50,
    "NAS100": 21420.0,
    "BTCUSD": 96850.0,
}


class ReadOnlyMT5Engine:
    """Expose uniquement des lectures (compte, positions, chandeliers, historique)."""

    def __init__(self) -> None:
        self.mode = "simulation"
        self.mt5 = None
        self.default_symbol = os.getenv("AURELIS_DEFAULT_SYMBOL", "XAUUSD.x")
        self._init_backend()

    def _init_backend(self) -> None:
        sim_env = os.getenv("AURELIS_SIM_MODE", "auto").strip().lower()
        if sim_env in {"1", "true", "yes"}:
            self.mode = "simulation"
            return
        try:
            import MetaTrader5 as mt5  # type: ignore
            if mt5.initialize():
                self.mt5 = mt5
                self.mode = "live_mt5_readonly"
            else:
                self.mode = "simulation"
        except Exception:
            self.mode = "simulation"

    @staticmethod
    def _now_paris() -> datetime:
        return datetime.now(PARIS_TZ)

    def _session_status(self, now: datetime) -> Dict[str, Any]:
        hm = now.hour * 60 + now.minute
        morning_active = (1 * 60 + 30) <= hm <= (14 * 60)
        us_active = (14 * 60 + 30) <= hm <= (22 * 60)
        if morning_active:
            label = "DUO MATIN (01:30–14:00 GMT+1)"
        elif us_active:
            label = "SESSION US (14:30–22:00 GMT+1)"
        else:
            label = "HORS SESSION PRINCIPALE (GMT+1)"
        return {
            "timezone": "GMT+1 (Europe/Paris)",
            "local_time": now.strftime("%Y-%m-%d %H:%M:%S"),
            "active_window": label,
            "morning_session_open": morning_active,
            "news_pause_active": False,
            "news_pause_rule": "±30 min autour des annonces USD à fort impact",
        }

    def get_snapshot(self, symbol: str | None = None) -> Dict[str, Any]:
        sym = symbol or self.default_symbol
        now = self._now_paris()

        if self.mode == "live_mt5_readonly" and self.mt5 is not None:
            info = self.mt5.account_info()
            tick = self.mt5.symbol_info_tick(sym)
            positions = self.mt5.positions_get() or []
            pos_list = [
                {
                    "ticket": int(p.ticket),
                    "symbol": p.symbol,
                    "magic": int(p.magic),
                    "type": "BUY" if p.type == 0 else "SELL",
                    "volume": round(float(p.volume), 2),
                    "open_price": round(float(p.price_open), 2),
                    "current_price": round(float(p.price_current), 2),
                    "sl": round(float(p.sl), 2),
                    "tp": round(float(p.tp), 2),
                    "profit": round(float(p.profit), 2),
                }
                for p in positions
            ]
            balance = float(info.balance) if info else 0.0
            equity = float(info.equity) if info else 0.0
            return {
                "timestamp": now.isoformat(),
                "mode": self.mode,
                "read_only": True,
                "symbol": sym,
                "bid": round(float(tick.bid), 2) if tick else 0.0,
                "ask": round(float(tick.ask), 2) if tick else 0.0,
                "spread": round(float(tick.ask - tick.bid), 2) if tick else 0.0,
                "account": {
                    "balance": round(balance, 2),
                    "equity": round(equity, 2),
                    "floating_pnl": round(equity - balance, 2),
                    "hwm": round(max(balance, equity), 2),
                    "dd_limit_usd": 750.0,
                    "daily_loss_cap_usd": 140.0,
                    "risk_per_trade_usd": 30.0,
                },
                "positions": pos_list,
                "bots": self._bot_registry(),
                "session": self._session_status(now),
            }

        # Mode simulation déterministe temps réel (compatible macOS / Linux / CI)
        seed_sec = int(now.timestamp()) // 2
        rng = random.Random(seed_sec + sum(ord(c) for c in sym))
        base = BASE_PRICES.get(sym, 2642.50)
        drift = math.sin(seed_sec / 15.0) * (base * 0.0008) + rng.uniform(-0.8, 0.8)
        bid = round(base + drift, 2)
        spread = 0.24 if "XAU" in sym else (1.40 if "NAS" in sym else 18.0)
        ask = round(bid + spread, 2)
        floating = round(math.sin(seed_sec / 9.0) * 18.5 + rng.uniform(-4.0, 4.0), 2)
        balance = 10248.60
        equity = round(balance + floating, 2)
        hwm = 10312.40
        dd = round(max(0.0, hwm - equity), 2)

        return {
            "timestamp": now.isoformat(),
            "mode": "simulation",
            "read_only": True,
            "symbol": sym,
            "bid": bid,
            "ask": ask,
            "spread": round(spread, 2),
            "account": {
                "balance": balance,
                "equity": equity,
                "floating_pnl": floating,
                "hwm": hwm,
                "drawdown_usd": dd,
                "dd_limit_usd": 750.0,
                "daily_loss_cap_usd": 140.0,
                "daily_pnl_usd": 42.30,
                "risk_per_trade_usd": 30.0,
            },
            "positions": [
                {
                    "ticket": 90015001,
                    "symbol": sym,
                    "magic": 15001,
                    "strategy": "S15 VWAP M15",
                    "type": "BUY",
                    "volume": 0.03,
                    "open_price": round(base - 4.10, 2),
                    "current_price": bid,
                    "sl": round(base - 14.10, 2),
                    "tp": round(base + 12.40, 2),
                    "profit": floating,
                }
            ],
            "bots": self._bot_registry(),
            "session": self._session_status(now),
        }

    @staticmethod
    def _bot_registry() -> List[Dict[str, Any]]:
        return [
            {
                "id": "S15",
                "name": "S15 VWAP M15",
                "magic": 15001,
                "timeframe": "M15",
                "risk_usd": 30.0,
                "indicators": "VWAP + EMA 100 + ATR 14",
                "session": "01:30–14:00 GMT+1",
                "news_filter": "±30 min USD High Impact",
                "status": "ARMED",
            },
            {
                "id": "S20",
                "name": "S20 Swing H4",
                "magic": 20001,
                "timeframe": "H4",
                "risk_usd": 30.0,
                "indicators": "Breakout + ATR 14",
                "session": "Continu GMT+1 (hors news)",
                "news_filter": "±30 min USD High Impact",
                "status": "ARMED",
            },
            {
                "id": "DUO",
                "name": "Duo Matin S15+S20 v1.42 NewsOnly",
                "magic": "15001/20001",
                "timeframe": "M15/H4",
                "risk_usd": 30.0,
                "indicators": "Combo S15+S20 + HWM Guard",
                "session": "01:30–14:00 GMT+1",
                "news_filter": "±30 min USD High Impact",
                "status": "ACTIVE",
            },
            {
                "id": "QUANT",
                "name": "QUANT v7.3",
                "magic": 73001,
                "timeframe": "H1",
                "risk_usd": 30.0,
                "indicators": "Donchian 24 + EMA 200 + Bollinger Squeeze + ATR 14",
                "session": "Filtré GMT+1",
                "news_filter": "±30 min USD High Impact",
                "status": "STANDBY",
            },
        ]

    def get_candles(self, symbol: str = "XAUUSD.x", timeframe: str = "M15", count: int = 120) -> Dict[str, Any]:
        tf = timeframe.upper()
        if tf not in TIMEFRAME_MINUTES:
            raise ValueError(f"Timeframe invalide: {tf}")
        count = max(20, min(500, int(count)))

        if self.mode == "live_mt5_readonly" and self.mt5 is not None:
            tf_map = {
                "M1": self.mt5.TIMEFRAME_M1,
                "M5": self.mt5.TIMEFRAME_M5,
                "M15": self.mt5.TIMEFRAME_M15,
                "M30": self.mt5.TIMEFRAME_M30,
                "H1": self.mt5.TIMEFRAME_H1,
                "H4": self.mt5.TIMEFRAME_H4,
                "D1": self.mt5.TIMEFRAME_D1,
            }
            rates = self.mt5.copy_rates_from_pos(symbol, tf_map[tf], 0, count) or []
            candles = [
                {
                    "time": datetime.fromtimestamp(int(r["time"]), tz=PARIS_TZ).isoformat(),
                    "open": round(float(r["open"]), 2),
                    "high": round(float(r["high"]), 2),
                    "low": round(float(r["low"]), 2),
                    "close": round(float(r["close"]), 2),
                    "volume": int(r["tick_volume"]),
                }
                for r in rates
            ]
            return {"symbol": symbol, "timeframe": tf, "mode": self.mode, "candles": candles}

        # Génération déterministe réaliste (OHLC cohérents + VWAP + EMA100)
        rng = random.Random(15001 + TIMEFRAME_MINUTES[tf] + sum(ord(c) for c in symbol))
        base = BASE_PRICES.get(symbol, 2642.50)
        vol_scale = base * (0.0007 if tf in {"M1", "M5", "M15"} else 0.0022)
        now = self._now_paris()
        step_min = TIMEFRAME_MINUTES[tf]
        candles: List[Dict[str, Any]] = []
        price = base - vol_scale * 6.0
        pv_sum = 0.0
        v_sum = 0.0
        ema = price
        k = 2.0 / (20.0 + 1.0)
        for i in range(count):
            t = now - timedelta(minutes=step_min * (count - i))
            o = price
            delta = rng.gauss(0.08 * vol_scale, vol_scale) + math.sin(i / 8.0) * vol_scale * 0.3
            c = o + delta
            wick_up = abs(rng.gauss(0.0, vol_scale * 0.55))
            wick_dn = abs(rng.gauss(0.0, vol_scale * 0.55))
            h = max(o, c) + wick_up
            l = min(o, c) - wick_dn
            vol = rng.randint(120, 980)
            typical = (h + l + c) / 3.0
            pv_sum += typical * vol
            v_sum += vol
            ema = c * k + ema * (1.0 - k)
            candles.append({
                "time": t.strftime("%Y-%m-%d %H:%M"),
                "open": round(o, 2),
                "high": round(h, 2),
                "low": round(l, 2),
                "close": round(c, 2),
                "volume": vol,
                "vwap": round(pv_sum / v_sum, 2),
                "ema": round(ema, 2),
            })
            price = c
        return {"symbol": symbol, "timeframe": tf, "mode": "simulation", "candles": candles}

    def get_history(self, limit: int = 25) -> Dict[str, Any]:
        limit = max(1, min(200, int(limit)))
        if self.mode == "live_mt5_readonly" and self.mt5 is not None:
            now = self._now_paris()
            deals = self.mt5.history_deals_get(now - timedelta(days=30), now) or []
            rows = [
                {
                    "ticket": int(d.ticket),
                    "symbol": d.symbol,
                    "magic": int(d.magic),
                    "volume": round(float(d.volume), 2),
                    "profit": round(float(d.profit), 2),
                    "time": datetime.fromtimestamp(int(d.time), tz=PARIS_TZ).strftime("%Y-%m-%d %H:%M"),
                }
                for d in deals[-limit:]
            ]
            return {"mode": self.mode, "trades": list(reversed(rows))}

        sample = [
            {"ticket": 80101, "time": "2026-12-23 11:15", "symbol": "XAUUSD.x", "magic": 15001, "strategy": "S15 VWAP", "side": "BUY", "volume": 0.03, "profit": 49.50},
            {"ticket": 80100, "time": "2026-12-23 09:45", "symbol": "XAUUSD.x", "magic": 20001, "strategy": "S20 Swing H4", "side": "SELL", "volume": 0.02, "profit": -29.80},
            {"ticket": 80099, "time": "2026-12-23 04:30", "symbol": "XAUUSD.x", "magic": 15001, "strategy": "S15 VWAP", "side": "BUY", "volume": 0.03, "profit": 51.20},
            {"ticket": 80098, "time": "2026-12-22 13:00", "symbol": "XAUUSD.x", "magic": 73001, "strategy": "QUANT v7.3", "side": "BUY", "volume": 0.02, "profit": 64.10},
            {"ticket": 80097, "time": "2026-12-22 08:15", "symbol": "XAUUSD.x", "magic": 15001, "strategy": "S15 VWAP", "side": "SELL", "volume": 0.03, "profit": -30.00},
            {"ticket": 80096, "time": "2026-12-21 10:30", "symbol": "XAUUSD.x", "magic": 20001, "strategy": "S20 Swing H4", "side": "BUY", "volume": 0.02, "profit": 72.40},
        ]
        return {"mode": "simulation", "trades": sample[:limit]}
