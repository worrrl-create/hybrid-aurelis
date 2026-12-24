"""HYBRID AURELIS V8 Liquid Glass — Bridge MT5 LECTURE SEULE (1B-bis, port 8765).

- Mode live : connecteur MetaTrader5 en lecture seule. Seuls initialize, account_info,
  symbol_info, symbol_info_tick, copy_rates_from_pos, positions_get, history_deals_get et last_error
  sont appelés. Aucune fonction d'envoi d'ordre (vérifié par guardian.py).
- Horodatages MT5 : heure serveur broker encodée comme UTC. Conversion via aurelis_config
  (offset hiver/été dans la config maître).
- PnL net = profit + commission + swap + fee, sur les deals de trading (BUY/SELL) uniquement.
  Les opérations de solde (DEAL_TYPE_BALANCE, crédit, etc.) sont exclues.
- Mode simulation : repli explicitement étiqueté "demo": true.
- Pas de SAMPLE_PNL : le superviseur n'évalue que l'historique réel.
- Calendrier news non branché : news_known=False, donc aucun trade n'est approuvé.
- ATTENTION : ce bridge n'a PAS d'OTP. Ne l'exposer qu'en 127.0.0.1 (Tailscale Serve compris).
"""
from __future__ import annotations

import math
import os
import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from aurelis_config import (
    account_settings,
    as_number,
    broker_epoch_from_utc,
    broker_epoch_to_local,
    broker_offset_hours,
    eu_anchor_minutes,
    load_config,
    measure_broker_offset_hours,
    now_local,
    regime_settings,
    resolve_symbol,
    timezone_label,
    to_broker_utc_label,
)
from benchmarks import load_benchmarks
from contracts import MarketSnapshot, MarketSpec
from guardian import assert_read_only_env
from modules import (
    BuyModule,
    ExecutionModule,
    PerformanceSupervisorModule,
    PositionModule,
    PredictiveModule,
    RiskGovernorModule,
    SellModule,
)
from regime_hmm import classify, load_default_model, STATES
from risk_calculator import spec_from_config
from skip_tracker import SkipTracker

assert_read_only_env()

HERE = Path(__file__).resolve().parent
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
ASSETS = ("XAUUSD", "NAS100", "BTCUSD")
ASSET_BROKER_SYMBOL: Dict[str, str] = {
    "XAUUSD": resolve_symbol("XAUUSD"),
    "NAS100": os.getenv("AURELIS_V8_NAS_SYMBOL", "NAS100"),
    "BTCUSD": os.getenv("AURELIS_V8_BTC_SYMBOL", "BTCUSD"),
}
DEMO_BASE_PRICE = {"XAUUSD": 2642.80, "NAS100": 21435.0, "BTCUSD": 96840.0}
DEMO_SPREAD = {"XAUUSD": 0.24, "NAS100": 1.4, "BTCUSD": 18.0}
DEMO_ATR_RATIO = {"XAUUSD": 0.0022, "NAS100": 0.0042, "BTCUSD": 0.0085}
SQUEEZE_RATIO = 0.85

STATIC_ALLOWLIST = {
    "index.html",
    "v8_index.html",
    "v8_app.js",
    "v8_styles.css",
    "v8_manifest.json",
    "brain_webgl.js",
    "benchmarks_v25_v28.json",
    "aurelis_master_config.json",
}
INDEX_CANDIDATES = ("v8_index.html", "index.html")


def _cors_origins() -> List[str]:
    raw = os.getenv("AURELIS_CORS_ORIGINS", "")
    items = [o.strip().rstrip("/") for o in raw.split(",") if o.strip()]
    if not items:
        default = load_config().get("security", {}).get("cors_default", "https://worrrl-create.github.io")
        items = [str(default).rstrip("/")]
    return [o for o in items if o != "*"]


def _positive_or_none(value: Any) -> Optional[float]:
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    return v if v > 0 else None


# ---------------------------------------------------------------------------
# Indicateurs (chandeliers réels en mode live)
# ---------------------------------------------------------------------------

