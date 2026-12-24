"""HYBRID AURELIS V6.2.3 — Connecteur MT5 strictement lecture seule (1B-bis).

- Fuseau, sessions, pauses news : lus dans aurelis_master_config.json (aurelis_config.py).
- Horodatages MT5 : heure serveur broker encodée comme UTC, convertie via aurelis_config.
- Mode live : seules les lectures sont appelées (initialize, account_info, symbol_info_tick,
  positions_get, copy_rates_from_pos, history_deals_get). Aucun envoi d'ordre.
- Mode simulation : toutes les données sont marquées "demo": true. Rien n'est présenté comme réel.
- PnL net = profit + commission + swap + fee, deals de trading uniquement.
"""
from __future__ import annotations

import math
import os
import random
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from aurelis_config import (
    account_settings,
    broker_epoch_from_utc,
    broker_epoch_to_local,
    eu_anchor_minutes,
    load_config,
    news_settings,
    now_local,
    session_label,
    timezone_label,
    to_broker_utc_label,
    trade_windows_minutes,
)

TIMEFRAME_MINUTES = {"M1": 1, "M5": 5, "M15": 15, "M30": 30, "H1": 60, "H4": 240, "D1": 1440}

BASE_PRICES = {
    "XAUUSD.x": 2642.50,
    "XAUUSD": 2642.50,
    "NAS100": 21420.0,
    "BTCUSD": 96850.0,
}

# Magics alignés sur magics de aurelis_master_config.json (Duo Matin = 15101 / 20101, disjoints).
MAGIC_S15 = 15001
MAGIC_S20 = 20001
MAGIC_QUANT = 73001
MAGIC_DUO_S15 = 15101
MAGIC_DUO_S20 = 20101


def _pnl_net(deal: Any) -> float:
    return (
        float(getattr(deal, "profit", 0.0))
        + float(getattr(deal, "commission", 0.0))
        + float(getattr(deal, "swap", 0.0))
        + float(getattr(deal, "fee", 0.0))
    )


