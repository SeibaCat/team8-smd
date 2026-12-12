// The common shell of every FlexPay page (owner: Nicolas, frontend shell and
// dashboard): a navigation bar with a link to each module's page.
//
// Add your page with one line in PAGES, and load the shell from your page:
//     <script src="/shell.js" defer></script>
// The bar goes right after the page's <header> (or at the top of <body>).

const PAGES = [
  { href: '/', label: 'Dashboard' },
  { href: '/employees/', label: 'Employees' },
  { href: '/catalogue/', label: 'Benefits catalogue' },
  { href: '/plans/', label: 'Benefit plans' },
  { href: '/savings/', label: 'Savings & budgets' },
  { href: '/spending/', label: 'Spending' },
  // Not built yet: add them when the page exists.
  // { href: '/catalogue/', label: 'Benefits catalogue' },
  // { href: '/spending/', label: 'Spending' },
  // { href: '/payroll/', label: 'Payroll' },
];

(function addShell() {
  const style = document.createElement('link');
  style.rel = 'stylesheet';
  style.href = '/shell.css';
  document.head.append(style);

  const nav = document.createElement('nav');
  nav.className = 'fp-shell';
  nav.setAttribute('aria-label', 'FlexPay modules');
  const list = document.createElement('div');
  list.className = 'fp-shell-links';

  // "/plans/index.html" and "/plans/" are the same page.
  const here = location.pathname.replace(/index\.html$/, '');
  for (const page of PAGES) {
    const link = document.createElement('a');
    link.href = page.href;
    link.textContent = page.label;
    if (here === page.href) link.setAttribute('aria-current', 'page');
    list.append(link);
  }
  nav.append(list);

  const header = document.querySelector('body > header');
  if (header) header.after(nav);
  else document.body.prepend(nav);
})();
