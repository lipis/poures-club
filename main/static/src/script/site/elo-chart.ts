// Elo line chart shared by /progress/ and the player page.
//
// Ratings only change on days a player plays, so every line is a step line.
// Hover (or touch and drag on phones) shows a crosshair, a rounded marker on
// every line and a tooltip with each player's Elo that day and the change if
// they played. Markers are rounded rectangles, never circles.
//
// window.EloChart(root, options) where root holds an <svg> and a .chart-tip:
//   players  [{username, name, color, me, active, points: [[iso, elo], ...]}]
//   today    'YYYY-MM-DD'
//   months   short month names in the page language
//   range    days to show, 0 for everything
//   labels   draw names at the line ends (when there is room)
// Returns {setRange(days), setPlayers(players), render()}.
import {pageSignal} from '../common/page';

export interface ChartPlayer {
  username: string;
  name: string;
  color: string;
  me?: boolean;
  active?: boolean;
  elo?: number;
  points: [string, number][];
  series?: {t: number; elo: number}[];
}
type Player = ChartPlayer & {series: {t: number; elo: number}[]};

export interface ChartOptions {
  players: ChartPlayer[];
  today: string;
  months: string[];
  range?: number;
  labels?: boolean;
}

interface Geo {
  x: (t: number) => number;
  y: (v: number) => number;
  m: {top: number; right: number; bottom: number; left: number};
  w: number;
  h: number;
  tMin: number;
  tMax: number;
  W: number;
  compact: boolean;
  cross?: SVGElement;
  marks?: SVGElement;
  pill?: SVGElement;
  pillBox?: SVGElement;
  pillText?: SVGTextElement;
}

