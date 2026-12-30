// The hidden page of champ.py: the axe cuts every ball in two and says another
// word, the lights of the garage, a walk along the days on the mountain, the climb
// up the weeks at No. 1, and a match against the champion with the chances that
// everybody has.
import {all} from '../common/dom';
import {later, whenSeen} from '../common/page';
import {GOLD, storm} from './eggs';
import {calm} from './my-runs';
import {CHOP, pock, wakeSound} from './pock';

const BALL_MS = 420; // to the axe
const SWING_MS = 900; // back, down on the ball, and still again
const FALL_MS = 950; // of its two halves
const RISE = 'cubic-bezier(0, 0.6, 0.6, 1)';
// How high each goes, how much it turns and where it comes down, as a part of the
// width: both are in.
const HALVES = [
  {up: 170, turn: -720, to: 0.1},
  {up: 60, turn: 375, to: 0.42},
];
const CLIMB_MS = 5200; // from the first week to the last one
const SET_MS = 750;
const SETS = 3; // to win

/** Plays the animation of a class from its start, also when it still runs. */
const again = (element: Element, name: string): void => {
  element.classList.remove(name);
  void (element as HTMLElement).offsetWidth;
  element.classList.add(name);
};

const initAxe = (root: HTMLElement): void => {
  const court = root.querySelector<HTMLElement>('[data-champ-court]');
  const axe = root.querySelector<HTMLElement>('[data-champ-axe]');
  const drawing = axe?.querySelector('svg');
  const edge = axe?.querySelector('[data-champ-edge]');
  const strings = axe?.querySelector('[data-champ-strings]');
  const ball = root.querySelector<HTMLElement>('[data-champ-ball]');
  const number = root.querySelector<HTMLElement>('[data-champ-number]');
  const line = root.querySelector<HTMLElement>('[data-champ-line]');
  const hit = root.querySelector<HTMLElement>('[data-champ-hit]');
  if (!court || !axe || !drawing || !edge || !strings) return;
  if (!ball || !number || !line || !hit) return;
  const says: [string, string][] = JSON.parse(court.dataset.says || '[]');
  let at = 0;
  let flying = false;

  const speak = (): void => {
    void pock(CHOP);
    again(strings, 'is-hit');
    at = (at + 1) % says.length;
    [number.textContent, line.textContent] = says[at];
    if (number.parentElement) again(number.parentElement, 'is-new');
  };

  const chop = async (): Promise<void> => {
    wakeSound();
    if (flying) return;
    if (calm()) return speak();
    flying = true;
    const halves = [...ball.children];
    for (const half of halves) {
      for (const old of half.getAnimations()) old.cancel();
    }
    ball.hidden = false;
    const swing = drawing.animate(
      [
        {rotate: '0deg', easing: 'ease-out'},
        {rotate: '15deg', easing: 'ease-in', offset: 0.3},
        {rotate: '-9deg', easing: 'ease-out', offset: BALL_MS / SWING_MS},
        {rotate: '-12deg', easing: 'ease-in-out', offset: 0.6},
        {rotate: '0deg'},
      ],
      SWING_MS,
    );
    // Where its edge will be when the ball gets there.
    const field = (ball.offsetParent || court).getBoundingClientRect();
    swing.pause();
    swing.currentTime = BALL_MS;
    const steel = edge.getBoundingClientRect();
    swing.currentTime = 0;
    swing.play();
    const size = ball.offsetWidth;
    const x = steel.left + steel.width / 2 - field.left - size / 2;
    const y = steel.top + steel.height / 2 - field.top - size / 2;
    const floor = field.height - size;
    try {
      await ball.animate(
        {
          transform: [
            `translate(-120px, ${field.height + 60}px) scale(1.6) rotate(-360deg)`,
            `translate(${x}px, ${y}px) scale(1) rotate(0deg)`,
          ],
        },
        {duration: BALL_MS, easing: 'ease-out', fill: 'forwards'},
      ).finished;
      speak();
      // They stay on the court until the next ball.
      halves.forEach((half, n) => {
        const {up, turn, to} = HALVES[n];
        const put = (way: number, down: number): string =>
          `translate(${(field.width * to - x) * way}px, ${down}px) rotate(${turn * way}deg)`;
        half.animate(
          [
            {transform: put(0, 0), easing: RISE},
            {transform: put(0.45, -up), easing: 'ease-in', offset: 0.36},
            {transform: put(0.94, floor - y), easing: RISE, offset: 0.78},
            {
              transform: put(0.97, floor - y - 14),
              easing: 'ease-in',
              offset: 0.9,
            },
            {transform: put(1, floor - y)},
          ],
          {duration: FALL_MS, fill: 'forwards'},
        );
      });
      await swing.finished;
    } finally {
      flying = false;
    }
  };

  hit.addEventListener('click', () => void chop());
  axe.addEventListener('click', () => void chop());
};

