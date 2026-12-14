(() => {
  let display = {};
  try { display = JSON.parse(localStorage.getItem('tradelab-display')) || {}; } catch {}
  const theme = display.theme || 'system';
  document.documentElement.dataset.bsTheme = theme === 'system' ? (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light') : theme;
  document.documentElement.dataset.prepared = display.presentation ? 'presentation' : '';
})();
