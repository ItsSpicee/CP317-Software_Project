/*
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      test_navigation_loading.cjs
Purpose:     Test the sidebar loading indicator during navigation.

Description:
    Exercises destination changes, sidebar rebuilds, and page-load completion
    using a simulated browser environment.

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

test('the ring follows the latest destination across sidebar rebuilds', () => {
  const listeners = {};
  const location = { href: 'http://localhost/overview', origin: 'http://localhost', pathname: '/overview' };
  const makeLink = (route) => {
    const classes = new Set(['ns-sidebar-link']);
    const attributes = {};
    return {
      href: `http://localhost${route}`, target: '',
      classList: { contains: (name) => classes.has(name),
        toggle: (name, enabled) => enabled ? classes.add(name) : classes.delete(name) },
      setAttribute: (key, value) => { attributes[key] = value; },
      removeAttribute: (key) => { delete attributes[key]; },
      hasAttribute: (key) => key in attributes,
      closest() { return this; }, classes, attributes,
    };
  };
  let links = [makeLink('/profile'), makeLink('/meals')];
  let observer;
  const document = {
    documentElement: {}, querySelectorAll: () => links,
    addEventListener: (name, callback) => { listeners[name] = callback; },
  };
  const window = { addEventListener() {} };
  class MutationObserver {
    constructor(callback) { observer = callback; }
    observe() {}
  }
  const source = fs.readFileSync(path.join(__dirname, '../../assets/navigation-loading.js'), 'utf8');
  vm.runInNewContext(source, { document, window, location, MutationObserver, URL,
    setTimeout: () => 1, clearTimeout() {} });
  const click = (link) => listeners.click({ target: link, button: 0 });

  click(links[0]);
  assert.equal(links[0].classes.has('is-loading'), true);
  assert.equal(links[0].attributes['aria-busy'], 'true');
  click(links[1]);
  assert.equal(links[0].classes.has('is-loading'), false);
  links = [makeLink('/profile'), makeLink('/meals')];
  observer();
  assert.equal(links[1].classes.has('is-loading'), true);
  window.nutriNavigationReady('/profile');
  assert.equal(links[1].classes.has('is-loading'), true);
  location.pathname = '/meals';
  window.nutriNavigationReady('/meals');
  assert.equal(links[1].classes.has('is-loading'), false);
  assert.equal(links[1].attributes['aria-busy'], undefined);
});
