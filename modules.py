"""Modules IA AURELIS V8 (1B-bis).

Recherche et supervision uniquement : aucun module n'envoie d'ordre.
Une valeur absente de la config ou du broker (None) n'est jamais inventée : le module refuse ou avertit.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from aurelis_config import account_settings, as_number, get_symbol_spec, in_trade_window
from benchmarks import compute_benchmarks, compute_stats, load_benchmarks
from contracts import (
    BuyModuleContract,
    ExecutionAssessment,
    ExecutionModuleContract,
    MarketSnapshot,
    MarketSpec,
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
from regime_hmm import classify
from risk_calculator import compute_lot, spec_from_config

SQUEEZE_RATIO = 0.85  # aligné sur QUANT_v7_3 (InpBBSqueezeRatio)
MIN_SAMPLE = 100  # aligné sur stats.min_sample_trades de la config

# Plafond de spread de repli, en PRIX. Utilisé seulement si max_spread_points ou point sont absents.
FALLBACK_MAX_SPREAD_PRICE = {"XAUUSD": 0.65, "NAS100": 4.0, "BTCUSD": 60.0}


def _max_spread_price(symbol: str, spec: Optional[MarketSpec]) -> Tuple[float, str]:
    """
    Plafond de spread en prix = max_spread_points x point (point MT5, distinct de tick_size).
    max_spread_points vient de la config ; point vient du broker (spec.point) si disponible.
    """
    points = as_number(get_symbol_spec(symbol).get("max_spread_points"))
    point = spec.point if spec is not None and spec.point else None
    if points is not None and point is not None:
        return points * point, "config_points_x_point"
    return FALLBACK_MAX_SPREAD_PRICE.get(symbol, 60.0), "fallback_provisoire"


class PredictiveModule(PredictiveModuleContract):
    """
    Régime + biais. Le régime vient de regime_hmm.classify() (HMM filtré si un modèle est chargé,
    sinon fallback heuristique non calibré). Si la confiance est sous le seuil, pred.abstained=True
    et BuyModule / SellModule ne proposent aucun trade.
    """

    def predict(self, snap: MarketSnapshot, regime: Optional[Dict[str, Any]] = None) -> PredictionOutput:
        bull = snap.price > snap.vwap and snap.price > snap.ema_100
        bear = snap.price < snap.vwap and snap.price < snap.ema_100
        bias = "BUY" if bull else ("SELL" if bear else "NEUTRAL")
        dist = abs(snap.price - snap.vwap) / max(snap.atr_14, 1e-9)
        conf = 0.52 + (0.18 if bias != "NEUTRAL" else -0.10) - min(0.18, dist * 0.04)
        conf = max(0.35, min(0.92, conf))

        if regime is None:
            regime = classify(
                None,
                {"price": snap.price, "vwap": snap.vwap, "ema_100": snap.ema_100,
                 "atr_14": snap.atr_14, "squeeze": snap.bb_squeeze_ratio},
                model=None,
            )
        state = regime["state"]
        rr = 1.8 if state == "TREND_UP" or state == "TREND_DOWN" else 1.4
        return PredictionOutput(
            symbol=snap.symbol,
            regime=state,
            directional_bias=bias,
            confidence=round(conf, 3),
            expected_rr=rr,
            state_probabilities=regime["probabilities"],
            abstained=bool(regime["abstained"]),
            abstention_reason=regime.get("abstention_reason"),
            confidence_threshold=float(regime["confidence_threshold"]),
            engine=regime["engine"],
            calibrated=bool(regime["calibrated"]),
            suggested_strategy=regime["suggested_strategy"],
            transition_matrix=regime.get("transition_matrix"),
        )


def _risk_per_trade() -> float:
    return account_settings()["risk_per_trade_usd"]


class BuyModule(BuyModuleContract):
    def evaluate(self, snap: MarketSnapshot, pred: PredictionOutput) -> Optional[TradeProposal]:
        if pred.abstained or pred.directional_bias != "BUY" or pred.confidence < 0.55:
            return None
        sl = round(snap.price - snap.atr_14 * 1.5, 4)
        tp = round(snap.price + snap.atr_14 * 1.5 * pred.expected_rr, 4)
        return TradeProposal("BUY_MODULE", snap.symbol, "BUY", snap.price, sl, tp,
                             _risk_per_trade(), f"{pred.regime} > VWAP & EMA100")


class SellModule(SellModuleContract):
    def evaluate(self, snap: MarketSnapshot, pred: PredictionOutput) -> Optional[TradeProposal]:
        if pred.abstained or pred.directional_bias != "SELL" or pred.confidence < 0.55:
            return None
        sl = round(snap.price + snap.atr_14 * 1.5, 4)
        tp = round(snap.price - snap.atr_14 * 1.5 * pred.expected_rr, 4)
        return TradeProposal("SELL_MODULE", snap.symbol, "SELL", snap.price, sl, tp,
                             _risk_per_trade(), f"{pred.regime} < VWAP & EMA100")


class ExecutionModule(ExecutionModuleContract):
    """Valide session, spread et news. Sans calendrier news (news_known=False), rien n'est approuvé."""

    def validate(self, snap: MarketSnapshot, proposal: TradeProposal, spread_price: float,
                 spec: Optional[MarketSpec] = None) -> ExecutionAssessment:
        minute = snap.hour_paris * 60 + snap.minute_paris
        session_ok = in_trade_window(minute)
        max_spread, source = _max_spread_price(snap.symbol, spec)
        spread_ok = spread_price <= max_spread
        news_clear = snap.news_known and not snap.news_pause_active

        if not snap.news_known:
            reason = "Calendrier news non évalué : trade refusé"
        elif snap.news_pause_active:
            reason = "Pause news active"
        elif not spread_ok:
            reason = f"Spread élevé (> {max_spread:.4f}, source {source})"
        elif not session_ok:
            reason = "Hors session de trading"
        else:
            reason = "OK"

        approved = session_ok and spread_ok and news_clear
        return ExecutionAssessment(
            approved,
            spread_ok,
            1.5 if snap.symbol == "XAUUSD" else 2.5,
            session_ok,
            reason,
        )


