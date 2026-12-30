// The score of a Slam match again, point by point, in a box over the page (Lipis, 2026-12-30:
// "choosing the speed as well", "score only"). The server has worked out all of it
// (control/score_replay.py): what was on the scoreboard every time that the score stood still, and
// how many seconds it stays there, in the whole match and in its key moments. Here is only the
// clock, as fast as they want it.
//
// Any page can have a button for one (templates/live/again.html), and until somebody presses it
// there is nothing of the match on that page.
import {keepAwake} from '../common/awake';
import {all, on} from '../common/dom';
import {pageSignal} from '../common/page';
import {type Board, writeBoard, writeTag} from './again-board';
import {
  clockText,
  firstOf,
  leftAfter,
  nextOf,
  SPEEDS,
  seconds,
  type Timed,
} from './replay-clock';

type Moment = Board &
  Timed & {
    tag: [string, string] | null; // what it says under the rows, and the look of that
    big: number | null; // whose point is worth more than any other
    took: number | null; // who won the point before
    says: string; // the umpire
    clock: string; // the time of the match
  };
type Film = {
  moments: Moment[];
  winner: number | null; // nobody, when they stopped before the end
  final: boolean;
};

const SPEED_KEY = 'replay-speed';
const READ = 0.6; // seconds: what is there for less than that nobody can read
const FLASH_MS = 650;
const POP_MS = 380;
const SPRING = 'cubic-bezier(0.3, 1.6, 0.5, 1)';

const isStill = (): boolean =>
  window.matchMedia('(prefers-reduced-motion: reduce)').matches;

const savedSpeed = (): number => {
  try {
    const speed = Number(localStorage.getItem(SPEED_KEY));
    return SPEEDS.includes(speed) ? speed : SPEEDS[0];
  } catch {
    return SPEEDS[0]; // private browsing
  }
};

class Player {
  isOn = false;
  private at = 0; // the number of the moment that is on the board
  private speed = savedSpeed();
  private isKey = false; // only the key moments
  private isHeld = false; // somebody has their finger on the line
  private timer = 0;
  private readonly film: Film;
  private readonly root: HTMLElement;
  private readonly line: HTMLInputElement;

  constructor(root: HTMLElement, film: Film) {
    this.root = root;
    this.film = film;
    this.line = this.part('[data-rp-seek]');
    this.listen();
    this.show(0);
    this.play();
  }

  private part<T extends HTMLElement>(selector: string): T {
    return this.root.querySelector<T>(selector) as T;
  }

  private get last(): number {
    return this.film.moments.length - 1;
  }

  private listen(): void {
    const {line} = this;
    this.part('[data-rs-play]').addEventListener('click', () => this.toggle());
    // As on any player, the picture itself is the largest button.
    this.part('[data-rs-scene]').addEventListener('click', () => this.toggle());
    this.part('[data-rs-speed]').addEventListener('click', () => this.faster());
    this.part('[data-rs-key]').addEventListener('click', () => this.pick());
    line.addEventListener('pointerdown', () => {
      this.isHeld = true;
    });
    for (const event of ['pointerup', 'pointercancel', 'change'])
      line.addEventListener(event, () => {
        this.isHeld = false;
        this.plan();
      });
    line.addEventListener('input', () => this.seek(Number(line.value)));
  }

  /** With the keys, a point back or ahead. */
  press(event: KeyboardEvent): void {
    const {key, target} = event;
    const by = key === 'ArrowRight' ? 1 : key === 'ArrowLeft' ? -1 : 0;
    if (by && target !== this.line) this.seek(this.at + by);
    else if (key !== ' ' || (target as Element).closest('button, a')) return;
    else this.toggle();
    event.preventDefault();
  }

  play(): void {
    if (this.at === this.last) this.show(this.first);
    this.isOn = true;
    this.draw();
    this.plan();
  }

