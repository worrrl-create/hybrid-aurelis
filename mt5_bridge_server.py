"""HYBRID AURELIS V8 — Bridge Python MT5 strictement LECTURE SEULE (port 8765)."""
from __future__ import annotations

import math
import os
import random
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict
from zoneinfo import ZoneInfo

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ai_engine.benchmarks import load_benchmarks
from ai_engine.contracts import MarketSnapshot
from ai_engine.modules import (
    BuyModule,
    ExecutionModule,
    PerformanceSupervisorModule,
    PositionModule,
    PredictiveModule,
    RiskGovernorModule,
    SellModule,
)

PARIS_TZ = ZoneInfo("Europe/Paris")
FRONTEND_DIR = ROOT / "frontend"

app = FastAPI(title="HYBRID AURELIS V8 Liquid Glass Bridge", version="8.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"], allow_headers=["*"])

predictive = PredictiveModule()
buy_mod = BuyModule()
sell_mod = SellModule()
exec_mod = ExecutionModule()
pos_mod = PositionModule()
risk_gov = RiskGovernorModule()
supervisor = PerformanceSupervisorModule()

ASSETS = {"XAUUSD": 2642.80, "NAS100": 21435.0, "BTCUSD": 96840.0}
SAMPLE_PNL = [49.5, -30.0, 52.1, 44.0, -29.8, 61.3, 47.2, -28.5, 58.0, 51.4, 39.2, -30.0, 64.5, 48.8, 53.0]


def build_asset_state(symbol: str) -> Dict[str, Any]:
    sym = symbol.upper() if symbol.upper() in ASSETS else "XAUUSD"
    now = datetime.now(PARIS_TZ)
    tick = int(now.timestamp()) // 2
    rng = random.Random(tick + sum(ord(c) for c in sym))
    base = ASSETS[sym]
    price = round(base + math.sin(tick / 12.0) * base * 0.0009 + rng.uniform(-0.5, 0.5), 2)
    atr = round(base * (0.0022 if sym == "XAUUSD" else (0.0042 if sym == "NAS100" else 0.0085)), 2)
    vwap = round(base * 0.9996, 2)
    ema100 = round(base * 0.9992, 2)
    ema200 = round(base * 0.9985, 2)
    spread = 0.24 if sym == "XAUUSD" else (1.4 if sym == "NAS100" else 18.0)

    snap = MarketSnapshot(
        symbol=sym,  # type: ignore[arg-type]
        price=price,
        atr_14=atr,
        vwap=vwap,
        ema_100=ema100,
        ema_200=ema200,
        donchian_high_24=round(price + atr * 1.4, 2),
        donchian_low_24=round(price - atr * 1.8, 2),
        bb_squeeze_ratio=0.88,
        news_pause_active=False,
        hour_paris=now.hour,
        minute_paris=now.minute,
        timestamp_iso=now.isoformat(),
    )
    pred = predictive.predict(snap)
    prop = buy_mod.evaluate(snap, pred) or sell_mod.evaluate(snap, pred)
    exec_info = exec_mod.validate(snap, prop, spread).__dict__ if prop else None
    risk_info = risk_gov.govern(prop, hwm_dd_usd=47.0, daily_loss_usd=0.0, news_pause=False).__dict__ if prop else None
    plan_info = pos_mod.size(snap, prop).__dict__ if prop else None

    return {
        "symbol": sym,
        "price": price,
        "spread": spread,
        "atr_14": atr,
        "vwap": vwap,
        "prediction": pred.__dict__,
        "proposal": prop.__dict__ if prop else None,
        "execution": exec_info,
        "position_plan": plan_info,
        "risk_decision": risk_info,
    }


@app.get("/api/health")
def health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "app": "HYBRID AURELIS V8 Liquid Glass",
        "port": 8765,
        "read_only": True,
        "allow_order_execution": False,
        "timezone": "GMT+1 (Europe/Paris)",
    }


@app.get("/api/overview")
def overview(symbol: str = Query(default="XAUUSD")) -> Dict[str, Any]:
    report = supervisor.audit(SAMPLE_PNL)
    return {
        "timestamp": datetime.now(PARIS_TZ).isoformat(),
        "timezone": "GMT+1 (Europe/Paris)",
        "read_only": True,
        "active_asset": build_asset_state(symbol),
        "all_assets": [build_asset_state(s) for s in ("XAUUSD", "NAS100", "BTCUSD")],
        "supervisor": {
            "best_benchmark_passed": report.best_benchmark_passed,
            "metrics": report.metrics,
            "benchmark_status": report.benchmark_status,
        },
        "benchmarks": load_benchmarks(),
    }


if FRONTEND_DIR.exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIR)), name="assets")

    @app.get("/")
    def index():
        return FileResponse(str(FRONTEND_DIR / "index.html"))


if __name__ == "__main__":
    import uvicorn
    host = os.getenv("AURELIS_V8_HOST", "127.0.0.1")
    port = int(os.getenv("AURELIS_V8_PORT", "8765"))
    uvicorn.run("bridge.mt5_bridge_server:app", host=host, port=port, reload=False)
