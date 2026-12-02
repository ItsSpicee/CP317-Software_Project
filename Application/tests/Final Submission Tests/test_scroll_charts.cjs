/*
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      test_scroll_charts.cjs
Purpose:     Test scroll-triggered chart animations.

Description:
    Exercises chart visibility, observer cleanup, reduced motion, and the work
    performed for unrelated DOM updates in a simulated browser environment.

Contributors:
    Zulqarnain Ali
    Fatima Afzal
    Dezirae Asante
    Toshani Settivari
    Bassil Obeidi

===============================================================================
*/
// Run with: node --test "tests/Final Submission Tests/test_scroll_charts.cjs"
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

// Run the chart script with controlled observers and animation frames.
function mount(reduced = false) {
  const stats = { scans: 0, geometryReads: 0, observers: 0 };
  class Element {
    constructor(chart = false, children = []) {
      this.chart = chart;
      this.children = children;
      this.isConnected = true;
      const classes = new Set();
      this.classList = {
        add: (name) => classes.add(name),
        remove: (name) => classes.delete(name),
        contains: (name) => classes.has(name),
      };
    }
    matches() { return this.chart; }
    querySelectorAll() {
      return this.children.flatMap((child) => [
        ...(child.chart ? [child] : []), ...child.querySelectorAll(),
      ]);
    }
    getBoundingClientRect() { stats.geometryReads++; return { top: 0, bottom: 300 }; }
    get offsetWidth() { stats.geometryReads++; return 500; }
  }
  const root = new Element(true);
  const observed = new Set();
  const frames = [];
  let intersect;
  let mutate;
  const context = {
    Element,
    window: { innerHeight: 800, matchMedia: () => ({ matches: reduced }) },
    document: { documentElement: {}, querySelectorAll: () => { stats.scans++; return [root]; } },
    requestAnimationFrame: (callback) => frames.push(callback),
    IntersectionObserver: class {
      constructor(callback) { stats.observers++; intersect = callback; }
      observe(node) { observed.add(node); }
      unobserve(node) { observed.delete(node); }
    },
    MutationObserver: class {
      constructor(callback) { mutate = callback; }
      observe() {}
    },
  };
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, "../../assets/scroll-charts.js"), "utf8"), context);
  return { root, Element, stats, observed,
    mutate: (addedNodes = [], removedNodes = []) => mutate([{ addedNodes, removedNodes }]),
    show: (target) => intersect([{ target, isIntersecting: true }]),
    flush: () => { while (frames.length) frames.shift()(); },
  };
}

test("100 unrelated DOM updates do not rescan the document or read layout", () => {
  const app = mount();
  for (let i = 0; i < 100; i++) app.mutate([new app.Element()]);
  assert.equal(app.stats.scans, 1);
  assert.equal(app.stats.geometryReads, 0);
});

test("new charts animate on visibility and share one observer", () => {
  const app = mount();
  const added = new app.Element(true);
  app.mutate([new app.Element(false, [added])]);
  assert.equal(app.stats.observers, 1);
  assert.equal(app.observed.size, 2);
  assert.equal(added.classList.contains("is-inview"), false);
  app.show(added);
  app.flush();
  assert.equal(added.classList.contains("is-inview"), true);
  assert.equal(app.observed.has(added), false);
});

test("unmounted charts are released and can be observed after remounting", () => {
  const app = mount();
  app.root.isConnected = false;
  app.mutate([], [app.root]);
  assert.equal(app.observed.size, 0);
  app.root.isConnected = true;
  app.mutate([app.root]);
  assert.equal(app.observed.has(app.root), true);
});

test("reduced motion displays charts without waiting for visibility", () => {
  const app = mount(true);
  assert.equal(app.root.classList.contains("is-inview"), true);
  assert.equal(app.observed.size, 0);
});
