"""Régimes de marché : HMM 4 états à filtrage causal + abstention + fallback heuristique (1B-ter).

Principes non négociables :
- 100 % déterministe. Aucun LLM, aucun appel réseau dans la boucle de décision.
- Features CAUSALES : la valeur à l'indice t ne dépend que des bougies <= t.
- Probabilités FILTRÉES P(état_t | y_1..t) par l'algorithme Forward en log-espace.
  Jamais predict_proba() global ni Viterbi : ils utilisent le futur (fuite de données).
- Sans hmmlearn ou sans modèle entraîné : fallback heuristique, calibrated=False, engine="heuristic_fallback".
- calibrated reste False tant qu'un rapport OOS validé n'a pas été chargé (oos_validated).
- Un score heuristique n'est PAS une probabilité calibrée. Il est normalisé à 100 % pour l'affichage seulement.
"""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import numpy as np

from aurelis_config import regime_settings

_HERE = Path(__file__).resolve().parent

STATES = ("TREND_UP", "TREND_DOWN", "RANGE_CHOP", "SQUEEZE")
SUGGESTED_STRATEGY = {
    "TREND_UP": "S15_LONG_PULLBACK",
    "TREND_DOWN": "S15_SHORT_PULLBACK",
    "RANGE_CHOP": "WAIT_OR_MEAN_REVERT",
    "SQUEEZE": "QUANT_BREAKOUT_WATCH",
}
FEATURE_NAMES = ("ret_4", "ret_8", "vol_20", "ret_vol_ratio", "squeeze_ratio")
WARMUP = 120  # 100 (moyenne de la largeur de bande) + 20 (bande) : premières valeurs valides


# ---------------------------------------------------------------------------
# Features causales
# ---------------------------------------------------------------------------

def causal_features(closes: Sequence[float]) -> np.ndarray:
    """
    Matrice (n, 5). Ligne t = features calculées avec closes[0..t] uniquement.
    Lignes trop tôt dans la série : NaN.
    """
    c = np.asarray(closes, dtype=float)
    n = len(c)
    out = np.full((n, len(FEATURE_NAMES)), np.nan)
    if n < 2:
        return out
    logc = np.log(c)
    ret1 = np.full(n, np.nan)
    ret1[1:] = np.diff(logc)

    for t in range(4, n):
        out[t, 0] = logc[t] - logc[t - 4]
    for t in range(8, n):
        out[t, 1] = logc[t] - logc[t - 8]

    # Volatilité réalisée sur 20 rendements (t-19..t)
    if n >= 21:
        from numpy.lib.stride_tricks import sliding_window_view

        rets_win = sliding_window_view(ret1[1:], 20)  # ligne k = ret1[k+1 .. k+20]
        vol = np.std(rets_win, axis=1)                # correspond à t = k+20
        out[20:, 2] = vol

    out[:, 3] = out[:, 1] / (out[:, 2] * math.sqrt(8.0) + 1e-12)

    # Largeur de bande Bollinger(20, 2) normalisée, puis ratio vs moyenne des 100 dernières
    if n >= 20:
        from numpy.lib.stride_tricks import sliding_window_view

        win_c = sliding_window_view(c, 20)
        mean = win_c.mean(axis=1)
        std = win_c.std(axis=1)
        bw = np.where(mean != 0, 4.0 * std / np.where(mean == 0, 1, mean), 0.0)  # bw[k] -> t = k+19
        bw_full = np.full(n, np.nan)
        bw_full[19:] = bw
        if n >= 119:
            from numpy.lib.stride_tricks import sliding_window_view as swv

            bw_valid = bw_full[19:]
            avg100 = swv(bw_valid, 100).mean(axis=1)  # k -> t = k+118
            current = bw_valid[99:]
            out[118:, 4] = current / np.where(avg100 == 0, 1, avg100)
    return out


def _valid_tail(features: np.ndarray) -> Optional[np.ndarray]:
    """Lignes sans NaN à partir de la première ligne valide (ordre chronologique conservé)."""
    ok = ~np.isnan(features).any(axis=1)
    if not ok.any():
        return None
    first = int(np.argmax(ok))
    tail = features[first:]
    if np.isnan(tail).any():
        return None
    return tail


