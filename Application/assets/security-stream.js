/*
===============================================================================
NutriSpoke | CP317 — Software Engineering
Module:      security-stream.js
Purpose:     Generate illustrative food and hexadecimal security streams.
Contributors: Zulqarnain Ali, Fatima Afzal, Dezirae Asante,
              Toshani Settivari, Bassil Obeidi
===============================================================================
*/

(() => {
  const foods = ['Oats', 'Rice', 'Apple', 'Salmon', 'Spinach', 'Tofu',
    'Lentils', 'Yogurt', 'Carrots', 'Chickpeas', 'Eggs', 'Broccoli',
    'Chicken', 'Banana', 'Quinoa', 'Almonds', 'Avocado', 'Tomato',
    'Potato', 'Turkey', 'Mushrooms', 'Blueberries', 'Cucumber', 'Beans',
    'Cheese', 'Peppers', 'Strawberries', 'Tuna', 'Kale', 'Peas'];
  const hexadecimal = '0123456789ABCDEF';
  const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
  const streams = new Map();
  const pixelsPerSecond = 175;
  const gapPixels = 6;

  function sampleFood() {
    return `${foods[Math.floor(Math.random() * foods.length)]} ${50 + Math.floor(Math.random() * 451)}g`;
  }

  function sampleHex() {
    return Array.from({ length: 12 }, (_, i) =>
      (i && i % 4 === 0 ? ' ' : '') + hexadecimal[Math.floor(Math.random() * 16)]).join('');
  }

  function spawn(stream, rightEdge = 0) {
    const container = stream.closest('.ns-lock-animation');
    const action = container?.dataset.action;
    if (!['lock', 'unlock', 'enable', 'disable'].includes(action)) return null;
    const opening = action === 'unlock' || action === 'disable';
    const isFood = (stream.dataset.streamSide === 'in') !== opening;
    const item = document.createElement('span');
    item.className = 'ns-data-token';
    item.textContent = isFood ? sampleFood() : sampleHex();
    item.addEventListener('animationend', () => item.remove(), { once: true });
    stream.appendChild(item);
    const itemWidth = item.getBoundingClientRect().width;
    const streamWidth = stream.getBoundingClientRect().width;
    const duration = (streamWidth + itemWidth) / pixelsPerSecond;
    item.style.animationDuration = `${duration}s`;
    if (rightEdge > 0) item.style.animationDelay = `${-rightEdge / pixelsPerSecond}s`;
    return { width: itemWidth, delay: (itemWidth + gapPixels) / pixelsPerSecond * 1000 };
  }

  function schedule(stream, initial = false) {
    if (!streams.has(stream)) return;
    let delay;
    if (initial && stream.dataset.streamSide === 'in') {
      // Seed the whole incoming lane, working backward from the lock. Each
      // token starts at the animation age matching its measured position.
      let rightEdge = stream.getBoundingClientRect().width - 8;
      while (rightEdge > 0) {
        const item = spawn(stream, rightEdge);
        if (!item) {
          streams.set(stream, setTimeout(() => schedule(stream, true), 250));
          return;
        }
        rightEdge -= item.width + gapPixels;
      }
      // Continue from the leftmost seeded token without a break in the row.
      delay = Math.max(0, -rightEdge / pixelsPerSecond * 1000);
    } else {
      delay = spawn(stream)?.delay ?? 250;
    }
    streams.set(stream, setTimeout(() => schedule(stream), delay));
  }

  function update() {
    const visible = new Set(motion.matches ? [] : document.querySelectorAll('.ns-data-stream'));
    for (const [stream, timer] of streams) {
      if (!visible.has(stream)) {
        clearTimeout(timer);
        streams.delete(stream);
      }
    }
    for (const stream of visible) {
      if (!streams.has(stream)) {
        streams.set(stream, null);
        schedule(stream, true);
      }
    }
  }

  new MutationObserver(update).observe(document.documentElement, { childList: true, subtree: true });
  motion.addEventListener('change', update);
  update();
})();
