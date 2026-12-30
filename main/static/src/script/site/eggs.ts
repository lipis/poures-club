// The easter eggs. Nothing on the site mentions them.
// - Tap the logo seven times: the potato takes its sunglasses off, winks and
//   asks for the password. On a keyboard a word works anywhere on the page.
// - The bagel on a match (eggs.py) rolls away when it's tapped.
// - The face at the sub-3 on the Marathon page opens a page of runs (my_runs.py).
// - The flag on a photo of a bet (bet.py) opens the page of a player from there.
// - Three quick taps on the photo of a member's profile open the page made for
//   them, if they have shared it (control/secret_page.py).
// - The thumb up on the page of one match opens the page of whoever has it up
//   (control/champ.py).
// - The white rabbit runs across the Agents page on Wednesday nights.
// - The teapot of the 418 page (error.html) pours when it's tapped.
// - After the hand against Gus Hansen (gus.ts), the face in the seat turns over to
//   whoever really sat there.
import {all, on} from '../common/dom';
import {visit} from '../common/nav';
import {later, pageSignal} from '../common/page';

const TAPS = 7;
const TAP_GAP_MS = 700;
const WARCRAFT = '/clubs/warcraft3/';
const LONGEST_WORD = 24;
// The storm is thick before the page behind it changes.
const STORM_VISIT_MS = 550;

const CLAY = ['--oc-orange-7', '--oc-orange-8', '--oc-orange-9'];
const GRASS = ['--oc-green-6', '--oc-green-8', '--oc-lime-6'];
const HARD = ['--oc-blue-5', '--oc-blue-7', '--oc-indigo-7'];
// A chess board: the two squares and the pieces.
const BOARD = ['--oc-green-7', '--oc-lime-2', '--oc-gray-8'];
// The club's own poker chips (poures_chips.py): 25, 100, 500 and 1000.
export const CHIPS = [
  '--oc-red-7',
  '--oc-blue-6',
  '--oc-green-7',
  '--oc-gray-9',
];
// What falls from the tree of a marathon runner (tree.ts).
const PETALS = ['--oc-orange-6', '--oc-red-7', '--oc-orange-7', '--oc-lime-6'];
// The paints of picasso.py.
const PAINTS = ['--oc-red-8', '--oc-yellow-4', '--oc-blue-7', '--oc-orange-5'];
// Oil, with the fire that comes with it (day_lewis.py).
const OIL = ['--oc-gray-9', '--oc-gray-8', '--oc-gray-7', '--oc-orange-7'];
// Tea leaves.
const TEA = ['--oc-orange-8', '--oc-yellow-8', '--oc-lime-8'];
export const GOLD = ['--oc-yellow-4', '--oc-yellow-5', '--oc-yellow-7'];
// A mountain with the sun on it.
const PEAKS = ['--oc-indigo-4', '--oc-teal-6', '--oc-yellow-4'];
// The confetti of a finish line.
const FINISH = ['--oc-orange-5', '--oc-red-7', '--oc-yellow-4'];

// Members only: what they find is kept (eggs.py). At half of them, and at
// the last one, the answer is the way into the hidden page.
const LAST_EGG_MS = 3500;
export const found = (egg: string): void => {
  if (!document.querySelector('.topbar-member')) return;
  window
    .fetch(`/profile/egg/${egg}/`, {
      method: 'POST',
      credentials: 'same-origin',
      keepalive: true,
    })
    .then((response) => response.json())
    .then((all: {url?: string; text?: string; button?: string}) => {
      // Once the storm of this one has passed.
      if (all.url) window.setTimeout(() => wayIn(all), LAST_EGG_MS);
    })
    .catch(() => {});
};

// The server says whether the eggs are there for whoever is looking.
const eggsOn = (): boolean =>
  document.querySelector('.topbar[data-eggs]') !== null;

export const still = (): boolean =>
  window.matchMedia('(prefers-reduced-motion: reduce)').matches;

///////////////////////////////////////////////////////////////////////////////
// What flies across the screen: court dust from the side, or gold from above
///////////////////////////////////////////////////////////////////////////////
type Bit = {
  x: number;
  y: number;
  dx: number;
  dy: number;
  size: number;
  turn: number;
  spin: number;
  wait: number;
  colour: string;
};

