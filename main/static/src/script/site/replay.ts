// A chess game that is played again: the famous ones on the hidden tributes
// (/magnus/, /kasparov/ and /crossover/) and the nicest one of each of us on
// their chess profile. The page has every position (legends.replay and
// chess_profile.replay), this puts them on the board. A board opens at its big
// moment and plays on from there. On the profile the clocks of the two follow,
// and so does the slider over the line of who was winning.
import {all} from '../common/dom';
import {later} from '../common/page';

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
  /** Whoever made the move, and what the clocks of White and Black say. */
  by?: 'w' | 'b' | null;
  clocks?: string[];
}

// From one move to the next, and after Play is pressed.
const STEP_MS = 900;
const FIRST_MS = 300;
// A longer look at a move with something to read, by how much there is.
const readMs = (text: string): number =>
  Math.min(1000 + text.length * 40, 3600);
// How long a piece takes to its square, and all of them on a jump.
const SLIDE_MS = 260;
const JUMP_MS = 600;

const still = (): boolean =>
  window.matchMedia('(prefers-reduced-motion: reduce)').matches;

// The board that is playing: another one that starts stops it.
let stopPlaying = (): void => {};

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
  const squares = all('[data-replay-board] > span', root);
  const move = root.querySelector<HTMLElement>('[data-replay-move]');
  const text = root.querySelector<HTMLElement>('[data-replay-text]');
  const play = root.querySelector<HTMLElement>('[data-replay-play]');
  const playText = play?.querySelector<HTMLElement>('span:last-child');
  const playIcon = play?.querySelector<HTMLElement>('.bi');
  const board = root.querySelector<HTMLElement>('[data-replay-board]');
  const white = root.querySelector<HTMLElement>('[data-replay-white]');
  const score = root.querySelector<HTMLElement>('[data-replay-score]');
  const slider = root.querySelector<HTMLInputElement>('[data-replay-slider]');
  const last = positions.length - 1;
  let at = Number(root.dataset.at);
  let running = false;
  // Changes with every start and stop, so an old timer knows it's over.
  let run = 0;

  // What the keys say and which of them have somewhere to go.
  const showKeys = (): void => {
    const state = running
      ? 'pause'
      : at === 0
        ? 'start'
        : at < last
          ? 'on'
          : 'again';
    if (playText) playText.textContent = play?.dataset[state] || '';
    playIcon?.classList.toggle('bi-pause-fill', state === 'pause');
    playIcon?.classList.toggle('bi-arrow-counterclockwise', state === 'again');
    playIcon?.classList.toggle(
      'bi-play-fill',
      state === 'start' || state === 'on',
    );
    for (const key of all<HTMLButtonElement>('[data-replay-go]', root)) {
      const back =
        key.dataset.replayGo === 'start' || key.dataset.replayGo === '-1';
      key.disabled = at === (back ? 0 : last);
    }
  };

  const goTo = (value: number): void => {
    const before = positions[at].board;
    const target = Math.min(Math.max(value, 0), last);
    const jump = Math.abs(target - at) > 1;
    const ahead = target > at;
    if (target === at) return;
    at = target;
    const now = positions[at];
    const from = origins(before, now.board, now.moved);
    const calm = still();
    // The pieces themselves go from square to square: a new picture could come
    // in late and leave its square empty.
    const pieces = squares.map((square) => {
      square.querySelector('.gone')?.remove();
      return square.querySelector('img');
    });
    squares.forEach((square, index) => {
      square.classList.toggle('moved', now.moved.includes(index));
      square.classList.toggle('check', now.check === index);
      square.classList.toggle('fell', now.fell === index);
      square.classList.toggle('good', now.good && now.moved[1] === index);
      const piece = now.board[index];
      if (piece === before[index]) return;
      // Whoever moved on to another square is taken along from there.
      if (pieces[index]?.parentElement === square) pieces[index].remove();
      if (piece === '.') return;
      const start = from.get(index);
      const same = start !== undefined && before[start] === piece;
      const image = (same && pieces[start]) || pieceImage(piece);
      for (const old of image.getAnimations()) old.cancel();
      square.append(image);
      if (calm) return;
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
      const taken = pieces[index];
      if (!taken) return;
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
    if (slider) slider.value = String(at);
    for (const clock of all('[data-replay-clock]', root)) {
      const which = clock.dataset.replayClock === 'w' ? 0 : 1;
      clock.textContent = now.clocks?.[which] || '';
    }
    for (const player of all('[data-replay-by]', root)) {
      player.classList.toggle('is-on', player.dataset.replayBy === now.by);
    }
    showKeys();
  };

  const setRunning = (value: boolean): void => {
    running = value;
    run++;
    showKeys();
  };
  const stop = (): void => {
    if (running) setRunning(false);
  };

  const next = (mine: number): void => {
    if (mine !== run) return;
    goTo(at + 1);
    if (at >= last) {
      setRunning(false);
      return;
    }
    const {text: words} = positions[at];
    later(() => next(mine), words ? readMs(words) : STEP_MS);
  };

  play?.addEventListener('click', () => {
    if (running) {
      setRunning(false);
      return;
    }
    stopPlaying();
    stopPlaying = stop;
    // Over: from the top, with a look at the board first.
    const again = at >= last;
    if (again) goTo(0);
    setRunning(true);
    const mine = run;
    later(() => next(mine), again ? readMs(positions[0].text) : FIRST_MS);
  });
  for (const key of all('[data-replay-go]', root)) {
    key.addEventListener('click', () => {
      stop();
      const go = key.dataset.replayGo || '';
      if (go === 'start') goTo(0);
      else if (go === 'end') goTo(last);
      else goTo(at + Number(go));
    });
  }
  slider?.addEventListener('input', () => {
    stop();
    goTo(Number(slider.value));
  });
};

export const initReplay = (): void => {
  for (const root of all('[data-replay]')) initGame(root);
};
