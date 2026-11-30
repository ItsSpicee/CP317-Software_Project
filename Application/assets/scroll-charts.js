/*
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      scroll-charts.js
Purpose:     Reveal home-page charts as they enter the viewport.

Description:
    Uses visibility observation to trigger chart presentation and respects the
    reduced-motion preference.

Contributors:
    Zulqarnain Ali
    Fatima Afzal
    Dezirae Asante
    Toshani Settivari
    Bassil Obeidi

===============================================================================
*/

(() => {
  const SELECTOR = ".ns-home-charts";
  const watched = new WeakSet();
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

  // Visibility callbacks run after layout; no forced geometry reads are needed.
  const visibility = new IntersectionObserver(
    (entries) => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        visibility.unobserve(entry.target);
        requestAnimationFrame(() => {
          if (entry.target.isConnected) entry.target.classList.add("is-inview");
        });
      }
    },
    { threshold: 0.25, rootMargin: "0px 0px -5% 0px" },
  );

  /**
   * Reveal a connected chart immediately or observe it until it enters view.
   * @param {Element} root - Chart container to register once.
   * @returns {void}
   */
  const observe = (root) => {
    if (!root.isConnected || watched.has(root)) return;
    watched.add(root);
    if (reducedMotion.matches) root.classList.add("is-inview");
    else visibility.observe(root);
  };

  /**
   * Visit matching chart containers on a node and within its descendants.
   * @param {Node} node - Added or removed DOM node to inspect.
   * @param {function(Element): void} visit - Action applied to each chart.
   * @returns {void}
   */
  const visitCharts = (node, visit) => {
    if (!(node instanceof Element)) return;
    if (node.matches(SELECTOR)) visit(node);
    if (node.children.length) node.querySelectorAll(SELECTOR).forEach(visit);
  };

  document.querySelectorAll(SELECTOR).forEach(observe);
  new MutationObserver((records) => {
    for (const record of records) {
      for (const node of record.removedNodes) {
        visitCharts(node, (root) => {
          if (root.isConnected) return;
          visibility.unobserve(root);
          watched.delete(root);
        });
      }
    }
    for (const record of records) {
      for (const node of record.addedNodes) visitCharts(node, observe);
    }
  }).observe(document.documentElement, { childList: true, subtree: true });
})();