export const storm = (names: string[], from: 'side' | 'above'): void => {
  if (still()) return;
  const canvas = document.createElement('canvas');
  canvas.className = 'egg-storm';
  canvas.setAttribute('aria-hidden', 'true');
  const pen = canvas.getContext('2d');
  if (!pen) return;
  const width = window.innerWidth;
  const height = window.innerHeight;
  const scale = Math.min(window.devicePixelRatio || 1, 2);
  canvas.width = width * scale;
  canvas.height = height * scale;
  pen.scale(scale, scale);
  const root = getComputedStyle(document.documentElement);
  const colours = names.map((name) => root.getPropertyValue(name).trim());
  const above = from === 'above';
  const some = (low: number, high: number): number =>
    low + Math.random() * (high - low);
  const bits: Bit[] = Array.from({length: above ? 110 : 420}, () => ({
    x: above ? some(0, width) : some(-0.25, 0) * width,
    y: above ? some(-60, -20) : some(-0.1, 1.1) * height,
    dx: above ? some(-0.3, 0.3) : (width / 900) * some(0.9, 2.2),
    dy: above ? some(0.1, 0.4) : some(-0.12, 0.12),
    size: above ? some(12, 22) : some(3, 15),
    turn: some(0, 6),
    spin: some(-0.008, 0.008),
    wait: some(0, above ? 2200 : 900),
    colour: colours[Math.floor(Math.random() * colours.length)],
  }));
  // Outside the <body>, so it keeps flying while the page changes under it.
  document.documentElement.append(canvas);
  let before = performance.now();
  const frame = (now: number): void => {
    const step = Math.min(now - before, 50);
    before = now;
    let flying = false;
    pen.clearRect(0, 0, width, height);
    for (const bit of bits) {
      if (bit.wait > 0) {
        bit.wait -= step;
        flying = true;
        continue;
      }
      bit.x += bit.dx * step;
      bit.y += bit.dy * step;
      bit.turn += bit.spin * step;
      if (above) bit.dy += 0.0009 * step;
      if (bit.x > width + 30 || bit.y > height + 30) continue;
      flying = true;
      pen.save();
      pen.translate(bit.x, bit.y);
      pen.rotate(above ? 0.2 : bit.turn);
      // A coin turns on itself as it falls.
      if (above) pen.scale(Math.max(0.15, Math.abs(Math.cos(bit.turn))), 1);
      pen.fillStyle = bit.colour;
      pen.beginPath();
      pen.roundRect(
        -bit.size / 2,
        -bit.size / 2,
        bit.size,
        bit.size,
        bit.size / 3,
      );
      pen.fill();
      pen.restore();
    }
    if (flying) requestAnimationFrame(frame);
    else canvas.remove();
  };
  requestAnimationFrame(frame);
};

///////////////////////////////////////////////////////////////////////////////
// The words
///////////////////////////////////////////////////////////////////////////////
// Once on the way there, a second press or word does nothing.
let onTheWay = false;
const open = (path: string, dust: string[]) => (): void => {
  if (onTheWay) return;
  onTheWay = true;
  storm(dust, 'side');
  window.setTimeout(
    () => void visit(path).finally(() => (onTheWay = false)),
    still() ? 0 : STORM_VISIT_MS,
  );
};

// Typed away from the Warcraft page: the founders turn gold once it's there.
let gods = false;
const showGods = (): void => {
  const page = document.querySelector('.warcraft-page');
  if (!page || !gods) return;
  gods = false;
  page.classList.add('wc-gods');
  storm(GOLD, 'above');
};
const whosYourDaddy = (): void => {
  gods = true;
  if (document.querySelector('.warcraft-page')) showGods();
  else void visit(WARCRAFT);
};

const word = (egg: string, run: () => void) => (): void => {
  found(egg);
  run();
};

const RAFA = word('vamos', open('/rafa/', CLAY));
const ROGER = word('maestro', open('/roger/', GRASS));
const NOLE = word('ajde', open('/nole/', HARD));
const BIG3 = word('big3', open('/big3/', [...CLAY, ...GRASS, ...HARD]));
const GUS = word('allin', open('/gus/', CHIPS));
const ELIUD = word('nohumanislimited', open('/kipchoge/', PETALS));
const PABLO = word('malaga', open('/picasso/', PAINTS));
const DANIEL = word('milkshake', open('/day-lewis/', OIL));
// Three ways to ask the teapot for coffee. What counts is pouring its tea.
const COFFEE = open('/418/', TEA);
const WORDS = new Map<string, () => void>([
  ['vamos', RAFA],
  ['βαμος', RAFA],
  ['maestro', ROGER],
  ['μαεστρο', ROGER],
  ['ajde', NOLE],
  ['αιντε', NOLE],
  ['2008', word('2008', open('/fedal/', [...CLAY, ...GRASS]))],
  ['big3', BIG3],
  ['bigthree', BIG3],
  ['goat', word('goat', open('/magnus/', BOARD))],
  ['jeans', word('jeans', open('/magnus/', BOARD))],
  ['deepblue', word('deepblue', open('/kasparov/', BOARD))],
  ['allin', GUS],
  ['greatdane', GUS],
  ['nohumanislimited', ELIUD],
  ['1:59:40', ELIUD],
  ['15940', ELIUD],
  ['malaga', PABLO],
  ['μαλαγα', PABLO],
  ['picasso', PABLO],
  ['πικασο', PABLO],
  ['pablo', PABLO],
  ['milkshake', DANIEL],
  ['μιλκσεικ', DANIEL],
  ['daylewis', DANIEL],
  ['day-lewis', DANIEL],
  ['418', COFFEE],
  ['coffee', COFFEE],
  ['καφες', COFFEE],
  ['greedisgood', word('greedisgood', () => storm(GOLD, 'above'))],
  ['whosyourdaddy', word('whosyourdaddy', whosYourDaddy)],
]);

