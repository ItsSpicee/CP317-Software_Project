/*
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      test_security_stream.cjs
Purpose:     Test the illustrative security animation streams.

Description:
    Exercises the stream content, positioning, and direction during locking,
    unlocking, and reset in a simulated browser environment.

Contributors:
    Zulqarnain Ali
    Fatima Afzal
    Dezirae Asante
    Toshani Settivari
    Bassil Obeidi

===============================================================================
*/
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');

test('locking and unlocking show opposite streams without reading saved data', () => {
  const container = { dataset: { action: 'lock' } };
  const stream = (side) => ({ dataset: { streamSide: side }, items: [],
    closest: () => container, getBoundingClientRect: () => ({ width: 280 }),
    appendChild(item) { this.items.push(item); } });
  const incoming = stream('in');
  const outgoing = stream('out');
  const ticks = [];
  const document = {
    documentElement: {}, querySelectorAll: () => [incoming, outgoing],
    createElement: () => ({ style: {}, addEventListener() {}, getBoundingClientRect: () => ({ width: 84 }) }),
  };
  const window = { matchMedia: () => ({ matches: false, addEventListener() {} }) };
  class MutationObserver { observe() {} }
  const source = fs.readFileSync(path.join(__dirname, '../../assets/security-stream.js'), 'utf8');
  vm.runInNewContext(source, { document, window, MutationObserver,
    setTimeout: (callback, delay) => { ticks.push({ callback, delay }); return ticks.length; }, clearTimeout() {} });

  assert.match(incoming.items[0].textContent, /^[A-Za-z]+ (?:[5-9]\d|[1-4]\d\d|500)g$/);
  assert.match(outgoing.items[0].textContent, /^[0-9A-F]{4}(?: [0-9A-F]{4}){2}$/);
  assert.ok(parseFloat(incoming.items[0].style.animationDelay) < 0);
  assert.equal(outgoing.items[0].style.animationDelay, undefined);
  assert.equal(incoming.items.length, 4);
  const rightEdges = incoming.items.map((item) => -parseFloat(item.style.animationDelay) * 175);
  assert.equal(rightEdges[0], 272);
  for (let i = 1; i < rightEdges.length; i++) {
    assert.ok(Math.abs(rightEdges[i - 1] - 84 - rightEdges[i] - 6) < 0.001);
  }
  assert.ok(Math.abs(ticks[0].delay / 1000 * 175 - (84 + 6 - rightEdges.at(-1))) < 0.001);
  container.dataset.action = 'unlock';
  ticks[0].callback();
  ticks[1].callback();
  assert.match(incoming.items.at(-1).textContent, /^[0-9A-F]{4}(?: [0-9A-F]{4}){2}$/);
  assert.match(outgoing.items[1].textContent, /^[A-Za-z]+ (?:[5-9]\d|[1-4]\d\d|500)g$/);
  container.dataset.action = 'reset';
  ticks[2].callback();
  ticks[3].callback();
  assert.equal(incoming.items.length, 5);
  assert.equal(outgoing.items.length, 2);
});
