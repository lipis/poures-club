// The famous chess games on the hidden tributes (/magnus/, /kasparov/): the
// page has every position (legends.replay), this puts them on the board.
import {all} from '../common/dom';
import {later} from '../common/page';

interface Position {
  board: string;
  moved: number[];
  move: string;
  text: string;
}

// A move, and a longer look at one with something to read.
const STEP_MS = 650;
const TEXT_MS = 3800;

const picture = (piece: string): string => {
  const colour = piece === piece.toUpperCase() ? 'w' : 'b';
  return `/p/img/chess/${colour}${piece.toUpperCase()}.svg`;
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
  const last = positions.length - 1;
  let at = Number(root.dataset.at);
  // Whether it has moved: the first play starts the game from the beginning.
  let touched = false;
  let running = false;
  // Changes with every start and stop, so an old timer knows it's over.
  let run = 0;

  const goTo = (value: number): void => {
    const before = positions[at].board;
    at = Math.min(Math.max(value, 0), last);
    touched = true;
    const now = positions[at];
    squares.forEach((square, index) => {
      square.classList.toggle('moved', now.moved.includes(index));
      const piece = now.board[index];
      if (piece === before[index]) return;
      square.replaceChildren();
      if (piece === '.') return;
      const image = document.createElement('img');
      image.src = picture(piece);
      image.alt = '';
      square.append(image);
    });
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
};
