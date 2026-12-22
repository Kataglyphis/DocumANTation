// A copy button on every code block. A console session copies its commands only, without prompts and output.
(() => {
  'use strict';
  // Missing on a plain-http host, where no browser lets a page write the clipboard.
  if (!navigator.clipboard) return;
  const icon = (path) => `<svg viewBox="0 0 16 16" width="16" height="16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${path}</svg>`;
  const COPY = icon('<rect x="5.5" y="5.5" width="8" height="8" rx="1.5"/><path d="M10.5 5.5V4A1.5 1.5 0 0 0 9 2.5H4A1.5 1.5 0 0 0 2.5 4v5A1.5 1.5 0 0 0 4 10.5h1.5"/>');
  const DONE = icon('<path d="M3 8.5l3.2 3L13 4.5"/>');

  const codeOf = (pre) => {
    const copy = pre.cloneNode(true);
    const session = copy.querySelector('.gp');
    copy.querySelectorAll('.linenos, .gp, .go').forEach((part) => part.remove());
    const text = copy.textContent;
    // Output leaves empty lines behind; code outside a session keeps its own.
    return (session ? text.replace(/\n{2,}/g, '\n') : text).trim();
  };

  for (const pre of document.querySelectorAll('div.highlight > pre')) {
    const button = document.createElement('button');
    const show = (copied) => {
      button.innerHTML = copied ? DONE : COPY;
      button.ariaLabel = copied ? 'Copied' : 'Copy this code';
      button.toggleAttribute('data-copied', copied);
    };
    button.type = 'button';
    button.className = 'kg-copy d-print-none';
    show(false);
    let timer;
    button.addEventListener('click', async () => {
      await navigator.clipboard.writeText(codeOf(pre));
      show(true);
      clearTimeout(timer);
      timer = setTimeout(show, 1600, false);
    });
    pre.parentElement.append(button);
  }
})();
