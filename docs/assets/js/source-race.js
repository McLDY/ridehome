/**
 * Source Trends chart on the homepage.
 * Draws a line per source from the data table in _includes/source-race.html.
 * Click a source in the legend to highlight it; hover, tap or use the arrow
 * keys to read a point.
 */
(function() {
  'use strict';

  const SVG_NS = 'http://www.w3.org/2000/svg';
  const HEIGHT = 380;
  const MARGIN = { top: 16, right: 18, bottom: 44, left: 40 };

  const section = document.getElementById('source-race');
  if (!section) return;
  const details = section.querySelector('.race-data');
  const { months, series } = readTable(details.querySelector('table'));
  const highest = Math.max(1, ...series.flatMap(s => s.counts));

  let selected = null; // Index of the highlighted source
  let active = null;   // The point being read: { source, month }
  let x, y;            // Scales, set by draw()

  // ── Page elements ─────────────────────────────────────────────────────────
  const legend = element('div', 'race-legend');
  legend.setAttribute('role', 'group');
  legend.setAttribute('aria-label', 'Highlight a source');
  const buttons = series.map((s, i) => {
    const button = element('button', seriesClass(i));
    button.type = 'button';
    button.textContent = `${s.name} (${s.total.toLocaleString()})`;
    button.setAttribute('aria-pressed', 'false');
    button.addEventListener('click', () => select(selected === i ? null : i));
    legend.append(button);
    return button;
  });

  const plot = element('div', 'race-plot');
  const svg = shape('svg', {
    height: HEIGHT, tabindex: 0, role: 'application',
    'aria-label': 'Line chart of links per month by source. Left and right arrows change the month, ' +
      'up and down change the source, Escape clears.',
  });
  const tooltip = element('div', 'race-tooltip');
  tooltip.setAttribute('role', 'status');
  tooltip.hidden = true;
  plot.append(svg, tooltip);

  const hint = element('p', 'status-updated');
  hint.textContent = 'Pick a source to highlight it. Hover over or tap a dot to see its count.';
  details.before(hint, legend, plot);
  details.open = false;

  // ── Events ────────────────────────────────────────────────────────────────
  svg.addEventListener('pointermove', readNearest);
  svg.addEventListener('pointerdown', readNearest);
  svg.addEventListener('pointerleave', event => {
    if (event.pointerType !== 'touch') read(null); // A tapped point stays readable
  });
  svg.addEventListener('blur', () => read(null));
  svg.addEventListener('keydown', moveByKey);
  section.addEventListener('keydown', event => {
    if (event.key === 'Escape') {
      read(null);
      select(null);
    }
  });
  new ResizeObserver(draw).observe(plot);

  // ── Behavior ──────────────────────────────────────────────────────────────
  function select(index) {
    selected = index;
    if (active && index !== null && active.source !== index) active = null;
    buttons.forEach((button, i) => button.setAttribute('aria-pressed', String(i === index)));
    section.classList.toggle('has-selection', index !== null);
    draw();
  }

  function readable() {
    return selected === null ? series.map((_, i) => i) : [selected];
  }

  function readNearest(event) {
    const box = svg.getBoundingClientRect();
    const px = event.clientX - box.left;
    const py = event.clientY - box.top;
    let best = null;
    let bestDistance = Infinity;
    for (const source of readable()) {
      series[source].counts.forEach((count, month) => {
        const distance = Math.hypot(x(month) - px, y(count) - py);
        if (distance < bestDistance) {
          bestDistance = distance;
          best = { source, month };
        }
      });
    }
    read(best);
  }

  function moveByKey(event) {
    const step = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[event.key];
    if (!step) return;
    event.preventDefault();
    if (!active) {
      read({ source: readable()[0], month: months.length - 1 });
      return;
    }
    // Up and down follow the lines as drawn; ties keep the legend's order
    const order = readable().sort((a, b) =>
      series[b].counts[active.month] - series[a].counts[active.month] || a - b);
    const position = clamp(order.indexOf(active.source) + step[1], order.length - 1);
    read({
      source: order[position],
      month: clamp(active.month + step[0], months.length - 1),
    });
  }

  /** Show the tooltip for a point, or hide it. */
  function read(point) {
    active = point;
    svg.querySelector('.race-marker')?.remove();
    tooltip.hidden = !point;
    if (!point) return;

    const count = series[point.source].counts[point.month];
    const left = x(point.month);
    const top = y(count);
    svg.append(shape('circle', { class: 'race-marker', cx: left, cy: top, r: 7 }));

    const heading = element('div');
    heading.textContent = months[point.month];
    // Sources with the same count share the dot, so name them all
    const rows = readable().filter(i => series[i].counts[point.month] === count)
      .sort((a, b) => (b === point.source) - (a === point.source))
      .map(i => {
        const row = element('div');
        const value = element('strong');
        value.textContent = `${count} ${count === 1 ? 'link' : 'links'}`;
        row.append(value, ` ${series[i].name}`);
        return row;
      });
    tooltip.replaceChildren(heading, ...rows);

    const gap = 14;
    const fitsRight = left + gap + tooltip.offsetWidth <= plot.clientWidth;
    tooltip.style.left = `${fitsRight ? left + gap : Math.max(0, left - gap - tooltip.offsetWidth)}px`;
    tooltip.style.top = `${clamp(top - tooltip.offsetHeight / 2, HEIGHT - tooltip.offsetHeight)}px`;
  }

  // ── Drawing ───────────────────────────────────────────────────────────────
  function draw() {
    const width = plot.clientWidth;
    if (!width) return;
    const right = width - MARGIN.right;
    const bottom = HEIGHT - MARGIN.bottom;
    const step = tickStep(highest);
    const top = Math.ceil(highest / step) * step;
    const monthWidth = (right - MARGIN.left) / Math.max(1, months.length - 1);
    x = month => MARGIN.left + month * monthWidth;
    y = count => bottom - (count / top) * (bottom - MARGIN.top);

    svg.setAttribute('viewBox', `0 0 ${width} ${HEIGHT}`);
    svg.replaceChildren();

    for (let value = 0; value <= top; value += step) {
      svg.append(
        shape('line', { class: 'race-grid', x1: MARGIN.left, x2: right, y1: y(value), y2: y(value) }),
        label(value, MARGIN.left - 8, y(value) + 4, 'end'));
    }

    // Months are labelled every 1, 2, 3 or 6 so that they never touch
    const every = [1, 2, 3, 6, 12].find(n => n * monthWidth >= 30) || 12;
    let yearShown = null;
    months.forEach((month, i) => {
      if (i % every) return;
      const [name, year] = month.split(' ');
      svg.append(label(name, x(i), bottom + 18, 'middle'));
      if (year !== yearShown) svg.append(label(year, x(i), bottom + 34, 'middle'));
      yearShown = year;
    });

    // Biggest sources on top, and the highlighted one above them all
    const order = series.map((_, i) => i).reverse().sort((a, b) => (a === selected) - (b === selected));
    for (const i of order) {
      const line = shape('g', { class: `race-line ${seriesClass(i)}${i === selected ? ' is-selected' : ''}` });
      line.append(shape('path', { d: 'M' + series[i].counts.map((count, m) => `${x(m)},${y(count)}`).join('L') }));
      series[i].counts.forEach((count, m) => line.append(shape('circle', { cx: x(m), cy: y(count), r: 4 })));
      svg.append(line);
    }
    read(active);
  }

  // ── Helpers ───────────────────────────────────────────────────────────────
  function readTable(table) {
    const names = [...table.tHead.rows[0].cells].slice(1).map(cell => cell.textContent);
    const rows = [...table.tBodies[0].rows];
    return {
      months: rows.map(row => row.cells[0].textContent),
      series: names.map((name, i) => {
        const counts = rows.map(row => Number(row.cells[i + 1].textContent));
        return { name, counts, total: counts.reduce((sum, count) => sum + count, 0) };
      }),
    };
  }

  function tickStep(max) {
    return [1, 2, 5, 10, 20, 25, 50, 100].find(step => max / step <= 7) || Math.ceil(max / 5);
  }

  function clamp(value, max) {
    return Math.min(Math.max(value, 0), max);
  }

  function seriesClass(index) {
    return `race-series-${index + 1}`;
  }

  function label(text, left, top, anchor) {
    const node = shape('text', { x: left, y: top, 'text-anchor': anchor });
    node.textContent = text;
    return node;
  }

  function element(tag, className = '') {
    const node = document.createElement(tag);
    node.className = className;
    return node;
  }

  function shape(tag, attributes) {
    const node = document.createElementNS(SVG_NS, tag);
    for (const [name, value] of Object.entries(attributes)) node.setAttribute(name, value);
    return node;
  }
})();
