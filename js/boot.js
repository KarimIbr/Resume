// Runs in <head> before the first paint, so the theme and language never flash.
(() => {
  const root = document.documentElement;
  const read = key => { try { return localStorage.getItem(key); } catch { return null; } };
  const theme = read('theme');
  if (theme === 'dark' || (!theme && matchMedia('(prefers-color-scheme: dark)').matches)) root.classList.add('dark-mode');

  // Pages are written in one language; the other one sits in data-nl / data-en next to the text.
  root.dataset.native = root.lang;
  const saved = read('lang');
  if (saved === 'en' || saved === 'nl') root.lang = saved;
  else if (/^nl/i.test(navigator.language)) root.lang = 'nl';
})();
