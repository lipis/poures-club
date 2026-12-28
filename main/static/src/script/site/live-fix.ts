// The score by hand (live/boxes.html), for whoever comes back to the match after a few games
// or opens one that is on already: plus and minus for the games of every set and for the
// points. It offers only what can happen in tennis, and the next set comes when the one
// before it is over. live_score.py has the last word.
import {all} from '../common/dom';

const CALLS = ['0', '15', '30', '40', 'Ad'];
const FORTY = 3;
const ADVANTAGE = 4;
const TIE_BREAK = 7;
const SUPER_TIE_BREAK = 10;

type Pair = [number, number];

const inputs = (row: HTMLElement): HTMLInputElement[] =>
  all<HTMLInputElement>('[data-fix] input', row);

const pairOf = (row: HTMLElement): Pair =>
  inputs(row).map((input) => Number(input.value)) as Pair;

/** What it was when the box opened. */
const wasOf = (row: HTMLElement): Pair =>
  inputs(row).map((input) => Number(input.dataset.was)) as Pair;

const put = (row: HTMLElement, pair: Pair): void => {
  inputs(row).forEach((input, side) => {
    input.value = String(pair[side]);
  });
};

/** A row that isn't there isn't sent, and keeps its numbers in case it comes back. */
const showRow = (row: HTMLElement | null, isOn: boolean): void => {
  if (!row) return;
  row.hidden = !isOn;
  for (const input of all<HTMLInputElement>('input', row))
    input.disabled = !isOn;
};

const canBeGames = (pair: Pair): boolean => {
  const high = Math.max(...pair);
  const low = Math.min(...pair);
  return low >= 0 && (high <= 6 || (high === 7 && (low === 5 || low === 6)));
};

/** Who has won this set, 6–4, 7–5 or 7–6, or null. */
const winnerOf = (row: HTMLElement): number | null => {
  const pair = pairOf(row);
  const was = wasOf(row);
  const high = Math.max(...pair);
  const low = Math.min(...pair);
  // A super tie-break is one to nil, as it was played.
  const isSuper = 'super' in row.dataset && String(pair) === String(was);
  const isWon = isSuper || high === 7 || (high === 6 && low <= 4);
  return isWon ? pair.indexOf(high) : null;
};

/** The points after plus or minus one of `side`, or null when there is no such score.
 * `to`: what wins the tie-break they are in, or 0. */
const stepPoints = (
  now: Pair,
  side: number,
  by: number,
  to: number,
): Pair | null => {
  const next: Pair = [...now];
  const other = 1 - side;
  next[side] += by;
  if (!to && now[other] === ADVANTAGE) {
    // It is lost with a point of the other one, and is nothing without their forty.
    next[other] = FORTY;
    if (by > 0) next[side] = FORTY;
  }
  const high = Math.max(...next);
  const low = Math.min(...next);
  const isFine = to
    ? high < to || high - low < 2
    : high <= FORTY || (high === ADVANTAGE && low === FORTY);
  return low >= 0 && isFine ? next : null;
};

class Box {
  readonly form: HTMLFormElement;
  readonly sets: HTMLElement[];
  readonly points: HTMLElement | null;
  readonly serves: HTMLElement | null;

  constructor(dialog: Element) {
    this.form = dialog.querySelector('form') as HTMLFormElement;
    this.sets = all('[data-fix-set]', dialog);
    this.points = dialog.querySelector<HTMLElement>('[data-fix-points]');
    this.serves = dialog.querySelector<HTMLElement>('[data-fix-serves]');
  }

  private get servers(): HTMLInputElement[] {
    return this.serves ? all<HTMLInputElement>('input', this.serves) : [];
  }

  /** The sets until now, and whether the last of them is still being played. */
  private get played(): {rows: HTMLElement[]; isOn: boolean} {
    const won = [0, 0];
    for (const [index, row] of this.sets.entries()) {
      const rows = this.sets.slice(0, index + 1);
      const side = winnerOf(row);
      if (side === null) return {rows, isOn: true};
      won[side] += 1;
      if (won[side] === Number(this.form.dataset.toWin))
        return {rows, isOn: false};
    }
    return {rows: this.sets, isOn: false};
  }

  private get tieBreak(): number {
    const {rows, isOn} = this.played;
    const games = String(pairOf(rows[rows.length - 1]));
    if (!isOn) return 0;
    if (games === '6,6') return TIE_BREAK;
    return 'super' in this.form.dataset && games === '0,0'
      ? SUPER_TIE_BREAK
      : 0;
  }

  /** The row that a button changes and what it would make of it, or null. */
  private after(button: HTMLElement): [HTMLElement, Pair] | null {
    const row = button.closest<HTMLElement>('.fix-row');
    const step = button.closest<HTMLElement>('[data-fix]');
    if (!row || !step) return null;
    const side = all('[data-fix]', row).indexOf(step);
    const by = Number(button.dataset.fixBy);
    let next: Pair | null = pairOf(row);
    if (row === this.points) next = stepPoints(next, side, by, this.tieBreak);
    else {
      next[side] += by;
      if (!canBeGames(next)) next = null;
    }
    return next && [row, next];
  }

  open(): void {
    this.form.reset();
    for (const row of [...this.sets, this.points])
      if (row) put(row, wasOf(row));
    this.show();
  }

  step(button: HTMLElement): void {
    const found = this.after(button);
    if (!found) return;
    put(...found);
    if (found[0] !== this.points) this.nextGame();
    this.show();
  }

  /** Another number of games, so it is 0–0 again, and the serve goes by turns. */
  private nextGame(): void {
    if (this.points) put(this.points, [0, 0]);
    const first = this.servers.findIndex((server) => server.defaultChecked);
    if (first < 0) return;
    const count = (pair: (row: HTMLElement) => Pair): number =>
      this.sets.flatMap(pair).reduce((sum, games) => sum + games, 0);
    const turns = Math.abs(count(pairOf) - count(wasOf));
    this.servers[(first + turns) % 2].checked = true;
  }

  /** What there is to see, and what every button can do. */
  show(): void {
    const {rows, isOn} = this.played;
    const isTie = this.tieBreak > 0;
    for (const row of this.sets) showRow(row, rows.includes(row));
    showRow(this.serves, isOn);
    // Points mean something once somebody serves.
    const isServed = this.servers.some((server) => server.checked);
    showRow(this.points, isOn && isServed);
    for (const input of all<HTMLInputElement>('[data-fix] input', this.form)) {
      const isCall = !isTie && this.points?.contains(input);
      const output = input.parentElement?.querySelector('output');
      if (output)
        output.textContent = isCall ? CALLS[Number(input.value)] : input.value;
    }
    for (const button of all<HTMLButtonElement>('[data-fix-by]', this.form))
      button.disabled = !this.after(button);
  }
}

/** The box starts from the score there is now, not from what was typed before. */
export const openFix = (dialog: Element): void => new Box(dialog).open();

/** A tap on plus or minus, or on who serves. */
export const changeFix = (target: Element): void => {
  const dialog = target.closest('.pad-fix');
  if (!dialog) return;
  const box = new Box(dialog);
  const button = target.closest<HTMLElement>('[data-fix-by]');
  if (button) box.step(button);
  else box.show();
};
