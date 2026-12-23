(function () {
  let token = localStorage.getItem("aurelis_v623_token") || "";
  let activeTf = "M15";
  let sse = null;

  const $ = (id) => document.getElementById(id);

  function headers() {
    return token ? { Authorization: "Bearer " + token } : {};
  }

  function formatUsd(v) {
    const sign = v > 0 ? "+" : "";
    return sign + v.toFixed(2) + " $";
  }

  function renderSnapshot(s) {
    $("modeBadge").textContent = s.mode === "simulation" ? "SIMULATION" : "MT5 LIVE (RO)";
    $("sessionLine").textContent = `${s.session.active_window} · ${s.session.local_time} · ${s.session.news_pause_rule}`;
    $("kpiBid").textContent = `${s.bid.toFixed(2)}`;
    $("kpiSpread").textContent = `Ask ${s.ask.toFixed(2)} · Spread ${s.spread.toFixed(2)}`;
    $("kpiEquity").textContent = `${s.account.equity.toFixed(2)} $`;
    $("kpiBalance").textContent = `Balance ${s.account.balance.toFixed(2)} $`;
    const fl = $("kpiFloat");
    fl.textContent = formatUsd(s.account.floating_pnl);
    fl.className = "val " + (s.account.floating_pnl >= 0 ? "pos" : "neg");
    $("kpiDaily").textContent = `Jour ${formatUsd(s.account.daily_pnl_usd || 0)} · Cap -$140`;
    $("kpiDD").textContent = `${(s.account.drawdown_usd || 0).toFixed(2)} $`;
    $("kpiDDLim").textContent = `HWM ${s.account.hwm.toFixed(2)} $ · Limite $${s.account.dd_limit_usd}`;

    $("botsBody").innerHTML = s.bots.map((b) => `
      <tr>
        <td><strong>${b.name}</strong><div style="font-size:0.7rem;color:var(--muted)">${b.indicators}</div></td>
        <td>${b.magic}</td>
        <td>${b.timeframe}</td>
        <td>$${b.risk_usd}</td>
        <td>${b.session}</td>
        <td>${b.news_filter}</td>
        <td><span class="badge">${b.status}</span></td>
      </tr>
    `).join("");
  }

  function fallbackCandles(tf) {
    const out = [];
    let p = 2635;
    let pv = 0, vs = 0, ema = p;
    for (let i = 0; i < 64; i++) {
      const o = p;
      const d = Math.sin(i * 0.25 + (tf === "H4" ? 1 : 0)) * 2.8 + (Math.random() - 0.48) * 3.1;
      const c = o + d;
      const h = Math.max(o, c) + Math.random() * 1.9;
      const l = Math.min(o, c) - Math.random() * 1.9;
      const v = 300 + (i % 7) * 80;
      pv += ((h + l + c) / 3) * v;
      vs += v;
      ema = c * 0.1 + ema * 0.9;
      out.push({ open: o, high: h, low: l, close: c, vwap: pv / vs, ema });
      p = c;
    }
    return out;
  }

  function localMonteCarlo() {
    const wr = 0.54, rr = 1.65, risk = 30, trades = 120, start = 10000;
    const finals = [], paths = [];
    for (let i = 0; i < 2000; i++) {
      let eq = start;
      const p = [eq];
      for (let t = 1; t <= trades; t++) {
        eq += Math.random() < wr ? risk * rr : -risk;
        if (t % 4 === 0) p.push(eq);
      }
      finals.push(eq);
      if (paths.length < 5) paths.push(p);
    }
    finals.sort((a, b) => a - b);
    window.AurelisChart.drawMonteCarlo($("mcCanvas"), paths, 750, start);
    $("mcStats").textContent = `Médiane: ${finals[1000].toFixed(0)} $ · P5: ${finals[100].toFixed(0)} $ · P95: ${finals[1900].toFixed(0)} $ (fallback client)`;
  }

  function renderKelly(data) {
    const wList = data ? data.win_rates : [0.40, 0.45, 0.50, 0.55, 0.60, 0.65];
    const rList = data ? data.rr_ratios : [1.0, 1.25, 1.5, 1.75, 2.0, 2.5];
    let html = `<div class="kcell khead">W \\ RR</div>` + rList.map((r) => `<div class="kcell khead">${r}</div>`).join("");
    wList.forEach((w, i) => {
      html += `<div class="kcell khead">${Math.round(w * 100)}%</div>`;
      rList.forEach((r, j) => {
        const val = data ? data.kelly_quarter_pct[i][j] : Math.max(0, (w - (1 - w) / r) * 25);
        const alpha = Math.min(0.65, val / 12);
        html += `<div class="kcell" style="background:rgba(94,234,212,${alpha.toFixed(2)})">${val.toFixed(1)}%</div>`;
      });
    });
    $("kellyGrid").innerHTML = html;
  }

  async function loadAll() {
    if (location.protocol === "file:" || !token) {
      // Démo locale fluide si ouvert directement sur macOS ou sans OTP
      renderSnapshot({
        mode: "simulation",
        bid: 2643.18, ask: 2643.42, spread: 0.24,
        account: { equity: 10265.40, balance: 10248.60, floating_pnl: 16.80, hwm: 10312.40, drawdown_usd: 47.00, dd_limit_usd: 750, daily_pnl_usd: 42.30 },
        session: { active_window: "DUO MATIN (01:30–14:00 GMT+1)", local_time: new Date().toLocaleTimeString("fr-FR"), news_pause_rule: "±30 min USD High Impact" },
        bots: [
          { name: "S15 VWAP M15", magic: 15001, timeframe: "M15", risk_usd: 30, indicators: "VWAP + EMA 100 + ATR 14", session: "01:30–14:00 GMT+1", news_filter: "±30 min USD", status: "ARMED" },
          { name: "S20 Swing H4", magic: 20001, timeframe: "H4", risk_usd: 30, indicators: "Breakout + ATR 14", session: "Continu GMT+1", news_filter: "±30 min USD", status: "ARMED" },
          { name: "Duo Matin S15+S20 v1.42 NewsOnly", magic: "15001/20001", timeframe: "M15/H4", risk_usd: 30, indicators: "HWM Guard + NewsOnly", session: "01:30–14:00 GMT+1", news_filter: "±30 min USD", status: "ACTIVE" },
          { name: "QUANT v7.3", magic: 73001, timeframe: "H1", risk_usd: 30, indicators: "Donchian 24 + EMA 200 + BB Squeeze + ATR 14", session: "Filtré GMT+1", news_filter: "±30 min USD", status: "STANDBY" },
        ]
      });
      window.AurelisChart.drawCandles($("candleCanvas"), fallbackCandles(activeTf));
      localMonteCarlo();
      renderKelly(null);
      $("histBody").innerHTML = `
        <tr><td>2026-12-23 11:15</td><td>80101</td><td>S15 VWAP</td><td>BUY</td><td>0.03</td><td class="pos">+49.50 $</td></tr>
        <tr><td>2026-12-23 09:45</td><td>80100</td><td>S20 Swing H4</td><td>SELL</td><td>0.02</td><td class="neg">-29.80 $</td></tr>
        <tr><td>2026-12-23 04:30</td><td>80099</td><td>S15 VWAP</td><td>BUY</td><td>0.03</td><td class="pos">+51.20 $</td></tr>
      `;
      return;
    }

    try {
      const [snap, cdl, hist, mc, kel] = await Promise.all([
        fetch("/api/snapshot", { headers: headers() }).then((r) => r.json()),
        fetch(`/api/candles?timeframe=${activeTf}`, { headers: headers() }).then((r) => r.json()),
        fetch("/api/history", { headers: headers() }).then((r) => r.json()),
        fetch("/api/quant/monte-carlo", { headers: headers() }).then((r) => r.json()),
        fetch("/api/quant/kelly", { headers: headers() }).then((r) => r.json()),
      ]);
      renderSnapshot(snap);
      window.AurelisChart.drawCandles($("candleCanvas"), cdl.candles);
      window.AurelisChart.drawMonteCarlo($("mcCanvas"), mc.sample_paths, mc.dd_limit);
      $("mcStats").textContent = `${mc.iterations} itérations · Médiane: ${mc.percentiles.p50} $ · P5: ${mc.percentiles.p5} $ · P95: ${mc.percentiles.p95} $ · Prob. breach DD: ${mc.prob_breach_dd_pct}%`;
      renderKelly(kel);
      $("histBody").innerHTML = hist.trades.map((t) => `
        <tr><td>${t.time}</td><td>${t.ticket}</td><td>${t.strategy || t.magic}</td><td>${t.side || "—"}</td><td>${t.volume}</td><td class="${t.profit >= 0 ? "pos" : "neg"}">${formatUsd(t.profit)}</td></tr>
      `).join("");
      startSSE();
    } catch (e) {
      $("authStatus").textContent = "Session expirée";
      token = "";
    }
  }

  function startSSE() {
    if (sse) sse.close();
    sse = new EventSource(`/api/stream?token=${encodeURIComponent(token)}`);
    sse.addEventListener("snapshot", (ev) => renderSnapshot(JSON.parse(ev.data)));
  }

  $("otpBtn").addEventListener("click", async () => {
    const code = $("otpInput").value.trim();
    if (!code) return;
    const res = await fetch("/api/auth/otp", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ code }),
    });
    if (res.ok) {
      const data = await res.json();
      token = data.access_token;
      localStorage.setItem("aurelis_v623_token", token);
      $("authStatus").textContent = "Connecté (OTP)";
      loadAll();
    } else {
      $("authStatus").textContent = "OTP invalide";
    }
  });

  $("tfButtons").addEventListener("click", (e) => {
    if (!e.target.dataset.tf) return;
    activeTf = e.target.dataset.tf;
    [...$("tfButtons").children].forEach((b) => b.classList.toggle("active", b === e.target));
    loadAll();
  });

  $("brainButtons").addEventListener("click", (e) => {
    if (!e.target.dataset.mode) return;
    [...$("brainButtons").children].forEach((b) => b.classList.toggle("active", b === e.target));
    window.AurelisBrain3D.setMode(e.target.dataset.mode);
  });

  $("runMcBtn").addEventListener("click", loadAll);

  window.AurelisBrain3D.init($("brainCanvas"));
  loadAll();
})();