const initView = (root: HTMLElement): void => {
  const view = root.querySelector<HTMLElement>('[data-champ-view]');
  const list = view?.querySelector<HTMLElement>('[data-champ-stops]');
  const walker = view?.querySelector<HTMLElement>('[data-champ-walker]');
  const land = view?.querySelector<HTMLElement>('[data-champ-land]');
  if (!view || !list || !walker || !land) return;
  const flags = all('[data-champ-flag]', view);
  const stops = all('[data-champ-stop]', view);
  const steps = all<HTMLButtonElement>('[data-champ-step]', view);
  const last = stops.length - 1;
  let at = -1;

  // As far to the side as it takes to have them in the middle.
  const follow = (): void => {
    const seen = land.parentElement?.clientWidth || 0;
    const to = Math.min(
      Math.max(flags[at].offsetLeft - seen / 2, 0),
      land.offsetWidth - seen,
    );
    land.style.transform = `translateX(${-to}px)`;
  };

  const show = (index: number): void => {
    if (index === at) return;
    at = index;
    flags.forEach((flag, n) => flag.classList.toggle('is-on', n === at));
    stops.forEach((stop, n) => stop.classList.toggle('is-on', n === at));
    walker.style.left = flags[at].style.left;
    walker.style.top = flags[at].style.top;
    follow();
    for (const step of steps) {
      step.disabled = at === (step.dataset.champStep === '1' ? last : 0);
    }
  };

  // The strip goes from the first day to today while it is scrolled from one
  // end to the other, however many of them fit on the screen.
  const room = (): number => list.scrollWidth - list.clientWidth;
  const go = (index: number): void => {
    if (room() < last) show(index);
    list.scrollTo({
      left: (room() * index) / last,
      behavior: calm() ? 'auto' : 'smooth',
    });
  };

  list.addEventListener(
    'scroll',
    () => {
      if (room() >= last) show(Math.round((last * list.scrollLeft) / room()));
    },
    {passive: true},
  );
  flags.forEach((flag, index) =>
    flag.addEventListener('click', () => go(index)),
  );
  stops.forEach((stop, index) =>
    stop.addEventListener('click', (event) => {
      if (!(event.target as Element).closest('a')) go(index);
    }),
  );
  for (const step of steps) {
    step.addEventListener('click', () =>
      go(Math.min(last, Math.max(0, at + Number(step.dataset.champStep)))),
    );
  }
  show(0);
  // A phone that is turned to its side has room for all of it.
  new ResizeObserver(follow).observe(view);
};

// They start at the bottom of the list with no weeks and go past everybody who is
// under them now, one after the other. The date of each shows as they do.
const initLadder = (root: HTMLElement): void => {
  const list = root.querySelector<HTMLElement>('[data-champ-ladder]');
  const mine = list?.querySelector<HTMLElement>('.is-theirs');
  const bar = mine?.querySelector('i');
  const count = mine?.querySelector('b');
  if (!list || !mine || !bar || !count || calm()) return;
  const rows = all('li', list);
  const others = rows.slice(rows.indexOf(mine) + 1);
  if (!others.length) return;
  const weeksOf = (row: Element): number =>
    Number(row.querySelector('b')?.textContent);
  const endOf = (row: HTMLElement): number => row.offsetTop + row.offsetHeight;
  const total = weeksOf(mine);

  // With so many weeks, and so many of the others still above them.
  const show = (weeks: number, ahead: number): void => {
    const up = mine.offsetTop - others[0].offsetTop;
    const down = ahead ? endOf(others[ahead - 1]) - endOf(mine) : 0;
    others.forEach((row, n) => {
      row.classList.toggle('is-ahead', n < ahead);
      row.style.translate = n < ahead ? `0 ${up}px` : '';
    });
    mine.style.translate = down ? `0 ${down}px` : '';
    bar.style.width = `calc(var(--part) * ${weeks / total})`;
    count.textContent = String(Math.floor(weeks));
  };

  const climb = (): void => {
    const start = performance.now();
    const step = (now: number): void => {
      const left = 1 - Math.min(Math.max(now - start, 0) / CLIMB_MS, 1);
      const weeks = total * (1 - left ** 3);
      const ahead = others.filter((row) => weeksOf(row) >= weeks).length;
      // In the end they are above whoever has as many weeks.
      show(weeks, left ? ahead : 0);
      if (left && list.isConnected) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  };

  show(0, others.length);
  whenSeen(list, 0.6, climb);
};

/** The lamps of the car and then the lights of its garage, once somebody is there. */
const initGarage = (root: HTMLElement): void => {
  const garage = root.querySelector<HTMLElement>('[data-champ-garage]');
  if (!garage?.firstElementChild || calm()) return;
  garage.classList.add('is-dark');
  whenSeen(garage.firstElementChild, 0.6, () =>
    garage.classList.replace('is-dark', 'is-lit'),
  );
};

const initTry = (root: HTMLElement): void => {
  const box = root.querySelector<HTMLElement>('[data-champ-try]');
  const mine = box?.querySelector<HTMLElement>('[data-champ-mine]');
  const theirs = box?.querySelector<HTMLElement>('[data-champ-theirs]');
  const result = box?.querySelector<HTMLElement>('[data-champ-result]');
  const play = box?.querySelector<HTMLButtonElement>('[data-champ-play]');
  if (!box || !mine || !theirs || !result || !play) return;
  const odds = Number(box.dataset.odds);
  const lost: string[] = JSON.parse(box.dataset.lost || '[]');
  let sets = [0, 0];

  const over = (): void => {
    const won = sets[0] === SETS;
    result.textContent = won ? box.dataset.won || '' : lost[sets[0]];
    box.classList.toggle('is-won', won);
    if (won) storm(GOLD, 'above');
    play.disabled = false;
    const word = play.querySelector('span:last-child');
    if (word) word.textContent = play.dataset.again || '';
  };

  const next = (): void => {
    const who = Math.random() < odds ? 0 : 1;
    sets[who] += 1;
    const board = who ? theirs : mine;
    board.textContent = String(sets[who]);
    again(board, 'is-new');
    void pock();
    later(sets[who] === SETS ? over : next, SET_MS);
  };

  play.addEventListener('click', () => {
    wakeSound();
    play.disabled = true;
    sets = [0, 0];
    mine.textContent = theirs.textContent = '0';
    result.textContent = '';
    box.classList.remove('is-won');
    later(next, SET_MS / 2);
  });
};

export const initChamp = (): void => {
  const root = document.querySelector<HTMLElement>('.champ');
  if (!root) return;
  initAxe(root);
  initGarage(root);
  initView(root);
  initLadder(root);
  initTry(root);
};
