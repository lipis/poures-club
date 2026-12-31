// The random segments of Poures TV (control/tv_segments.py, templates/tv/spot/). Most of them ask
// something, and whoever sits at the table has a few seconds to say it first: then the screen says
// it too. In the meantime a face comes out of the fog, a page of teletext looks for its number, or
// the letters on the board of an airport turn until they are the right ones.
import {all} from '../common/dom';
import {later} from '../common/page';
import {still} from './eggs';

const DOTS = [5, 7, 10, 14, 20, 30, 46]; // of a face, next to each other
const TURN = 55; // ms, for a letter on the board, or a page of teletext
const ROWS = 5; // letters later the next line of the board stops
const PAGE = 100; // the first one of teletext
const PAGES = 26; // that go by, before the right one
const LETTERS = 'ΑΒΓΔΕΖΗΘΚΛΜΝΞΠΡΣΤΦΧΨΩ0123456789';

type Cell = {cell: HTMLElement; text: string; from: number};

const randomOf = (text: string): string =>
  text[Math.floor(Math.random() * text.length)];

/** The face of somebody in a few big dots, and then in more and more of them. */
const clearUp = (fog: HTMLElement, seconds: number): void => {
  const image = fog.querySelector('img');
  const canvas = fog.querySelector('canvas');
  const paper = canvas?.getContext('2d');
  if (!image || !canvas || !paper) return;
  const paint = (dots: number): void => {
    const side = Math.min(image.naturalWidth, image.naturalHeight);
    if (!side) return;
    canvas.width = dots;
    canvas.height = dots;
    paper.drawImage(
      image,
      (image.naturalWidth - side) / 2,
      (image.naturalHeight - side) / 2,
      side,
      side,
      0,
      0,
      dots,
      dots,
    );
  };
  let dots = DOTS[0];
  const next = (): void => paint(dots);
  // A picture that comes late is as clear as it would have been by now.
  if (image.complete) next();
  else image.addEventListener('load', next, {once: true});
  DOTS.forEach((many, step) => {
    later(
      () => {
        dots = many;
        next();
      },
      (step * seconds * 1000) / DOTS.length,
    );
  });
};

const lookFor = (page: HTMLElement): void => {
  const right = Number(page.dataset.page);
  for (let step = 0; step < PAGES; step += 1)
    later(() => {
      const number = PAGE + ((right - PAGE) * step) / (PAGES - 1);
      page.textContent = String(Math.round(number));
    }, step * TURN);
};

/** Every line of the board, from the left to the right. A gap between two words stays one. */
const turn = (cells: Cell[], step = 0): void => {
  for (const {cell, text, from} of cells)
    cell.textContent = [...text]
      .map((one, at) =>
        at < step - from || one === ' ' ? one : randomOf(LETTERS),
      )
      .join('');
  const isOver = cells.every(({text, from}) => step - from >= text.length);
  if (!isOver && cells[0].cell.isConnected)
    later(() => turn(cells, step + 1), TURN);
};

/** It is on. */
export const openSegment = (spot: HTMLElement): void => {
  const seconds = Number(
    spot.querySelector<HTMLElement>('[data-tells]')?.dataset.tells,
  );
  if (!seconds) return; // an ad like all the others
  later(() => spot.classList.add('is-told'), seconds * 1000);
  for (const fog of all('[data-fog]', spot)) clearUp(fog, seconds);
  if (still()) return;
  for (const page of all('[data-page]', spot)) lookFor(page);
  const cells = all('[data-flap]', spot).map((cell) => {
    const line = cell.closest('li');
    const row = [...(line?.parentElement?.children ?? [])].indexOf(
      line as Element,
    );
    return {cell, text: cell.textContent ?? '', from: row * ROWS};
  });
  if (cells.length) turn(cells);
};
