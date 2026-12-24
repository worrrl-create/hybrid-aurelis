"""Tests 1B-ter. Lancer depuis AURELIS_FLAT :  python test_1bter.py

- Les tests du bridge utilisent des STUBS de FastAPI (écrits dans un dossier temporaire) : ils
  testent la logique métier, pas le serveur HTTP. Les tests HTTP réels demandent FastAPI.
- Aucun test n'appelle MetaTrader5 ni n'envoie d'ordre.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import types
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402

RESULTS: list = []


def check(name: str, cond: bool, detail: str = "") -> None:
    RESULTS.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (f" :: {detail}" if detail and not cond else ""))


# ---------------------------------------------------------------------------
# 1. Heure broker : été lu en hiver, to_broker_utc_label
# ---------------------------------------------------------------------------

def test_broker_time() -> None:
    tmp = Path(tempfile.mkdtemp())
    cfg = json.loads((HERE / "aurelis_master_config.json").read_text(encoding="utf-8"))
    cfg["timezone"]["broker_server_offset_summer_hours"] = 2
    cfg_path = tmp / "cfg.json"
    cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
    code = (
        "from datetime import datetime, timezone\n"
        "from aurelis_config import broker_epoch_from_utc, broker_epoch_to_local, to_broker_utc_label\n"
        "s = datetime(2026,7,1,12,0,tzinfo=timezone.utc)\n"
        "ep = broker_epoch_from_utc(s)\n"
        "print(broker_epoch_to_local(ep).astimezone(timezone.utc).isoformat())\n"
        "lab = to_broker_utc_label(s)\n"
        "print(lab.tzinfo == timezone.utc, lab.isoformat())\n"
    )
    env = dict(os.environ, AURELIS_CONFIG_PATH=str(cfg_path))
    out = subprocess.run([sys.executable, "-c", code], cwd=HERE, env=env,
                         capture_output=True, text=True).stdout.strip().splitlines()
    # Affichage en GMT+1 fixe : on vérifie l'INSTANT UTC (12:00 UTC), pas le libellé du fuseau
    check("été : epoch d'été relu à l'instant UTC correct (12:00 UTC)",
          out and out[0].startswith("2026-07-01T12:00:00+00:00"), out[0] if out else "no output")
    check("to_broker_utc_label renvoie tzinfo=UTC et heure serveur (14:00)",
          len(out) > 1 and out[1].startswith("True 2026-07-01T14:00:00+00:00"), out[1] if len(out) > 1 else "")


# ---------------------------------------------------------------------------
# 2. Anti-lookahead du filtre Forward (régime HMM)
# ---------------------------------------------------------------------------

def _toy_model():
    from regime_hmm import MarketRegimeHMM
    d = 5
    means = np.array([[0.02, 0.01, 0.002, 1.0, 1.0],
                      [-0.02, -0.01, 0.002, -1.0, 1.0],
                      [0.0, 0.0, 0.001, 0.0, 1.2],
                      [0.0, 0.0, 0.0005, 0.0, 0.6]])
    covs = np.array([np.eye(d) * 0.5e-4 + np.eye(d) * 1e-6 * (k + 1) for k in range(4)])
    transmat = np.full((4, 4), 0.05)
    np.fill_diagonal(transmat, 0.85)
    params = {
        "means": means.tolist(),
        "covs": covs.tolist(),
        "startprob": [0.25, 0.25, 0.25, 0.25],
        "transmat": transmat.tolist(),
        "scaler_mean": [0.0] * d,
        "scaler_scale": [1.0] * d,
        "hidden_to_state": ["TREND_UP", "TREND_DOWN", "RANGE_CHOP", "SQUEEZE"],
        "oos_validated": False,
    }
    return MarketRegimeHMM(params)


def test_forward_no_lookahead() -> None:
    from regime_hmm import causal_features, forward_filtered
    rng = np.random.default_rng(0)
    closes = 2600.0 * np.exp(np.cumsum(rng.normal(0, 0.001, 700)))
    model = _toy_model()
    t = 400

    def filtered_all(series):
        f = causal_features(series)
        valid = ~np.isnan(f).any(axis=1)
        first = int(np.argmax(valid))
        X = (f[first:] - model.scaler_mean) / model.scaler_scale
        filt = forward_filtered(X, model.startprob, model.transmat, model.means, model.covs)
        return first, filt

    first_a, filt_a = filtered_all(closes)
    future = closes.copy()
    future[t + 1:] = future[t + 1:] * 1.8 + 50.0  # on modifie tout le futur
    first_b, filt_b = filtered_all(future)
    pa = filt_a[t - first_a]
    pb = filt_b[t - first_b]
    check("forward : probabilités à t inchangées si t+1..T sont modifiés",
          first_a == first_b and np.allclose(pa, pb, atol=1e-12),
          f"max diff={np.max(np.abs(pa - pb)) if first_a == first_b else 'index'}")

    feats_a = causal_features(closes)
    feats_b = causal_features(future)
    check("features : lignes <= t identiques si le futur change",
          np.allclose(feats_a[: t + 1], feats_b[: t + 1], equal_nan=True))
    check("forward : somme des probabilités = 1 à chaque instant",
          np.allclose(filt_a.sum(axis=1), 1.0, atol=1e-9))


# ---------------------------------------------------------------------------
# 3. skip_tracker : déduplication et plafond
# ---------------------------------------------------------------------------

def test_skip_tracker() -> None:
    from skip_tracker import MAX_RECENT, SkipTracker
    st = SkipTracker()
    first = st.observe_bar("XAUUSD", "M15", 1_800_000_000, "LOW_CONFIDENCE")
    second = st.observe_bar("XAUUSD", "M15", 1_800_000_000, "LOW_CONFIDENCE")
    check("skip_tracker : même bougie comptée une seule fois", first and not second)
    s = st.summary()
    check("skip_tracker : total = 1 après doublon", s["total_skipped"] == 1, str(s["total_skipped"]))

    for i in range(100):
        st.observe_bar("XAUUSD", "M15", 1_800_000_900 + i * 900, "NEWS_UNKNOWN")
    s = st.summary()
    check("skip_tracker : recent_skips plafonné à 64", len(s["recent_skips"]) == MAX_RECENT,
          str(len(s["recent_skips"])))
    check("skip_tracker : total exact (1 + 100)", s["total_skipped"] == 101, str(s["total_skipped"]))
    check("skip_tracker : décompte par motif",
          s["by_reason"]["LOW_CONFIDENCE"] == 1 and s["by_reason"]["NEWS_UNKNOWN"] == 100)
    try:
        st.observe_bar("XAUUSD", "M15", 1, "MOTIF_INCONNU")
        ok_raise = False
    except ValueError:
        ok_raise = True
    check("skip_tracker : motif inconnu refusé", ok_raise)


# ---------------------------------------------------------------------------
# 4. Bridge : stubs FastAPI, historique par position_id, overview dédoublonné
# ---------------------------------------------------------------------------

def _install_fastapi_stubs() -> None:
    if "fastapi" in sys.modules and getattr(sys.modules["fastapi"], "IS_STUB", False):
        return
    fa = types.ModuleType("fastapi")
    fa.IS_STUB = True

    class HTTPException(Exception):
        def __init__(self, status_code=500, detail=""):
            super().__init__(detail)
            self.status_code = status_code
            self.detail = detail

    class FastAPI:
        def __init__(self, *a, **k):
            pass

        def add_middleware(self, *a, **k):
            pass

        def _decorator(self, *a, **k):
            return lambda fn: fn

        get = post = _decorator

    def Query(default=None, **k):
        return default

    fa.FastAPI = FastAPI
    fa.HTTPException = HTTPException
    fa.Query = Query
    fa.Depends = lambda x=None: x
    fa.Header = lambda default=None, **k: default
    fa.Request = object
    fa.status = types.SimpleNamespace(HTTP_401_UNAUTHORIZED=401, HTTP_403_FORBIDDEN=403,
                                      HTTP_429_TOO_MANY_REQUESTS=429)
    mw = types.ModuleType("fastapi.middleware")
    cors = types.ModuleType("fastapi.middleware.cors")
    cors.CORSMiddleware = object
    resp = types.ModuleType("fastapi.responses")
    resp.FileResponse = object
    resp.StreamingResponse = object
    sys.modules["fastapi"] = fa
    sys.modules["fastapi.middleware"] = mw
    sys.modules["fastapi.middleware.cors"] = cors
    sys.modules["fastapi.responses"] = resp


def _fake_mt5(deals):
    m = types.SimpleNamespace()
    m.DEAL_TYPE_BUY = 0
    m.DEAL_TYPE_SELL = 1
    m.DEAL_TYPE_BALANCE = 2
    m.DEAL_ENTRY_IN = 0
    m.DEAL_ENTRY_OUT = 1
    m.DEAL_ENTRY_INOUT = 2
    m.DEAL_ENTRY_OUT_BY = 3
    m.history_deals_get = lambda start, end: deals
    return m


def _deal(**kw):
    base = dict(ticket=1, position_id=1, type=0, entry=0, profit=0.0, commission=0.0,
                swap=0.0, fee=0.0, time=1_800_000_000.0, symbol="XAUUSD.x", magic=15001, volume=0.3)
    base.update(kw)
    return types.SimpleNamespace(**base)


def test_trade_history_position_grouping() -> None:
    _install_fastapi_stubs()
    import mt5_bridge_server as b
    deals = [
        _deal(ticket=10, position_id=7, type=0, entry=0, commission=-4.0),            # IN : commission d'entrée
        _deal(ticket=11, position_id=7, type=1, entry=1, profit=50.0, commission=-4.0),  # OUT
        _deal(ticket=12, position_id=8, type=2, entry=0, profit=1000.0),              # solde : exclu
        _deal(ticket=13, position_id=9, type=0, entry=0, commission=-2.0),            # position encore ouverte
    ]
    inst = b.Mt5ReadOnly.__new__(b.Mt5ReadOnly)
    inst.mode = "live_mt5_readonly"
    inst.mt5 = _fake_mt5(deals)
    inst.init_error = None
    rows = inst.trade_history(days=30)
    check("historique : une seule ligne par position clôturée", len(rows) == 1, str(rows))
    expected = 42.0  # IN : -4 de commission ; OUT : 50 de profit - 4 de commission
    check("historique : commission d'entrée incluse (attendu 42.0)",
          bool(rows) and abs(rows[0]["pnl"] - expected) < 1e-6, str(rows))
    check("historique : balance exclue", all(abs(r["pnl"] - 1000.0) > 1e-6 for r in rows))


def test_overview_dedup_and_regime() -> None:
    _install_fastapi_stubs()
    import mt5_bridge_server as b
    b.skip_tracker.__init__()
    first = b.overview("XAUUSD")
    evaluated_1 = first["skips"]["evaluated_bars"]
    second = b.overview("XAUUSD")
    evaluated_2 = second["skips"]["evaluated_bars"]
    check("overview : polling sur la même bougie ne gonfle pas le compteur",
          evaluated_2 == evaluated_1, f"{evaluated_1} -> {evaluated_2}")
    reg = first["regime"]
    check("overview : régime exposé avec engine/calibrated/seuil",
          reg["engine"] == "heuristic_fallback" and reg["calibrated"] is False
          and abs(reg["confidence_threshold"] - 0.80) < 1e-9, str(reg))
    check("overview : probabilités normalisées à 100 %",
          abs(sum(reg["probabilities"].values()) - 1.0) < 1e-3)
    check("overview : abstention si max_prob < 0.80",
          reg["abstained"] == (reg["max_prob"] < 0.80))
    check("overview : cartes par actif contiennent un régime",
          all("regime" in v for v in first["all_assets"]))
    route = b.regime_route("NAS100")
    check("route /api/regime répond en lecture seule", route["symbol"] == "NAS100" and "regime" in route)


def main() -> int:
    test_broker_time()
    test_forward_no_lookahead()
    test_skip_tracker()
    test_trade_history_position_grouping()
    test_overview_dedup_and_regime()
    failed = [r for r in RESULTS if not r[1]]
    print(f"\n{len(RESULTS) - len(failed)}/{len(RESULTS)} tests OK")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
