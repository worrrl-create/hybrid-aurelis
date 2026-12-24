"""HYBRID AURELIS V6.2.3 — Serveur FastAPI (REST + SSE + OTP + strict read-only).

Sécurité :
- Token uniquement dans l'en-tête Authorization: Bearer <token>. Jamais dans l'URL.
- Le flux SSE /api/stream se consomme avec fetch() et l'en-tête (EventSource ne peut pas en envoyer).
- CORS restreint : AURELIS_CORS_ORIGINS, sinon security.cors_default de la config. Le joker '*' est refusé.
- OTP à usage unique, TTL configurable. Régénéré et affiché dans la console à l'expiration,
  et après 25 échecs globaux.
- Rate-limit et lockout OTP par IP (security.otp de la config maître).
- Fichiers statiques servis uniquement via une allowlist : jamais de .py, jamais de dossier.

Réseau (à connaître) :
- Derrière `tailscale serve`, request.client.host vaut 127.0.0.1 pour TOUS les appareils du tailnet.
  Conséquence : 5 échecs OTP verrouillent 15 min tous les appareils, pas seulement l'attaquant.
  C'est volontairement conservateur. Ne pas lire X-Forwarded-For sans vérification.

Arborescence : FLAT (fichiers web à côté du serveur) ou NESTED (../WEB). Surcharge : AURELIS_WEB_DIR.
"""
from __future__ import annotations

import asyncio
import json
import os
import secrets
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

from aurelis_config import load_config
from brain_vision import compute_hwm_metrics, compute_kelly_surface, run_monte_carlo
from guardian import assert_read_only_env
from mt5_engine import ReadOnlyMT5Engine

assert_read_only_env()

HERE = Path(__file__).resolve().parent
CONFIG: Dict[str, Any] = load_config()
SECURITY: Dict[str, Any] = CONFIG.get("security", {})
OTP_CFG: Dict[str, Any] = SECURITY.get("otp", {})


def _int_setting(env_name: str, default: int) -> int:
    raw = os.getenv(env_name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


OTP_TTL = _int_setting("AURELIS_OTP_TTL_SECONDS", int(OTP_CFG.get("ttl_seconds", 300)))
SESSION_TTL = _int_setting("AURELIS_SESSION_TTL_SECONDS", int(OTP_CFG.get("session_ttl_seconds", 43200)))
OTP_MAX_ATTEMPTS = _int_setting("AURELIS_OTP_MAX_ATTEMPTS", int(OTP_CFG.get("max_attempts", 5)))
OTP_LOCKOUT = _int_setting("AURELIS_OTP_LOCKOUT_SECONDS", int(OTP_CFG.get("lockout_seconds", 900)))
GLOBAL_FAILURE_RESET = OTP_MAX_ATTEMPTS * 5  # 25 échecs au total : régénération du code
DEV_BYPASS = os.getenv("AURELIS_DEV_BYPASS_AUTH", "false").strip().lower() == "true"
_BIND_HOST = os.getenv("AURELIS_HOST", "127.0.0.1").strip()
if DEV_BYPASS and _BIND_HOST not in {"127.0.0.1", "localhost", "::1"}:
    raise RuntimeError(
        "AURELIS_DEV_BYPASS_AUTH=true refusé : AURELIS_HOST doit être 127.0.0.1 ou localhost."
    )

# Fichiers servis par GET /<nom>. Rien d'autre n'est accessible (pas de .py, pas de .env).
STATIC_ALLOWLIST = {
    "index.html",
    "v623_index.html",
    "v623_app.js",
    "v623_styles.css",
    "v623_manifest.json",
    "v8_index.html",
    "v8_app.js",
    "v8_styles.css",
    "v8_manifest.json",
    "chart.js",
    "brain3d.js",
    "brain_webgl.js",
    "manifest.json",
    "hub_app.js",
    "hub_styles.css",
    "aurelis_conn.js",
    "sw.js",
    "strategies_hub.html",
    "risk_calc.html",
    "risk_calc.js",
    "AURELIS_V8_Standalone_Preview.html",
    "benchmarks_v25_v28.json",
    "news_windows_gmt1.json",
    "shared_prop_firm_params.json",
    "aurelis_master_config.json",
}
INDEX_CANDIDATES = ("v623_index.html", "index.html")


def _resolve_web_dir() -> Path:
    override = os.getenv("AURELIS_WEB_DIR")
    if override:
        return Path(override).resolve()
    nested = HERE.parent / "WEB"
    if nested.is_dir():
        return nested
    return HERE  # structure FLAT


WEB_DIR = _resolve_web_dir()


def _cors_origins() -> List[str]:
    raw = os.getenv("AURELIS_CORS_ORIGINS", "")
    items = [o.strip().rstrip("/") for o in raw.split(",") if o.strip()]
    if not items:
        items = [str(SECURITY.get("cors_default", "https://worrrl-create.github.io")).rstrip("/")]
    if "*" in items:
        items = [o for o in items if o != "*"]
        print("[AURELIS] CORS : le joker '*' est refusé et a été retiré.")
    return items


app = FastAPI(title="HYBRID AURELIS V6.2.3", version="6.2.3", docs_url="/api/docs")

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins(),
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)

engine = ReadOnlyMT5Engine()