class PositionModule(PositionModuleContract):
    """Taille via risk_calculator.compute_lot : floor au pas, refus si le lot min dépasse le risque."""

    def size(self, snap: MarketSnapshot, proposal: TradeProposal,
             spec: Optional[MarketSpec] = None) -> PositionPlan:
        spec = spec if spec is not None else spec_from_config(snap.symbol)
        result = compute_lot(
            proposal.risk_usd,
            abs(proposal.entry_price - proposal.stop_loss),
            tick_size=spec.tick_size,
            tick_value=spec.tick_value,
            contract_size=spec.contract_size,
            vol_min=spec.vol_min,
            vol_step=spec.vol_step,
        )
        return PositionPlan(
            symbol=snap.symbol,
            estimated_lots=result["lots"],
            risk_usd=result["risk_real_usd"],
            breakeven_trigger_r=1.0,
            trailing_atr_mult=1.2,
            allowed=result["allowed"],
            warnings=result["warnings"],
            spec_source=spec.source,
        )


class RiskGovernorModule(RiskGovernorContract):
    def __init__(self, total_dd_limit: Optional[float] = None, daily_loss_cap: Optional[float] = None,
                 max_risk_trade: Optional[float] = None) -> None:
        acc = account_settings()
        self.total_dd_limit = acc["hwm_max_usd"] if total_dd_limit is None else total_dd_limit
        self.daily_loss_cap = acc["daily_loss_cap_usd"] if daily_loss_cap is None else daily_loss_cap
        self.max_risk_trade = acc["risk_per_trade_usd"] if max_risk_trade is None else max_risk_trade

    def govern(self, proposal: TradeProposal, hwm_dd_usd: float, daily_loss_usd: float,
               news_pause: bool) -> RiskDecision:
        notes: List[str] = []
        kill = False
        if news_pause:
            notes.append("Bloqué : news non évaluée ou fenêtre news active")
        if proposal.risk_usd > self.max_risk_trade:
            notes.append(f"Bloqué : risque {proposal.risk_usd} $ > cap {self.max_risk_trade} $")
        if hwm_dd_usd >= self.total_dd_limit:
            notes.append(f"KILL-SWITCH : drawdown HWM {hwm_dd_usd} $ >= limite {self.total_dd_limit} $")
            kill = True
        if daily_loss_usd >= self.daily_loss_cap:
            notes.append(f"KILL-SWITCH : perte du jour {daily_loss_usd} $ >= cap {self.daily_loss_cap} $")
            kill = True
        return RiskDecision(len(notes) == 0, hwm_dd_usd, daily_loss_usd, kill, notes)


def compute_metrics(pnl_series: List[float], trades: Optional[List[dict]] = None) -> Dict[str, Any]:
    """Métriques pour le superviseur. Avec dates : Sharpe annualisé. Sans dates : Sharpe non évalué."""
    ref = account_settings()["reference_balance_usd"]
    if trades:
        full = compute_benchmarks(trades, initial_balance=ref, bootstrap_iter=0, min_sample=MIN_SAMPLE)
        if "error" not in full:
            return {
                "n_trades": full["n_trades"],
                "insufficient_sample": full["insufficient_sample"],
                "win_rate": round(full["win_rate_pct"] / 100.0, 4),
                "profit_factor": full["profit_factor"],
                "max_dd_usd": full["max_drawdown_abs"],
                "sharpe": full["sharpe_annualized"],
                "net_pnl": full["net_pnl"],
                "warnings": full["warnings"],
            }
    stats = compute_stats(pnl_series)
    n = int(stats["trades"] or 0)
    return {
        "n_trades": n,
        "insufficient_sample": n < MIN_SAMPLE,
        "win_rate": stats["win_rate"],
        "profit_factor": stats["profit_factor"],
        "max_dd_usd": stats["max_dd_usd"],
        "sharpe": None,
        "net_pnl": stats["total_pnl"],
        "warnings": ["dates_missing: Sharpe non évalué"] if n else ["no_trades"],
    }


class PerformanceSupervisorModule(PerformanceSupervisorContract):
    """Compare l'historique réel aux benchmarks V25-V28. Rien n'est validé sans échantillon suffisant."""

    def audit(self, pnl_series: List[float], trades: Optional[List[dict]] = None) -> SupervisorReport:
        metrics = compute_metrics(pnl_series, trades)
        status: Dict[str, bool] = {}
        best = "NONE"
        benchmarks = load_benchmarks()

        if metrics["insufficient_sample"]:
            for b in benchmarks:
                status[str(b["id"])] = False
            best = "INSUFFICIENT_SAMPLE"
        elif metrics["sharpe"] is None:
            for b in benchmarks:
                status[str(b["id"])] = False
            best = "NOT_EVALUATED"
        else:
            for b in benchmarks:
                pf = metrics["profit_factor"]
                ok = (
                    metrics["win_rate"] >= float(b["win_rate_target"])
                    and pf is not None
                    and pf >= float(b["profit_factor_min"])
                    and metrics["max_dd_usd"] <= float(b["max_dd_usd_limit"])
                    and metrics["sharpe"] >= float(b["sharpe_min"])
                )
                bid = str(b["id"])
                status[bid] = ok
                if ok:
                    best = bid
        return SupervisorReport(best, metrics, status)