# ---------------------------------------------------------------------------
# Forward (filtrage) en log-espace
# ---------------------------------------------------------------------------

def _logsumexp(a: np.ndarray, axis: Optional[int] = None) -> np.ndarray:
    m = np.max(a, axis=axis, keepdims=True)
    out = m + np.log(np.sum(np.exp(a - m), axis=axis, keepdims=True))
    return np.squeeze(out, axis=axis) if axis is not None else float(out.squeeze())


def _log_gauss_full(x: np.ndarray, mu: np.ndarray, chol: np.ndarray) -> float:
    d = mu.shape[0]
    sol = np.linalg.solve(chol, x - mu)
    log_det_half = np.sum(np.log(np.diag(chol)))
    return -0.5 * (d * math.log(2 * math.pi) + 2.0 * log_det_half + float(sol @ sol))


def forward_filtered(X: np.ndarray, startprob: np.ndarray, transmat: np.ndarray,
                     means: np.ndarray, covs: np.ndarray) -> np.ndarray:
    """
    P(state_t | y_1..t) pour chaque t. Forward pur : aucune information future.
    X : (T, d) déjà normalisé. Retourne (T, K).
    """
    T, _ = X.shape
    K = means.shape[0]
    chols = [np.linalg.cholesky(covs[k]) for k in range(K)]
    logb = np.zeros((T, K))
    for t in range(T):
        for k in range(K):
            logb[t, k] = _log_gauss_full(X[t], means[k], chols[k])

    log_pi = np.log(np.clip(startprob, 1e-300, None))
    log_A = np.log(np.clip(transmat, 1e-300, None))
    out = np.zeros((T, K))
    la = log_pi + logb[0]
    la = la - _logsumexp(la)
    out[0] = np.exp(la)
    for t in range(1, T):
        pred = _logsumexp(la[:, None] + log_A, axis=0)  # sur i, pour chaque j
        la = pred + logb[t]
        la = la - _logsumexp(la)
        out[t] = np.exp(la)
    return out


# ---------------------------------------------------------------------------
# Modèle HMM (paramètres chargés depuis JSON ; hmmlearn seulement pour l'entraînement)
# ---------------------------------------------------------------------------

class MarketRegimeHMM:
    def __init__(self, params: Dict[str, Any]) -> None:
        self.means = np.asarray(params["means"], dtype=float)
        self.covs = np.asarray(params["covs"], dtype=float)
        self.startprob = np.asarray(params["startprob"], dtype=float)
        self.transmat = np.asarray(params["transmat"], dtype=float)
        self.scaler_mean = np.asarray(params["scaler_mean"], dtype=float)
        self.scaler_scale = np.asarray(params["scaler_scale"], dtype=float)
        self.hidden_to_state: List[str] = list(params["hidden_to_state"])
        self.oos_validated = bool(params.get("oos_validated", False))
        self.trained_on = params.get("trained_on", "unknown")
        if sorted(self.hidden_to_state) != sorted(STATES):
            raise ValueError("hidden_to_state doit contenir exactement les 4 états")

    @classmethod
    def load(cls, path: Path) -> Optional["MarketRegimeHMM"]:
        try:
            with Path(path).open("r", encoding="utf-8") as fh:
                return cls(json.load(fh))
        except (OSError, ValueError, KeyError):
            return None

    def save(self, path: Path) -> None:
        params = {
            "means": self.means.tolist(),
            "covs": self.covs.tolist(),
            "startprob": self.startprob.tolist(),
            "transmat": self.transmat.tolist(),
            "scaler_mean": self.scaler_mean.tolist(),
            "scaler_scale": self.scaler_scale.tolist(),
            "hidden_to_state": self.hidden_to_state,
            "oos_validated": self.oos_validated,
            "trained_on": self.trained_on,
            "feature_names": list(FEATURE_NAMES),
        }
        tmp = Path(str(path) + ".tmp")
        tmp.write_text(json.dumps(params, indent=2), encoding="utf-8")
        tmp.replace(path)

    def filtered_probabilities(self, features: np.ndarray) -> Optional[Dict[str, Any]]:
        """Probabilités filtrées au DERNIER instant de la matrice de features (causales)."""
        tail = _valid_tail(features)
        if tail is None or len(tail) < 2:
            return None
        X = (tail - self.scaler_mean) / self.scaler_scale
        filt = forward_filtered(X, self.startprob, self.transmat, self.means, self.covs)
        last = filt[-1]
        return self._to_state_order(last)

    def _to_state_order(self, hidden_vector: np.ndarray) -> Dict[str, Any]:
        probs = {name: float(hidden_vector[i]) for i, name in enumerate(self.hidden_to_state)}
        ordered = {s: probs[s] for s in STATES}
        return {"probabilities": ordered, "hidden_order": self.hidden_to_state}

    def transition_matrix_state_order(self) -> List[List[float]]:
        idx = [self.hidden_to_state.index(s) for s in STATES]
        return [[float(self.transmat[i, j]) for j in idx] for i in idx]