def _ema(values: List[float], period: int) -> float:
    if len(values) < period:
        raise ValueError(f"EMA{period} : {len(values)} bougies, minimum {period}")
    k = 2.0 / (period + 1.0)
    ema = sum(values[:period]) / period
    for v in values[period:]:
        ema = v * k + ema * (1.0 - k)
    return ema


def _atr(bars: List[Dict[str, float]], period: int = 14) -> float:
    trs: List[float] = []
    for i in range(1, len(bars)):
        h, low, pc = bars[i]["high"], bars[i]["low"], bars[i - 1]["close"]
        trs.append(max(h - low, abs(h - pc), abs(low - pc)))
    if len(trs) < period:
        raise ValueError("ATR : historique insuffisant")
    return sum(trs[-period:]) / period


def _bandwidth(closes: List[float], period: int = 20) -> float:
    window = closes[-period:]
    mean = sum(window) / period
    var = sum((c - mean) ** 2 for c in window) / period
    return (4.0 * math.sqrt(var)) / mean if mean else 0.0


def _squeeze_ratio(closes: List[float]) -> float:
    """Largeur de bande actuelle / moyenne des 100 dernières largeurs (même logique que QUANT)."""
    series = [_bandwidth(closes[:i]) for i in range(len(closes) - 100, len(closes) + 1)]
    current = series[-1]
    avg = sum(series[:-1]) / len(series[:-1])
    return current / avg if avg > 0 else 1.0


def _session_vwap(bars: List[Dict[str, float]], now: datetime) -> Optional[float]:
    """VWAP ancré au début de la session EU, dans le même référentiel que les bougies (heure serveur)."""
    anchor = now.replace(hour=eu_anchor_minutes() // 60, minute=eu_anchor_minutes() % 60,
                         second=0, microsecond=0)
    if now < anchor:
        anchor -= timedelta(days=1)
    anchor_epoch = broker_epoch_from_utc(anchor)
    pv = 0.0
    vol = 0.0
    for b in bars:
        if b["time"] >= anchor_epoch:
            typical = (b["high"] + b["low"] + b["close"]) / 3.0
            pv += typical * b["volume"]
            vol += b["volume"]
    return pv / vol if vol > 0 else None


# ---------------------------------------------------------------------------
# Backend : live (MetaTrader5, lecture seule) ou simulation étiquetée
# ---------------------------------------------------------------------------

