// Switches between the tabs.
document.querySelectorAll('[data-tab]').forEach(b => b.addEventListener('click', () => {
  document.querySelectorAll('[data-tab]').forEach(t => { const on = t === b; t.setAttribute('aria-selected', String(on)); document.getElementById(t.dataset.tab).hidden = !on; });
  dash.setLink(b.dataset.tab);
}));