def map_hidden_states(raw_train: np.ndarray, posteriors: np.ndarray) -> List[str]:
    """
    Mapping déterministe HMM -> états métier, à partir des statistiques posteriors du TRAIN seul.
      1. plus faible squeeze_ratio moyen  -> SQUEEZE
      2. plus faible |ret_vol_ratio| moyen parmi les 3 restants -> RANGE_CHOP
      3. plus fort ret_8 moyen parmi les 2 restants -> TREND_UP ; l'autre -> TREND_DOWN
    """
    K = posteriors.shape[1]
    def wmean(col: int, k: int) -> float:
        w = posteriors[:, k]
        return float(np.sum(w * raw_train[:, col]) / max(np.sum(w), 1e-12))

    sq_idx = FEATURE_NAMES.index("squeeze_ratio")
    ret8_idx = FEATURE_NAMES.index("ret_8")
    rv_idx = FEATURE_NAMES.index("ret_vol_ratio")

    remaining = list(range(K))
    squeeze_k = min(remaining, key=lambda k: (wmean(sq_idx, k), k))
    remaining.remove(squeeze_k)
    chop_k = min(remaining, key=lambda k: (abs(wmean(rv_idx, k)), k))
    remaining.remove(chop_k)
    up_k = max(remaining, key=lambda k: (wmean(ret8_idx, k), -k))
    down_k = [k for k in remaining if k != up_k][0]

    mapping = [""] * K
    mapping[squeeze_k] = "SQUEEZE"
    mapping[chop_k] = "RANGE_CHOP"
    mapping[up_k] = "TREND_UP"
    mapping[down_k] = "TREND_DOWN"
    return mapping


def fit_hmm(raw_train_features: np.ndarray, n_iter: int = 200) -> MarketRegimeHMM:
    """
    Entraînement hors-ligne. Nécessite hmmlearn (ImportError sinon).
    Scaler et HMM ajustés UNIQUEMENT sur raw_train_features (train, jamais OOS).
    """
    from hmmlearn.hmm import GaussianHMM  # type: ignore

    tail = _valid_tail(raw_train_features)
    if tail is None or len(tail) < 200:
        raise ValueError("Train insuffisant (au moins 200 lignes valides après warmup).")
    mean = tail.mean(axis=0)
    scale = tail.std(axis=0)
    scale = np.where(scale == 0, 1.0, scale)
    X = (tail - mean) / scale
    model = GaussianHMM(n_components=4, covariance_type="full", random_state=42, n_iter=n_iter)
    model.fit(X)
    posteriors = model.predict_proba(X)  # train seulement, utilisé pour le mapping
    mapping = map_hidden_states(tail, posteriors)
    return MarketRegimeHMM({
        "means": model.means_.tolist(),
        "covs": model.covars_.tolist(),
        "startprob": model.startprob_.tolist(),
        "transmat": model.transmat_.tolist(),
        "scaler_mean": mean.tolist(),
        "scaler_scale": scale.tolist(),
        "hidden_to_state": mapping,
        "oos_validated": False,
        "trained_on": f"train_rows={len(tail)}",
    })


