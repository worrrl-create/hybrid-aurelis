"""Compteur d'occasions sautées (1B-ter).

- Déduplication par bougie : clé (symbol, timeframe, bar_epoch). Une bougie compte une seule fois,
  même si /api/overview est appelé toutes les 4 secondes.
- Raisons normalisées uniquement (pas de texte libre dans le compteur).
- Mémoire bornée : 64 décisions récentes, 5000 clés de déduplication.
- Export JSON atomique (fichier temporaire + os.replace), horodaté dans le fuseau configuré.
- Lecture seule : ne décide rien, ne déclenche aucun ordre.
"""
from __future__ import annotations

import json
import os
import threading
from collections import Counter, OrderedDict, deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Deque, Dict, Optional

from aurelis_config import local_tz

REASONS = (
    "LOW_CONFIDENCE",
    "NEWS_UNKNOWN",
    "NEWS_PAUSE",
    "OUT_OF_SESSION",
    "HIGH_SPREAD",
    "SQUEEZE_BLOCK",
    "RISK_CAP",
    "MIN_LOT_REFUSED",
    "NO_SIGNAL",
)
MAX_RECENT = 64
MAX_DEDUP_KEYS = 5000


class SkipTracker:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._seen: "OrderedDict[tuple, None]" = OrderedDict()
        self._by_reason: Counter = Counter()
        self._recent: Deque[Dict[str, Any]] = deque(maxlen=MAX_RECENT)
        self._evaluated = 0
        self._skipped = 0

    def observe_bar(self, symbol: str, timeframe: str, bar_epoch: int,
                    reason: Optional[str], detail: str = "") -> bool:
        """
        Enregistre l'évaluation d'une bougie. reason=None signifie : bougie évaluée, pas de saut.
        Retourne False si la bougie a déjà été comptée (déduplication).
        """
        if reason is not None and reason not in REASONS:
            raise ValueError(f"Raison inconnue : {reason}")
        key = (symbol, timeframe, int(bar_epoch))
        with self._lock:
            if key in self._seen:
                return False
            self._seen[key] = None
            while len(self._seen) > MAX_DEDUP_KEYS:
                self._seen.popitem(last=False)
            self._evaluated += 1
            if reason is not None:
                self._skipped += 1
                self._by_reason[reason] += 1
                local_iso = datetime.fromtimestamp(int(bar_epoch), tz=timezone.utc).astimezone(local_tz()).isoformat()
                self._recent.append({
                    "symbol": symbol,
                    "timeframe": timeframe,
                    "bar_epoch": int(bar_epoch),
                    "time_local": local_iso,
                    "reason": reason,
                    "detail": detail[:160],
                })
            return True

    def summary(self) -> Dict[str, Any]:
        with self._lock:
            by_reason = {r: int(self._by_reason.get(r, 0)) for r in REASONS}
            ratio = (self._skipped / self._evaluated) if self._evaluated else 0.0
            return {
                "total_skipped": self._skipped,
                "evaluated_bars": self._evaluated,
                "abstention_ratio": round(ratio, 4),
                "by_reason": by_reason,
                "recent_skips": list(self._recent),
                "max_grid": MAX_RECENT,
                "dedup_key": "symbol+timeframe+bar_epoch",
            }

    def export(self, path: Path) -> Path:
        """Écrit un JSON horodaté de façon atomique."""
        payload = self.summary()
        payload["exported_at"] = datetime.now(local_tz()).isoformat()
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        with tmp.open("w", encoding="utf-8") as fh:
            json.dump(payload, fh, indent=2, ensure_ascii=False)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
        return path
