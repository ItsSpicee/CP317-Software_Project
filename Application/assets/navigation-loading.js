/*
===============================================================================
NutriSpoke | CP317 — Software Engineering
Module:      navigation-loading.js
Purpose:     Show navigation progress around the selected sidebar icon.
Contributors: Zulqarnain Ali, Fatima Afzal, Dezirae Asante,
              Toshani Settivari, Bassil Obeidi
===============================================================================
*/

(() => {
  let pendingPath = null;
  let fallback = null;

  function paint() {
    document.querySelectorAll('.ns-sidebar-link').forEach((link) => {
      const selected = pendingPath !== null && new URL(link.href, location.href).pathname === pendingPath;
      if (link.classList.contains('is-loading') !== selected) {
        link.classList.toggle('is-loading', selected);
      }
      if (selected) link.setAttribute('aria-busy', 'true');
      else link.removeAttribute('aria-busy');
    });
  }

  function clearPending() {
    clearTimeout(fallback);
    pendingPath = null;
    paint();
  }

  window.nutriNavigationReady = (path) => {
    if (pendingPath === path && location.pathname === path) clearPending();
  };

  document.addEventListener('click', (event) => {
    const link = event.target.closest?.('a.ns-sidebar-link');
    if (!link || event.defaultPrevented || event.button !== 0 || event.metaKey ||
        event.ctrlKey || event.shiftKey || event.altKey || link.target || link.hasAttribute('download')) return;
    const destination = new URL(link.href, location.href);
    if (destination.origin !== location.origin || destination.pathname === location.pathname) return;
    clearTimeout(fallback);
    pendingPath = destination.pathname;
    paint();
    // A disconnected server or interrupted navigation must not leave a permanent spinner.
    fallback = setTimeout(clearPending, 15000);
  }, true);

  window.addEventListener('popstate', clearPending);
  new MutationObserver(paint).observe(document.documentElement, {childList: true, subtree: true});
})();
