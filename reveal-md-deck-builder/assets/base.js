// Minimal hook for slide-aware tweaks.
window.addEventListener('load', () => {
  if (!window.Reveal) return;
  const update = () => {
    const { h, v } = window.Reveal.getIndices();
    document.documentElement.dataset.slide = `${h}.${v}`;
  };
  window.Reveal.on('slidechanged', update);
  update();
});