class Mt5ReadOnly:
    def __init__(self) -> None:
        self.mode = "simulation"
        self.mt5: Any = None
        self.init_error: Optional[str] = None
        if os.getenv("AURELIS_V8_MODE", "auto").strip().lower() == "simulation":
            return
        try:
            import MetaTrader5 as mt5  # type: ignore
        except Exception as exc:  # noqa: BLE001
            self.init_error = f"module MetaTrader5 indisponible ({exc.__class__.__name__})"
            return
        try:
            ok = mt5.initialize()
        except Exception as exc:  # noqa: BLE001
            ok = False
            self.init_error = f"initialize() a levé une exception ({exc.__class__.__name__})"
        if ok:
            self.mt5 = mt5
            self.mode = "live_mt5_readonly"
        elif self.init_error is None:
            try:
                self.init_error = f"initialize() a échoué : {mt5.last_error()}"
            except Exception:  # noqa: BLE001
                self.init_error = "initialize() a échoué"

    @property
    def is_live(self) -> bool:
        return self.mode == "live_mt5_readonly" and self.mt5 is not None

    # -- spécifications -------------------------------------------------------

    def asset_spec(self, asset: str) -> MarketSpec:
        """Spécification réelle du broker si disponible, sinon config (chaque champ garde sa source)."""
        cfg = spec_from_config(asset)
        if not self.is_live:
            return cfg
        info = self.mt5.symbol_info(ASSET_BROKER_SYMBOL[asset])
        if info is None:
            return cfg
        live = MarketSpec(
            tick_size=_positive_or_none(getattr(info, "trade_tick_size", None)),
            tick_value=_positive_or_none(getattr(info, "trade_tick_value", None)),
            contract_size=_positive_or_none(getattr(info, "trade_contract_size", None)),
            vol_min=_positive_or_none(getattr(info, "volume_min", None)),
            vol_step=_positive_or_none(getattr(info, "volume_step", None)),
            point=_positive_or_none(getattr(info, "point", None)),
            source="mt5_symbol_info",
        )
        return MarketSpec(
            tick_size=live.tick_size or cfg.tick_size,
            tick_value=live.tick_value or cfg.tick_value,
            contract_size=live.contract_size or cfg.contract_size,
            vol_min=live.vol_min or cfg.vol_min,
            vol_step=live.vol_step or cfg.vol_step,
            point=live.point or cfg.point,
            source="mt5_symbol_info" if live.tick_value else "mt5_partiel_plus_config",
        )

    # -- chandeliers et ticks -------------------------------------------------

    def _rates(self, broker_symbol: str, tf_name: str, count: int) -> List[Dict[str, float]]:
        tf = getattr(self.mt5, f"TIMEFRAME_{tf_name}")
        raw = self.mt5.copy_rates_from_pos(broker_symbol, tf, 0, count) or []
        return [
            {
                "time": float(r["time"]),  # epoch encodé heure serveur
                "open": float(r["open"]),
                "high": float(r["high"]),
                "low": float(r["low"]),
                "close": float(r["close"]),
                "volume": float(r["tick_volume"]),
            }
            for r in raw
        ]

    def _live_asset_state(self, asset: str, now: datetime) -> Dict[str, Any]:
        broker = ASSET_BROKER_SYMBOL[asset]
        tick = self.mt5.symbol_info_tick(broker)
        if tick is None:
            raise RuntimeError(f"Pas de tick pour {broker}")
        bid, ask = float(tick.bid), float(tick.ask)
        price = (bid + ask) / 2.0
        m15 = self._rates(broker, "M15", 260)
        h1 = self._rates(broker, "H1", 30)
        if len(m15) < 210 or len(h1) < 26:
            raise RuntimeError(f"Historique insuffisant pour {broker}")
        closes = [b["close"] for b in m15]
        donchian_window = h1[-25:-1]  # 24 bougies H1 terminées
        return {
            "price": round(price, 4),
            "bid": bid,
            "ask": ask,
            "spread": round(ask - bid, 4),
            "atr_14": round(_atr(m15, 14), 4),
            "vwap": round(_session_vwap(m15, now) or price, 4),
            "ema_100": round(_ema(closes, 100), 4),
            "ema_200": round(_ema(closes, 200), 4),
            "donchian_high_24": round(max(b["high"] for b in donchian_window), 4),
            "donchian_low_24": round(min(b["low"] for b in donchian_window), 4),
            "bb_squeeze_ratio": round(_squeeze_ratio(closes), 4),
            "data_source": "live_mt5_readonly",
            "demo": False,
            "_closes": closes,
            "closed_bar_epoch_utc": broker_epoch_to_local(m15[-2]["time"]).timestamp(),
        }

    def _demo_asset_state(self, asset: str, now: datetime) -> Dict[str, Any]:
        tick_idx = int(now.timestamp()) // 2
        rng = random.Random(tick_idx + sum(ord(c) for c in asset))
        base = DEMO_BASE_PRICE[asset]
        price = round(base + math.sin(tick_idx / 12.0) * base * 0.0009 + rng.uniform(-0.5, 0.5), 2)
        atr = round(base * DEMO_ATR_RATIO[asset], 2)
        spread = DEMO_SPREAD[asset]
        return {
            "price": price,
            "bid": price,
            "ask": round(price + spread, 2),
            "spread": spread,
            "atr_14": atr,
            "vwap": round(base * 0.9996, 2),
            "ema_100": round(base * 0.9992, 2),
            "ema_200": round(base * 0.9985, 2),
            "donchian_high_24": round(price + atr * 1.4, 2),
            "donchian_low_24": round(price - atr * 1.8, 2),
            "bb_squeeze_ratio": 0.88,
            "data_source": "simulation",
            "demo": True,
        }

    def asset_state(self, asset: str) -> Dict[str, Any]:
        now = now_local()
        try:
            data = self._live_asset_state(asset, now) if self.is_live else self._demo_asset_state(asset, now)
        except Exception as exc:  # noqa: BLE001
            data = self._demo_asset_state(asset, now)
            data["live_error"] = str(exc)
            data["demo"] = True
            data["data_source"] = "simulation_after_live_error"
        closes = data.pop("_closes", None)
        closed_epoch = data.pop("closed_bar_epoch_utc", None)
        if closed_epoch is None:
            # Démo : bougie M15 fermée la plus récente, dérivée de l'horloge
            closed_epoch = (int(now.timestamp()) // 900) * 900 - 900
        regime = classify(
            closes,
            {"price": data["price"], "vwap": data["vwap"], "ema_100": data["ema_100"],
             "atr_14": data["atr_14"], "squeeze": data["bb_squeeze_ratio"]},
            model=load_default_model(),
            threshold=regime_settings()["confidence_threshold"],
        )
        return {
            "symbol": asset,
            "timestamp": now.isoformat(),
            **data,
            "regime": regime,
            "closed_bar_epoch_utc": int(closed_epoch),
        }

    # -- compte et historique ---------------------------------------------------

    @staticmethod
    def _net_pnl(deal: Any) -> float:
        """PnL net d'un deal = profit + commission + swap + fee."""
        return (
            float(getattr(deal, "profit", 0.0))
            + float(getattr(deal, "commission", 0.0))
            + float(getattr(deal, "swap", 0.0))
            + float(getattr(deal, "fee", 0.0))
        )

    def _trading_deals(self, deals: List[Any]) -> List[Any]:
        """Deals de trading uniquement (BUY/SELL). Exclut solde, crédit, charges, corrections."""
        trade_types = {getattr(self.mt5, "DEAL_TYPE_BUY", 0), getattr(self.mt5, "DEAL_TYPE_SELL", 1)}
        return [d for d in deals if int(d.type) in trade_types]

    def account_state(self) -> Dict[str, Any]:
        acc = account_settings()
        if not self.is_live:
            return {
                "demo": True,
                "balance": None,
                "equity": None,
                "hwm_dd_usd": 0.0,
                "daily_loss_usd": 0.0,
                "positions": [],
                "warnings": ["Simulation : aucun compte réel lu."],
            }
        info = self.mt5.account_info()
        balance = float(info.balance) if info else 0.0
        equity = float(info.equity) if info else 0.0
        floating = equity - balance

        now_aware = now_local()
        day_start = now_aware.replace(hour=0, minute=0, second=0, microsecond=0)
        deals = self.mt5.history_deals_get(to_broker_utc_label(day_start), to_broker_utc_label(now_aware)) or []
        realised_today = sum(self._net_pnl(d) for d in self._trading_deals(deals))

        approx_hwm = max(balance, equity)
        positions = self.mt5.positions_get() or []
        return {
            "demo": False,
            "balance": round(balance, 2),
            "equity": round(equity, 2),
            "floating_pnl": round(floating, 2),
            "hwm_approx_usd": round(approx_hwm, 2),
            "hwm_dd_usd": round(max(0.0, approx_hwm - equity), 2),
            "daily_pnl_realised_net_usd": round(realised_today, 2),
            "daily_loss_usd": round(max(0.0, -(realised_today + min(0.0, floating))), 2),
            "daily_loss_cap_usd": acc["daily_loss_cap_usd"],
            "hwm_max_usd": acc["hwm_max_usd"],
            "warnings": [
                "hwm_approx_usd est approximé par max(balance, equity) : pas le vrai HWM de la Prop Firm.",
                "daily_loss_usd inclut le PnL flottant des positions ouvertes (pessimiste, à valider avec la règle de la Prop Firm).",
                "daily_pnl_realised_net_usd = profit + commission + swap + fee des deals de trading du jour (heure serveur).",
            ],
            "positions": [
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
            ],
        }

    def trade_history(self, days: int = 90) -> List[Dict[str, Any]]:
        """
        Trades clôturés, PnL net agrégé PAR position_id : la commission et le swap des deals IN
        (entrée) sont additionnés aux deals OUT / INOUT / OUT_BY. Liste vide en simulation.
        """
        if not self.is_live:
            return []
        end = now_local()
        start = end - timedelta(days=days)
        deals = self.mt5.history_deals_get(to_broker_utc_label(start), to_broker_utc_label(end)) or []
        out_entries = {
            getattr(self.mt5, "DEAL_ENTRY_OUT", 1),
            getattr(self.mt5, "DEAL_ENTRY_INOUT", 2),
            getattr(self.mt5, "DEAL_ENTRY_OUT_BY", 3),
        }
        groups: Dict[int, Dict[str, Any]] = {}
        for d in self._trading_deals(deals):
            pid = int(d.position_id)
            g = groups.setdefault(pid, {"pnl": 0.0, "closed": False, "time": 0.0})
            g["pnl"] += self._net_pnl(d)  # inclut la commission et le swap d'entrée
            if int(d.entry) in out_entries:
                g["closed"] = True
                g["time"] = max(g["time"], float(d.time))
        rows: List[Dict[str, Any]] = []
        for g in groups.values():
            if not g["closed"]:
                continue
            local = broker_epoch_to_local(g["time"])
            rows.append({"pnl": round(g["pnl"], 2), "date": local.strftime("%Y-%m-%d %H:%M")})
        return rows

backend = Mt5ReadOnly()
skip_tracker = SkipTracker()

predictive = PredictiveModule()
buy_mod = BuyModule()
sell_mod = SellModule()
exec_mod = ExecutionModule()
pos_mod = PositionModule()
risk_gov = RiskGovernorModule()
supervisor = PerformanceSupervisorModule()


def _build_proposal_bundle(state: Dict[str, Any], asset: str, spec: MarketSpec) -> Dict[str, Any]:
    now = now_local()
    snap = MarketSnapshot(
        symbol=asset,  # type: ignore[arg-type]
        price=float(state["price"]),
        atr_14=float(state["atr_14"]),
        vwap=float(state["vwap"]),
        ema_100=float(state["ema_100"]),
        ema_200=float(state["ema_200"]),
        donchian_high_24=float(state["donchian_high_24"]),
        donchian_low_24=float(state["donchian_low_24"]),
        bb_squeeze_ratio=float(state["bb_squeeze_ratio"]),
        news_pause_active=False,
        hour_paris=now.hour,
        minute_paris=now.minute,
        timestamp_iso=now.isoformat(),
        news_known=False,  # calendrier news non branché : aucun trade approuvé
    )
    pred = predictive.predict(snap, state.get("regime"))
    prop = buy_mod.evaluate(snap, pred) or sell_mod.evaluate(snap, pred)
    exec_info = exec_mod.validate(snap, prop, float(state["spread"]), spec).__dict__ if prop else None
    risk_info = None
    plan_info = None
    if prop:
        risk_info = risk_gov.govern(
            prop,
            hwm_dd_usd=float(state.get("hwm_dd_usd", 0.0)),
            daily_loss_usd=float(state.get("daily_loss_usd", 0.0)),
            news_pause=not snap.news_known or snap.news_pause_active,
        ).__dict__
        plan_info = pos_mod.size(snap, prop, spec).__dict__
    return {
        "prediction": pred.__dict__,
        "proposal": prop.__dict__ if prop else None,
        "execution": exec_info,
        "position_plan": plan_info,
        "risk_decision": risk_info,
        "spec_source": spec.source,
    }


def _skip_reason(bundle: Dict[str, Any]) -> Optional[str]:
    """Une seule raison par bougie, par ordre de priorité. None = pas de saut."""
    pred = bundle["prediction"]
    if pred.get("abstained"):
        return "LOW_CONFIDENCE"
    ex = bundle.get("execution")
    if ex is not None:
        if not ex["session_ok"]:
            return "OUT_OF_SESSION"
        if "Calendrier news" in ex["reason"]:
            return "NEWS_UNKNOWN"
        if ex["reason"].startswith("Pause news"):
            return "NEWS_PAUSE"
        if not ex["spread_ok"]:
            return "HIGH_SPREAD"
    if bundle.get("proposal") is None:
        return "NO_SIGNAL" if pred.get("regime") != "SQUEEZE" else "SQUEEZE_BLOCK"
    rd = bundle.get("risk_decision")
    if rd is not None and not rd["allowed"]:
        return "RISK_CAP"
    plan = bundle.get("position_plan")
    if plan is not None and not plan["allowed"]:
        return "MIN_LOT_REFUSED"
    if ex is not None and not ex["approved"]:
        return "NO_SIGNAL"
    return None


def build_asset_view(asset: str, account: Dict[str, Any]) -> Dict[str, Any]:
    state = backend.asset_state(asset)
    spec = backend.asset_spec(asset)
    merged = {**state, **{k: account[k] for k in ("hwm_dd_usd", "daily_loss_usd") if k in account}}
    bundle = _build_proposal_bundle(merged, asset, spec)
    reason = _skip_reason(bundle)
    # Déduplication par bougie M15 fermée : un seul comptage même si /api/overview est appelé en boucle
    skip_tracker.observe_bar(
        symbol=asset,
        timeframe="M15",
        bar_epoch=state["closed_bar_epoch_utc"],
        reason=reason,
        detail=(bundle["prediction"].get("regime") or ""),
    )
    return {
        "symbol": asset,
        "broker_symbol": ASSET_BROKER_SYMBOL[asset],
        "price": state["price"],
        "bid": state["bid"],
        "ask": state["ask"],
        "spread": state["spread"],
        "atr_14": state["atr_14"],
        "vwap": state["vwap"],
        "data_source": state["data_source"],
        "demo": state["demo"],
        "regime": _regime_view(state["regime"], bundle["prediction"]),
        "skip_reason": reason,
        **bundle,
    }


def _regime_view(regime: Dict[str, Any], prediction: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "state": regime["state"],
        "probabilities": regime["probabilities"],
        "max_prob": regime["max_prob"],
        "confidence_threshold": regime["confidence_threshold"],
        "abstained": regime["abstained"],
        "abstention_reason": regime["abstention_reason"],
        "decision": regime["decision"],
        "suggested_strategy": regime["suggested_strategy"],
        "engine": regime["engine"],
        "calibrated": regime["calibrated"],
        "transition_matrix": regime["transition_matrix"],
        "warning": regime["warning"],
    }


app = FastAPI(title="HYBRID AURELIS V8 Liquid Glass Bridge", version="8.1.0-1Bbis", docs_url="/api/docs")
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins(),
    allow_methods=["GET"],
    allow_headers=["Content-Type"],
)


