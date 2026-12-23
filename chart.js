// HYBRID AURELIS V6.2.3 — Graphique chandeliers + VWAP + EMA (Canvas 2D haute densité)
window.AurelisChart = {
  drawCandles(canvas, candles) {
    if (!canvas || !candles || candles.length === 0) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const rect = canvas.getBoundingClientRect();
    canvas.width = Math.max(300, Math.floor(rect.width * dpr));
    canvas.height = Math.max(180, Math.floor(rect.height * dpr));
    const ctx = canvas.getContext("2d");
    ctx.scale(dpr, dpr);
    const W = rect.width, H = rect.height;
    const pad = { l: 10, r: 62, t: 16, b: 24 };
    const cw = W - pad.l - pad.r;
    const ch = H - pad.t - pad.b;

    let minP = Infinity, maxP = -Infinity;
    for (const c of candles) {
      if (c.low < minP) minP = c.low;
      if (c.high > maxP) maxP = c.high;
    }
    const span = Math.max(0.01, maxP - minP);
    minP -= span * 0.08;
    maxP += span * 0.08;
    const yOf = (p) => pad.t + (1 - (p - minP) / (maxP - minP)) * ch;

    ctx.clearRect(0, 0, W, H);
    ctx.strokeStyle = "rgba(255,255,255,0.06)";
    ctx.fillStyle = "rgba(226,236,255,0.55)";
    ctx.font = "11px -apple-system, system-ui, sans-serif";
    ctx.lineWidth = 1;
    for (let i = 0; i <= 4; i++) {
      const p = minP + (maxP - minP) * (i / 4);
      const y = yOf(p);
      ctx.beginPath();
      ctx.moveTo(pad.l, y);
      ctx.lineTo(W - pad.r, y);
      ctx.stroke();
      ctx.fillText(p.toFixed(2), W - pad.r + 6, y + 4);
    }

    const step = cw / candles.length;
    const bodyW = Math.max(2, step * 0.62);
    candles.forEach((c, i) => {
      const x = pad.l + i * step + step / 2;
      const bull = c.close >= c.open;
      const color = bull ? "#34d399" : "#fb7185";
      ctx.strokeStyle = color;
      ctx.fillStyle = color;
      ctx.beginPath();
      ctx.moveTo(x, yOf(c.high));
      ctx.lineTo(x, yOf(c.low));
      ctx.stroke();
      const yt = yOf(Math.max(c.open, c.close));
      const yb = yOf(Math.min(c.open, c.close));
      ctx.fillRect(x - bodyW / 2, yt, bodyW, Math.max(1.5, yb - yt));
    });

    // VWAP
    if (candles[0].vwap !== undefined) {
      ctx.strokeStyle = "#5eead4";
      ctx.lineWidth = 1.6;
      ctx.beginPath();
      candles.forEach((c, i) => {
        const x = pad.l + i * step + step / 2;
        const y = yOf(c.vwap);
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      });
      ctx.stroke();
    }
    // EMA
    if (candles[0].ema !== undefined) {
      ctx.strokeStyle = "#a78bfa";
      ctx.lineWidth = 1.3;
      ctx.beginPath();
      candles.forEach((c, i) => {
        const x = pad.l + i * step + step / 2;
        const y = yOf(c.ema);
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      });
      ctx.stroke();
    }

    ctx.fillStyle = "#5eead4";
    ctx.fillText("VWAP", pad.l + 6, 14);
    ctx.fillStyle = "#a78bfa";
    ctx.fillText("EMA", pad.l + 50, 14);
  },

  drawMonteCarlo(canvas, samplePaths, ddLimit, startEq = 10000) {
    if (!canvas || !samplePaths || !samplePaths.length) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const rect = canvas.getBoundingClientRect();
    canvas.width = Math.max(300, Math.floor(rect.width * dpr));
    canvas.height = Math.max(140, Math.floor(rect.height * dpr));
    const ctx = canvas.getContext("2d");
    ctx.scale(dpr, dpr);
    const W = rect.width, H = rect.height;
    let minV = startEq - ddLimit * 1.1, maxV = startEq + ddLimit;
    for (const path of samplePaths) {
      for (const v of path) { minV = Math.min(minV, v); maxV = Math.max(maxV, v); }
    }
    const yOf = (v) => 16 + (1 - (v - minV) / Math.max(1, maxV - minV)) * (H - 32);
    ctx.clearRect(0, 0, W, H);
    const yFloor = yOf(startEq - ddLimit);
    ctx.strokeStyle = "rgba(251,113,133,0.65)";
    ctx.setLineDash([5, 4]);
    ctx.beginPath(); ctx.moveTo(10, yFloor); ctx.lineTo(W - 10, yFloor); ctx.stroke();
    ctx.setLineDash([]);
    const colors = ["#fb7185", "#fbbf24", "#5eead4", "#60a5fa", "#34d399"];
    samplePaths.forEach((path, idx) => {
      ctx.strokeStyle = colors[idx % colors.length];
      ctx.lineWidth = idx === 2 ? 2.2 : 1.3;
      ctx.beginPath();
      path.forEach((v, i) => {
        const x = 10 + (i / (path.length - 1)) * (W - 20);
        const y = yOf(v);
        if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      });
      ctx.stroke();
    });
  }
};
