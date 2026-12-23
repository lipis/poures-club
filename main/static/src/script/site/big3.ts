// The hidden /big3/: the all vs all table counts the matches (the tiles) that
// are on, by surface and stage, and the player runs through them fast.
import {all} from '../common/dom';
import {later} from '../common/page';
import {initSeg} from './elo-chart';

// A match in the run, and a longer look at a Grand Slam final.
const STEP_MS = 60;
const BIG_MS = 350;
// How a number that just changed jumps.
const JUMP = [{transform: 'scale(1.4)'}, {transform: 'none'}];

const calm = (): boolean =>
  window.matchMedia('(prefers-reduced-motion: reduce)').matches;

type Getty = {
  (run: () => void): void;
  q?: (() => void)[];
  widgets?: {load: (options: unknown) => void};
};

// The hero's photo: what Getty's embed code does, for a page that may come in
// without a full reload.
const loadGetty = (link: HTMLElement): void => {
  const page = window as unknown as {gie?: Getty};
  if (!page.gie) {
    const queue: Getty = (run) => {
      queue.q = queue.q || [];
      queue.q.push(run);
    };
    page.gie = queue;
    const script = document.createElement('script');
    script.src = 'https://embed-cdn.gettyimages.com/widgets.js';
    script.async = true;
    document.head.append(script);
  }
  const options: unknown = JSON.parse(link.dataset.b3Getty || '{}');
  page.gie(() => page.gie?.widgets?.load(options));
};

/** One of the three with his flag and colour, as in the table. */
const nameTag = (root: HTMLElement, key: string): Node =>
  root.querySelector(`tbody th .b3-${key}`)?.cloneNode(true) || new Text(key);

// "Who won it?": a Grand Slam match or a final of theirs, two names, a streak.
const BEST = 'big3-best';
const initQuiz = (root: HTMLElement, tiles: HTMLElement[]): void => {
  const quiz = root.querySelector<HTMLElement>('[data-b3-quiz]');
  const get = (name: string): HTMLElement | null =>
    quiz?.querySelector<HTMLElement>(`[data-b3-${name}]`) || null;
  const next = get('quiz-next') as HTMLButtonElement | null;
  const result = get('quiz-result');
  const [year, what, streakText, bestText] = [
    'quiz-year',
    'quiz-what',
    'streak',
    'best',
  ].map(get);
  if (!quiz || !next || !result) return;
  const picks = all<HTMLButtonElement>('[data-b3-pick]', quiz);
  const start = result.textContent || '';
  let left: HTMLElement[] = [];
  let match: HTMLElement | undefined;
  let streak = 0;
  let best = 0;
  try {
    best = Number(localStorage.getItem(BEST)) || 0;
  } catch (_e) {
    /* private mode */
  }

  const show = (): void => {
    if (streakText) streakText.textContent = String(streak);
    if (bestText) bestText.textContent = String(best);
  };

  const ask = (): void => {
    // Every match once before any comes again.
    if (!left.length) left = tiles.filter((tile) => tile.dataset.stage?.trim());
    [match] = left.splice(Math.floor(Math.random() * left.length), 1);
    const {winner = '', loser = ''} = match.dataset;
    if (year) year.textContent = match.dataset.year || '';
    if (what) what.textContent = match.dataset.what || '';
    // In the alphabet's order, so the place gives nothing away.
    [winner, loser].sort().forEach((key, index) => {
      picks[index].dataset.b3Pick = key;
      picks[index].className = `b3-${key}`;
      picks[index].disabled = false;
      picks[index].replaceChildren(nameTag(root, key));
    });
    result.textContent = start;
    next.disabled = true;
    next.classList.remove('is-filling');
  };

  for (const pick of picks) {
    pick.addEventListener('click', () => {
      if (!match) return;
      const {winner = '', score = ''} = match.dataset;
      const right = pick.dataset.b3Pick === winner;
      for (const other of picks) {
        other.disabled = true;
        other.classList.add(
          other.dataset.b3Pick === winner ? 'is-winner' : 'is-loser',
        );
      }
      const word = document.createElement('b');
      word.textContent =
        (right ? result.dataset.right : result.dataset.wrong) || '';
      const sets = document.createElement('span');
      sets.className = 'b3-quiz-sets';
      sets.textContent = score;
      result.replaceChildren(word, ' ', nameTag(root, winner), ' ', sets);
      streak = right ? streak + 1 : 0;
      if (streak > best) {
        best = streak;
        try {
          localStorage.setItem(BEST, String(best));
        } catch (_e) {
          /* private mode */
        }
      }
      show();
      // Fills up (big3.css) and the next match comes by itself.
      next.disabled = false;
      next.classList.add('is-filling');
      next.focus({preventScroll: true});
    });
  }
  next.addEventListener('click', ask);
  next.addEventListener('animationend', ask);
  show();
  ask();
  quiz.hidden = false;
};