class OTPStore:
    """OTP à usage unique, sessions à durée limitée, lockout par IP et garde-fou global."""

    def __init__(self) -> None:
        self.active_otp: str = ""
        self.otp_expires: float = 0.0
        self.sessions: Dict[str, float] = {}
        self.failures: Dict[str, Tuple[int, float]] = {}  # ip -> (échecs, verrouillé_jusqu_à)
        self.global_failures: int = 0
        self.rotate_otp()

    def rotate_otp(self) -> str:
        """Génère un nouveau code, l'affiche dans la console et réinitialise le compteur global."""
        self.active_otp = f"{secrets.randbelow(1_000_000):06d}"
        self.otp_expires = time.time() + OTP_TTL
        self.global_failures = 0
        print(
            f"[AURELIS] Nouvel OTP (valide {OTP_TTL} s, usage unique) : {self.active_otp}",
            flush=True,
        )
        return self.active_otp

    def lock_remaining(self, ip: str) -> float:
        _, locked_until = self.failures.get(ip, (0, 0.0))
        remaining = locked_until - time.time()
        return remaining if remaining > 0 else 0.0

    def _register_failure(self, ip: str) -> None:
        count, locked_until = self.failures.get(ip, (0, 0.0))
        if locked_until and time.time() >= locked_until:
            count = 0
        count += 1
        self.global_failures += 1
        if count >= OTP_MAX_ATTEMPTS:
            self.failures[ip] = (0, time.time() + OTP_LOCKOUT)
        else:
            self.failures[ip] = (count, 0.0)
        if self.global_failures >= GLOBAL_FAILURE_RESET:
            self.rotate_otp()  # un attaquant qui change d'IP ne peut pas deviner en continu

    def _purge_sessions(self, now: float) -> None:
        expired = [token for token, exp in self.sessions.items() if now > exp]
        for token in expired:
            self.sessions.pop(token, None)

    def consume_otp(self, code: str, ip: str) -> Optional[str]:
        if self.lock_remaining(ip) > 0:
            return None
        now = time.time()
        if now > self.otp_expires:
            # Code expiré : on en génère un nouveau, sinon le serveur reste inutilisable.
            self.rotate_otp()
            return None
        candidate = (code or "").strip()
        valid = len(candidate) == len(self.active_otp) and secrets.compare_digest(
            candidate.encode("utf-8"), self.active_otp.encode("utf-8")
        )
        if not valid:
            self._register_failure(ip)
            return None
        self.failures.pop(ip, None)
        self._purge_sessions(now)
        token = secrets.token_urlsafe(32)
        self.sessions[token] = now + SESSION_TTL
        self.rotate_otp()  # usage unique
        return token

    def validate_token(self, token: str) -> bool:
        exp = self.sessions.get(token)
        if not exp or time.time() > exp:
            self.sessions.pop(token, None)
            return False
        return True


otp_store = OTPStore()
print(
    f"[AURELIS V6.2.3] Mode={engine.mode} | ReadOnly=TRUE | WEB_DIR={WEB_DIR}",
    flush=True,
)


class OTPRequest(BaseModel):
    code: str


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def require_session(authorization: Optional[str] = Header(default=None)) -> str:
    """Accepte uniquement 'Authorization: Bearer <token>'. Aucun token dans l'URL."""
    if DEV_BYPASS:
        return "dev-bypass"
    raw: Optional[str] = None
    if authorization and authorization.lower().startswith("bearer "):
        raw = authorization[7:].strip()
    if not raw or not otp_store.validate_token(raw):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session OTP requise ou expirée",
        )
    return raw


@app.get("/api/health")
def api_health() -> Dict[str, Any]:
    return {
        "status": "ok",
        "app": "HYBRID AURELIS",
        "version": "6.2.3",
        "mode": engine.mode,
        "read_only": True,
        "timezone_mode": CONFIG.get("timezone", {}).get("mode", "FIXED_GMT1"),
        "config_version": CONFIG.get("_meta", {}).get("version", "unknown"),
    }


@app.post("/api/auth/otp")
def api_auth_otp(payload: OTPRequest, request: Request) -> Dict[str, Any]:
    ip = _client_ip(request)
    remaining = otp_store.lock_remaining(ip)
    if remaining > 0:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Trop de tentatives. Réessayez plus tard.",
            headers={"Retry-After": str(int(remaining) + 1)},
        )
    token = otp_store.consume_otp(payload.code, ip)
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
    seed: Optional[int] = Query(default=None, ge=0, le=4294967295),
    _auth: str = Depends(require_session),
) -> Dict[str, Any]:
    """seed absent : nouveau tirage à chaque appel. seed fourni : résultat reproductible."""
    return run_monte_carlo(
        win_rate=win_rate,
        rr_ratio=rr_ratio,
        risk_usd=risk_usd,
        trades=trades,
        iterations=iterations,
        seed=seed,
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
async def api_stream(
    request: Request,
    symbol: str = Query(default="XAUUSD.x"),
    _auth: str = Depends(require_session),
) -> StreamingResponse:
    async def event_generator():
        while True:
            if await request.is_disconnected():
                break
            data = json.dumps(engine.get_snapshot(symbol), ensure_ascii=False)
            yield f"event: snapshot\ndata: {data}\n\n"
            await asyncio.sleep(2.0)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/")
def index() -> FileResponse:
    for name in INDEX_CANDIDATES:
        candidate = WEB_DIR / name
        if candidate.is_file():
            return FileResponse(str(candidate))
    raise HTTPException(status_code=404, detail="Page d'accueil introuvable")


@app.get("/{asset}")
def static_asset(asset: str) -> FileResponse:
    """Fichiers web uniquement, via allowlist. Les chemins avec '/' ne sont pas servis ici."""
    if asset not in STATIC_ALLOWLIST:
        raise HTTPException(status_code=404, detail="Introuvable")
    candidate = WEB_DIR / asset
    if not candidate.is_file():
        raise HTTPException(status_code=404, detail="Introuvable")
    return FileResponse(str(candidate))


if __name__ == "__main__":
    import uvicorn

    host = os.getenv("AURELIS_HOST", "127.0.0.1")
    port = int(os.getenv("AURELIS_PORT", "8799"))
    uvicorn.run("aurelis_server:app", host=host, port=port, reload=False)
