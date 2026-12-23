"""Implémentations de référence des 7 modules IA AURELIS V8 (recherche / simulation uniquement)."""
from __future__ import annotations

from typing import Dict, List

from .benchmarks import compute_stats, load_benchmarks
from .contracts import (
    BuyModuleContract,
    ExecutionAssessment,
    ExecutionModuleContract,
    MarketSnapshot,
    PerformanceSupervisorContract,
    PositionModuleContract,
    PositionPlan,
    PredictionOutput,
    PredictiveModuleContract,
    RiskDecision,
    RiskGovernorContract,
    SellModuleContract,
    SupervisorReport,
    TradeProposal,
)


class PredictiveModule(PredictiveModuleContract):
    def predict(self, snap: MarketSnapshot) -> PredictionOutput:
        bull = snap.price > snap.vwap and snap.price > snap.ema_100
        bear = snap.price < snap.vwap and snap.price < snap.ema_100
        if snap.bb_squeeze_ratio < 0.75:
            regime = "COMPRESSION_SQUEEZE"
        elif bull or bear:
            regime = "TREND_EXPANSION"
        else:
            regime = "RANGE_ROTATION"
        bias = "BUY" if bull else ("SELL" if bear else "NEUTRAL")
        dist = abs(snap.price - snap.vwap) / max(snap.atr_14, 1e-6)
        conf = max(0.35, min(0.92, 0.52 + (0.18 if bias != "NEUTRAL" else -0.10) - min(0.18, dist * 0.04)))
        rr = 1.8 if regime == "TREND_EXPANSION" else 1.4
        return PredictionOutput(snap.symbol, regime, bias, round(conf, 3), rr)


class BuyModule(BuyModuleContract):
    def evaluate(self, snap: MarketSnapshot, pred: PredictionOutput) -> TradeProposal | None:
        if pred.directional_bias != "BUY" or pred.confidence < 0.55:
            return None
        sl = round(snap.price - snap.atr_14 * 1.5, 2)
        tp = round(snap.price + snap.atr_14 * 1.5 * pred.expected_rr, 2)
        return TradeProposal("BUY_MODULE", snap.symbol, "BUY", snap.price, sl, tp, 30.0, f"{pred.regime} > VWAP & EMA100")


class SellModule(SellModuleContract):
    def evaluate(self, snap: MarketSnapshot, pred: PredictionOutput) -> TradeProposal | None:
        if pred.directional_bias != "SELL" or pred.confidence < 0.55:
            return None
        sl = round(snap.price + snap.atr_14 * 1.5, 2)
        tp = round(snap.price - snap.atr_14 * 1.5 * pred.expected_rr, 2)
        return TradeProposal("SELL_MODULE", snap.symbol, "SELL", snap.price, sl, tp, 30.0, f"{pred.regime} < VWAP & EMA100")


class ExecutionModule(ExecutionModuleContract):
    def validate(self, snap: MarketSnapshot, proposal: TradeProposal, spread_points: float) -> ExecutionAssessment:
        hm = snap.hour_paris * 60 + snap.minute_paris
        session_ok = (1 * 60 + 30) <= hm <= (14 * 60) or (14 * 60 + 30) <= hm <= (22 * 60)
        max_spread = 0.65 if snap.symbol == "XAUUSD" else (4.0 if snap.symbol == "NAS100" else 60.0)
        spread_ok = spread_points <= max_spread
        approved = session_ok and spread_ok and not snap.news_pause_active
        reason = "OK" if approved else (
            "Pause news USD ±30 min" if snap.news_pause_active else
            ("Spread élevé" if not spread_ok else "Hors session GMT+1")
        )
        return ExecutionAssessment(approved, spread_ok, 1.5 if snap.symbol == "XAUUSD" else 2.5, session_ok, reason)


class PositionModule(PositionModuleContract):
    def size(self, snap: MarketSnapshot, proposal: TradeProposal, tick_value_per_lot: float = 100.0) -> PositionPlan:
        sl_dist = max(0.01, abs(proposal.entry_price - proposal.stop_loss))
        raw_lots = proposal.risk_usd / (sl_dist * tick_value_per_lot)
        lots = max(0.01, round(raw_lots, 2))
        return PositionPlan(snap.symbol, lots, proposal.risk_usd, 1.0, 1.2)


class RiskGovernorModule(RiskGovernorContract):
    def __init__(self, total_dd_limit: float = 750.0, daily_loss_cap: float = 140.0, max_risk_trade: float = 30.0) -> None:
        self.total_dd_limit = total_dd_limit
        self.daily_loss_cap = daily_loss_cap
        self.max_risk_trade = max_risk_trade

    def govern(self, proposal: TradeProposal, hwm_dd_usd: float, daily_loss_usd: float, news_pause: bool) -> RiskDecision:
        notes: List[str] = []
        kill = False
        if news_pause:
            notes.append("Bloqué : fenêtre news USD ±30 min")
        if proposal.risk_usd > self.max_risk_trade:
            notes.append(f"Bloqué : risque ${proposal.risk_usd} > cap ${self.max_risk_trade}")
        if hwm_dd_usd >= self.total_dd_limit:
            notes.append(f"KILL-SWITCH : HWM DD ${hwm_dd_usd} >= limite ${self.total_dd_limit}")
            kill = True
        if daily_loss_usd >= self.daily_loss_cap:
            notes.append(f"KILL-SWITCH : perte jour ${daily_loss_usd} >= cap ${self.daily_loss_cap}")
            kill = True
        return RiskDecision(len(notes) == 0, hwm_dd_usd, daily_loss_usd, kill, notes)


class PerformanceSupervisorModule(PerformanceSupervisorContract):
    def audit(self, pnl_series: List[float]) -> SupervisorReport:
        metrics = compute_stats(pnl_series)
        status: Dict[str, bool] = {}
        best = "NONE"
        for b in load_benchmarks():
            ok = (
                metrics["win_rate"] >= float(b["win_rate_target"])
                and metrics["profit_factor"] >= float(b["profit_factor_min"])
                and metrics["max_dd_usd"] <= float(b["max_dd_usd_limit"])
                and metrics["sharpe"] >= float(b["sharpe_min"])
            )
            bid = str(b["id"])
            status[bid] = ok
            if ok:
                best = bid
        return SupervisorReport(best, metrics, status)
