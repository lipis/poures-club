// The hidden page of champ.py: every ball gets another word out of the racket,
// a walk along the days on the mountain, and a match against the champion with
// the chances that everybody has.
import {all} from '../common/dom';
import {later} from '../common/page';
import {GOLD, storm} from './eggs';
import {calm} from './my-runs';
import {pock, wakeSound} from './pock';

const BALL_MS = 380; // to the strings
const AWAY_MS = 620; // and off them
const SET_MS = 750;
const SETS = 3; // to win

/** Plays the animation of a class from its start, also when it still runs. */
const again = (element: Element, name: string): void => {
  element.classList.remove(name);
  void (element as HTMLElement).offsetWidth;
  element.classList.add(name);
};

const initRacket = (root: HTMLElement): void => {
  const court = root.querySelector<HTMLElement>('[data-champ-court]');
  const strings = root.querySelector<SVGGElement>('[data-champ-strings]');
  const ball = root.querySelector<HTMLElement>('[data-champ-ball]');
  const number = root.querySelector<HTMLElement>('[data-champ-number]');
  const line = root.querySelector<HTMLElement>('[data-champ-line]');
  const hit = root.querySelector<HTMLElement>('[data-champ-hit]');
  if (!court || !strings || !ball || !number || !line || !hit) return;
  const says: [string, string][] = JSON.parse(court.dataset.says || '[]');
  let at = 0;
  let flying = false;

  const speak = (): void => {
    void pock();
    again(strings, 'is-hit');
    at = (at + 1) % says.length;
    [number.textContent, line.textContent] = says[at];
    if (number.parentElement) again(number.parentElement, 'is-new');
  };

  const swing = async (): Promise<void> => {
    wakeSound();
    if (flying) return;
    if (calm()) return speak();
    flying = true;
    ball.hidden = false;
    // From under the words to the middle of the strings, and away over them.
    const from = (ball.offsetParent || court).getBoundingClientRect();
    const head = strings.getBoundingClientRect();
    const x = head.left + head.width / 2 - from.left - ball.offsetWidth / 2;
    const y = head.top + head.height / 2 - from.top - ball.offsetHeight / 2;
    const fly = (steps: string[], duration: number, easing: string) =>
      ball.animate({transform: steps}, {duration, easing, fill: 'forwards'})
        .finished;
    try {
      await fly(
        [
          `translate(-120px, ${from.height + 60}px) scale(1.5)`,
          `translate(${x}px, ${y}px) scale(0.8) rotate(280deg)`,
        ],
        BALL_MS,
        'cubic-bezier(0.3, 0, 0.8, 0.7)',
      );
      speak();
      await fly(
        [
          `translate(${x}px, ${y}px) scale(0.8)`,
          `translate(${x - from.width}px, ${-from.height}px) scale(2) rotate(-500deg)`,
        ],
        AWAY_MS,
        'cubic-bezier(0.2, 0.4, 0.6, 1)',
      );
    } finally {
      flying = false;
      ball.hidden = true;
    }
  };

  hit.addEventListener('click', () => void swing());
  root
    .querySelector('.champ-racket')
    ?.addEventListener('click', () => void swing());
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
  initRacket(root);
  initView(root);
  initTry(root);
};
