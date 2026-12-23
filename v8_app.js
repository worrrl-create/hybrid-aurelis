(function () {
  let selectedAsset = "XAUUSD";
  const $ = (id) => document.getElementById(id);

  const FALLBACK = {
    timezone: "GMT+1 (Europe/Paris)",
    all_assets: [
      { symbol: "XAUUSD", price: 2642.80, spread: 0.24, atr_14: 5.81, prediction: { regime: "TREND_EXPANSION", directional_bias: "BUY", confidence: 0.69, expected_rr: 1.8 } },
      { symbol: "NAS100", price: 21435.0, spread: 1.40, atr_14: 90.02, prediction: { regime: "COMPRESSION_SQUEEZE", directional_bias: "NEUTRAL", confidence: 0.44, expected_rr: 1.4 } },
      { symbol: "BTCUSD", price: 96840.0, spread: 18.0, atr_14: 823.14, prediction: { regime: "TREND_EXPANSION", directional_bias: "BUY", confidence: 0.64, expected_rr: 1.8 } },
    ],
    supervisor: {
      best_benchmark_passed: "V27",
      metrics: { trades: 15, win_rate: 0.7333, profit_factor: 4.46, max_dd_usd: 30.0, sharpe: 5.18, total_pnl: 408.7 },
      benchmark_status: { V25: true, V26: true, V27: true, V28: true },
    },
    benchmarks: [
      { id: "V25", label: "V25 Baseline XAUUSD", win_rate_target: 0.50, profit_factor_min: 1.25, max_dd_usd_limit: 750, sharpe_min: 1.10 },
      { id: "V26", label: "V26 News-Filtered Duo", win_rate_target: 0.53, profit_factor_min: 1.40, max_dd_usd_limit: 600, sharpe_min: 1.35 },
      { id: "V27", label: "V27 Multi-Asset Vol-Scaled", win_rate_target: 0.55, profit_factor_min: 1.55, max_dd_usd_limit: 520, sharpe_min: 1.60 },
      { id: "V28", label: "V28 Sovereign Target", win_rate_target: 0.58, profit_factor_min: 1.75, max_dd_usd_limit: 420, sharpe_min: 1.90 },
    ]
  };

  function render(data) {
    $("tzLine").textContent = `Labo de recherche autonome · XAUUSD / NAS100 / BTCUSD · ${data.timezone} · Strict Lecture Seule`;
    $("assetRow").innerHTML = data.all_assets.map((a) => `
      <div class="glass asset-card ${a.symbol === selectedAsset ? "selected" : ""}" data-sym="${a.symbol}">
        <div class="asset-sym">${a.symbol} · ${a.prediction.directional_bias}</div>
        <div class="asset-price">${a.price.toFixed(2)}</div>
        <div class="asset-meta">ATR14 ${a.atr_14} · Spread ${a.spread} · Conf ${Math.round(a.prediction.confidence * 100)}%</div>
      </div>
    `).join("");

    document.querySelectorAll(".asset-card").forEach((card) => {
      card.addEventListener("click", () => {
        selectedAsset = card.dataset.sym;
        refresh();
      });
    });

    const cur = data.all_assets.find((x) => x.symbol === selectedAsset) || data.all_assets[0];
    $("moduleGrid").innerHTML = [
      ["Predictive", cur.prediction.regime, `Biais ${cur.prediction.directional_bias} · RR ${cur.prediction.expected_rr}`],
      ["Buy Module", cur.prediction.directional_bias === "BUY" ? "Signal Candidat" : "Veille", "VWAP + EMA100"],
      ["Sell Module", cur.prediction.directional_bias === "SELL" ? "Signal Candidat" : "Veille", "VWAP + EMA100"],
      ["Execution", "Lecture Seule", "Aucun ordre envoyé · News ±30 min"],
      ["Position", "Risque $30", "Dimensionnement dynamique ATR"],
      ["Risk Governor", "ACTIF", "HWM $750 · Jour -$140"],
      ["Performance Sup.", `Statut ${data.supervisor.best_benchmark_passed}`, `PF ${data.supervisor.metrics.profit_factor} · DD $${data.supervisor.metrics.max_dd_usd}`],
    ].map(([k, v, d]) => `<div class="mod-box"><div class="k">${k}</div><div class="v">${v}</div><div class="d">${d}</div></div>`).join("");

    $("benchBody").innerHTML = data.benchmarks.map((b) => {
      const ok = data.supervisor.benchmark_status[b.id];
      return `<tr>
        <td><strong>${b.id}</strong> — ${b.label}</td>
        <td>≥ ${Math.round(b.win_rate_target * 100)}%</td>
        <td>≥ ${b.profit_factor_min}</td>
        <td>≤ $${b.max_dd_usd_limit}</td>
        <td>≥ ${b.sharpe_min}</td>
        <td class="${ok ? "pass" : "wait"}">${ok ? "VALIDÉ" : "EN COURS"}</td>
      </tr>`;
    }).join("");
  }

  async function refresh() {
    if (location.protocol === "file:") { render(FALLBACK); return; }
    try {
      const res = await fetch(`/api/overview?symbol=${selectedAsset}`);
      if (!res.ok) throw new Error("bridge offline");
      render(await res.json());
    } catch (_) {
      render(FALLBACK);
    }
  }

  $("sceneButtons").addEventListener("click", (e) => {
    if (!e.target.dataset.scene) return;
    [...$("sceneButtons").children].forEach((b) => b.classList.toggle("active", b === e.target));
    window.AurelisV8Visual.setMode(e.target.dataset.scene);
  });

  window.AurelisV8Visual.init($("v8BrainCanvas"));
  refresh();
  if (location.protocol !== "file:") setInterval(refresh, 4000);
})();