  pause(): void {
    this.isOn = false;
    window.clearTimeout(this.timer);
    this.draw();
  }

  private toggle(): void {
    if (this.isOn) this.pause();
    else this.play();
  }

  /** It waits while nobody can see it, and while somebody holds the line. */
  plan(): void {
    window.clearTimeout(this.timer);
    if (!this.isOn || this.isHeld || document.hidden) return;
    this.timer = window.setTimeout(() => this.goOn(), this.stays * 1000);
  }

  /** The seconds of this moment. One that isn't a key moment has some too, when they have gone
   * there themselves. */
  private get stays(): number {
    const moment = this.film.moments[this.at];
    return (seconds(moment, this.isKey) || moment.lasts) / this.speed;
  }

  private goOn(): void {
    this.show(nextOf(this.film.moments, this.at, this.isKey));
    if (this.at === this.last) this.pause();
    else this.plan();
  }

  private get first(): number {
    return firstOf(this.film.moments, this.isKey);
  }

  private seek(at: number): void {
    this.show(Math.max(0, Math.min(this.last, at)));
    if (this.at === this.last) this.pause();
    else this.plan();
  }

  private faster(): void {
    this.speed = SPEEDS[(SPEEDS.indexOf(this.speed) + 1) % SPEEDS.length];
    try {
      localStorage.setItem(SPEED_KEY, String(this.speed));
    } catch {
      // Private browsing: it is only for now.
    }
    this.draw();
    this.plan();
  }

  /** The key moments, from here on: from the beginning, when none are left. */
  private pick(): void {
    const {moments} = this.film;
    this.isKey = !this.isKey;
    if (this.isKey && !moments[this.at].key) {
      const next = nextOf(moments, this.at, true);
      this.show(next === this.last ? this.first : next);
    }
    this.play();
  }

  /** What was on the board at this moment. */
  private show(at: number): void {
    const {film, root, line} = this;
    const isNext = at === this.at + 1;
    const cells = all('[data-rp-set]:not([hidden]), [data-rp-points]', root);
    const before = new Map(cells.map((cell) => [cell, cell.textContent]));
    this.at = at;
    const moment = film.moments[at];
    const isOver = at === this.last && film.winner !== null;
    writeBoard(root, moment, {
      big: moment.big,
      isOver,
      winner: film.winner,
      icon: film.final ? 'trophy-fill' : 'check-lg',
    });
    writeTag(root, ...(moment.tag ?? []));
    const clock = root.querySelector('[data-rp-clock]');
    if (clock) clock.textContent = moment.clock;
    this.part('[data-rs-party]').hidden = !isOver;
    if (!this.isHeld) line.value = String(at);
    root.style.setProperty('--done', String(at / this.last));
    if (isNext && !isStill()) this.celebrate(moment.took, before);
    this.draw();
  }

  /** Whoever won the point, and the numbers that it changed. */
  private celebrate(
    side: number | null,
    before: Map<HTMLElement, string | null>,
  ): void {
    const speed = this.isOn ? this.speed : 1;
    const row = side === null ? null : all('[data-rp-row]', this.root)[side];
    row?.animate(
      [
        {
          background: `color-mix(in srgb, var(--side-${side}) 60%, transparent)`,
        },
        {},
      ],
      {duration: FLASH_MS / speed, easing: 'ease-out'},
    );
    for (const [cell, text] of before)
      if (cell.textContent !== text)
        cell.animate([{transform: 'scale(1.32)'}, {transform: 'none'}], {
          duration: POP_MS / speed,
          easing: SPRING,
        });
  }