// A Latin word typed with the keyboard left in Greek, and the plain word:
// small letters, no accents, no spaces.
const GREEK_KEYS = new Map(
  Array.from(';ςερτυθιοπασδφγηξκλζχψωβνμ', (key, i) => [
    key,
    'qwertyuiopasdfghjklzxcvbnm'[i],
  ]),
);
const plain = (text: string): string =>
  text
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f\s'’]/g, '');
const asLatin = (text: string): string =>
  Array.from(text, (key) => GREEK_KEYS.get(key) || key).join('');

const wordIn = (
  text: string,
  fits: (typed: string, word: string) => boolean,
): (() => void) | undefined => {
  for (const [word, run] of WORDS) {
    if (fits(text, word) || fits(asLatin(text), word)) return run;
  }
  return undefined;
};

let typed = '';
const listen = (event: KeyboardEvent): void => {
  const target = event.target as Element | null;
  if (
    !eggsOn() ||
    event.ctrlKey ||
    event.metaKey ||
    event.altKey ||
    event.key.length !== 1 ||
    target?.closest?.('input, textarea, select, dialog, [contenteditable]')
  ) {
    return;
  }
  typed = (typed + plain(event.key)).slice(-LONGEST_WORD);
  const run = wordIn(typed, (text, word) => text.endsWith(word));
  if (!run) return;
  typed = '';
  run();
};

///////////////////////////////////////////////////////////////////////////////
// The potato: the logo (static/img/logo.svg) with eyes behind the sunglasses
///////////////////////////////////////////////////////////////////////////////
const POTATO = `
<svg viewBox="4 4 56 56" aria-hidden="true"><g transform="rotate(-12 32 33)">
<defs><path id="egg-spud" d="M10.5 34c-1.2-9.5 5-18 15-19.5 6-.9 9.5 2.6 14.5 2.3 8.5-.5 14.5 5 14.5 13.2 0 9.5-8 16.5-18 17.5-6.5.7-10-1.3-15.5-1.5-6.3-.3-9.8-5.5-10.5-12z"/><clipPath id="egg-skin"><use href="#egg-spud"/></clipPath></defs>
<use href="#egg-spud" fill="var(--oc-orange-4)"/>
<g clip-path="url(#egg-skin)"><use href="#egg-spud" fill="var(--oc-orange-3)" transform="translate(-2.5 -3)"/><path d="M16.5 29c1-5 4.5-8.5 9.5-9.5" fill="none" stroke="var(--oc-white)" stroke-width="2.6" stroke-linecap="round" opacity=".75"/></g>
<use href="#egg-spud" fill="none" stroke="var(--oc-gray-8)" stroke-width="3" stroke-linejoin="round"/>
<g transform="rotate(12 32 33)" stroke-linecap="round" stroke-linejoin="round">
<g fill="var(--oc-gray-9)"><rect x="22.4" y="27" width="4" height="6" rx="1.8"/><rect class="egg-eye" x="37.8" y="27" width="4" height="6" rx="1.8"/></g>
<path class="egg-wink" d="M36.6 30.8q3.2-2.8 6.4 0" fill="none" stroke="var(--oc-gray-9)" stroke-width="2"/>
<path d="M27 40.5c3.5 2.4 8 1.8 10.5-1.5" fill="none" stroke="var(--oc-gray-8)" stroke-width="2.2"/>
<g class="egg-shades" fill="var(--oc-gray-9)" stroke="var(--oc-gray-8)" stroke-width="1.6"><path d="M12.5 26.2l7 1.2M51.5 26.2l-7 1.2" stroke-width="2.4"/><path d="M29.5 28.5q2.5-1.5 5 0" fill="none" stroke-width="2.4"/><path d="M18.5 26h11.5v4.5a4.5 4.5 0 0 1-4.5 4.5h-2.5a4.5 4.5 0 0 1-4.5-4.5zM34 26h11.5v4.5a4.5 4.5 0 0 1-4.5 4.5h-2.5a4.5 4.5 0 0 1-4.5-4.5z"/><path d="M21.5 31.5l3-3.5M37 31.5l3-3.5" stroke="var(--oc-white)" stroke-width="1.5" opacity=".8"/></g>
</g></g></svg>`;