@app.get("/api/health")
def health() -> Dict[str, Any]:
    offset, offset_source = broker_offset_hours()
    out: Dict[str, Any] = {
        "status": "ok",
        "app": "HYBRID AURELIS V8 Liquid Glass",
        "port": 8765,
        "mode": backend.mode,
        "init_error": backend.init_error,
        "read_only": True,
        "allow_order_execution": False,
        "timezone": timezone_label(),
        "timezone_mode": load_config().get("timezone", {}).get("mode", "FIXED_GMT1"),
        "broker_offset_hours": offset,
        "broker_offset_source": offset_source,
        "config_found": bool(load_config()),
    }
    if backend.is_live:
        try:
            tick = backend.mt5.symbol_info_tick(ASSET_BROKER_SYMBOL["XAUUSD"])
            if tick is not None:
                out["measured_broker_offset_hours"] = measure_broker_offset_hours(
                    float(tick.time), datetime.now(timezone.utc).timestamp()
                )
        except Exception as exc:  # noqa: BLE001
            out["measured_broker_offset_hours"] = {"error": exc.__class__.__name__}
    return out


def _skips_payload() -> Dict[str, Any]:
    summary = skip_tracker.summary()
    return {
        "total_skipped": summary["total_skipped"],
        "by_reason": summary["by_reason"],
        "recent_skips": summary["recent_skips"],
        "max_grid": summary["max_grid"],
        "abstention_ratio": summary["abstention_ratio"],
        "evaluated_bars": summary["evaluated_bars"],
    }


