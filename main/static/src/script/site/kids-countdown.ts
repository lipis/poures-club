// Midnight for small children (macro/kids_countdown.html, kids-countdown.css): it is by the
// clock of the device, to the second, and needs no signal once it is on the screen. A phone
// that was asleep comes back at the right number. At zero it says so to the page with an
// event, kids:midnight.
import {all} from '../common/dom';
import {every, later} from '../common/page';

const HOUR = 3600;
const TEN = 10;
const PARTY = 80; // seconds of fireworks, and then to bed
const TOUCHES = ['star-fill', 'heart-fill', 'balloon-fill', 'moon-stars-fill'];
// What there is to count in each of the last seconds. For one there is the potato.
const THINGS = [
  '',
  '',
  'cake2-fill',
  'rocket-takeoff-fill',
  'cup-hot-fill',
  'tree-fill',
  'balloon-fill',
  'bell-fill',
  'snow2',
  'gift-fill',
  'star-fill',
];

export type Stage = 'wait' | 'ten' | 'party' | 'bed';

/** What it shows with so many seconds left, fewer than none once the new year is here. */
export const stageAt = (left: number): Stage => {
  if (left > TEN) return 'wait';
  if (left > 0) return 'ten';
  return left > -PARTY ? 'party' : 'bed';
};

/** 1:02:03 while there is an hour left, then 02:03. */
export const clockOf = (left: number): string => {
  const seconds = Math.ceil(left);
  const two = (n: number): string => String(Math.floor(n)).padStart(2, '0');
  const hours = Math.floor(seconds / HOUR);
  const rest = `${two((seconds % HOUR) / 60)}:${two(seconds % 60)}`;
  return hours ? `${hours}:${rest}` : rest;
};

const icon = (name: string, className = ''): HTMLElement => {
  const one = document.createElement('i');
  one.className = `bi bi-${name} ${className}`.trim();
  return one;
};

/** As many things as the number says, one after the other. */
const showNumber = (root: HTMLElement, count: number): void => {
  root.dataset.count = String(count);
  const number = root.querySelector('.kc-number');
  if (number) number.textContent = String(count);
  const name = THINGS[count];
  root.querySelector('.kc-things')?.replaceChildren(
    ...(name
      ? Array.from({length: count}, (_one, n) => {
          const thing = icon(name);
          thing.style.setProperty('--n', String(n));
          return thing;
        })
      : []),
  );
};

/** The blocks stay where they are and only the ones that changed hop. */
const showClock = (clock: HTMLElement, text: string): void => {
  const old = clock.dataset.shows ?? '';
  if (text === old) return;
  if (text.length !== old.length) {
    clock.replaceChildren(
      ...[...text].map((one) => {
        const block = document.createElement(one === ':' ? 'i' : 'b');
        if (one !== ':') block.append(document.createElement('span'));
        return block;
      }),
    );
    const colons = text.split(':').length - 1;
    const digits = text.length - colons;
    clock.style.setProperty('--wide', String(digits * 1.09 + colons * 0.42));
  }
  [...text].forEach((one, n) => {
    if (one === ':' || (one === old[n] && text.length === old.length)) return;
    const block = clock.children[n] as HTMLElement;
    if (block.firstElementChild) block.firstElementChild.textContent = one;
    block.classList.remove('kc-hop');
    void block.offsetWidth; // so that it hops again
    block.classList.add('kc-hop');
  });
  clock.dataset.shows = text;
};

/** Snowflakes, each in its own place and time. */
const scatter = (root: HTMLElement): void => {
  all('.kc-snow i', root).forEach((flake, n) => {
    flake.style.setProperty('--x', String((n * 37 + 9) % 100));
    flake.style.setProperty('--late', `${-((n * 2.7) % 12).toFixed(1)}s`);
  });
};

/** Plays an animation of the style again, from the start. */
const again = (element: Element | null, name: string): void => {
  if (!element) return;
  element.classList.remove(name);
  void (element as HTMLElement).offsetWidth;
  element.classList.add(name);
  element.addEventListener(
    'animationend',
    () => element.classList.remove(name),
    {once: true},
  );
};

/** Whatever they touch does something, and nobody has told them so: a snowball for the one on
 * the ladder, a present out of the sleigh, a firework of their own. */
