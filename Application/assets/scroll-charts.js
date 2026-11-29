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

  const observe = (root) => {
    if (!root.isConnected || watched.has(root)) return;
    watched.add(root);
    if (reducedMotion.matches) root.classList.add("is-inview");
    else visibility.observe(root);
  };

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