@app.get("/api/overview")
def overview(symbol: str = Query(default="XAUUSD")) -> Dict[str, Any]:
    sym = symbol.upper()
    if sym not in ASSETS:
        raise HTTPException(status_code=400, detail=f"Symbole inconnu : {symbol}. Attendu : {', '.join(ASSETS)}")

    account = backend.account_state()
    trades = backend.trade_history(days=90)
    pnl = [t["pnl"] for t in trades]
    report = supervisor.audit(pnl, trades=trades if trades else None)

    all_views = [build_asset_view(a, account) for a in ASSETS]
    active = next(v for v in all_views if v["symbol"] == sym)
    offset, offset_source = broker_offset_hours()
    acc = account_settings()

    return {
        "timestamp": now_local().isoformat(),
        "timezone": timezone_label(),
        "timezone_mode": load_config().get("timezone", {}).get("mode", "FIXED_GMT1"),
        "broker_offset_hours": offset,
        "broker_offset_source": offset_source,
        "read_only": True,
        "demo": backend.mode != "live_mt5_readonly",
        "mode": backend.mode,
        "active_asset": active,
        "all_assets": all_views,
        "regime": active["regime"],
        "skips": _skips_payload(),
        "account": account,
        "news": {"status": "NOT_CONNECTED", "note": "Calendrier news non branché : aucun trade approuvé."},
        "supervisor": {
            "best_benchmark_passed": report.best_benchmark_passed,
            "metrics": report.metrics,
            "benchmark_status": report.benchmark_status,
            "evaluation_source": "live_history" if trades else "no_real_history",
            "min_sample_trades": 100,
        },
        "benchmarks": load_benchmarks(),
        "limits": {
            "risk_per_trade_usd": acc["risk_per_trade_usd"],
            "daily_loss_cap_usd": acc["daily_loss_cap_usd"],
            "hwm_max_usd": acc["hwm_max_usd"],
        },
    }