const potatoBox = (label: string): HTMLDialogElement => {
  const box = document.createElement('dialog');
  box.className = 'egg-potato';
  box.setAttribute('aria-label', label);
  box.innerHTML = POTATO;
  box.addEventListener('close', () => box.remove());
  // A tap outside closes it, but not one tap too many on the logo.
  const openedAt = performance.now();
  box.addEventListener('click', (event) => {
    if (event.target === box && event.timeStamp - openedAt > TAP_GAP_MS) {
      box.close();
    }
  });
  return box;
};

const wayIn = (all: {url?: string; text?: string; button?: string}) => {
  document.querySelector<HTMLDialogElement>('.egg-potato')?.close();
  const box = potatoBox(all.text || '');
  const text = document.createElement('p');
  text.textContent = all.text || '';
  const button = document.createElement('button');
  button.type = 'button';
  button.textContent = all.button || '';
  button.addEventListener('click', () => {
    box.close();
    void visit(all.url || '/');
  });
  box.append(text, button);
  document.documentElement.append(box);
  box.showModal();
  storm(GOLD, 'above');
};

const askPassword = (): void => {
  if (document.querySelector('.egg-potato')) return;
  found('potato');
  const box = potatoBox('password?');
  box.insertAdjacentHTML(
    'beforeend',
    `<form><input type="text" name="word" placeholder="password?" aria-label="password?" autocomplete="off" autocapitalize="none" autocorrect="off" spellcheck="false" enterkeyhint="go" maxlength="40"></form>`,
  );
  const input = box.querySelector('input') as HTMLInputElement;
  box.addEventListener('submit', (event) => {
    event.preventDefault();
    event.stopPropagation();
    const run = wordIn(plain(input.value), (text, word) => text === word);
    if (run) {
      box.close();
      run();
      return;
    }
    // Wrong: the potato shakes its head.
    input.select();
    box.classList.remove('egg-no');
    void box.offsetWidth;
    box.classList.add('egg-no');
  });
  // Outside the <body>: the first tap may still be bringing the homepage in.
  document.documentElement.append(box);
  box.showModal();
  input.focus();
};

let taps = 0;
let tappedAt = 0;
let tapX = 0;
let tapY = 0;
const tapLogo = (event: MouseEvent): void => {
  const target = event.target as Element | null;
  if (event.button || event.ctrlKey || event.metaKey || event.shiftKey) return;
  if (!eggsOn()) return;
  const again = event.timeStamp - tappedAt < TAP_GAP_MS;
  // While the homepage fades in, a tap on the logo lands on <html>.
  const fading =
    again &&
    target === document.documentElement &&
    Math.hypot(event.clientX - tapX, event.clientY - tapY) < 40;
  if (!fading && !target?.closest?.('.topbar-brand')) return;
  taps = again ? taps + 1 : 1;
  tappedAt = event.timeStamp;
  tapX = event.clientX;
  tapY = event.clientY;
  // The first tap goes home, as always. The next ones don't load it again.
  if (taps === 1) return;
  event.preventDefault();
  event.stopPropagation();
  if (taps < TAPS) return;
  taps = 0;
  askPassword();
};

///////////////////////////////////////////////////////////////////////////////
// The photo of a member, and a thumb up
///////////////////////////////////////////////////////////////////////////////
// Where they lead is a secret: the server says it, to whoever may go there.
const askWay = (element: HTMLElement, path = '', dust: string[]): void => {
  window
    .fetch(path, {method: 'POST', credentials: 'same-origin'})
    .then((response) => response.json())
    .then((page: {url?: string}) => {
      if (page.url && element.isConnected) open(page.url, dust)();
    })
    .catch(() => {});
};

const PHOTO_TAPS = 3;
const initPhoto = (): void => {
  const photo = document.querySelector<HTMLElement>('[data-photo]');
  if (!photo) return;
  let count = 0;
  let last = 0;
  photo.addEventListener('click', (event) => {
    count = event.timeStamp - last < TAP_GAP_MS ? count + 1 : 1;
    last = event.timeStamp;
    if (count < PHOTO_TAPS) return;
    count = 0;
    askWay(photo, photo.dataset.photo, FINISH);
  });
};