class Touches {
  private readonly root: HTMLElement;
  private slip = 0;

  constructor(root: HTMLElement) {
    this.root = root;
    root.addEventListener('pointerdown', (event) => this.touch(event));
  }

  /** It climbs back to where the clock says that it is. */
  climb(): void {
    if (!this.slip) return;
    this.slip = Math.max(0, this.slip - 0.03);
    this.root.style.setProperty('--slip', this.slip.toFixed(2));
  }

  private put(element: Element, x: number, y: number): void {
    const {style} = element as HTMLElement;
    style.left = `${x}px`;
    style.top = `${y}px`;
    element.addEventListener('animationend', () => element.remove());
    this.root.append(element);
    // Where there are no animations, nothing ends either.
    later(() => element.remove(), 2000);
  }

  private hits(selector: string, event: PointerEvent): boolean {
    const box = this.root.querySelector(selector)?.getBoundingClientRect();
    return Boolean(
      box &&
        event.clientX > box.left &&
        event.clientX < box.right &&
        event.clientY > box.top &&
        event.clientY < box.bottom,
    );
  }

  private touch(event: PointerEvent): void {
    const box = this.root.getBoundingClientRect();
    const [x, y] = [event.clientX - box.left, event.clientY - box.top];
    const {now} = this.root.dataset;
    if (now === 'party') {
      const [, , ...bursts] = all('.kc-works .kc-burst', this.root);
      const from = bursts[Math.floor(Math.random() * bursts.length)];
      const burst = from.cloneNode(true) as HTMLElement;
      burst.style.color = getComputedStyle(from).color;
      this.put(burst, x, y);
    } else if (now !== 'wait') {
      const name = TOUCHES[Math.floor(Math.random() * TOUCHES.length)];
      this.put(icon(name, 'kc-touch'), x, y);
    } else if (this.hits('.kc-santa', event)) {
      this.put(icon('gift-fill', 'kc-gift'), x, y);
    } else {
      const ball = document.createElement('i');
      ball.className = 'kc-ball';
      ball.style.setProperty('--from-x', `${box.width / 2 - x}px`);
      ball.style.setProperty('--from-y', `${box.height * 1.2 - y}px`);
      this.put(ball, x, y);
      const isHit = this.hits('.kc-potato', event);
      const isStar = this.hits('.kc-star', event);
      later(() => {
        if (isHit) {
          this.slip = Math.min(1, this.slip + 0.3);
          this.root.style.setProperty('--slip', this.slip.toFixed(2));
          again(this.root.querySelector('.kc-potato'), 'kc-hit');
        } else if (isStar)
          again(this.root.querySelector('.kc-star'), 'kc-spin');
      }, 330);
    }
  }
}

/** Starts one. Whoever takes it off the page before the page is left calls what it gives
 * back, and it stops. */
export const runKidsCountdown = (root: HTMLElement): (() => void) => {
  const {at, year, kidsCountdown} = root.dataset;
  scatter(root);
  const touches = new Touches(root);
  if (kidsCountdown === undefined) return () => {}; // only a picture
  const midnight = at ? Date.parse(at) : new Date(Number(year), 0, 1).getTime();
  const clock = root.querySelector<HTMLElement>('.kc-clock');
  let shown = Number.NaN;
  const tick = (): void => {
    if (!root.getClientRects().length) return; // in a box that nobody has opened
    touches.climb();
    const left = (midnight - Date.now()) / 1000;
    if (Math.ceil(left) === shown) return;
    const stage = stageAt(left);
    const isNow = shown > 0 && stage === 'party';
    shown = Math.ceil(left);
    root.dataset.now = stage;
    root.style.setProperty(
      '--up',
      (1 - Math.min(HOUR, Math.max(0, left)) / HOUR).toFixed(4),
    );
    if (stage === 'ten') showNumber(root, shown);
    else delete root.dataset.count;
    if (stage === 'wait' && clock) showClock(clock, clockOf(left));
    if (isNow)
      root.dispatchEvent(new CustomEvent('kids:midnight', {bubbles: true}));
  };
  tick();
  const id = every(tick, 100);
  return () => window.clearInterval(id);
};

export const initKidsCountdown = (): void => {
  for (const root of all('.kids-count')) runKidsCountdown(root);
};
