"""Gestionnaire de sessions et pauses news AURELIS (1B-bis).

Source unique : aurelis_master_config.json (via aurelis_config.py).
- Fenêtres : 01:30–14:00 (EU) puis 14:00–22:00 (US), sans trou.
- Pause news : 30 min avant / 30 min après par défaut (config news.pre_minutes / post_minutes).
- Fuseau : timezone.mode (FIXED_GMT1 ou EUROPE_PARIS).
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

from aurelis_config import news_settings, now_local, session_label


def now_paris() -> datetime:
    """Maintenu pour compatibilité : renvoie l'heure locale configurée (pas forcément Paris)."""
    return now_local()


def active_session_label(dt: Optional[datetime] = None) -> str:
    """EU_MORNING, US_SESSION ou OUT_OF_SESSION. Borne haute exclue : 14:00 = US_SESSION."""
    dt = dt or now_local()
    return session_label(dt.hour * 60 + dt.minute)


def is_in_news_pause(dt: datetime, event_dt: datetime,
                     before_min: Optional[int] = None, after_min: Optional[int] = None) -> bool:
    """Vrai si dt est dans la fenêtre de pause autour de event_dt. Valeurs par défaut : config."""
    cfg = news_settings()
    before = cfg["pre_minutes"] if before_min is None else before_min
    after = cfg["post_minutes"] if after_min is None else after_min
    return (event_dt - timedelta(minutes=before)) <= dt <= (event_dt + timedelta(minutes=after))
