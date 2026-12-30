// A match again on Poures TV, point by point (templates/tv/replay.html). The server has worked
// out all of it (control/tv_replay.py): what is on the scoreboard every time that the score
// stands still, who stands where, who wins the point that comes and how many seconds it takes.
// Here is only the clock: whoever turns it on in the middle sees the point that everybody else
// sees, and fast forward is the same clock, a lot quicker. The ball is the one of the live
// matches (live-stage.ts).
import {all} from '../common/dom';
import {pageSignal} from '../common/page';
import {Stage} from './live-stage';

type Place = {what: string; move: string; near: boolean; x: number; y: number};
type Big = {what: string; side: number | null; text: string};
type Moment = {
  sets: number[][];
  ties: (number | null)[][];
  won: (number | null)[]; // who has won each set, and null for the one that they play
  points: string[];
  serves: number | null;
  big: Big | null; // what the next point is worth
  tag: string;
  says: string; // the umpire
  spots: number[]; // which of the places each of them stands on
  set: number; // from 0
  over: boolean;
  wins: number | null; // who wins the point, or nobody plays
  ready: number; // seconds before the serve
  shots: number;
  lasts: number;
};
type Film = {
  length: number;
  pace: number;
  places: Place[];
  moments: Moment[];
};

// Fast forward: how many times faster. A bit slower where somebody could break, and at a set
// point or a match point it lets go by itself, for those are the ones to see.
const FAST = 9;
const FAST_AT_BREAK = 3;
const LEAP = 10; // seconds, back or ahead, with a key
const DROP = 60; // times faster: the ball of a point that they have left is on the ground
const LONG = 14; // letters that need the whole wall behind the court
const GAP = 500; // ms. Nobody was looking for longer than that: the clock waited for them.

/** The same one again, or the next show about it, doesn't need it twice. */
const asked = new Map<string, Promise<string>>();

const ask = (url: string): Promise<string> => {
  const known = asked.get(url);
  if (known) return known;
  const answer = fetch(url, {
    credentials: 'same-origin',
    signal: pageSignal(),
  }).then((response) => (response.ok ? response.text() : ''));
  asked.set(url, answer);
  answer.catch(() => asked.delete(url));
  return answer;
};

/** So that it is here when its turn comes. */
export const prepare = (scenes: HTMLElement[]): void => {
  for (const scene of scenes)
    for (const {dataset} of all('[data-replay]', scene))
      void ask(dataset.replay || '').catch(() => {});
};

export class Replay {
  readonly url: string;
  isOver = false; // or it never came
  isFast = false;
  at: number; // seconds from the beginning
  private readonly host: HTMLElement;
  private film: Film | null = null;
  private stage: Stage | null = null;
  private starts: number[] = [];
  private index = -1;
  private hasServed = false;
  private isHeld = false; // somebody has their finger on the line
  private last = 0;

  constructor(host: HTMLElement, at = 0) {
    this.host = host;
    this.url = host.dataset.replay || '';
    this.at = at;
    void this.load();
  }

  private async load(): Promise<void> {
    let html = '';
    try {
      html = await ask(this.url);
    } catch {
      // No signal, or they have left the page.
    }
    const template = document.createElement('template');
    template.innerHTML = html;
    const inside = template.content.querySelector<HTMLElement>('.rp-in');
    const data = inside?.querySelector('[data-rp-film]')?.textContent;
    if (!inside || !data) {
      this.isOver = true;
      return;
    }
    const film: Film = JSON.parse(data);
    let start = 0;
    this.starts = film.moments.map(({lasts}) => {
      start += lasts;
      return start - lasts;
    });
    this.host.replaceChildren(inside);
    this.stage = new Stage(inside);
    this.film = film;
    const line = inside.querySelector<HTMLInputElement>('[data-rp-seek]');
    line?.addEventListener('pointerdown', () => {
      this.isHeld = true;
    });
    for (const event of ['pointerup', 'pointercancel', 'change'])
      line?.addEventListener(event, () => {
        this.isHeld = false;
      });
    line?.addEventListener('input', () => this.seek(Number(line.value)));
    this.seek(Math.min(this.at, film.length - 1));
  }

  /** The seconds that are left, when nobody is in a hurry. */
  get left(): number {
    return this.film ? this.film.length - this.at : 1;
  }

  /** Goes on by as much time as has passed. */
  tick(): void {
    const now = performance.now();
    const passed = now - this.last;
    this.last = now;
    const {film} = this;
    if (!film || this.isOver || this.isHeld || passed > GAP) return;
    const speed = this.isFast ? this.speedAt(this.index) : 1;
    const isRacing = speed > 1;
    this.host.toggleAttribute('data-racing', isRacing);
    this.at += (passed / 1000) * speed;
    if (this.at >= film.length) this.isOver = true;
    else this.play(isRacing);
  }

  private play(isRacing: boolean): void {
    const {film, starts, stage} = this;
    if (!film || !stage) return;
    let next = Math.max(0, this.index);
    while (next + 1 < starts.length && this.at >= starts[next + 1]) next += 1;
    // It flies by up to the next point that decided something, and never over it.
    if (isRacing)
      for (let one = this.index + 1; one <= next; one += 1)
        if (this.speedAt(one) < FAST) {
          next = one;
          this.at = starts[one];
        }
    if (next !== this.index) this.enter(next);
    const moment = film.moments[next];
    const into = this.at - starts[next];
    if (this.hasServed || moment.wins === null || into < moment.ready) return;
    if (stage.isBusy && !isRacing) return;
    this.hasServed = true;
    if (isRacing) return;
    stage.pace = film.pace;
    void stage.finish(moment.wins, moment.shots).then(() => {
      // The new score comes with the end of the rally, while they still stand there.
      if (this.index === next) this.write(film.moments[next + 1]);
    });
  }

