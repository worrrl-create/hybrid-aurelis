// HYBRID AURELIS V8 — 6 scènes interactives WebGL-inspired (projection 3D fluide compatible Safari macOS/iOS)
window.AurelisV8Visual = (function () {
  let canvas, ctx, mode = "AURORA_SPHERE", tick = 0, raf = 0;

  const SCENES = {
    AURORA_SPHERE: { label: "1 · AURORA SPHERE", color: "#67e8f9" },
    NEURAL_LATTICE: { label: "2 · NEURAL LATTICE", color: "#c084fc" },
    LIQUID_WAVE: { label: "3 · LIQUID WAVE", color: "#34d399" },
    VOL_TORNADO: { label: "4 · VOL TORNADO", color: "#fcd34d" },
    RISK_SHIELD: { label: "5 · RISK SHIELD", color: "#fb7185" },
    QUANT_HELIX: { label: "6 · QUANT HELIX", color: "#60a5fa" },
  };

  function resize() {
    if (!canvas) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const r = canvas.getBoundingClientRect();
    canvas.width = Math.max(300, Math.floor(r.width * dpr));
    canvas.height = Math.max(220, Math.floor(r.height * dpr));
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  function render() {
    const r = canvas.getBoundingClientRect();
    const W = r.width, H = r.height;
    ctx.clearRect(0, 0, W, H);
    tick += 0.02;
    const accent = SCENES[mode].color;
    const N = 120;
    const pts = [];

    for (let i = 0; i < N; i++) {
      const u = i / N;
      let x = 0, y = 0, z = 0;
      if (mode === "AURORA_SPHERE") {
        const phi = Math.acos(1 - 2 * u);
        const th = Math.PI * (1 + Math.sqrt(5)) * i + tick * 0.5;
        const rad = 84 + Math.sin(u * 18 + tick * 2) * 10;
        x = rad * Math.sin(phi) * Math.cos(th);
        y = rad * Math.cos(phi);
        z = rad * Math.sin(phi) * Math.sin(th);
      } else if (mode === "NEURAL_LATTICE") {
        const gx = (i % 6) - 2.5, gy = (Math.floor(i / 6) % 5) - 2, gz = Math.floor(i / 30) - 1.5;
        x = gx * 28; y = gy * 24 + Math.sin(tick + gx) * 6; z = gz * 32;
      } else if (mode === "LIQUID_WAVE") {
        const gx = (i % 12) - 5.5, gz = Math.floor(i / 12) - 4.5;
        x = gx * 18; z = gz * 18;
        y = Math.sin(gx * 0.55 + tick * 2) * 26 + Math.cos(gz * 0.55 - tick * 1.4) * 16;
      } else if (mode === "VOL_TORNADO") {
        const h = (u - 0.5) * 150;
        const rad = 20 + Math.abs(h) * 0.72;
        const a = u * 22 + tick * 2.2;
        x = Math.cos(a) * rad; z = Math.sin(a) * rad; y = h;
      } else if (mode === "RISK_SHIELD") {
        const ring = (i % 5) * 18 + 26;
        const a = u * Math.PI * 6 + tick * 0.6;
        x = Math.cos(a) * ring;
        y = Math.sin(a) * ring * 0.8;
        z = Math.sin(ring * 0.1 + tick * 1.8) * 32;
      } else {
        const strand = i % 2 === 0 ? 0 : Math.PI;
        const a = u * Math.PI * 6 + tick * 1.4 + strand;
        x = Math.cos(a) * 62;
        z = Math.sin(a) * 62;
        y = (u - 0.5) * 156;
      }
      const cy = Math.cos(tick * 0.4), sy = Math.sin(tick * 0.4);
      const rx = x * cy - z * sy;
      const rz = x * sy + z * cy;
      const sc = 360 / (360 + rz + 260);
      pts.push([W / 2 + rx * sc, H / 2 + y * sc, sc]);
    }

    ctx.strokeStyle = accent + "36";
    ctx.lineWidth = 0.8;
    ctx.beginPath();
    for (let i = 1; i < pts.length; i++) {
      ctx.moveTo(pts[i - 1][0], pts[i - 1][1]);
      ctx.lineTo(pts[i][0], pts[i][1]);
    }
    ctx.stroke();

    pts.forEach(([px, py, s]) => {
      ctx.fillStyle = accent;
      ctx.globalAlpha = Math.max(0.22, Math.min(1, s * 1.25));
      ctx.beginPath();
      ctx.arc(px, py, Math.max(1.5, s * 3.3), 0, Math.PI * 2);
      ctx.fill();
    });
    ctx.globalAlpha = 1;
    ctx.fillStyle = "rgba(245,248,255,0.82)";
    ctx.font = "600 11px -apple-system, system-ui, sans-serif";
    ctx.fillText(SCENES[mode].label, 14, 22);
    raf = requestAnimationFrame(render);
  }

  return {
    init(el) {
      canvas = el;
      ctx = canvas.getContext("2d");
      resize();
      window.addEventListener("resize", resize);
      if (raf) cancelAnimationFrame(raf);
      render();
    },
    setMode(m) { if (SCENES[m]) mode = m; }
  };
})();
