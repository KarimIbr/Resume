(() => {
  // [path, English, Dutch]
  const pages = [
    ['/', 'Home', 'Home'],
    ['/about/', 'About', 'Over mij'],
    ['/skills/', 'Skills', 'Vaardigheden'],
    ['/projects/', 'Projects', 'Projecten'],
    ['/experience/', 'Experience', 'Ervaring'],
    ['/resume/', 'Resume', 'Cv'],
    ['/contact/', 'Contact', 'Contact'],
    ['/websites/', 'Websites for shops', 'Websites voor zaken']
  ];
  const both = (en, nl) => `data-en="${en}" data-nl="${nl}"`;
  const links = pages
    .map(([path, en, nl]) => `<li><a href="${path}" ${path === location.pathname ? 'aria-current="page"' : ''} ${both(en, nl)}>${en}</a></li>`)
    .join('');

  document.querySelector('[data-site-header]').outerHTML = `
    <header class="site-header">
      <div class="wrap">
        <a class="logo" href="/">Karim Ibrahim</a>
        <nav id="site-nav" aria-label="Menu"><ul>${links}</ul></nav>
        <div class="tools">
          <button class="lang-toggle" type="button"></button>
          <button class="theme-toggle" type="button"><i aria-hidden="true"></i></button>
          <button class="menu-toggle" type="button" aria-controls="site-nav" aria-expanded="false"><i class="fas fa-bars" aria-hidden="true"></i></button>
        </div>
      </div>
    </header>`;

  document.querySelector('[data-site-footer]').outerHTML = `
    <footer class="site-footer">
      <div class="wrap">
        <p class="footer-name">Karim Ibrahim<br><span ${both('IT and AI developer in Antwerp', 'IT en AI developer in Antwerpen')}>IT and AI developer in Antwerp</span></p>
        <ul class="footer-links">${links}</ul>
        <ul class="footer-contact">
          <li><a href="mailto:KarimKhaledIbrahim2003@gmail.com">KarimKhaledIbrahim2003@gmail.com</a></li>
          <li><a href="https://github.com/KarimIbr">GitHub</a></li>
          <li><a href="https://www.linkedin.com/in/karim-khaled-ibrahim/">LinkedIn</a></li>
          <li>&copy; ${new Date().getFullYear()} Karim Ibrahim</li>
        </ul>
      </div>
    </footer>`;
})();
