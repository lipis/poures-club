// The famous chess games on the hidden tributes (/magnus/, /kasparov/): the
// page has every position (legends.replay), this puts them on the board.
import {all} from '../common/dom';
import {later, pageSignal} from '../common/page';

interface Position {
  board: string;
  moved: number[];
  move: string;
  text: string;
  good: boolean;
  check: number | null;
  fell: number | null;
  white: number | null;
  score: string | null;
}

// A move, and a longer look at one with something to read.
const STEP_MS = 650;
const TEXT_MS = 3800;
// How long a piece takes to its square, and all of them on a jump.
const SLIDE_MS = 260;
const JUMP_MS = 600;

const still = (): boolean =>
  window.matchMedia('(prefers-reduced-motion: reduce)').matches;

const picture = (piece: string): string => {
  const colour = piece === piece.toUpperCase() ? 'w' : 'b';
  return `/p/img/chess/${colour}${piece.toUpperCase()}.svg`;
};

const pieceImage = (piece: string): HTMLImageElement => {
  const image = document.createElement('img');
  image.src = picture(piece);
  image.alt = '';
  return image;
};

/** Where each piece that shows up on a square came from: the nearest square
 * that lost the same piece (two of them when castling). A new queen comes from
 * the pawn's square. */
const origins = (
  before: string,
  now: string,
  moved: number[],
): Map<number, number> => {
  const left = new Set<number>();
  for (let i = 0; i < 64; i++) {
    if (before[i] !== '.' && before[i] !== now[i]) left.add(i);
  }
  const from = new Map<number, number>();
  const far = (a: number, b: number): number =>
    Math.hypot((a % 8) - (b % 8), (a >> 3) - (b >> 3));
  for (let i = 0; i < 64; i++) {
    if (now[i] === '.' || now[i] === before[i]) continue;
    const near = [...left]
      .filter((square) => before[square] === now[i])
      .sort((a, b) => far(a, i) - far(b, i))[0];
    if (near !== undefined) {
      from.set(i, near);
      left.delete(near);
    } else if (i === moved[1]) {
      from.set(i, moved[0]);
    }
  }
  return from;
};

const initGame = (root: HTMLElement): void => {
  const positions: Position[] = JSON.parse(root.dataset.positions || '[]');
  const squares = all('.legend-board > span', root);
  const move = root.querySelector<HTMLElement>('[data-replay-move]');
  const text = root.querySelector<HTMLElement>('[data-replay-text]');
  const play = root.querySelector<HTMLElement>('[data-replay-play]');
  const playText = play?.querySelector<HTMLElement>('span:last-child');
  const playIcon = play?.querySelector<HTMLElement>('.bi');
  const playLabel = playText?.textContent || '';
  const board = root.querySelector<HTMLElement>('.legend-board');
  const white = root.querySelector<HTMLElement>('[data-replay-white]');
  const score = root.querySelector<HTMLElement>('[data-replay-score]');
  const last = positions.length - 1;
  let at = Number(root.dataset.at);
  // Whether it has moved: the first play starts the game from the beginning.
  let touched = false;
  let running = false;
  // Changes with every start and stop, so an old timer knows it's over.
  let run = 0;

  const goTo = (value: number): void => {
    const before = positions[at].board;
    const target = Math.min(Math.max(value, 0), last);
    const jump = Math.abs(target - at) > 1;
    const ahead = target > at;
    const same = target === at;
    at = target;
    touched = true;
    if (same) return;
    const now = positions[at];
    const from = origins(before, now.board, now.moved);
    const calm = still();
    squares.forEach((square, index) => {
      square.classList.toggle('moved', now.moved.includes(index));
      square.classList.toggle('check', now.check === index);
      square.classList.toggle('fell', now.fell === index);
      square.classList.toggle('good', now.good && now.moved[1] === index);
      const piece = now.board[index];
      if (piece === before[index]) return;
      square.replaceChildren();
      if (piece === '.') return;
      const image = pieceImage(piece);
      square.append(image);
      if (calm) return;
      const start = from.get(index);
      if (start === undefined) {
        // Back from being taken.
        image.animate([{opacity: 0}, {opacity: 1}], SLIDE_MS);
        return;
      }
      const x = ((start % 8) - (index % 8)) * 100;
      const y = ((start >> 3) - (index >> 3)) * 100;
      image.animate(
        [
          {transform: `translate(${x}%, ${y}%)`, zIndex: 2},
          {transform: 'none', zIndex: 2},
        ],
        {duration: jump ? JUMP_MS : SLIDE_MS, easing: 'ease-in-out'},
      );
      if (jump || !ahead || before[index] === '.') return;
      const taken = pieceImage(before[index]);
      taken.className = 'gone';
      square.prepend(taken);
      taken
        .animate(
          [
            {opacity: 1, transform: 'none'},
            {opacity: 1, transform: 'none', offset: 0.5},
            {opacity: 0, transform: 'scale(1.5) rotate(25deg)'},
          ],
          {duration: SLIDE_MS * 1.6, fill: 'forwards'},
        )
        .finished.then(() => taken.remove())
        .catch(() => {});
    });
    // The table shakes when the king falls.
    if (now.fell !== null && !calm) {
      board?.animate(
        [0, -5, 5, -3, 3, 0].map((x) => ({transform: `translateX(${x}px)`})),
        {duration: 380, delay: jump ? JUMP_MS : SLIDE_MS},
      );
    }
    if (white && now.white !== null) white.style.height = `${now.white}%`;
    if (score) score.textContent = now.score;
    if (move) move.textContent = now.move;
    if (text) text.textContent = now.text;
  };

  const setRunning = (value: boolean): void => {
    running = value;
    run++;
    if (playText) {
      playText.textContent = value ? play?.dataset.pause || '' : playLabel;
    }
    playIcon?.classList.toggle('bi-play-fill', !value);
    playIcon?.classList.toggle('bi-pause-fill', value);
  };

  const next = (mine: number): void => {
    if (mine !== run) return;
    goTo(at + 1);
    if (at >= last) {
      setRunning(false);
      return;
    }
    later(() => next(mine), positions[at].text ? TEXT_MS : STEP_MS);
  };

  play?.addEventListener('click', () => {
    if (running) {
      setRunning(false);
      return;
    }
    if (!touched || at >= last) goTo(0);
    setRunning(true);
    const mine = run;
    later(() => next(mine), STEP_MS);
  });
  for (const key of all('[data-replay-go]', root)) {
    key.addEventListener('click', () => {
      setRunning(false);
      const go = key.dataset.replayGo || '';
      if (go === 'start') goTo(0);
      else if (go === 'end') goTo(last);
      else goTo(at + Number(go));
    });
  }
};

export const initReplay = (): void => {
  for (const root of all('[data-replay]')) initGame(root);
  const cabinet = document.querySelector<HTMLElement>('[data-cabinet]');
  if (!cabinet || still()) return;
  // The medals wait for the reader.
  cabinet.classList.add('waiting');
  const watcher = new IntersectionObserver(
    (entries) => {
      if (!entries.some((entry) => entry.isIntersecting)) return;
      watcher.disconnect();
      cabinet.classList.replace('waiting', 'opened');
    },
    {rootMargin: '0px 0px -25% 0px'},
  );
  watcher.observe(cabinet);
  pageSignal().addEventListener('abort', () => watcher.disconnect());
};
