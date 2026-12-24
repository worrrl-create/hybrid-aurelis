"""Chargeur unique de aurelis_master_config.json (1B-bis).

Règles :
- Une valeur TODO_VERIFY (non numérique) est renvoyée comme None par as_number().
  Le code appelant doit alors refuser ou avertir, jamais inventer une valeur.
- Les valeurs de repli ne servent QUE si la config est absente, et elles sont déclarées.
- Fuseau local : timezone.mode = FIXED_GMT1 (+1 h toute l'année) ou EUROPE_PARIS (DST).
- Heure serveur broker : MT5 encode les horodatages serveur comme s'ils étaient UTC.
  Offset hiver : timezone.broker_server_offset_winter_hours. Offset été : ..._summer_hours (TODO_VERIFY).
- XAUUSD (nom interne V8) est résolu vers XAUUSD.x, le symbole par défaut de la config.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone, tzinfo
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

_HERE = Path(__file__).resolve().parent
_CONFIG_NAME = "aurelis_master_config.json"
PARIS = ZoneInfo("Europe/Paris")

FALLBACK_ACCOUNT: Dict[str, float] = {
    "reference_balance_usd": 10000.0,
    "risk_per_trade_usd": 30.0,
    "daily_loss_cap_usd": 140.0,
    "hwm_max_usd": 750.0,
}
FALLBACK_NEWS = {"pre_minutes": 30, "post_minutes": 30}

# Nom interne V8 -> symbole de la config. Par défaut, XAUUSD désigne XAUUSD.x.
SYMBOL_ALIASES: Dict[str, str] = {"XAUUSD": "XAUUSD.x"}


def config_path() -> Optional[Path]:
    env = os.getenv("AURELIS_CONFIG_PATH")
    candidates: List[Path] = [Path(env)] if env else []
    candidates += [_HERE / _CONFIG_NAME, _HERE.parent / _CONFIG_NAME]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


@lru_cache(maxsize=1)
def load_config() -> Dict[str, Any]:
    path = config_path()
    if path is None:
        return {}
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def as_number(value: Any) -> Optional[float]:
    """Renvoie un float si la valeur est numérique, None sinon (ex. 'TODO_VERIFY')."""
    return float(value) if is_number(value) else None


def resolve_symbol(symbol: str) -> str:
    return SYMBOL_ALIASES.get(symbol, symbol)


def get_symbol_spec(symbol: str) -> Dict[str, Any]:
    key = resolve_symbol(symbol)
    return dict(load_config().get("symbols", {}).get(key, {}))


def account_settings() -> Dict[str, float]:
    acc = load_config().get("account", {})
    out = dict(FALLBACK_ACCOUNT)
    for key in FALLBACK_ACCOUNT:
        value = as_number(acc.get(key))
        if value is not None:
            out[key] = value
    return out


def news_settings() -> Dict[str, int]:
    news = load_config().get("news", {})
    pre = as_number(news.get("pre_minutes"))
    post = as_number(news.get("post_minutes"))
    return {
        "pre_minutes": int(pre) if pre is not None else FALLBACK_NEWS["pre_minutes"],
        "post_minutes": int(post) if post is not None else FALLBACK_NEWS["post_minutes"],
    }


def hhmm_to_minutes(text: str) -> int:
    hours, minutes = text.split(":")
    return int(hours) * 60 + int(minutes)


def trade_windows_minutes() -> List[Tuple[int, int]]:
    """Fenêtres de trading en minutes depuis minuit. Sans trou entre les deux fenêtres."""
    sessions = load_config().get("sessions", {})
    windows: List[Tuple[int, int]] = []
    for key in ("eu_morning_window", "us_session_window"):
        win = sessions.get(key)
        if win and "start" in win and "end" in win:
            windows.append((hhmm_to_minutes(win["start"]), hhmm_to_minutes(win["end"])))
    if not windows:
        windows = [(90, 840), (840, 1320)]  # 01:30-14:00 puis 14:00-22:00, repli déclaré
    return windows


def in_trade_window(minute_of_day: int) -> bool:
    return any(start <= minute_of_day <= end for start, end in trade_windows_minutes())


def session_label(minute_of_day: int) -> str:
    """Étiquette de session. Borne haute exclue : 14:00 appartient à la session US."""
    windows = trade_windows_minutes()
    if len(windows) >= 1 and windows[0][0] <= minute_of_day < windows[0][1]:
        return "EU_MORNING"
    if len(windows) >= 2 and windows[1][0] <= minute_of_day < windows[1][1]:
        return "US_SESSION"
    return "OUT_OF_SESSION"


def eu_anchor_minutes() -> int:
    """Début de la session EU (ancre VWAP), en minutes depuis minuit."""
    return trade_windows_minutes()[0][0]


def local_tz() -> tzinfo:
    tz_cfg = load_config().get("timezone", {})
    if tz_cfg.get("mode") == "EUROPE_PARIS":
        return ZoneInfo(tz_cfg.get("iana_zone", "Europe/Paris"))
    offset = as_number(tz_cfg.get("fixed_offset_hours"))
    if offset is None:
        offset = 1.0
    return timezone(timedelta(hours=offset))


def timezone_label() -> str:
    mode = load_config().get("timezone", {}).get("mode", "FIXED_GMT1")
    if mode == "EUROPE_PARIS":
        return "Europe/Paris (DST)"
    return "GMT+1 (fixe)"


def now_local() -> datetime:
    return datetime.now(local_tz())


# ---------------------------------------------------------------------------
# Heure serveur broker (MT5)
# ---------------------------------------------------------------------------

def broker_offset_hours(now_utc: Optional[datetime] = None) -> Tuple[float, str]:
    """
    Décalage du serveur broker par rapport à UTC, en heures, et sa source.
    Été (Europe/Paris en DST) : offset d'été si renseigné, sinon offset d'hiver avec avertissement.
    """
    tz_cfg = load_config().get("timezone", {})
    winter = as_number(tz_cfg.get("broker_server_offset_winter_hours"))
    summer = as_number(tz_cfg.get("broker_server_offset_summer_hours"))
    if winter is None:
        winter = 1.0
        winter_source = "winter_default_unverified"
    else:
        winter_source = "config"
    when = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
    is_summer = when.astimezone(PARIS).utcoffset() == timedelta(hours=2)
    if not is_summer:
        return winter, winter_source
    if summer is not None:
        return summer, "config"
    return winter, "summer_unverified_fallback_winter"


def broker_epoch_from_utc(dt_aware: datetime) -> float:
    """Epoch tel que MT5 l'encode : l'heure serveur broker est stockée comme si c'était de l'UTC."""
    offset, _ = broker_offset_hours(dt_aware)
    return dt_aware.astimezone(timezone.utc).timestamp() + offset * 3600.0


def broker_epoch_to_local(epoch: float) -> datetime:
    """
    Convertit un horodatage MT5 (heure serveur encodée en UTC) en datetime local aware.
    L'offset (hiver/été) est estimé à la date de l'epoch lui-même, pas à datetime.now().
    Approximation : l'epoch est lu comme UTC pour choisir la saison ; l'erreur ne touche
    que les quelques heures autour du changement d'heure.
    """
    epoch = float(epoch)
    seasonal_guess = datetime.fromtimestamp(epoch, tz=timezone.utc)
    offset, _ = broker_offset_hours(seasonal_guess)
    utc_dt = datetime.fromtimestamp(epoch - offset * 3600.0, tz=timezone.utc)
    return utc_dt.astimezone(local_tz())


def to_broker_utc_label(dt_aware: datetime) -> datetime:
    """
    Datetime aware en tzinfo=UTC portant l'HEURE MURALE DU SERVEUR BROKER.
    Évite que l'API Python MetaTrader5 applique le fuseau local de l'OS à une date naïve.
    """
    offset, _ = broker_offset_hours(dt_aware)
    server_wall = dt_aware.astimezone(timezone.utc) + timedelta(hours=offset)
    return server_wall.replace(tzinfo=timezone.utc)


def measure_broker_offset_hours(tick_epoch: float, now_utc_epoch: float) -> Dict[str, Any]:
    """
    Mesure l'écart entre tick.time (heure serveur encodée) et l'UTC réel, arrondi à l'heure.
    Valide UNIQUEMENT marché ouvert (un tick récent). Certains brokers renvoient de l'UTC sur tick.time :
    dans ce cas la mesure vaut 0 et doit être vérifiée à la main.
    """
    raw = float(tick_epoch) - float(now_utc_epoch)
    hours = round(raw / 3600.0)
    warning = (
        "Mesure valide uniquement marché ouvert (tick récent). Certains brokers renvoient de l'UTC "
        "sur tick.time : si la valeur est 0, vérifiez l'offset manuellement."
    )
    return {"measured_hours": float(hours), "raw_seconds": round(raw, 1), "warning": warning}


# ---------------------------------------------------------------------------
# Régimes (1B-ter)
# ---------------------------------------------------------------------------

def regime_settings() -> Dict[str, Any]:
    reg = load_config().get("regime", {})
    thr = as_number(reg.get("confidence_threshold"))
    return {
        "confidence_threshold": thr if thr is not None else 0.80,
        "model_path": reg.get("model_path", "models/hmm_xauusd_m15.json"),
    }
