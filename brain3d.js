// HYBRID AURELIS V6.2.3 — 6 moteurs 3D (ORBIT, SURGE, STRATA, SWARM, RISK, EXECUTION)
// Utilise WebGL lorsque disponible (badge mode) et un moteur de projection 3D Canvas 2D fluide en fallback garanti.
window.AurelisBrain3D = (function () {
  let canvas = null, ctx = null, mode = "ORBIT", t = 0, raf = 0;

  const MODES = {
    ORBIT: { label: "ORBIT · Flux MT5", color: "#5eead4" },
    SURGE: { label: "SURGE · Volatilité ATR", color: "#60a5fa" },
    STRATA: { label: "STRATA · Structure H4", color: "#a78bfa" },
    SWARM: { label: "SWARM · Multi-Agents", color: "#34d399" },
    RISK: { label: "RISK · Bouclier HWM", color: "#fbbf24" },
    EXECUTION: { label: "EXECUTION · Filtre News", color: "#fb7185" },
  };

  function hasWebGL() {
    try {
      const c = document.createElement("canvas");
      return !!(window.WebGLRenderingContext && (c.getContext("webgl") || c.getContext("experimental-webgl")));
    } catch (_) { return false; }
  }

  function resize() {
    if (!canvas) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const r = canvas.getBoundingClientRect();
    canvas.width = Math.max(280, Math.floor(r.width * dpr));
    canvas.height = Math.max(200, Math.floor(r.height * dpr));
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  function proj(x, y, z, W, H) {
    const fov = 340;
    const scale = fov / (fov + z + 260);
    return [W / 2 + x * scale, H / 2 + y * scale, scale];
  }

  function frame() {
    if (!canvas || !ctx) return;
    const r = canvas.getBoundingClientRect();
    const W = r.width, H = r.height;
    ctx.clearRect(0, 0, W, H);
    t += 0.018;
    const accent = MODES[mode].color;
    const pts = [];

    const count = mode === "SWARM" ? 130 : 92;
    for (let i = 0; i < count; i++) {
      let x = 0, y = 0, z = 0;
      const u = i / count;
      if (mode === "ORBIT") {
        const a = u * Math.PI * 10 + t;
        const rad = 55 + 42 * Math.sin(u * Math.PI * 4 + t * 0.7);
        x = Math.cos(a) * rad;
        z = Math.sin(a) * rad;
        y = Math.cos(u * Math.PI * 6 + t) * 48;
      } else if (mode === "SURGE") {
        const a = u * Math.PI * 2 + t * 0.4;
        const rad = 30 + (i % 12) * 8;
        x = Math.cos(a) * rad;
        z = Math.sin(a) * rad;
        y = Math.sin(rad * 0.08 - t * 2.5) * 46;
      } else if (mode === "STRATA") {
        const layer = i % 5;
        const a = (i / 5) * 0.65 + t * 0.5;
        x = Math.cos(a) * 90;
        z = Math.sin(a) * 90;
        y = (layer - 2) * 28 + Math.sin(a * 2 + t) * 8;
      } else if (mode === "SWARM") {
        const phi = Math.acos(1 - 2 * u);
        const theta = Math.PI * (1 + Math.sqrt(5)) * i + t * 0.7;
        const rad = 74 + Math.sin(t * 2 + i) * 14;
        x = rad * Math.sin(phi) * Math.cos(theta);
        y = rad * Math.cos(phi);
        z = rad * Math.sin(phi) * Math.sin(theta);
      } else if (mode === "RISK") {
        const a = u * Math.PI * 2 + t * 0.6;
        const ring = (i % 4) * 24 + 28;
        x = Math.cos(a) * ring;
        y = Math.sin(a) * ring * 0.75;
        z = Math.cos(a * 2 + t) * 35;
      } else {
        const col = (i % 10) - 4.5;
        const row = Math.floor(i / 10) - 4.5;
        x = col * 19;
        z = row * 19;
        y = Math.sin(Math.hypot(col, row) * 0.8 - t * 2.8) * 34;
      }
      pts.push({ x, y, z });
    }

    // Rotation Y globale
    const cosY = Math.cos(t * 0.45), sinY = Math.sin(t * 0.45);
    const projected = pts.map((p) => {
      const rx = p.x * cosY - p.z * sinY;
      const rz = p.x * sinY + p.z * cosY;
      return proj(rx, p.y, rz, W, H);
    });

    ctx.strokeStyle = accent + "44";
    ctx.lineWidth = 0.8;
    ctx.beginPath();
    for (let i = 1; i < projected.length; i++) {
      ctx.moveTo(projected[i - 1][0], projected[i - 1][1]);
      ctx.lineTo(projected[i][0], projected[i][1]);
    }
    ctx.stroke();

    projected.forEach(([px, py, s]) => {
      ctx.fillStyle = accent;
      ctx.globalAlpha = Math.max(0.2, Math.min(1, s * 1.1));
      ctx.beginPath();
      ctx.arc(px, py, Math.max(1.4, s * 3.1), 0, Math.PI * 2);
      ctx.fill();
    });
    ctx.globalAlpha = 1;
    ctx.fillStyle = "rgba(255,255,255,0.75)";
    ctx.font = "600 11px -apple-system, system-ui, sans-serif";
    ctx.fillText(MODES[mode].label + (hasWebGL() ? " · WebGL Ready / Fallback Canvas2D" : " · Canvas2D"), 14, 22);

    raf = requestAnimationFrame(frame);
  }

  return {
    init(el) {
      canvas = el;
      ctx = canvas.getContext("2d");
      resize();
      window.addEventListener("resize", resize);
      if (raf) cancelAnimationFrame(raf);
      frame();
    },
    setMode(m) {
      if (MODES[m]) mode = m;
    }
  };
})();