export const initBig3 = (): void => {
  const root = document.querySelector<HTMLElement>('[data-big3]');
  if (!root) return;
  const photo = root.querySelector<HTMLElement>('[data-b3-getty]');
  if (photo) loadGetty(photo);
  const find = (name: string): HTMLElement | null =>
    root.querySelector<HTMLElement>(`[data-b3-${name}]`);
  const tiles = all<HTMLButtonElement>('.b3-tile', root).sort(
    (a, b) => Number(a.dataset.n) - Number(b.dataset.n),
  );
  const names = new Map(
    all('tbody th .b3-name', root).map((name) => [
      name.classList[1].replace('b3-', ''),
      name.textContent?.trim() || '',
    ]),
  );
  initQuiz(root, tiles);
  const play = find('play');
  const playText = play?.querySelector<HTMLElement>('span:last-child');
  const playIcon = play?.querySelector<HTMLElement>('.bi');
  const playLabel = playText?.textContent || '';
  const filter: Record<string, string> = {surface: '', stage: ''};
  const start = ['year', 'who', 'what'].map((name) => find(name)?.innerHTML);
  let shown = tiles;
  // How many of the shown matches have been played so far.
  let played = shown.length;
  // The match a tap picked, for the arrows to go on from.
  let picked = -1;
  // Changes with every start and stop, so an old timer knows it's over.
  let run = 0;
  let running = false;

  // Every score of the board: a cell or a lane is one of them against
  // another, a total is one against everybody (no second name).
  const scores = all(
    '[data-b3-cell], [data-b3-lane], [data-b3-total]',
    root,
  ).map((element) => {
    const {b3Cell, b3Lane, b3Total = ''} = element.dataset;
    const [one, two = ''] = (b3Cell || b3Lane || b3Total).split('-');
    return {element, one, two, numbers: all('.b3-score', element)};
  });

  const count = (): void => {
    const won = new Map<string, number>();
    const add = (key: string) => won.set(key, (won.get(key) || 0) + 1);
    for (const tile of shown.slice(0, played)) {
      const {winner = '', loser = ''} = tile.dataset;
      add(`${winner}-${loser}`);
      add(`${winner}-`);
      add(`-${loser}`);
    }
    for (const {element, one, two, numbers} of scores) {
      const wins = won.get(`${one}-${two}`) || 0;
      const losses = won.get(`${two}-${one}`) || 0;
      numbers[0].textContent = String(wins);
      numbers[1].textContent = String(losses);
      if (element.dataset.b3Cell) {
        element.classList.toggle('up', wins > losses);
        element.classList.toggle('down', wins < losses);
        element.classList.toggle('even', wins === losses);
      }
      const share = two ? null : find(`share="${one}"`);
      if (share) {
        const value = wins + losses ? (100 * wins) / (wins + losses) : 0;
        share.textContent = `${value.toLocaleString(
          document.documentElement.lang || 'el',
          {minimumFractionDigits: 1, maximumFractionDigits: 1},
        )}%`;
      }
    }
  };

  // Shows on the board what the match did, in the colour of who won it: his
  // cell against the other lights up and, when it's the last match counted,
  // so does every number it moved.
  const light = (tile?: HTMLElement): void => {
    const {winner, loser} = tile?.dataset || {};
    const last = tile === shown[played - 1];
    if (tile) {
      const colour = getComputedStyle(tile).getPropertyValue('--tile');
      root.style.setProperty('--won', colour);
    }
    for (const {element, one, two, numbers} of scores) {
      const moved = [
        one === winner && (!two || two === loser),
        one === loser && (!two || two === winner),
      ];
      element.classList.toggle('is-won', moved[0]);
      numbers.forEach((number, side) => {
        number.classList.toggle('is-moved', last && moved[side]);
        // Two in a row for the same score: the jump tells them apart.
        if (last && moved[side] && !running && !calm()) {
          number.animate(JUMP, 300);
        }
      });
    }
  };

  const describe = (tile?: HTMLElement): void => {
    for (const other of tiles) other.classList.toggle('is-now', other === tile);
    light(tile);
    const [year, who, what] = ['year', 'who', 'what'].map(find);
    if (!year || !who || !what) return;
    if (!tile) {
      [year, who, what].forEach((element, index) => {
        element.innerHTML = start[index] || '';
      });
      return;
    }
    const {winner = '', loser = '', score = ''} = tile.dataset;
    year.textContent = tile.dataset.year || '';
    who.replaceChildren(
      nameTag(root, winner),
      ` – ${names.get(loser)} ${score}`,
    );
    what.textContent = tile.dataset.what || '';
  };

  const paint = (): void => {
    const on = new Set(shown.slice(0, played));
    for (const tile of tiles) tile.classList.toggle('is-off', !on.has(tile));
    count();
  };

  const setRunning = (value: boolean): void => {
    running = value;
    run++;
    if (playText) {
      playText.textContent = value ? play?.dataset.pause || '' : playLabel;
    }
    playIcon?.classList.toggle('bi-lightning-charge-fill', !value);
    playIcon?.classList.toggle('bi-pause-fill', value);
  };

  const goTo = (value: number): void => {
    played = Math.min(Math.max(value, 1), shown.length);
    picked = -1;
    paint();
    describe(shown[played - 1]);
  };

  const next = (mine: number): void => {
    if (mine !== run) return;
    if (played >= shown.length) {
      setRunning(false);
      return;
    }
    goTo(played + 1);
    const big = shown[played - 1].classList.contains('b3-big');
    later(() => next(mine), big ? BIG_MS : STEP_MS);
  };

  play?.addEventListener('click', () => {
    if (running) {
      setRunning(false);
      return;
    }
    if (played >= shown.length) played = 0;
    setRunning(true);
    next(run);
  });
  for (const step of all('[data-b3-step]', root)) {
    step.addEventListener('click', () => {
      setRunning(false);
      goTo((picked < 0 ? played : picked) + Number(step.dataset.b3Step));
    });
  }
  // A tap shows that match; the table stays as it is.
  for (const tile of tiles) {
    tile.addEventListener('click', () => {
      setRunning(false);
      if (!shown.includes(tile)) return;
      picked = shown.indexOf(tile) + 1;
      describe(tile);
    });
  }
  for (const seg of all('[data-b3-filter]', root)) {
    initSeg(seg, (value) => {
      filter[seg.dataset.b3Filter || ''] = value || '';
      setRunning(false);
      shown = tiles.filter(
        (tile) =>
          (!filter.surface || tile.dataset.surface === filter.surface) &&
          (!filter.stage ||
            tile.dataset.stage?.split(' ').includes(filter.stage)),
      );
      played = shown.length;
      picked = -1;
      paint();
      describe();
    });
  }
};
