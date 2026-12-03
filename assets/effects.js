// Counts the headline figures up once.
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

  // Streamlit adds elements after this script runs, so watch for them.
  if (!window.__forestEffects) {
    window.__forestEffects = new MutationObserver(countUp);
    window.__forestEffects.observe(document.body, { childList: true, subtree: true });
  }
  countUp();
})();
