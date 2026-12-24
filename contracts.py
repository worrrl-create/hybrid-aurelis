"""Contrats modulaires typés pour les modules IA d'AURELIS V8 (recherche / supervision uniquement).

1B-bis :
- MarketSpec sépare les grandeurs qui étaient confondues :
    tick_size  : pas de prix minimal (ex. 0.01)
    tick_value : valeur monétaire d'UN tick_size pour UN lot (ex. 1.00 $)
    contract_size : valeur monétaire d'un mouvement de 1.00 de prix pour UN lot (ex. 100 $),
                    utilisée UNIQUEMENT si tick_size / tick_value sont absents.
    point      : unité de cotation MT5 (sert au spread max, distinct de tick_size).
- MarketSnapshot.news_known : False tant que le calendrier news n'est pas branché.
- PositionPlan.allowed / warnings : un lot refusé est explicite, jamais forcé.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Literal, Optional

AssetSymbol = Literal["XAUUSD", "NAS100", "BTCUSD"]
SignalSide = Literal["BUY", "SELL", "NEUTRAL"]


@dataclass(frozen=True)
class MarketSpec:
    tick_size: Optional[float] = None
    tick_value: Optional[float] = None
    contract_size: Optional[float] = None
    vol_min: Optional[float] = None
    vol_step: Optional[float] = None
    point: Optional[float] = None
    source: str = "unknown"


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
    news_known: bool = True


@dataclass(frozen=True)
class PredictionOutput:
    symbol: AssetSymbol
    regime: str
    directional_bias: SignalSide
    confidence: float
    expected_rr: float
    state_probabilities: Dict[str, float] = field(default_factory=dict)
    abstained: bool = False
    abstention_reason: Optional[str] = None
    confidence_threshold: float = 0.80
    engine: str = "heuristic_fallback"
    calibrated: bool = False
    suggested_strategy: str = "WAIT"
    transition_matrix: Optional[List[List[float]]] = None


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
    allowed: bool = True
    warnings: List[str] = field(default_factory=list)
    spec_source: str = "unknown"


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
    metrics: Dict[str, Any]
    benchmark_status: Dict[str, bool]


class PredictiveModuleContract(ABC):
    @abstractmethod
    def predict(self, snap: MarketSnapshot) -> PredictionOutput: ...


class BuyModuleContract(ABC):
    @abstractmethod
    def evaluate(self, snap: MarketSnapshot, pred: PredictionOutput) -> Optional[TradeProposal]: ...


class SellModuleContract(ABC):
    @abstractmethod
    def evaluate(self, snap: MarketSnapshot, pred: PredictionOutput) -> Optional[TradeProposal]: ...


class ExecutionModuleContract(ABC):
    @abstractmethod
    def validate(self, snap: MarketSnapshot, proposal: TradeProposal, spread_price: float,
                 spec: Optional[MarketSpec] = None) -> ExecutionAssessment: ...


class PositionModuleContract(ABC):
    @abstractmethod
    def size(self, snap: MarketSnapshot, proposal: TradeProposal,
             spec: Optional[MarketSpec] = None) -> PositionPlan: ...


class RiskGovernorContract(ABC):
    @abstractmethod
    def govern(self, proposal: TradeProposal, hwm_dd_usd: float, daily_loss_usd: float,
               news_pause: bool) -> RiskDecision: ...


class PerformanceSupervisorContract(ABC):
    @abstractmethod
    def audit(self, pnl_series: List[float], trades: Optional[List[dict]] = None) -> SupervisorReport: ...
