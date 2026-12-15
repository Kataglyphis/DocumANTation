// The family menu is a <details>: Escape, a click elsewhere and tabbing out of it close it.
(() => {
  'use strict';
  const menu = document.querySelector('.kg-family__switch');
  if (!menu) return;
  const close = (focusSummary) => {
    menu.open = false;
    if (focusSummary) menu.querySelector('summary').focus();
  };
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape' && menu.open) close(true);
  });
  document.addEventListener('click', (event) => {
    if (menu.open && !menu.contains(event.target)) close(false);
  });
  // A click inside moves focus to nothing (relatedTarget null); only Tab onto another element closes it.
  menu.addEventListener('focusout', (event) => {
    if (menu.open && event.relatedTarget && !menu.contains(event.relatedTarget)) close(false);
  });
})();