@app.get("/api/regime")
def regime_route(symbol: str = Query(default="XAUUSD")) -> Dict[str, Any]:
    """Lecture seule. Régime et abstention pour un actif."""
    sym = symbol.upper()
    if sym not in ASSETS:
        raise HTTPException(status_code=400, detail=f"Symbole inconnu : {symbol}")
    account = backend.account_state()
    view = build_asset_view(sym, account)
    return {"symbol": sym, "regime": view["regime"], "skip_reason": view["skip_reason"],
            "demo": view["demo"], "states": list(STATES)}


@app.get("/")
def index() -> FileResponse:
    for name in INDEX_CANDIDATES:
        candidate = HERE / name
        if candidate.is_file():
            return FileResponse(str(candidate))
    raise HTTPException(status_code=404, detail="Page d'accueil introuvable")


@app.get("/{asset}")
def static_asset(asset: str) -> FileResponse:
    if asset not in STATIC_ALLOWLIST:
        raise HTTPException(status_code=404, detail="Introuvable")
    candidate = HERE / asset
    if not candidate.is_file():
        raise HTTPException(status_code=404, detail="Introuvable")
    return FileResponse(str(candidate))


if __name__ == "__main__":
    import uvicorn

    host = os.getenv("AURELIS_V8_HOST", "127.0.0.1")
    port = int(os.getenv("AURELIS_V8_PORT", "8765"))
    if host not in LOOPBACK_HOSTS:
        print(
            f"[AVERTISSEMENT] AURELIS_V8_HOST={host} : ce bridge n'a PAS d'authentification (pas d'OTP). "
            "Ne l'exposez qu'en 127.0.0.1, via Tailscale Serve uniquement.",
            file=sys.stderr,
            flush=True,
        )
    uvicorn.run("mt5_bridge_server:app", host=host, port=port, reload=False)