///////////////////////////////////////////////////////////////////////////////
// The bagel and the rabbit
///////////////////////////////////////////////////////////////////////////////
const rollAway = (bagel: HTMLElement): void => {
  const box = bagel.getBoundingClientRect();
  const roller = document.createElement('span');
  roller.className = 'egg-bagel';
  roller.textContent = bagel.textContent;
  roller.style.left = `${box.left}px`;
  roller.style.top = `${box.top}px`;
  bagel.style.visibility = 'hidden';
  if (still()) return;
  document.documentElement.append(roller);
  const across = window.innerWidth - box.left + 40;
  const down = window.innerHeight - box.bottom;
  const roll = roller.animate(
    [
      {transform: 'none', easing: 'cubic-bezier(0.5, 0, 0.9, 0.6)'},
      {
        transform: `translate(${across * 0.2}px, ${down}px) rotate(200deg)`,
        easing: 'ease-out',
        offset: 0.35,
      },
      {
        transform: `translate(${across * 0.4}px, ${down - 70}px) rotate(420deg)`,
        easing: 'ease-in',
        offset: 0.55,
      },
      {
        transform: `translate(${across * 0.6}px, ${down}px) rotate(640deg)`,
        offset: 0.75,
      },
      {transform: `translate(${across}px, ${down}px) rotate(1000deg)`},
    ],
    {duration: 1900, fill: 'forwards'},
  );
  roll.onfinish = () => roller.remove();
};

const RUN_MS = 8000;
const initRabbit = (): void => {
  const rabbit = document.querySelector<HTMLElement>('[data-rabbit]');
  const shaman = document.querySelector<HTMLDialogElement>('[data-shaman]');
  if (!rabbit || !shaman) return;
  let run: Animation | null = null;
  const cross = (): void => {
    rabbit.hidden = false;
    // Whoever asked for less motion finds it sitting in the corner.
    if (still()) return;
    run = rabbit.animate(
      {transform: ['translateX(-80px)', 'translateX(100vw)']},
      {duration: RUN_MS, fill: 'both'},
    );
    run.onfinish = () => {
      rabbit.hidden = true;
      later(cross, 15000 + Math.random() * 20000);
    };
  };
  rabbit.addEventListener('click', () => {
    if (run) run.onfinish = null;
    run?.cancel();
    rabbit.hidden = true;
    found('rabbit');
    shaman.showModal();
  });
  pageSignal().addEventListener('abort', () => run?.cancel());
  later(cross, still() ? 0 : 4000);
};

// Three pours fill the glass.
const POURS = 3;
const POUR_MS = 1300;
const initTeapot = (): void => {
  const teapot = document.querySelector<HTMLElement>('[data-teapot]');
  if (!teapot) return;
  let pours = 0;
  let pouring = false;
  teapot.addEventListener('click', () => {
    if (pouring || pours === POURS) return;
    pouring = true;
    pours += 1;
    teapot.classList.add('is-pouring');
    teapot.style.setProperty('--tea', String(pours));
    later(
      () => {
        pouring = false;
        teapot.classList.remove('is-pouring');
        if (pours < POURS) return;
        teapot.classList.add('is-served');
        found('teapot');
        const says = document.querySelector('[data-error-says]');
        if (says) says.textContent = teapot.dataset.served || '';
      },
      still() ? 0 : POUR_MS,
    );
  });
};

// One that sits in a row that is a link.
export const onTap = (egg: HTMLElement, run: () => void): void =>
  egg.addEventListener('click', (event) => {
    event.preventDefault();
    event.stopPropagation();
    run();
  });

export const initEggsPage = (): void => {
  for (const bagel of all('[data-bagel]')) {
    onTap(bagel, () => {
      found('bagel');
      rollAway(bagel);
    });
  }
  for (const flag of all('[data-bet-flag]')) {
    const path = flag.dataset.betFlag || '';
    onTap(flag, word('bet', open(path, path === '/rafa/' ? CLAY : HARD)));
  }
  for (const face of all('[data-sub3]')) {
    onTap(face, word('sub3', open('/42195/', FINISH)));
  }
  for (const thumb of all('[data-thumb]')) {
    onTap(thumb, () => askWay(thumb, thumb.dataset.thumb, PEAKS));
  }
  initPhoto();
  initRabbit();
  initTeapot();
  showGods();
};

export const initEggs = (): void => {
  // Before the page change that a tap on a link starts (nav.ts).
  window.addEventListener('click', tapLogo, {capture: true});
  document.addEventListener('keydown', listen);
  on('click', '.tour-rival', () => found('tour'));
};
