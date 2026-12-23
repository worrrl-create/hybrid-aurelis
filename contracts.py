"""Contrats modulaires typés pour les 7 modules IA d'AURELIS V8 (strict recherche / supervision)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Dict, List, Literal

AssetSymbol = Literal["XAUUSD", "NAS100", "BTCUSD"]
SignalSide = Literal["BUY", "SELL", "NEUTRAL"]


@dataclass(frozen=True)
class MarketSnapshot:
    symbol: AssetSymbol
    price: float
    atr_14: float
    vwap: float
    ema_100: float
    ema_200: float
    donchian_high_24: float
    donchian_low_24: float
    bb_squeeze_ratio: float
    news_pause_active: bool
    hour_paris: int
    minute_paris: int
    timestamp_iso: str


@dataclass(frozen=True)
class PredictionOutput:
    symbol: AssetSymbol
    regime: str
    directional_bias: SignalSide
    confidence: float
    expected_rr: float


@dataclass(frozen=True)
class TradeProposal:
    module: str
    symbol: AssetSymbol
    side: SignalSide
    entry_price: float
    stop_loss: float
    take_profit: float
    risk_usd: float
    rationale: str


@dataclass(frozen=True)
class ExecutionAssessment:
    approved: bool
    spread_ok: bool
    slippage_budget_bps: float
    session_ok: bool
    reason: str


@dataclass(frozen=True)
class PositionPlan:
    symbol: AssetSymbol
    estimated_lots: float
    risk_usd: float
    breakeven_trigger_r: float
    trailing_atr_mult: float


@dataclass(frozen=True)
class RiskDecision:
    allowed: bool
    hwm_drawdown_usd: float
    daily_loss_usd: float
    kill_switch_triggered: bool
    notes: List[str] = field(default_factory=list)


@dataclass(frozen=True)
class SupervisorReport:
    best_benchmark_passed: str
    metrics: Dict[str, float]
    benchmark_status: Dict[str, bool]


class PredictiveModuleContract(ABC):
    @abstractmethod
    def predict(self, snap: MarketSnapshot) -> PredictionOutput: ...


class BuyModuleContract(ABC):
    @abstractmethod
    def evaluate(self, snap: MarketSnapshot, pred: PredictionOutput) -> TradeProposal | None: ...


class SellModuleContract(ABC):
    @abstractmethod
    def evaluate(self, snap: MarketSnapshot, pred: PredictionOutput) -> TradeProposal | None: ...


class ExecutionModuleContract(ABC):
    @abstractmethod
    def validate(self, snap: MarketSnapshot, proposal: TradeProposal, spread_points: float) -> ExecutionAssessment: ...


class PositionModuleContract(ABC):
    @abstractmethod
    def size(self, snap: MarketSnapshot, proposal: TradeProposal, tick_value_per_lot: float) -> PositionPlan: ...


class RiskGovernorContract(ABC):
    @abstractmethod
    def govern(self, proposal: TradeProposal, hwm_dd_usd: float, daily_loss_usd: float, news_pause: bool) -> RiskDecision: ...


class PerformanceSupervisorContract(ABC):
    @abstractmethod
    def audit(self, pnl_series: List[float]) -> SupervisorReport: ...