# ---------------------------------------------------------------------------
# Fallback heuristique (déterministe, NON calibré)
# ---------------------------------------------------------------------------

def heuristic_probabilities(ret8: float, ratio: float, squeeze: float) -> Dict[str, float]:
    """
    Scores heuristiques normalisés à 100 %. Ce n'est PAS une probabilité calibrée.
    """
    eps = 1e-6
    scores = {
        "SQUEEZE": max(0.0, 0.9 - squeeze) * 10.0 + eps,
        "RANGE_CHOP": max(0.0, 1.0 - abs(ratio)) + eps,
        "TREND_UP": max(0.0, ratio) + eps,
        "TREND_DOWN": max(0.0, -ratio) + eps,
    }
    total = sum(scores.values())
    return {s: scores[s] / total for s in STATES}


def heuristic_from_snapshot(price: float, vwap: float, ema_100: float, atr: float,
                            squeeze: float) -> Dict[str, float]:
    ratio = (price - vwap) / max(atr, 1e-9)
    ret8 = 1.0 if price > ema_100 else (-1.0 if price < ema_100 else 0.0)
    return heuristic_probabilities(ret8, ratio, squeeze)


# ---------------------------------------------------------------------------
# Décision publique
# ---------------------------------------------------------------------------

@lru_cache(maxsize=1)
def load_default_model() -> Optional[MarketRegimeHMM]:
    """Charge le modèle configuré. None si absent : ne bloque jamais le démarrage."""
    rel = regime_settings()["model_path"]
    path = Path(rel)
    if not path.is_absolute():
        path = _HERE / rel
    if not path.is_file():
        return None
    return MarketRegimeHMM.load(path)


def classify(
    closes: Optional[Sequence[float]],
    snapshot: Dict[str, float],
    model: Optional[MarketRegimeHMM] = None,
    threshold: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Régime + abstention. closes : bougies closes chronologiques (dernière = t).
    snapshot : price, vwap, ema_100, atr_14, squeeze (utilisé par le fallback).
    """
    thr = regime_settings()["confidence_threshold"] if threshold is None else float(threshold)
    warning = None
    result = None

    if model is not None and closes is not None and len(closes) >= WARMUP:
        feats = causal_features(closes)
        filt = model.filtered_probabilities(feats)
        if filt is not None:
            probs = filt["probabilities"]
            result = {
                "engine": "hmm_filtered",
                "calibrated": bool(model.oos_validated),
                "probabilities": probs,
                "transition_matrix": model.transition_matrix_state_order(),
            }
        else:
            warning = "Features incomplètes : fallback heuristique."

    if result is None:
        probs = heuristic_from_snapshot(
            snapshot["price"], snapshot["vwap"], snapshot["ema_100"],
            snapshot["atr_14"], snapshot["squeeze"],
        )
        result = {
            "engine": "heuristic_fallback",
            "calibrated": False,
            "probabilities": probs,
            "transition_matrix": None,
        }
        warning = warning or (
            "Modèle HMM absent ou non entraîné : scores heuristiques, NON calibrés, non probabilités."
        )

    state = max(STATES, key=lambda s: (result["probabilities"][s], -STATES.index(s)))
    max_prob = result["probabilities"][state]
    abstained = max_prob < thr
    return {
        "state": state,
        "probabilities": {s: round(p, 4) for s, p in result["probabilities"].items()},
        "max_prob": round(max_prob, 4),
        "confidence_threshold": thr,
        "abstained": abstained,
        "abstention_reason": "LOW_CONFIDENCE" if abstained else None,
        "decision": "NO_TRADE" if abstained else "CANDIDATE",
        "suggested_strategy": SUGGESTED_STRATEGY[state],
        "engine": result["engine"],
        "calibrated": result["calibrated"],
        "transition_matrix": result["transition_matrix"],
        "warning": warning,
    }
