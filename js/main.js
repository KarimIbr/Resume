(() => {
  const root = document.documentElement;
  const save = (key, value) => { try { localStorage.setItem(key, value); } catch { /* private mode */ } };
  const tr = (en, nl) => (root.lang === 'nl' ? nl : en);

  const langToggle = document.querySelector('.lang-toggle');
  const themeToggle = document.querySelector('.theme-toggle');
  const menuToggle = document.querySelector('.menu-toggle');
  const header = document.querySelector('.site-header');

  // Language: data-nl / data-en hold the text, data-nl-alt and data-nl-placeholder hold attributes.
  const native = root.dataset.native;
  const attributes = ['alt', 'placeholder', 'content'];
  function applyLanguage() {
    const lang = root.lang;
    document.querySelectorAll('[data-nl], [data-en]').forEach(el => {
      if (el.dataset[native] === undefined) el.dataset[native] = el.innerHTML;
      el.innerHTML = el.dataset[lang];
    });
    attributes.forEach(name => {
      document.querySelectorAll(`[data-nl-${name}], [data-en-${name}]`).forEach(el => {
        if (!el.hasAttribute(`data-${native}-${name}`)) el.setAttribute(`data-${native}-${name}`, el.getAttribute(name));
        el.setAttribute(name, el.getAttribute(`data-${lang}-${name}`));
      });
    });
    langToggle.textContent = tr('NL', 'EN');
    langToggle.lang = tr('nl', 'en');
    langToggle.setAttribute('aria-label', tr('NL, bekijk in het Nederlands', 'EN, view in English'));
    labelTheme();
    menuToggle.setAttribute('aria-label', 'Menu');
    document.dispatchEvent(new Event('langchange'));
  }
  langToggle.addEventListener('click', () => {
    root.lang = tr('nl', 'en');
    save('lang', root.lang);
    applyLanguage();
  });

  function labelTheme() {
    const dark = root.classList.contains('dark-mode');
    themeToggle.firstElementChild.className = `fas fa-${dark ? 'sun' : 'moon'}`;
    themeToggle.setAttribute('aria-label', dark ? tr('Switch to day', 'Naar dag') : tr('Switch to night', 'Naar nacht'));
  }
  themeToggle.addEventListener('click', () => {
    save('theme', root.classList.toggle('dark-mode') ? 'dark' : 'light');
    labelTheme();
    document.dispatchEvent(new Event('themechange'));
  });
  applyLanguage();

  const setMenu = open => {
    header.classList.toggle('menu-open', open);
    menuToggle.setAttribute('aria-expanded', String(open));
  };
  menuToggle.addEventListener('click', () => setMenu(!header.classList.contains('menu-open')));
  document.addEventListener('keydown', event => { if (event.key === 'Escape') setMenu(false); });

  const filters = document.querySelectorAll('[data-filter]');
  filters.forEach(button => button.addEventListener('click', () => {
    filters.forEach(b => b.setAttribute('aria-pressed', String(b === button)));
    document.querySelectorAll('[data-category]').forEach(project => {
      project.hidden = button.dataset.filter !== 'all' && project.dataset.category !== button.dataset.filter;
    });
  }));

  const form = document.getElementById('contactForm');
  if (form) {
    const submit = form.querySelector('button[type="submit"]');
    const error = form.querySelector('.form-error');
    const dialog = document.getElementById('sentDialog');
    form.addEventListener('submit', async event => {
      event.preventDefault();
      submit.disabled = true;
      submit.textContent = tr('Sending...', 'Bezig met versturen...');
      error.hidden = true;
      try {
        const response = await fetch(form.action, { method: 'POST', body: new FormData(form), headers: { Accept: 'application/json' } });
        if (!response.ok) throw new Error('Form submission failed');
        form.reset();
        dialog.showModal();
      } catch {
        error.hidden = false;
      } finally {
        submit.disabled = false;
        submit.textContent = tr('Send message', 'Bericht versturen');
      }
    });
  }
})();
