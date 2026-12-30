// The table where a small one draws (family_draw.html), with a finger, with all of them
// at once, with a pen or a mouse. A drawing is a list of lines, [with what, how thick,
// [x, y, x, y…]], and on the page each is what family_room.svg() makes of it, so it looks
// the same on the fridge. Until it hangs there it is kept on this device, for when they
// leave the table and come back.
import {all} from '../common/dom';
import {visit} from '../common/nav';
import {pageSignal} from '../common/page';
import {savedNote} from '../common/saved';
import {calm} from './my-runs';

type Line = [tool: string, size: number, path: number[]];
// A line, and what it is on the page.
type Drawn = {line: Line; marks: SVGElement[]};

interface Table {
  side: number; // the paper is so many by so many
  widths: number[];
  stamps: number[];
  glows: [wider: number, faint: number][];
  rubber: string; // the colour of the paper
  full: [lines: number, points: number];
}

const SVG = 'http://www.w3.org/2000/svg';
const RUBBER = 'rubber';
const NEAR = 6; // of the paper: a finger that moves less than that is still
const SLACK = 1.8; // how far from the line a point may be, to be left out of it
const LONG = 500; // points: a line that is longer goes on as another one
const APART = 0.8; // of its size: from one stamp to the next, under the same finger
const OVER = 0.25; // of the paper: they can go that far over its edge
const HANGS_MS = 700; // as long as easel-hang

/** The points that are enough for the same line (Ramer, Douglas, Peucker). */
const fewer = (path: number[]): number[] => {
  const keep = new Set([0, path.length - 2]);
  const between = [[0, path.length - 2]];
  for (let pair = between.pop(); pair; pair = between.pop()) {
    const [from, to] = pair;
    const [x, y] = [path[from], path[from + 1]];
    const [dx, dy] = [path[to] - x, path[to + 1] - y];
    const long = Math.hypot(dx, dy);
    let far = SLACK;
    let at = 0;
    for (let n = from + 2; n < to; n += 2) {
      const [px, py] = [path[n] - x, path[n + 1] - y];
      const off = long
        ? Math.abs(px * dy - py * dx) / long
        : Math.hypot(px, py);
      if (off > far) [far, at] = [off, n];
    }
    if (!at) continue;
    keep.add(at);
    between.push([from, at], [at, to]);
  }
  return [...keep].sort((a, b) => a - b).flatMap((n) => [path[n], path[n + 1]]);
};

// Where the one that has just left the table is: on the fridge it comes in from above, and
// a card for the new year is in its envelope.
let hung = '';