  /** Of fast forward, at this moment. */
  private speedAt(index: number): number {
    const moment = this.film?.moments[index];
    if (moment?.over) return 1; // for the winner
    const what = moment?.wins === null ? '' : moment?.big?.what;
    if (!what) return FAST;
    return what === 'break' ? FAST_AT_BREAK : 1;
  }

  /** To these seconds of it. */
  seek(at: number): void {
    const {film, starts} = this;
    if (!film) return;
    this.at = Math.max(0, Math.min(film.length - 0.5, at));
    this.isOver = false;
    this.last = performance.now();
    if (this.stage) this.stage.pace = DROP;
    const index = starts.findLastIndex((start) => start <= this.at);
    this.enter(index);
    this.show();
  }

  leap(by: 1 | -1): void {
    this.seek(this.at + by * LEAP);
  }

  hurry(): void {
    this.isFast = !this.isFast;
  }

  /** The line under it: how much of it is over. */
  show(): void {
    const line = this.host.querySelector<HTMLInputElement>('[data-rp-seek]');
    const {film} = this;
    if (!film || !line) return;
    this.host.style.setProperty('--done', String(this.at / film.length));
    if (!this.isHeld) line.value = String(this.at);
  }

  /** They walk to their places for the next point. */
  private enter(index: number): void {
    const {film} = this;
    if (!film) return;
    this.index = index;
    this.hasServed = false;
    const moment = film.moments[index];
    this.host.dataset.state = moment.over ? 'over' : moment.shots ? 'play' : '';
    moment.spots.forEach((place, side) => {
      const {what, move, near, x, y} = film.places[place];
      const player = this.host.querySelector<SVGElement>(`#ct-player-${side}`);
      if (!player) return;
      player.setAttribute(
        'class',
        `ct-player is-${what}${near ? ' is-near' : ''}`,
      );
      player.style.transform = move;
      player.dataset.x = String(x);
      player.dataset.y = String(y);
    });
    this.write(moment);
    this.stage?.rest();
  }

  private write(moment: Moment): void {
    const {film, host} = this;
    if (!film) return;
    const {sets, ties, won, points, serves, big, tag, says, over} = moment;
    const winner = moment.spots.findIndex(
      (place) => film.places[place].what === 'won',
    );
    all('[data-rp-row]', host).forEach((row, side) => {
      row.classList.toggle('is-serving', serves === side);
      row.classList.toggle('has-big', big?.side === side);
      row.classList.toggle('is-lost', over && winner !== side);
      all('[data-rp-set]', row).forEach((cell, n) => {
        const isHere = n < sets.length;
        cell.hidden = !isHere;
        if (!isHere) return;
        const small = ties[n][side];
        cell.textContent = String(sets[n][side]);
        if (small !== null) {
          const tie = document.createElement('sup');
          tie.textContent = String(small);
          cell.append(tie);
        }
        cell.classList.toggle('is-now', won[n] === null);
        cell.classList.toggle('is-taken', won[n] === side);
      });
      const cell = row.querySelector('[data-rp-points]');
      cell?.classList.toggle('lb-tick', over);
      if (cell) cell.textContent = over ? '' : points[side];
      if (cell && winner === side) {
        const tick = document.createElement('i');
        tick.className = 'bi bi-check-lg';
        cell.append(tick);
      }
    });
    this.say(says);
    this.writeWall(big, tag);
    const party = host.querySelector<HTMLElement>('[data-rp-party]');
    if (party) party.hidden = !over;
    host
      .querySelector('[data-rp-seek]')
      ?.setAttribute(
        'aria-valuetext',
        sets.map((games) => games.join('–')).join(' '),
      );
  }

  private say(words: string): void {
    const call = this.host.querySelector<HTMLElement>('[data-rp-says]');
    const span = call?.querySelector('span');
    if (!call || !span || span.textContent === words) return;
    span.textContent = words;
    call.classList.add('is-quiet');
    void call.offsetWidth; // so that it comes in again
    call.classList.toggle('is-quiet', !words);
  }

  /** What the point is worth, under the score and on the wall behind the court. */
  private writeWall(big: Big | null, tag: string): void {
    const sign = this.host.querySelector<HTMLElement>('[data-rp-tag]');
    const text = big?.text || tag;
    if (sign) {
      sign.textContent = text;
      sign.className = `lb-tag is-${big?.what || (tag && 'tiebreak')}`;
      sign.hidden = !text;
    }
    const wall = this.host.querySelector('#ct-board');
    wall?.classList.toggle('is-big', Boolean(big));
    all('text', wall ?? undefined).forEach((one, n) => {
      const isMiddle = n === 1;
      const name = isMiddle ? 'POURES TV' : 'POURES CLUB';
      const isAlone = Boolean(big && big.text.length > LONG);
      one.textContent = isAlone && !isMiddle ? '' : big?.text || name;
    });
  }
}