  /** The buttons, the time that is left and what the umpire says. */
  private draw(): void {
    const {root, at, isKey, speed} = this;
    const {moments} = this.film;
    const what = this.isOn ? 'pause' : at === this.last ? 'again' : 'play';
    const icon = what === 'again' ? 'arrow-counterclockwise' : `${what}-fill`;
    const play = this.part('[data-rs-play]');
    play.title = play.dataset[what] || '';
    play.setAttribute('aria-label', play.title);
    const drawing = play.querySelector('.bi');
    if (drawing) drawing.className = `bi bi-${icon}`;
    this.part('[data-rs-speed]').textContent = `${speed}×`;
    this.part('[data-rs-key]').setAttribute('aria-pressed', String(isKey));
    root.classList.toggle('is-key', isKey);
    const left = leftAfter(moments, at, isKey, speed);
    this.part('[data-rs-left]').textContent = clockText(left);
    const {says} = moments[at];
    this.say(!this.isOn || this.stays >= READ ? says : '');
  }

  private say(words: string): void {
    const call = this.part('[data-rs-says]');
    if (call.textContent === words && call.hidden === !words) return;
    call.textContent = words;
    call.hidden = !words;
    if (words && !isStill())
      call.animate(
        [
          {opacity: 0, transform: 'scale(0.8)'},
          {opacity: 1, transform: 'none'},
        ],
        {duration: 160, easing: 'ease-out'},
      );
  }
}

///////////////////////////////////////////////////////////////////////////////
// The box
///////////////////////////////////////////////////////////////////////////////
let player: Player | undefined;
let awake: AbortSignal | undefined; // the page that has been told not to go to sleep

const stayAwake = (): void => {
  const signal = pageSignal();
  if (awake === signal) return;
  awake = signal;
  keepAwake(() => player?.isOn ?? false);
};

/** Nothing in it yet, but that it's on its way. */
const newBox = (label = ''): HTMLDialogElement => {
  const box = document.createElement('dialog');
  box.className = 'rs-box';
  box.setAttribute('aria-label', 'Replay');
  box.innerHTML = `
    <p class="rs-wait" role="status"><span class="bi bi-rewind-fill" aria-hidden="true"></span></p>
    <button type="button" class="rs-close" data-ask-close>
      <span class="bi bi-x-lg" aria-hidden="true"></span>
    </button>`;
  const close = box.querySelector('button');
  if (close) close.title = label;
  close?.setAttribute('aria-label', label);
  box.addEventListener('click', (event) => {
    if (event.target === box) box.close(); // next to it
  });
  return box;
};

const open = async (button: HTMLElement): Promise<void> => {
  if (document.querySelector('.rs-box')) return;
  const {scoreReplay = '', close, failed = ''} = button.dataset;
  const box = newBox(close);
  const closed = new AbortController();
  const {signal} = closed;
  let mine: Player | undefined;
  signal.addEventListener('abort', () => {
    mine?.pause();
    box.remove();
  });
  const end = (): void => closed.abort();
  box.addEventListener('close', end);
  pageSignal().addEventListener('abort', end, {signal});
  document.body.append(box);
  box.showModal();

  let html = '';
  try {
    const response = await fetch(scoreReplay, {
      credentials: 'same-origin',
      signal,
    });
    if (response.ok) html = await response.text();
  } catch {
    // No signal, or they have closed it.
  }
  if (signal.aborted) return;
  const wait = box.querySelector('.rs-wait');
  const template = document.createElement('template');
  template.innerHTML = html;
  const root = template.content.querySelector<HTMLElement>('.rs');
  const film = root?.querySelector('[data-rs-film]')?.textContent;
  if (!root || !film) {
    if (wait) wait.textContent = failed;
    return;
  }
  wait?.replaceWith(root);
  box.setAttribute('aria-label', root.dataset.title || 'Replay');
  mine = new Player(root, JSON.parse(film));
  player = mine;
  stayAwake();
  root.querySelector<HTMLElement>('[data-rs-play]')?.focus();
  box.addEventListener('keydown', (event) => mine?.press(event));
  document.addEventListener('visibilitychange', () => mine?.plan(), {signal});
};

export const initScoreReplay = (): void =>
  on('click', '[data-score-replay]', (_event, button) => void open(button));
