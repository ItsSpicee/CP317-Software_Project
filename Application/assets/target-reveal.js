(() => {
  const SELECTOR = "[data-count-target]";
  const counters = new WeakMap();
  const active = new Set();
  const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const format = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });

  const cancel = (root) => {
    const counter = counters.get(root);
    if (counter?.frame != null) cancelAnimationFrame(counter.frame);
    active.delete(root);
  };

  const paint = (counter, value) => {
    counter.value = value;
    const text = format.format(value);
    if (counter.output.textContent !== text) counter.output.textContent = text;
  };

  const animate = (root) => {
    const raw = root.dataset.countTarget?.trim() ?? "";
    const output = root.querySelector(".ns-target-count-output");
    const previous = counters.get(root);
    if (!root.isConnected || !output || previous?.raw === raw) return;
    cancel(root);
    if (!/^\d[\d,]*$/.test(raw)) {
      counters.delete(root);
      root.classList.remove("is-counted");
      return;
    }
    const target = Number(raw.replace(/,/g, ""));
    if (!Number.isSafeInteger(target)) {
      counters.delete(root);
      root.classList.remove("is-counted");
      return;
    }
    const from = previous?.value ?? 0;
    const counter = { raw, output, target, value: from, frame: null };
    counters.set(root, counter);
    root.classList.add("is-counted");
    if (motion.matches || from === target) {
      paint(counter, target);
      return;
    }
    const start = performance.now();
    paint(counter, from);
    active.add(root);
    const tick = (now) => {
      if (!root.isConnected) { cancel(root); counters.delete(root); return; }
      const progress = Math.min(1, Math.max(0, (now - start) / 1250));
      const eased = 1 - (1 - progress) ** 3;
      paint(counter, Math.round(from + (target - from) * eased));
      if (progress < 1) counter.frame = requestAnimationFrame(tick);
      else { counter.frame = null; active.delete(root); }
    };
    counter.frame = requestAnimationFrame(tick);
  };

  const visit = (node, callback) => {
    if (!(node instanceof Element)) return;
    if (node.matches(SELECTOR)) callback(node);
    if (node.children.length) node.querySelectorAll(SELECTOR).forEach(callback);
  };

  document.querySelectorAll(SELECTOR).forEach(animate);
  new MutationObserver((records) => {
    for (const record of records) {
      if (record.type === "attributes") { animate(record.target); continue; }
      for (const node of record.removedNodes) visit(node, (root) => {
        if (!root.isConnected) { cancel(root); counters.delete(root); }
      });
      for (const node of record.addedNodes) visit(node, animate);
    }
  }).observe(document.documentElement, {
    childList: true, subtree: true, attributes: true, attributeFilter: ["data-count-target"],
  });

  motion.addEventListener?.("change", () => {
    if (!motion.matches) return;
    for (const root of [...active]) {
      cancel(root);
      const counter = counters.get(root);
      paint(counter, counter.target);
      counter.frame = null;
    }
  });
})();
