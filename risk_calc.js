/* Calculateur de risque XAUUSD — 1B-bis.
 * Mêmes règles que risk_calculator.py :
 *  - arrondi VERS LE BAS au pas de lot (Math.floor), jamais de lot forcé ;
 *  - refus explicite si le lot minimum dépasse le risque autorisé ;
 *  - vol_min / vol_step <= 0 : refus explicite ;
 *  - aucune tick_value inventée : repli sur contract_size (100 par défaut) avec avertissement.
 * Champs HTML obligatoires : rcBalance, rcRiskPct, rcSl, rcDailyCap, rcHwm, rcForm.
 * Champs optionnels : rcContract, rcTickSize, rcTickValue, rcVolMin, rcVolStep.
 * Sorties : outRiskAmt, outLots, outDailyTrades, outHwmTrades, outWarn (optionnel).
 */
(function () {
  'use strict';

  const DEFAULT_CONTRACT_SIZE = 100;   // symbols.XAUUSD.x.contract_size dans la config maître
  const FALLBACK_VOL_MIN = 0.01;       // provisoire : vol_min non confirmé
  const FALLBACK_VOL_STEP = 0.01;      // provisoire : vol_step non confirmé

  function readNum(id, fallback) {
    const el = document.getElementById(id);
    if (!el) return fallback;
    const v = parseFloat(el.value);
    return Number.isFinite(v) ? v : fallback;
  }

  function setText(id, text) {
    const el = document.getElementById(id);
    if (el) el.textContent = text;
  }

  function decimals(step) {
    let d = 0;
    let s = step;
    while (s < 1 - 1e-9 && d < 8) { s *= 10; d += 1; }
    return d;
  }

  /* Retourne { lots, allowed, riskRealUsd, lossPerLotUsd, minLotRiskUsd, warnings } */
  function computeLot(riskUsd, slDist, spec, capUsd) {
    const warnings = [];
    const refused = (msgs, loss, minRisk) => ({
      lots: 0, allowed: false, riskRealUsd: 0,
      lossPerLotUsd: loss || 0,
      minLotRiskUsd: minRisk === undefined ? null : minRisk,
      warnings: msgs,
    });

    if (!(riskUsd > 0) || !(slDist > 0)) {
      return refused(['Risque ou distance de stop non strictement positifs.']);
    }
    if (riskUsd > capUsd + 1e-9) {
      return refused([`Refusé : risque demandé ${riskUsd.toFixed(2)} $ > plafond ${capUsd.toFixed(2)} $.`]);
    }

    if (spec.volMin !== null && !(spec.volMin > 0)) {
      return refused([`Refusé : vol_min invalide (${spec.volMin}), doit être > 0.`]);
    }
    if (spec.volStep !== null && !(spec.volStep > 0)) {
      return refused([`Refusé : vol_step invalide (${spec.volStep}), doit être > 0.`]);
    }

    let lossPerLot;
    if (spec.tickSize && spec.tickValue) {
      lossPerLot = slDist / spec.tickSize * spec.tickValue;
    } else if (spec.contractSize) {
      lossPerLot = slDist * spec.contractSize;
      warnings.push('tick_size / tick_value absents : repli sur contract_size. À vérifier avec le broker.');
    } else {
      return refused(['Spécifications manquantes : taille non calculée.']);
    }

    const volMin = spec.volMin !== null ? spec.volMin : FALLBACK_VOL_MIN;
    const volStep = spec.volStep !== null ? spec.volStep : FALLBACK_VOL_STEP;
    if (spec.volMin === null) warnings.push(`vol_min non confirmé : ${FALLBACK_VOL_MIN} utilisé provisoirement.`);
    if (spec.volStep === null) warnings.push(`vol_step non confirmé : ${FALLBACK_VOL_STEP} utilisé provisoirement.`);

    const minLotRisk = volMin * lossPerLot;
    const rawLots = riskUsd / lossPerLot;
    let lots = Math.floor(rawLots / volStep + 1e-9) * volStep;
    lots = Number(lots.toFixed(decimals(volStep)));

    if (lots + 1e-12 < volMin) {
      if (minLotRisk > capUsd) {
        warnings.push(`Refusé : le lot minimum ${volMin} risque ${minLotRisk.toFixed(2)} $, au-dessus du plafond ${capUsd.toFixed(2)} $.`);
      } else {
        warnings.push(`Refusé : le risque demandé ${riskUsd.toFixed(2)} $ est inférieur au lot minimum (${minLotRisk.toFixed(2)} $).`);
      }
      return refused(warnings, lossPerLot, minLotRisk);
    }

    const riskReal = lots * lossPerLot;
    if (riskReal > capUsd + 1e-9) {
      return refused([...warnings, 'Refusé : risque réel au-dessus du plafond.'], lossPerLot, minLotRisk);
    }

    return {
      lots,
      allowed: true,
      riskRealUsd: Math.round(riskReal * 100) / 100,
      lossPerLotUsd: Math.round(lossPerLot * 10000) / 10000,
      minLotRiskUsd: Math.round(minLotRisk * 10000) / 10000,
      warnings,
      volStepUsed: volStep,
    };
  }

  function calcRisk() {
    const balance = readNum('rcBalance', 0);
    const riskPct = readNum('rcRiskPct', 0);
    const slDollars = readNum('rcSl', 0);          // 0 par défaut : pas de lot proposé si le SL est vide
    const dailyCap = readNum('rcDailyCap', 0);
    const hwmMax = readNum('rcHwm', 0);

    const pick = (id) => {
      const v = readNum(id, NaN);
      return Number.isFinite(v) ? v : null;
    };
    const spec = {
      contractSize: readNum('rcContract', DEFAULT_CONTRACT_SIZE),
      tickSize: pick('rcTickSize'),
      tickValue: pick('rcTickValue'),
      volMin: pick('rcVolMin'),
      volStep: pick('rcVolStep'),
    };

    const riskAmt = balance * (riskPct / 100);
    const res = computeLot(riskAmt, slDollars, spec, riskAmt);
    const riskForCaps = res.allowed ? res.riskRealUsd : riskAmt;

    const tradesToDailyCap = riskForCaps > 0 ? Math.floor(dailyCap / riskForCaps) : 0;
    const tradesToHwm = riskForCaps > 0 ? Math.floor(hwmMax / riskForCaps) : 0;
    const shownDecimals = decimals(res.volStepUsed || FALLBACK_VOL_STEP);

    setText('outRiskAmt', '$' + riskAmt.toFixed(2));
    setText('outLots', res.allowed ? res.lots.toFixed(shownDecimals) + ' lot' : '0 lot (refusé)');
    setText('outDailyTrades', res.allowed ? tradesToDailyCap + ' SL' : '—');
    setText('outHwmTrades', res.allowed ? tradesToHwm + ' SL' : '—');
    setText('outWarn', res.warnings.join(' ')); // no-op si l'élément n'existe pas
  }

  document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('#rcForm input').forEach((i) => i.addEventListener('input', calcRisk));
    calcRisk();
  });
})();