export const initFamilyEasel = (): void => {
  if (hung) {
    const arrives = document.querySelector(hung);
    arrives?.classList.add('is-landing');
    hung = '';
  }
  const form = document.querySelector<HTMLFormElement>('[data-easel]');
  const sheet = form?.querySelector<HTMLElement>('.easel-sheet');
  const layer = sheet?.querySelector('g');
  if (!form || !sheet || !layer) return;
  const table: Table = JSON.parse(form.dataset.easel || '{}');
  const main = form.closest<HTMLElement>('.easel');
  const find = <T extends HTMLElement>(selector: string): T | null =>
    form.querySelector<T>(selector);
  const size = find('[data-size]');
  const undo = find<HTMLButtonElement>('[data-undo]');
  const clear = find<HTMLButtonElement>('[data-clear]');
  const hang = find<HTMLButtonElement>('.easel-hang');
  const say = savedNote(form);
  const signal = pageSignal();
  const {artist, card} = form.dataset;
  const draft = `${card ? `card-${card}` : 'drawing'}-${artist}`;

  const inks = new Map(
    all('[data-ink]', form).map((one) => [
      one.dataset.tool || '',
      one.dataset.ink || '',
    ]),
  );
  inks.set(RUBBER, table.rubber);

  // On the page ----------------------------------------------------------------
  const pathOf = ([, , path]: Line): string => {
    const [x, y, ...rest] = path;
    // Somebody only touched the paper: a dot.
    return `M${x} ${y}${rest.length ? `L${rest.join(' ')}` : 'h1'}`;
  };
  const mark = (name: string, values: Record<string, unknown>): SVGElement => {
    const one = document.createElementNS(SVG, name);
    for (const [key, value] of Object.entries(values)) {
      one.setAttribute(key, String(value));
    }
    return one;
  };
  const marksOf = (line: Line): SVGElement[] => {
    const [tool, thick, [x, y]] = line;
    const ink = inks.get(tool);
    if (!ink) {
      const stamp = {x, y, dy: '.35em', fill: '#000'};
      const text = mark('text', {...stamp, 'font-size': table.stamps[thick]});
      text.textContent = tool;
      return [text];
    }
    const around = tool === RUBBER ? [] : table.glows;
    return [...around, [0, 1]].map(([wider, faint]) =>
      mark('path', {
        d: pathOf(line),
        stroke: ink,
        'stroke-width': table.widths[thick] + wider,
        'stroke-opacity': faint,
      }),
    );
  };
  const redraw = ({line, marks}: Drawn): void => {
    for (const one of marks) one.setAttribute('d', pathOf(line));
  };

  // What they have done, a step for each touch and for each new sheet ----------
  let drawn: Drawn[] = [];
  const steps: (() => void)[] = []; // each takes itself back

  const isFull = (): boolean => {
    const points = drawn.reduce((sum, {line}) => sum + line[2].length / 2, 0);
    return drawn.length >= table.full[0] || points >= table.full[1];
  };
  const settle = (): void => {
    if (undo) undo.disabled = !steps.length;
    if (clear) clear.disabled = !drawn.length;
    if (hang) hang.disabled = !drawn.length;
    try {
      if (drawn.length) {
        localStorage.setItem(
          draft,
          JSON.stringify(drawn.map(({line}) => line)),
        );
      } else {
        localStorage.removeItem(draft);
      }
    } catch {
      // A private window: it is only on the page.
    }
  };
  const put = (line: Line): Drawn => {
    const one = {line, marks: marksOf(line)};
    drawn.push(one);
    layer.append(...one.marks);
    return one;
  };
  const takeBack = (some: Drawn[]): void => {
    for (const {marks} of some) for (const one of marks) one.remove();
    drawn = drawn.filter((one) => !some.includes(one));
  };
  try {
    const lines: Line[] = JSON.parse(localStorage.getItem(draft) || '[]');
    for (const line of lines) {
      const one = put(line);
      steps.push(() => takeBack([one]));
    }
  } catch {
    localStorage.removeItem(draft);
  }

  undo?.addEventListener('click', () => {
    steps.pop()?.();
    settle();
  });
  clear?.addEventListener('click', () => {
    const before = drawn;
    takeBack(before);
    steps.push(() => {
      drawn = before;
      layer.append(...before.flatMap(({marks}) => marks));
    });
    settle();
  });
  document.addEventListener(
    'keydown',
    (event) => {
      if (event.key !== 'z' || !(event.ctrlKey || event.metaKey)) return;
      event.preventDefault();
      undo?.click();
    },
    {signal},
  );

  // What is in their hand ------------------------------------------------------
  let tool = '';
  let thick = Number(size?.dataset.size);
  const take = (next: string): void => {
    tool = next;
    for (const one of all('[data-tool]', form)) {
      one.setAttribute('aria-pressed', String(one.dataset.tool === tool));
    }
    // The next line, as it will be.
    if (size && inks.has(tool) && tool !== RUBBER) {
      size.style.setProperty('--ink-now', inks.get(tool) || '');
    }
  };
  for (const one of all('[data-tool]', form)) {
    one.addEventListener('click', () => take(one.dataset.tool || ''));
  }
  size?.addEventListener('click', () => {
    thick = (thick + 1) % table.widths.length;
    size.dataset.size = String(thick);
  });
  const favourite = main?.dataset.hue || '';
  take(inks.has(favourite) ? favourite : 'blue');

  // Drawing --------------------------------------------------------------------
  type Touch = {step: Drawn[]; now: Drawn};
  const touches = new Map<number, Touch>();
  let hasPen = false; // then a hand that rests on the paper isn't drawing

  const placeOf = (event: PointerEvent): [number, number] => {
    const {left, top, width} = sheet.getBoundingClientRect();
    const at = (from: number): number =>
      Math.round(
        table.side * Math.max(-OVER, Math.min(from / width, 1 + OVER)),
      );
    return [at(event.clientX - left), at(event.clientY - top)];
  };
  // The rubber is a size bigger than what it takes out.
  const sizeNow = (): number =>
    tool === RUBBER ? Math.min(thick + 1, table.widths.length - 1) : thick;

  const goOn = (touch: Touch, event: PointerEvent): void => {
    const {line} = touch.now;
    const [, of, path] = line;
    const to = placeOf(event);
    const [x, y] = path.slice(-2);
    const far = Math.hypot(to[0] - x, to[1] - y);
    if (!inks.has(line[0])) {
      // A row of them, one after the other.
      if (far < table.stamps[of] * APART || isFull()) return;
      touch.now = put([line[0], of, to]);
      touch.step.push(touch.now);
      return;
    }
    if (far < NEAR) return;
    if (path.length < 2 * LONG) {
      path.push(...to);
    } else if (!isFull()) {
      touch.now = put([line[0], of, [x, y, ...to]]);
      touch.step.push(touch.now);
    }
  };

  sheet.addEventListener('pointerdown', (event) => {
    if (event.pointerType === 'mouse' && event.button) return;
    if (event.pointerType === 'pen') hasPen = true;
    if (hasPen && event.pointerType === 'touch') return;
    event.preventDefault();
    if (isFull()) {
      say(form.dataset.full || '', true);
      return;
    }
    sheet.setPointerCapture(event.pointerId);
    const now = put([tool, sizeNow(), placeOf(event)]);
    touches.set(event.pointerId, {step: [now], now});
  });
  sheet.addEventListener('pointermove', (event) => {
    const touch = touches.get(event.pointerId);
    if (!touch) return;
    const before = touch.now;
    const moves = event.getCoalescedEvents?.() || [];
    for (const move of moves.length ? moves : [event]) goOn(touch, move);
    for (const one of new Set([before, touch.now])) {
      if (inks.has(one.line[0])) redraw(one);
    }
  });
  const lift = (event: PointerEvent): void => {
    const touch = touches.get(event.pointerId);
    if (!touch) return;
    touches.delete(event.pointerId);
    const {step} = touch;
    for (const one of step) {
      if (!inks.has(one.line[0])) continue;
      one.line[2] = fewer(one.line[2]);
      redraw(one);
    }
    steps.push(() => takeBack(step));
    settle();
  };
  sheet.addEventListener('pointerup', lift);
  sheet.addEventListener('pointercancel', lift);
  // A phone would show its own menu, or move the page under the finger.
  sheet.addEventListener('contextmenu', (event) => event.preventDefault());
  sheet.addEventListener('touchmove', (event) => event.preventDefault(), {
    passive: false,
  });

  // To the fridge --------------------------------------------------------------
  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    if (!drawn.length || !main || !hang) return;
    const data = new FormData(form);
    data.set('lines', JSON.stringify(drawn.map(({line}) => line)));
    hang.disabled = true;
    main.classList.add('is-hanging');
    const flown = new Promise((resolve) => {
      window.setTimeout(resolve, calm() ? 0 : HANGS_MS);
    });
    try {
      const response = await fetch(form.action, {
        method: 'POST',
        body: data,
        credentials: 'same-origin',
      });
      if (!response.ok || response.redirected) {
        throw new Error(String(response.status));
      }
      await flown;
      localStorage.removeItem(draft);
      hung = card
        ? `[data-envelope="${artist}"]`
        : `[data-sheet="${artist}-${data.get('sheet')}"]`;
      if (!signal.aborted) await visit(form.dataset.to || '/family/');
    } catch {
      if (signal.aborted) return;
      main.classList.remove('is-hanging');
      hang.disabled = false;
      say(form.dataset.failed || '', true);
    }
  });
  settle();
};