class ReadOnlyMT5Engine:
    """Expose uniquement des lectures (compte, positions, chandeliers, historique)."""

    def __init__(self) -> None:
        self.mode = "simulation"
        self.mt5: Any = None
        self.init_error: Optional[str] = None
        self.default_symbol = os.getenv("AURELIS_DEFAULT_SYMBOL", "XAUUSD.x")
        self._init_backend()

    def _init_backend(self) -> None:
        if os.getenv("AURELIS_SIM_MODE", "auto").strip().lower() in {"1", "true", "yes"}:
            self.mode = "simulation"
            return
        try:
            import MetaTrader5 as mt5  # type: ignore
        except Exception as exc:  # noqa: BLE001
            self.init_error = f"module MetaTrader5 indisponible ({exc.__class__.__name__})"
            self.mode = "simulation"
            return
        try:
            ok = mt5.initialize()
        except Exception as exc:  # noqa: BLE001
            ok = False
            self.init_error = f"initialize() exception ({exc.__class__.__name__})"
        if ok:
            self.mt5 = mt5
            self.mode = "live_mt5_readonly"
        else:
            self.mode = "simulation"
            if self.init_error is None:
                try:
                    self.init_error = f"initialize() a échoué : {mt5.last_error()}"
                except Exception:  # noqa: BLE001
                    self.init_error = "initialize() a échoué"

    @property
    def is_live(self) -> bool:
        return self.mode == "live_mt5_readonly" and self.mt5 is not None

    # -- session --------------------------------------------------------------

    def _session_status(self, now: datetime) -> Dict[str, Any]:
        minute = now.hour * 60 + now.minute
        label = session_label(minute)
        windows = trade_windows_minutes()
        news = news_settings()
        text = {
            "EU_MORNING": f"DUO MATIN ({_hm(windows[0][0])}–{_hm(windows[0][1])} GMT+1)",
            "US_SESSION": f"SESSION US ({_hm(windows[1][0])}–{_hm(windows[1][1])} GMT+1)",
            "OUT_OF_SESSION": "HORS SESSION PRINCIPALE (GMT+1)",
        }[label]
        return {
            "timezone": timezone_label(),
            "local_time": now.strftime("%Y-%m-%d %H:%M:%S"),
            "active_window": text,
            "session_code": label,
            "morning_session_open": label == "EU_MORNING",
            "news_pause_active": False,
            "news_status": "NOT_CONNECTED",
            "news_pause_rule": f"-{news['pre_minutes']} / +{news['post_minutes']} min autour des annonces USD/EUR à fort impact",
        }

    # -- snapshot -------------------------------------------------------------

    def get_snapshot(self, symbol: Optional[str] = None) -> Dict[str, Any]:
        sym = symbol or self.default_symbol
        now = now_local()
        acc_cfg = account_settings()

        if self.is_live:
            info = self.mt5.account_info()
            tick = self.mt5.symbol_info_tick(sym)
            positions = self.mt5.positions_get() or []
            balance = float(info.balance) if info else 0.0
            equity = float(info.equity) if info else 0.0
            floating = equity - balance
            day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
            deals = self.mt5.history_deals_get(to_broker_utc_label(day_start), to_broker_utc_label(now)) or []
            trade_types = {getattr(self.mt5, "DEAL_TYPE_BUY", 0), getattr(self.mt5, "DEAL_TYPE_SELL", 1)}
            daily_pnl = sum(_pnl_net(d) for d in deals if int(d.type) in trade_types)
            pos_list = [
                {
                    "ticket": int(p.ticket),
                    "symbol": p.symbol,
                    "magic": int(p.magic),
                    "type": "BUY" if p.type == 0 else "SELL",
                    "volume": round(float(p.volume), 2),
                    "open_price": round(float(p.price_open), 4),
                    "current_price": round(float(p.price_current), 4),
                    "sl": round(float(p.sl), 4),
                    "tp": round(float(p.tp), 4),
                    "profit": round(float(p.profit), 2),
                }
                for p in positions
            ]
            hwm = max(balance, equity)
            return {
                "timestamp": now.isoformat(),
                "mode": self.mode,
                "demo": False,
                "read_only": True,
                "symbol": sym,
                "bid": round(float(tick.bid), 4) if tick else 0.0,
                "ask": round(float(tick.ask), 4) if tick else 0.0,
                "spread": round(float(tick.ask - tick.bid), 4) if tick else 0.0,
                "account": {
                    "balance": round(balance, 2),
                    "equity": round(equity, 2),
                    "floating_pnl": round(floating, 2),
                    "hwm": round(hwm, 2),
                    "hwm_warning": "approximé par max(balance, equity), pas le vrai HWM Prop Firm",
                    "drawdown_usd": round(max(0.0, hwm - equity), 2),
                    "dd_limit_usd": acc_cfg["hwm_max_usd"],
                    "daily_loss_cap_usd": acc_cfg["daily_loss_cap_usd"],
                    "daily_pnl_usd": round(daily_pnl, 2),
                    "risk_per_trade_usd": acc_cfg["risk_per_trade_usd"],
                },
                "positions": pos_list,
                "bots": self._bot_registry(),
                "session": self._session_status(now),
            }

        # Simulation : toutes les valeurs sont étiquetées demo.
        seed_sec = int(now.timestamp()) // 2
        rng = random.Random(seed_sec + sum(ord(c) for c in sym))
        base = BASE_PRICES.get(sym, 2642.50)
        drift = math.sin(seed_sec / 15.0) * (base * 0.0008) + rng.uniform(-0.8, 0.8)
        bid = round(base + drift, 2)
        spread = 0.24 if "XAU" in sym else (1.40 if "NAS" in sym else 18.0)
        ask = round(bid + spread, 2)
        floating = round(math.sin(seed_sec / 9.0) * 18.5 + rng.uniform(-4.0, 4.0), 2)
        balance = acc_cfg["reference_balance_usd"]
        equity = round(balance + floating, 2)
        return {
            "timestamp": now.isoformat(),
            "mode": "simulation",
            "demo": True,
            "demo_warning": "DONNÉES SIMULÉES. Aucun compte ni marché réel n'est lu.",
            "read_only": True,
            "symbol": sym,
            "bid": bid,
            "ask": ask,
            "spread": round(spread, 2),
            "account": {
                "balance": balance,
                "equity": equity,
                "floating_pnl": floating,
                "hwm": balance,
                "drawdown_usd": round(max(0.0, balance - equity), 2),
                "dd_limit_usd": acc_cfg["hwm_max_usd"],
                "daily_loss_cap_usd": acc_cfg["daily_loss_cap_usd"],
                "daily_pnl_usd": 0.0,
                "risk_per_trade_usd": acc_cfg["risk_per_trade_usd"],
            },
            "positions": [],
            "bots": self._bot_registry(),
            "session": self._session_status(now),
        }

    @staticmethod
    def _bot_registry() -> List[Dict[str, Any]]:
        news = news_settings()
        news_txt = f"-{news['pre_minutes']} / +{news['post_minutes']} min"
        return [
            {"id": "S15", "name": "S15 VWAP M15", "magic": MAGIC_S15, "timeframe": "M15",
             "risk_usd": 30.0, "indicators": "VWAP + EMA 100 + ATR 14",
             "session": "01:30–14:00 GMT+1", "news_filter": news_txt, "status": "ARMED"},
            {"id": "S20", "name": "S20 Swing H4", "magic": MAGIC_S20, "timeframe": "H4",
             "risk_usd": 30.0, "indicators": "Breakout + ATR 14",
             "session": _bot_windows_text("S20"), "news_filter": news_txt, "status": "ARMED"},
            {"id": "DUO", "name": "Duo Matin S15+S20 v1.42 NewsOnly",
             "magic": f"{MAGIC_DUO_S15}/{MAGIC_DUO_S20}", "timeframe": "M15/H4",
             "risk_usd": 30.0, "indicators": "Combo S15+S20 + HWM Guard",
             "session": "01:30–14:00 GMT+1", "news_filter": news_txt, "status": "ACTIVE"},
            {"id": "QUANT", "name": "QUANT v7.3", "magic": MAGIC_QUANT, "timeframe": "H1",
             "risk_usd": 30.0, "indicators": "Donchian 24 + EMA 200 + Bollinger Squeeze + ATR 14",
             "session": _bot_windows_text("QUANT"), "news_filter": news_txt, "status": "STANDBY"},
        ]

    # -- chandeliers ----------------------------------------------------------

    def get_candles(self, symbol: str = "XAUUSD.x", timeframe: str = "M15", count: int = 120) -> Dict[str, Any]:
        tf = timeframe.upper()
        if tf not in TIMEFRAME_MINUTES:
            raise ValueError(f"Timeframe invalide: {tf}")
        count = max(20, min(500, int(count)))

        if self.is_live:
            tf_map = {name: getattr(self.mt5, f"TIMEFRAME_{name}") for name in TIMEFRAME_MINUTES}
            rates = self.mt5.copy_rates_from_pos(symbol, tf_map[tf], 0, count) or []
            closes = [float(r["close"]) for r in rates]
            ema_series = _ema_series(closes, 20)
            anchor_epoch = _session_anchor_epoch(now_local())
            pv = 0.0
            vol = 0.0
            candles = []
            for i, r in enumerate(rates):
                t_epoch = float(r["time"])
                typical = (float(r["high"]) + float(r["low"]) + float(r["close"])) / 3.0
                tv = float(r["tick_volume"])
                if t_epoch >= anchor_epoch:
                    pv += typical * tv
                    vol += tv
                candles.append({
                    "time": broker_epoch_to_local(t_epoch).isoformat(),
                    "open": round(float(r["open"]), 4),
                    "high": round(float(r["high"]), 4),
                    "low": round(float(r["low"]), 4),
                    "close": round(float(r["close"]), 4),
                    "volume": int(tv),
                    "vwap": round(pv / vol, 4) if vol > 0 else None,
                    "ema": round(ema_series[i], 4) if ema_series[i] is not None else None,
                })
            return {"symbol": symbol, "timeframe": tf, "mode": self.mode, "demo": False, "candles": candles}

        # Simulation étiquetée
        rng = random.Random(15001 + TIMEFRAME_MINUTES[tf] + sum(ord(c) for c in symbol))
        base = BASE_PRICES.get(symbol, 2642.50)
        vol_scale = base * (0.0007 if tf in {"M1", "M5", "M15"} else 0.0022)
        now = now_local()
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
            low = min(o, c) - wick_dn
            vol = rng.randint(120, 980)
            typical = (h + low + c) / 3.0
            pv_sum += typical * vol
            v_sum += vol
            ema = c * k + ema * (1.0 - k)
            candles.append({
                "time": t.strftime("%Y-%m-%d %H:%M"),
                "open": round(o, 2),
                "high": round(h, 2),
                "low": round(low, 2),
                "close": round(c, 2),
                "volume": vol,
                "vwap": round(pv_sum / v_sum, 2),
                "ema": round(ema, 2),
            })
            price = c
        return {"symbol": symbol, "timeframe": tf, "mode": "simulation", "demo": True,
                "demo_warning": "DONNÉES SIMULÉES", "candles": candles}

    # -- historique -----------------------------------------------------------

    def get_history(self, limit: int = 25) -> Dict[str, Any]:
        """Trades clôturés, PnL net agrégé par position_id (commission d'entrée incluse)."""
        limit = max(1, min(200, int(limit)))
        if self.is_live:
            now = now_local()
            deals = self.mt5.history_deals_get(
                to_broker_utc_label(now - timedelta(days=30)), to_broker_utc_label(now)
            ) or []
            trade_types = {getattr(self.mt5, "DEAL_TYPE_BUY", 0), getattr(self.mt5, "DEAL_TYPE_SELL", 1)}
            out_entries = {
                getattr(self.mt5, "DEAL_ENTRY_OUT", 1),
                getattr(self.mt5, "DEAL_ENTRY_INOUT", 2),
                getattr(self.mt5, "DEAL_ENTRY_OUT_BY", 3),
            }
            groups: Dict[int, Dict[str, Any]] = {}
            for d in deals:
                if int(d.type) not in trade_types:
                    continue
                pid = int(d.position_id)
                g = groups.setdefault(pid, {"pnl": 0.0, "closed": False, "time": 0.0,
                                             "symbol": d.symbol, "magic": int(d.magic),
                                             "volume": 0.0, "ticket": int(d.ticket)})
                g["pnl"] += _pnl_net(d)  # inclut commission et swap d'entrée
                if int(d.entry) in out_entries:
                    g["closed"] = True
                    g["time"] = max(g["time"], float(d.time))
                    g["volume"] = round(float(d.volume), 2)
                    g["ticket"] = int(d.ticket)
            rows = [
                {
                    "position_id": pid,
                    "ticket": g["ticket"],
                    "symbol": g["symbol"],
                    "magic": g["magic"],
                    "volume": g["volume"],
                    "pnl_net": round(g["pnl"], 2),
                    "time": broker_epoch_to_local(g["time"]).strftime("%Y-%m-%d %H:%M"),
                }
                for pid, g in groups.items() if g["closed"]
            ]
            rows.sort(key=lambda r: r["time"], reverse=True)
            return {"mode": self.mode, "demo": False, "trades": rows[:limit]}

        return {
            "mode": "simulation",
            "demo": True,
            "demo_warning": "DONNÉES SIMULÉES : aucun historique réel.",
            "trades": [],
        }

def _hm(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def _bot_windows_text(bot: str) -> str:
    """Fenêtres dérivées de la config (sessions.eu_morning_window / us_session_window)."""
    w = trade_windows_minutes()
    if bot == "S20":
        return f"{_hm(w[0][0])}–{_hm(w[-1][1])} GMT+1 (fenêtres config, hors news)"
    return f"{_hm(w[-1][0])}–{_hm(w[-1][1])} GMT+1 (fenêtre US config, à confirmer dans QUANT_v7_3.mq5)"


def _ema_series(values: List[float], period: int) -> List[Optional[float]]:
    out: List[Optional[float]] = [None] * len(values)
    if len(values) < period:
        return out
    k = 2.0 / (period + 1.0)
    ema = sum(values[:period]) / period
    out[period - 1] = ema
    for i in range(period, len(values)):
        ema = values[i] * k + ema * (1.0 - k)
        out[i] = ema
    return out


def _session_anchor_epoch(now: datetime) -> float:
    anchor = now.replace(hour=eu_anchor_minutes() // 60, minute=eu_anchor_minutes() % 60,
                         second=0, microsecond=0)
    if now < anchor:
        anchor -= timedelta(days=1)
    return broker_epoch_from_utc(anchor)
