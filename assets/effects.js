// Counts KPI values up and draws drifting particles behind the hero.
// The final values are already in the HTML, so the page is correct without this script.
(() => {
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

  const countUp = () => {
    document.querySelectorAll("[data-count]:not([data-done])").forEach((el) => {
      el.dataset.done = "1";
      const target = Number(el.dataset.count);
      const decimals = Number(el.dataset.decimals || 0);
      const finalText = el.textContent;
      const prefix = el.dataset.prefix || "";
      const suffix = el.dataset.suffix || "";
      const start = performance.now();
      const step = (now) => {
        const t = Math.min((now - start) / 900, 1);
        const value = target * (1 - Math.pow(1 - t, 3));
        el.textContent = t < 1
          ? prefix + value.toLocaleString("en-IN", { minimumFractionDigits: decimals, maximumFractionDigits: decimals }) + suffix
          : finalText;
        if (t < 1) requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    });
  };

  const particles = () => {
    const canvas = document.querySelector(".hero canvas:not([data-done])");
    if (!canvas) return;
    canvas.dataset.done = "1";
    const ctx = canvas.getContext("2d");
    const dots = Array.from({ length: 38 }, () => ({
      x: Math.random(), y: Math.random(), r: 1 + Math.random() * 2.4, v: 0.0004 + Math.random() * 0.0009,
    }));
    const draw = () => {
      if (!canvas.isConnected) return;
      const w = (canvas.width = canvas.clientWidth);
      const h = (canvas.height = canvas.clientHeight);
      ctx.fillStyle = "#5fd3a0";
      dots.forEach((d) => {
        d.y -= d.v;
        if (d.y < 0) { d.y = 1; d.x = Math.random(); }
        ctx.globalAlpha = 0.25 + d.r / 8;
        ctx.beginPath();
        ctx.arc(d.x * w, d.y * h, d.r, 0, Math.PI * 2);
        ctx.fill();
      });
      requestAnimationFrame(draw);
    };
    draw();
  };

  const run = () => { countUp(); particles(); };
  // Streamlit adds elements after this script runs, so watch for them.
  if (!window.__forestEffects) {
    window.__forestEffects = new MutationObserver(run);
    window.__forestEffects.observe(document.body, { childList: true, subtree: true });
  }
  run();
})();
