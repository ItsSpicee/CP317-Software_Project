/*
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      test_target_reveal.cjs
Purpose:     Test the animated calorie target reveal.

Description:
    Exercises counting, target updates, reduced motion, invalid values, and
    cleanup using controlled animation frames and DOM mutations.

Contributors:
    Zulqarnain Ali
    Fatima Afzal
    Dezirae Asante
    Toshani Settivari
    Bassil Obeidi

===============================================================================
*/
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

// Run the reveal script with controlled animation frames and DOM mutations.
function mount(value = "2,400", reduced = false) {
  let time = 0;
  let id = 0;
  let mutate;
  let preferenceChanged;
  let scans = 0;
  const frames = new Map();
  class Element {
    constructor(value = null) {
      this.dataset = value == null ? {} : { countTarget: value };
      this.children = value == null ? [] : [{}];
      this.isConnected = true;
      this.output = { textContent: "" };
      const classes = new Set();
      this.classList = { add: (name) => classes.add(name), remove: (name) => classes.delete(name), contains: (name) => classes.has(name) };
    }
    matches() { return this.dataset.countTarget != null; }
    querySelector() { return this.output; }
    querySelectorAll() { return []; }
  }
  const root = new Element(value);
  const motion = { matches: reduced, addEventListener: (_name, callback) => { preferenceChanged = callback; } };
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, "../../assets/target-reveal.js"), "utf8"), {
    Element, Intl,
    window: { matchMedia: () => motion },
    performance: { now: () => time },
    requestAnimationFrame: (callback) => { frames.set(++id, callback); return id; },
    cancelAnimationFrame: (key) => frames.delete(key),
    document: { documentElement: {}, querySelectorAll: () => { scans++; return [root]; } },
    MutationObserver: class { constructor(callback) { mutate = callback; } observe() {} },
  });
  return { root, frames, Element,
    step: (timestamp) => {
      time = timestamp;
      const pending = [...frames.values()];
      frames.clear();
      pending.forEach((callback) => callback(time));
    },
    update: (value) => { root.dataset.countTarget = value; mutate([{ type: "attributes", target: root }]); },
    remove: () => { root.isConnected = false; mutate([{ type: "childList", addedNodes: [], removedNodes: [root] }]); },
    reduce: () => { motion.matches = true; preferenceChanged(); },
    unrelated: () => mutate([{ type: "childList", addedNodes: [new Element()], removedNodes: [] }]),
    scans: () => scans,
  };
}

test("calories tick upward without overshooting and finish on the exact formatted target", () => {
  const app = mount();
  let previous = 0;
  for (let now = 0; now <= 1400; now += 100) {
    app.step(now);
    const current = Number(app.root.output.textContent.replace(/,/g, ""));
    assert.ok(current >= previous && current <= 2400);
    previous = current;
  }
  assert.equal(app.root.output.textContent, "2,400");
  assert.equal(app.frames.size, 0);
});

test("a changed target cancels the old animation and finishes with the new number", () => {
  const app = mount();
  app.step(400);
  app.update("1,800");
  assert.equal(app.frames.size, 1);
  app.step(1800);
  assert.equal(app.root.output.textContent, "1,800");
});

test("reduced motion shows the final number immediately, including during a running animation", () => {
  const immediate = mount("2,100", true);
  assert.equal(immediate.root.output.textContent, "2,100");
  assert.equal(immediate.frames.size, 0);
  const running = mount();
  running.step(300);
  running.reduce();
  assert.equal(running.root.output.textContent, "2,400");
  assert.equal(running.frames.size, 0);
});

test("zero targets, removal, and unrelated updates create no extra work", () => {
  const zero = mount("0");
  assert.equal(zero.root.output.textContent, "0");
  assert.equal(zero.frames.size, 0);
  const app = mount();
  for (let i = 0; i < 100; i++) app.unrelated();
  assert.equal(app.scans(), 1);
  app.remove();
  assert.equal(app.frames.size, 0);
});

test("invalid values leave the real fallback text visible", () => {
  const app = mount("invalid");
  assert.equal(app.root.classList.contains("is-counted"), false);
  assert.equal(app.frames.size, 0);
});
