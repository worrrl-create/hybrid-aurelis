"""Calcul de taille de position et contrôle du risque (1B-bis).

Source unique : compute_lot() est utilisé par modules.py. risk_calc.js applique la même logique côté web.

Règles :
- Arrondi VERS LE BAS au pas de lot (math.floor), jamais round() : le risque ne dépasse jamais le plafond.
- Si le lot minimum dépasse le risque autorisé : refus explicite (allowed=False), jamais de lot forcé.
- vol_min <= 0 ou vol_step <= 0 : refus explicite (pas de division par zéro).
- Aucune tick_value n'est inventée. Si elle manque, repli sur contract_size avec avertissement.
- Un contract_value_per_dollar passé explicitement à xauusd_lot_size() a priorité sur la config.
"""
from __future__ import annotations

import math
from typing import Any, Dict, List, Optional

from aurelis_config import account_settings, as_number, get_symbol_spec
from contracts import MarketSpec

FALLBACK_VOL_MIN = 0.01
FALLBACK_VOL_STEP = 0.01


class RiskRefused(ValueError):
    """Trade refusé : taille impossible sous le risque autorisé, ou spécification invalide."""


def spec_from_config(symbol: str) -> MarketSpec:
    """Spécification depuis aurelis_master_config.json. Les TODO_VERIFY deviennent None."""
    spec = get_symbol_spec(symbol)
    return MarketSpec(
        tick_size=as_number(spec.get("tick_size")),
        tick_value=as_number(spec.get("tick_value")),
        contract_size=as_number(spec.get("contract_size")),
        vol_min=as_number(spec.get("vol_min")),
        vol_step=as_number(spec.get("vol_step")),
        point=as_number(spec.get("point")),
        source="aurelis_master_config",
    )


def _decimals(step: float) -> int:
    """Nombre de décimales d'un pas de lot (0.01 -> 2, 0.1 -> 1)."""
    if step <= 0:
        return 2
    digits = 0
    scaled = step
    while scaled < 1.0 - 1e-9 and digits < 8:
        scaled *= 10.0
        digits += 1
    return digits


def _refused(warnings: List[str], loss_per_lot: float = 0.0, min_lot_risk: Optional[float] = None) -> Dict[str, Any]:
    return {
        "lots": 0.0,
        "allowed": False,
        "risk_real_usd": 0.0,
        "loss_per_lot_usd": round(loss_per_lot, 4),
        "min_lot_risk_usd": None if min_lot_risk is None else round(min_lot_risk, 4),
        "warnings": warnings,
    }


def compute_lot(
    risk_usd: float,
    sl_distance: float,
    *,
    tick_size: Optional[float] = None,
    tick_value: Optional[float] = None,
    contract_size: Optional[float] = None,
    vol_min: Optional[float] = None,
    vol_step: Optional[float] = None,
    max_risk_usd: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Lot pour un risque donné. Retourne lots, allowed, risk_real_usd,
    loss_per_lot_usd, min_lot_risk_usd, warnings.

    Perte par lot :
      - si tick_size et tick_value sont renseignés : sl / tick_size * tick_value
      - sinon, si contract_size est renseigné : sl * contract_size (avertissement)
    """
    warnings: List[str] = []
    cap = account_settings()["risk_per_trade_usd"] if max_risk_usd is None else float(max_risk_usd)

    if risk_usd <= 0 or sl_distance <= 0:
        return _refused(warnings + ["Risque ou distance de stop non strictement positifs."])
    if risk_usd > cap + 1e-9:
        return _refused(warnings + [f"Refusé : risque demandé {risk_usd:.2f} $ > plafond {cap:.2f} $."])

    if vol_min is not None and vol_min <= 0:
        return _refused(warnings + [f"Refusé : vol_min invalide ({vol_min}), doit être > 0."])
    if vol_step is not None and vol_step <= 0:
        return _refused(warnings + [f"Refusé : vol_step invalide ({vol_step}), doit être > 0."])

    if tick_size and tick_value:
        loss_per_lot = sl_distance / tick_size * tick_value
    elif contract_size:
        loss_per_lot = sl_distance * contract_size
        warnings.append(
            "tick_size / tick_value absents : repli sur contract_size "
            "(1.00 de mouvement = contract_size $ par lot). À vérifier avec le broker."
        )
    else:
        return _refused(warnings + ["Spécifications manquantes (tick_value ou contract_size) : taille non calculée."])

    if vol_min is None:
        vol_min = FALLBACK_VOL_MIN
        warnings.append(f"vol_min non confirmé : {FALLBACK_VOL_MIN} utilisé provisoirement.")
    if vol_step is None:
        vol_step = FALLBACK_VOL_STEP
        warnings.append(f"vol_step non confirmé : {FALLBACK_VOL_STEP} utilisé provisoirement.")

    min_lot_risk = vol_min * loss_per_lot
    raw_lots = risk_usd / loss_per_lot
    lots = math.floor(raw_lots / vol_step + 1e-9) * vol_step
    lots = round(lots, _decimals(vol_step))

    if lots + 1e-12 < vol_min:
        if min_lot_risk > cap:
            warnings.append(
                f"Refusé : le lot minimum {vol_min} risque {min_lot_risk:.2f} $, "
                f"au-dessus du plafond {cap:.2f} $."
            )
        else:
            warnings.append(
                f"Refusé : le risque demandé {risk_usd:.2f} $ est inférieur au lot minimum ({min_lot_risk:.2f} $)."
            )
        return _refused(warnings, loss_per_lot, min_lot_risk)

    risk_real = lots * loss_per_lot
    if risk_real > cap + 1e-9:
        return _refused(warnings + ["Refusé : risque réel calculé au-dessus du plafond."], loss_per_lot, min_lot_risk)

    return {
        "lots": lots,
        "allowed": True,
        "risk_real_usd": round(risk_real, 2),
        "loss_per_lot_usd": round(loss_per_lot, 4),
        "min_lot_risk_usd": round(min_lot_risk, 4),
        "warnings": warnings,
    }


def xauusd_lot_size(
    balance: float,
    risk_pct: float,
    sl_dollars: float,
    contract_value_per_dollar: Optional[float] = None,
) -> float:
    """
    Taille XAUUSD.x depuis un pourcentage du solde. Lève RiskRefused si refus.
    contract_value_per_dollar explicite : utilisé TEL QUEL, la config tick_size/tick_value est ignorée.
    """
    if balance <= 0 or risk_pct <= 0 or sl_dollars <= 0:
        raise ValueError("Les paramètres doivent être strictement positifs.")
    spec = spec_from_config("XAUUSD")
    risk_usd = balance * (risk_pct / 100.0)

    if contract_value_per_dollar is not None:
        tick_size, tick_value = None, None
        contract = float(contract_value_per_dollar)
    else:
        tick_size, tick_value = spec.tick_size, spec.tick_value
        contract = spec.contract_size

    result = compute_lot(
        risk_usd,
        sl_dollars,
        tick_size=tick_size,
        tick_value=tick_value,
        contract_size=contract,
        vol_min=spec.vol_min,
        vol_step=spec.vol_step,
        max_risk_usd=risk_usd,
    )
    if not result["allowed"]:
        raise RiskRefused(" ; ".join(result["warnings"]))
    return result["lots"]


def quarter_kelly(win_rate: float, reward_risk: float) -> float:
    if not (0.0 < win_rate < 1.0) or reward_risk <= 0:
        return 0.0
    full_kelly = win_rate - (1.0 - win_rate) / reward_risk
    return max(0.0, round(full_kelly * 0.25, 4))