export function EloChart(root: HTMLElement, options: ChartOptions) {
  const NS = 'http://www.w3.org/2000/svg';
  const DAY = 86400000;
  const lang = document.documentElement.lang || 'el';
  const NUM = new Intl.NumberFormat(lang, {maximumFractionDigits: 0});
  const DIFF = new Intl.NumberFormat(lang, {
    maximumFractionDigits: 1,
    minimumFractionDigits: 1,
    signDisplay: 'exceptZero',
  });
  const svg = root.querySelector('svg') as SVGSVGElement;
  const tip = root.querySelector('.chart-tip') as HTMLElement;
  const months = options.months;
  const today = Date.parse(options.today);
  let range = options.range || 0;
  let players: Player[] = [];
  let geo: Geo | null = null;
  let pinned = false;
  let highlight: string | null = null;

  function prepare(list: ChartPlayer[]): void {
    players = list.map((p) => {
      p.series =
        p.series || p.points.map((pt) => ({t: Date.parse(pt[0]), elo: pt[1]}));
      return p as Player;
    });
  }

  function el(
    name: string,
    attrs: Record<string, string | number | undefined>,
    parent?: Element,
  ): SVGElement {
    const node = document.createElementNS(NS, name) as SVGElement;
    Object.keys(attrs).forEach((k) => node.setAttribute(k, String(attrs[k])));
    if (parent) parent.appendChild(node);
    return node;
  }

  // Elo at the end of day t and, if the player played that day, the change.
  function eloAt(p: Player, t: number) {
    let value: number | null = null;
    let before: number | null = null;
    let played = false;
    for (let i = 0; i < p.series.length && p.series[i].t <= t; i++) {
      before = value;
      value = p.series[i].elo;
      played = p.series[i].t === t;
    }
    return {
      value: value,
      diff: played && before !== null && value !== null ? value - before : null,
      played: played,
    };
  }

  function niceStep(span: number, count: number): number {
    const raw = span / Math.max(1, count);
    const mag = 10 ** Math.floor(Math.log10(raw));
    const steps = [1, 2, 2.5, 5, 10];
    for (let i = 0; i < steps.length; i++)
      if (raw <= steps[i] * mag) return steps[i] * mag;
    return 10 * mag;
  }

  function fmtDate(t: number): string {
    const d = new Date(t);
    return `${d.getUTCDate()} ${months[d.getUTCMonth()]} ${d.getUTCFullYear()}`;
  }

  function render() {
    while (svg.firstChild) svg.removeChild(svg.firstChild);
    hideTip();
    const W = svg.clientWidth;
    const H = svg.clientHeight;
    const compact = W < 560;
    const labels = options.labels && !compact;
    const tMax = today;
    const firsts = players
      .filter((p) => p.series.length)
      .map((p) => p.series[0].t);
    const tMin = range
      ? tMax - range * DAY
      : Math.min.apply(null, firsts.length ? firsts : [tMax - 365 * DAY]);

    // End labels: measure the longest one so it never gets cut off.
    let right = compact ? 10 : 16;
    if (labels) {
      const probe = el('text', {class: 'chart-end'}, svg);
      players.forEach((p) => {
        probe.textContent = `${p.name} ${NUM.format(p.elo ?? 0)}`;
        const text = probe as SVGTextElement;
        right = Math.max(right, text.getComputedTextLength() + 18);
      });
      svg.removeChild(probe);
    }
    const m = {top: 14, right: right, bottom: 30, left: compact ? 40 : 48};
    const w = W - m.left - m.right;
    const h = H - m.top - m.bottom;

    let lo = Infinity;
    let hi = -Infinity;
    players.forEach((p) => {
      const start = eloAt(p, tMin).value;
      if (start !== null) {
        lo = Math.min(lo, start);
        hi = Math.max(hi, start);
      }
      p.series.forEach((pt) => {
        if (pt.t >= tMin) {
          lo = Math.min(lo, pt.elo);
          hi = Math.max(hi, pt.elo);
        }
      });
    });
    if (!Number.isFinite(lo)) {
      lo = 1400;
      hi = 1600;
    }
    const pad = Math.max(12, (hi - lo) * 0.08);
    lo -= pad;
    hi += pad;
    const x = (t: number): number => m.left + ((t - tMin) / (tMax - tMin)) * w;
    const y = (v: number): number => m.top + ((hi - v) / (hi - lo)) * h;
    geo = {
      x: x,
      y: y,
      m: m,
      w: w,
      h: h,
      tMin: tMin,
      tMax: tMax,
      W: W,
      compact: compact,
    };

    // Phones: the tooltip sits under the chart instead of covering it.
    tip.classList.toggle('is-docked', compact);
    if (compact && tip.parentNode === root)
      root.parentNode?.insertBefore(tip, root.nextSibling);
    if (!compact && tip.parentNode !== root) root.appendChild(tip);

    const defs = el('defs', {}, svg);

    // Horizontal grid with Elo labels.
    const grid = el('g', {class: 'chart-grid'}, svg);
    const step = niceStep(hi - lo, Math.max(3, Math.round(h / 44)));
    for (let v = Math.ceil(lo / step) * step; v <= hi; v += step) {
      el('line', {x1: m.left, x2: m.left + w, y1: y(v), y2: y(v)}, grid);
      el(
        'text',
        {x: m.left - 8, y: y(v) + 4, 'text-anchor': 'end'},
        grid,
      ).textContent = NUM.format(v);
    }
    el(
      'line',
      {
        class: 'chart-base',
        x1: m.left,
        x2: m.left + w,
        y1: m.top + h,
        y2: m.top + h,
      },
      svg,
    );

    // Months (or years) on the x axis, as many as fit without touching.
    const axis = el('g', {class: 'chart-axis'}, svg);
    const pxPerMonth = w / ((tMax - tMin) / DAY / 30.44);
    const every =
      [1, 2, 3, 6, 12, 24].find((n) => n * pxPerMonth >= (compact ? 46 : 64)) ||
      24;
    let d = new Date(tMin);
    d = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 1));
    while (d.getTime() <= tMax) {
      const month = d.getUTCMonth();
      if ((d.getUTCFullYear() * 12 + month) % every === 0) {
        const tx = x(d.getTime());
        el(
          'line',
          {
            class: 'chart-tick',
            x1: tx,
            x2: tx,
            y1: m.top + h,
            y2: m.top + h + 5,
          },
          axis,
        );
        let text = months[month];
        if (every >= 12) text = String(d.getUTCFullYear());
        else if (month === 0)
          text = `${months[0]} ${String(d.getUTCFullYear()).slice(-2)}`;
        el(
          'text',
          {x: tx, y: m.top + h + 20, 'text-anchor': 'middle'},
          axis,
        ).textContent = text;
      }
      d = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 1));
    }

    // Lines: inactive first, then the rest, the emphasised player on top.
    const order = (p: Player): number =>
      p.active === false ? 0 : p.me ? 2 : 1;
    const lines = el('g', {class: 'chart-lines'}, svg);
    const ends: {p: Player; x: number; y: number}[] = [];
    players
      .slice()
      .sort((a, b) => order(a) - order(b))
      .forEach((p) => {
        const pts: [number, number][] = [];
        const start = eloAt(p, tMin).value;
        if (start !== null) pts.push([tMin, start]);
        p.series.forEach((pt) => {
          if (pt.t > tMin) pts.push([pt.t, pt.elo]);
        });
        if (!pts.length) return;
        const end = p.active === false ? pts[pts.length - 1][0] : tMax;
        if (end <= tMin) return; // stopped playing before this range
        let path = `M${x(pts[0][0]).toFixed(1)},${y(pts[0][1]).toFixed(1)}`;
        for (let i = 1; i < pts.length; i++)
          path += `H${x(pts[i][0]).toFixed(1)}V${y(pts[i][1]).toFixed(1)}`;
        path += `H${x(end).toFixed(1)}`;
        const group = el(
          'g',
          {
            class:
              'chart-series' +
              (p.me ? ' is-me' : '') +
              (p.active === false ? ' is-inactive' : ''),
            'data-player': p.username,
          },
          lines,
        );
        if (p.me) {
          const id = `chart-fill-${p.username.replace(/[^a-z0-9]/gi, '')}`;
          const gradient = el(
            'linearGradient',
            {id: id, x1: 0, x2: 0, y1: 0, y2: 1},
            defs,
          );
          el(
            'stop',
            {offset: '0%', 'stop-color': p.color, 'stop-opacity': 0.1},
            gradient,
          );
          el(
            'stop',
            {offset: '100%', 'stop-color': p.color, 'stop-opacity': 0},
            gradient,
          );
          el(
            'path',
            {
              class: 'chart-area',
              d: `${path}V${m.top + h}H${x(pts[0][0]).toFixed(1)}Z`,
              fill: `url(#${id})`,
            },
            group,
          );
        }
        el('path', {class: 'chart-line', d: path, stroke: p.color}, group);
        const lastY = y(pts[pts.length - 1][1]);
        el(
          'rect',
          {
            class: 'chart-mark',
            x: x(end) - 4.5,
            y: lastY - 4.5,
            width: 9,
            height: 9,
            rx: 2.5,
            fill: p.color,
          },
          group,
        );
        ends.push({p: p, x: x(end) + 10, y: lastY});
      });

    // Names at the line ends, nudged apart so they never overlap.
    if (labels) {
      ends.sort((a, b) => a.y - b.y);
      for (let pass = 0; pass < 30; pass++) {
        for (let i = 1; i < ends.length; i++) {
          const gap = ends[i].y - ends[i - 1].y;
          if (gap < 16) {
            ends[i].y += (16 - gap) / 2;
            ends[i - 1].y -= (16 - gap) / 2;
          }
        }
      }
      ends.forEach((e) => {
        const text = el(
          'text',
          {
            class:
              'chart-end' +
              (e.p.me ? ' is-me' : '') +
              (e.p.active === false ? ' is-inactive' : ''),
            x: e.x,
            y: e.y + 4,
            'data-player': e.p.username,
          },
          svg,
        );
        const name = el('tspan', {}, text);
        name.textContent = `${e.p.name} `;
        const value = el('tspan', {class: 'chart-end-value'}, text);
        value.textContent = NUM.format(eloAt(e.p, tMax).value ?? 0);
      });
    }

    // Hover layer: crosshair, a date pill on the axis and the markers.
    geo.cross = el(
      'line',
      {class: 'chart-cross', y1: m.top, y2: m.top + h, visibility: 'hidden'},
      svg,
    );
    geo.marks = el('g', {}, svg);
    geo.pill = el('g', {class: 'chart-pill', visibility: 'hidden'}, svg);
    geo.pillBox = el('rect', {y: m.top + h + 6, height: 20, rx: 6}, geo.pill);
    geo.pillText = el(
      'text',
      {y: m.top + h + 20, 'text-anchor': 'middle'},
      geo.pill,
    ) as SVGTextElement;
    const hit = el(
      'rect',
      {
        class: 'chart-hit',
        x: m.left,
        y: 0,
        width: w,
        height: m.top + h,
        fill: 'transparent',
      },
      svg,
    );
    hit.addEventListener('pointermove', (e: PointerEvent) => {
      if (e.pointerType === 'mouse' || pinned) show(e);
    });
    hit.addEventListener('pointerdown', (e: PointerEvent) => {
      pinned = e.pointerType !== 'mouse';
      show(e);
    });
    hit.addEventListener('pointerleave', (e: PointerEvent) => {
      if (e.pointerType === 'mouse') hideTip();
    });
    applyHighlight();
  }

  function show(e: PointerEvent): void {
    const g = geo as Required<Geo>;
    const box = svg.getBoundingClientRect();
    const px = Math.max(
      g.m.left,
      Math.min(g.m.left + g.w, e.clientX - box.left),
    );
    const py = e.clientY - box.top;
    const t = Math.min(
      g.tMax,
      Math.floor((g.tMin + ((px - g.m.left) / g.w) * (g.tMax - g.tMin)) / DAY) *
        DAY,
    );
    const cx = g.x(t);
    g.cross.setAttribute('x1', String(cx));
    g.cross.setAttribute('x2', String(cx));
    g.cross.setAttribute('visibility', 'visible');

    g.pillText.textContent = fmtDate(t);
    const pw = g.pillText.getComputedTextLength() + 16;
    const pillX = Math.max(
      g.m.left - 20,
      Math.min(g.m.left + g.w + 20 - pw, cx - pw / 2),
    );
    g.pillBox.setAttribute('x', String(pillX));
    g.pillBox.setAttribute('width', String(pw));
    g.pillText.setAttribute('x', String(pillX + pw / 2));
    g.pill.setAttribute('visibility', 'visible');

    while (g.marks.firstChild) g.marks.removeChild(g.marks.firstChild);
    const rows: {
      p: Player;
      at: {value: number; diff: number | null; played: boolean};
    }[] = [];
    let nearest: string | null = null;
    let nearestDist = Infinity;
    players.forEach((p) => {
      if (
        !p.series.length ||
        (p.active === false && t > p.series[p.series.length - 1].t)
      )
        return;
      const at = eloAt(p, t);
      if (at.value === null) return;
      rows.push({p: p, at: {...at, value: at.value}});
      const dist = Math.abs(g.y(at.value) - py);
      if (dist < nearestDist) {
        nearestDist = dist;
        nearest = p.username;
      }
    });
    highlight = nearestDist < 22 ? nearest : null;
    rows.forEach((r) => {
      const size = r.at.played ? 11 : 8;
      el(
        'rect',
        {
          class: `chart-mark${r.at.played ? ' is-played' : ''}`,
          x: cx - size / 2,
          y: g.y(r.at.value) - size / 2,
          width: size,
          height: size,
          rx: r.at.played ? 3 : 2,
          fill: r.p.color,
          'data-player': r.p.username,
        },
        g.marks,
      );
    });
    applyHighlight();

    rows.sort((a, b) => b.at.value - a.at.value);
    tip.innerHTML = '';
    const head = document.createElement('div');
    head.className = 'chart-tip-date';
    head.textContent = fmtDate(t);
    tip.appendChild(head);
    rows.forEach((r) => {
      const row = document.createElement('div');
      row.className =
        'chart-tip-row' +
        (r.p.me ? ' is-me' : '') +
        (r.p.username === highlight ? ' is-hot' : '');
      const sw = document.createElement('i');
      sw.style.background = r.p.color;
      const name = document.createElement('span');
      name.className = 'chart-tip-name';
      name.textContent = r.p.name;
      const value = document.createElement('b');
      value.textContent = NUM.format(r.at.value);
      const diff = document.createElement('span');
      diff.className = 'chart-tip-diff';
      if (r.at.diff !== null && Math.abs(r.at.diff) >= 0.05) {
        diff.textContent = DIFF.format(r.at.diff);
        diff.classList.add(r.at.diff > 0 ? 'is-up' : 'is-down');
      }
      row.append(sw, name, diff, value);
      tip.appendChild(row);
    });
    tip.classList.toggle('is-visible', rows.length > 0);

    if (g.compact) return;
    // Beside the crosshair, on whichever side has room; near the top.
    const tw = tip.offsetWidth;
    let left = cx + 14;
    if (left + tw > g.W) left = cx - tw - 14;
    if (left < 0) left = Math.max(0, Math.min(g.W - tw, cx - tw / 2));
    tip.style.left = `${left}px`;
    tip.style.top = `${g.m.top}px`;
  }

  function hideTip() {
    pinned = false;
    highlight = null;
    tip.classList.remove('is-visible');
    if (geo?.cross && geo.pill && geo.marks) {
      geo.cross.setAttribute('visibility', 'hidden');
      geo.pill.setAttribute('visibility', 'hidden');
      const marks = geo.marks;
      while (marks.firstChild) marks.removeChild(marks.firstChild);
    }
    applyHighlight();
  }

  function applyHighlight() {
    svg.classList.toggle('has-hot', !!highlight);
    svg.querySelectorAll('[data-player]').forEach((node) => {
      node.classList.toggle(
        'is-hot',
        node.getAttribute('data-player') === highlight,
      );
    });
  }

  // A tap outside the chart closes the pinned tooltip on phones.
  document.addEventListener(
    'pointerdown',
    (e) => {
      const target = e.target as Node | null;
      if (pinned && !svg.contains(target) && !tip.contains(target)) hideTip();
    },
    {signal: pageSignal()},
  );
  let timer: number | undefined;
  window.addEventListener(
    'resize',
    () => {
      clearTimeout(timer);
      timer = window.setTimeout(render, 100);
    },
    {signal: pageSignal()},
  );

  prepare(options.players);
  render();
  return {
    render: render,
    setRange: (days: number): void => {
      range = days;
      render();
    },
    setPlayers: (list: ChartPlayer[]): void => {
      prepare(list);
      render();
    },
    highlight: (username: string | null): void => {
      highlight = username;
      applyHighlight();
    },
  };
}

// Segmented controls (.seg): one pressed button at a time. The choice is
// remembered per control in localStorage when it has data-remember.
export function initSeg(
  seg: HTMLElement,
  onChange: (value: string | null) => void,
): string | null {
  const key = seg.getAttribute('data-remember');
  const buttons = Array.from(seg.querySelectorAll('button'));
  function select(button: HTMLButtonElement, silent = false): void {
    buttons.forEach((b) => {
      b.classList.toggle('is-active', b === button);
      b.setAttribute('aria-pressed', b === button ? 'true' : 'false');
    });
    if (key) {
      try {
        localStorage.setItem(key, button.getAttribute('data-value') || '');
      } catch (_e) {
        /* private mode */
      }
    }
    if (!silent) onChange(button.getAttribute('data-value'));
  }
  buttons.forEach((b) => b.addEventListener('click', () => select(b)));
  let saved: string | null = null;
  try {
    saved = key && localStorage.getItem(key);
  } catch (_e) {
    /* private mode */
  }
  const initial =
    buttons.find((b) => b.getAttribute('data-value') === saved) ||
    buttons.find((b) => b.classList.contains('is-active')) ||
    buttons[0];
  select(initial, true);
  return initial.getAttribute('data-value');
}
