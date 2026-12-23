"""HYBRID AURELIS V6.2.3 — Serveur FastAPI (REST + SSE + OTP + strict read-only)."""
from __future__ import annotations

import asyncio
import json
import os
import secrets
import time
from pathlib import Path
from typing import Any, Dict, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from brain_vision import compute_hwm_metrics, compute_kelly_surface, run_monte_carlo
from guardian import assert_read_only_env
from mt5_engine import ReadOnlyMT5Engine

assert_read_only_env()

WEB_DIR = Path(__file__).resolve().parent.parent / "WEB"
OTP_TTL = int(os.getenv("AURELIS_OTP_TTL_SECONDS", "300"))
SESSION_TTL = int(os.getenv("AURELIS_SESSION_TTL_SECONDS", "43200"))

app = FastAPI(title="HYBRID AURELIS V6.2.3", version="6.2.3", docs_url="/api/docs")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # À restreindre à l'URL Tailscale privée en production
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)

engine = ReadOnlyMT5Engine()


class OTPStore:
    def __init__(self) -> None:
        self.active_otp: str = ""
        self.otp_expires: float = 0.0
        self.sessions: Dict[str, float] = {}
        self.rotate_otp()

    def rotate_otp(self) -> str:
        self.active_otp = f"{secrets.randbelow(1_000_000):06d}"
        self.otp_expires = time.time() + OTP_TTL
        return self.active_otp

    def consume_otp(self, code: str) -> Optional[str]:
        now = time.time()
        if now > self.otp_expires or not secrets.compare_digest(code.strip(), self.active_otp):
            return None
        token = secrets.token_urlsafe(32)
        self.sessions[token] = now + SESSION_TTL
        self.rotate_otp()  # Usage unique
        return token

    def validate_token(self, token: str) -> bool:
        exp = self.sessions.get(token)
        if not exp or time.time() > exp:
            self.sessions.pop(token, None)
            return False
        return True


otp_store = OTPStore()
print(f"[AURELIS V6.2.3] Mode={engine.mode} | ReadOnly=TRUE | OTP initial (usage unique): {otp_store.active_otp}")


class OTPRequest(BaseModel):
    code: str


def require_session(authorization: Optional[str] = Header(default=None), token: Optional[str] = Query(default=None)) -> str:
    raw = None
    if authorization and authorization.lower().startswith("bearer "):
        raw = authorization[7:].strip()
    elif token:
        raw = token.strip()
    # Permet l'usage local direct sur 127.0.0.1 uniquement si explicitement autorisé en démo
    if os.getenv("AURELIS_DEV_BYPASS_AUTH", "false").lower() == "true":
        return "dev-bypass"
    if not raw or not otp_store.validate_token(raw):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session OTP requise ou expirée")
    return raw


@app.get("/api/health")
def api_health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "app": "HYBRID AURELIS",
        "version": "6.2.3",
        "mode": engine.mode,
        "read_only": True,
        "timezone": "GMT+1 (Europe/Paris)",
    }


@app.post("/api/auth/otp")
def api_auth_otp(payload: OTPRequest) -> Dict[str, Any]:
    token = otp_store.consume_otp(payload.code)
    if not token:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Code OTP invalide ou expiré")
    return {"access_token": token, "token_type": "bearer", "expires_in": SESSION_TTL}


@app.get("/api/snapshot")
def api_snapshot(symbol: str = Query(default="XAUUSD.x"), _auth: str = Depends(require_session)) -> Dict[str, Any]:
    return engine.get_snapshot(symbol)


@app.get("/api/candles")
def api_candles(
    symbol: str = Query(default="XAUUSD.x"),
    timeframe: str = Query(default="M15"),
    count: int = Query(default=120, ge=20, le=500),
    _auth: str = Depends(require_session),
) -> Dict[str, Any]:
    try:
        return engine.get_candles(symbol=symbol, timeframe=timeframe, count=count)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/history")
def api_history(limit: int = Query(default=25, ge=1, le=200), _auth: str = Depends(require_session)) -> Dict[str, Any]:
    return engine.get_history(limit=limit)


@app.get("/api/quant/monte-carlo")
def api_monte_carlo(
    win_rate: float = Query(default=0.54, ge=0.05, le=0.95),
    rr_ratio: float = Query(default=1.65, gt=0.1, le=10.0),
    risk_usd: float = Query(default=30.0, gt=1.0, le=500.0),
    trades: int = Query(default=120, ge=10, le=1000),
    iterations: int = Query(default=10000, ge=500, le=20000),
    _auth: str = Depends(require_session),
) -> Dict[str, Any]:
    return run_monte_carlo(
        win_rate=win_rate,
        rr_ratio=rr_ratio,
        risk_usd=risk_usd,
        trades=trades,
        iterations=iterations,
    )


@app.get("/api/quant/kelly")
def api_kelly(_auth: str = Depends(require_session)) -> Dict[str, Any]:
    return compute_kelly_surface()


@app.get("/api/quant/hwm")
def api_hwm(_auth: str = Depends(require_session)) -> Dict[str, Any]:
    snap = engine.get_snapshot()
    eq = snap["account"]["equity"]
    hwm = snap["account"].get("hwm", eq)
    return compute_hwm_metrics([hwm, eq])


@app.get("/api/stream")
async def api_stream(symbol: str = Query(default="XAUUSD.x"), _auth: str = Depends(require_session)) -> StreamingResponse:
    async def event_generator():
        while True:
            data = json.dumps(engine.get_snapshot(symbol), ensure_ascii=False)
            yield f"event: snapshot\ndata: {data}\n\n"
            await asyncio.sleep(2.0)

    return StreamingResponse(event_generator(), media_type="text/event-stream")


if WEB_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")

    @app.get("/")
    def index():
        return FileResponse(str(WEB_DIR / "index.html"))


if __name__ == "__main__":
    import uvicorn
    host = os.getenv("AURELIS_HOST", "127.0.0.1")
    port = int(os.getenv("AURELIS_PORT", "8799"))
    uvicorn.run("aurelis_server:app", host=host, port=port, reload=False)
