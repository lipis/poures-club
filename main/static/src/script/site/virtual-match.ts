// The match under construction on Poures TV (templates/tv/virtual.html): two potatoes, on a court of
// triangles. The server has played all of it already (main/virtual_match.py), so here is only the
// clock, as with a match of ours that is played again (tv-replay.ts): whoever turns it on in the
// middle sees the ball where everybody else sees it, and one can go back and ahead in it. What is
// on the screen comes from the second that it is at and from nothing else.
import {all} from '../common/dom';
import {type Board, writeBoard, writeTag} from './again-board';
import {ask, type Played, SPEED} from './tv-replay';
import {
  ballAt,
  bounceBefore,
  type Leg,
  runAt,
  type Spot,
  type Step,
} from './virtual-ball';
import {Court, type View} from './virtual-court';
import {figure, type Hit} from './virtual-player';

type Big = {what: string; side: number | null; text: string};
type Scene = Board & {
  kind: 'intro' | 'point' | 'turn' | 'break' | 'end';
  lasts: number;
  big: Big | null; // what the point is worth
  tag: string;
  call: string; // the umpire, of the score as it is
  says: [number, string][]; // and in the middle of a point
  signs: [number, string, number | string][];
  legs: Leg[];
  runs: Step[][];
  hits: Hit[];
  pages: [number, number][]; // which numbers of a break, and when
  winner: number | null;
  dead?: number; // when the new score is on
};
type Film = {length: number; scenes: Scene[]};

const HANDS = [1, -1]; // as PLAYERS of virtual_match.py
const BEHIND: View = {from: [0, -42, 17.5], to: [0, -0.9, 0], zoom: 1.62};
const COMES = 6.5; // seconds until the court is there
const SPOKEN = 2.2; // before the end of the opening, the umpire
const SAID = 2.6; // how long their words stay
const SIGN = 1.9; // and an ace
const PAGE = 6.6; // of the numbers
const LEAP = 10;
const GAP = 500; // ms. Nobody was looking for longer than that: the clock waited for them.
const FIRST = 0.05; // of the court, when they begin to play
const BUILT = 0.94; // and how much more by the end. It is never ready.
const TRAIL = 7;

const calm = (): boolean =>
  window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const soft = (part: number): number => {
  const t = Math.max(0, Math.min(1, part));
  return t * t * (3 - 2 * t);
};
const mix = (a: Spot, b: Spot, part: number): Spot => [
  a[0] + (b[0] - a[0]) * part,
  a[1] + (b[1] - a[1]) * part,
  a[2] + (b[2] - a[2]) * part,
];
const blend = (a: View, b: View, part: number): View => ({
  from: mix(a.from, b.from, part),
  to: mix(a.to, b.to, part),
  zoom: a.zoom + (b.zoom - a.zoom) * part,
});

export class VirtualMatch implements Played {
  readonly url: string;
  isOver = false; // or it never came
  isFast = false;
  at: number;
  private readonly host: HTMLElement;
  private film: Film | null = null;
  private court: Court | null = null;
  private starts: number[] = [];
  private written = ''; // what the scoreboard has on it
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
    const inside = template.content.querySelector<HTMLElement>('.vm-in');
    const data = inside?.querySelector('[data-vm-film]')?.textContent;
    const canvas = inside?.querySelector('canvas');
    if (!inside || !data || !canvas) {
      this.isOver = true;
      return;
    }
    const film: Film = JSON.parse(data);
    let start = 0;
    this.starts = film.scenes.map(({lasts}) => {
      start += lasts;
      return start - lasts;
    });
    this.host.replaceChildren(inside);
    this.court = new Court(canvas);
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
    requestAnimationFrame(this.roll);
  }

  get left(): number {
    return this.film ? this.film.length - this.at : 1;
  }

  /** The channel has a slower clock than the picture, and stops it when nobody is there. */
  tick(): void {
    const now = performance.now();
    const passed = now - this.last;
    this.last = now;
    const {film} = this;
    if (!film || this.isOver || this.isHeld || passed > GAP) return;
    this.at += (passed / 1000) * this.speed;
    this.host.toggleAttribute('data-racing', this.speed > 1);
    if (this.at >= film.length) this.isOver = true;
  }

  /** As fast as the browser can, for as long as it is on the screen. */
  private readonly roll = (): void => {
    if (!this.host.isConnected) return;
    const late = (performance.now() - this.last) / 1000;
    const isRolling = late < GAP / 4000 && !this.isHeld;
    this.draw(this.at + (isRolling ? late * this.speed : 0));
    requestAnimationFrame(this.roll);
  };

  /** Fast forward goes by everything but what decides something. */
  private get speed(): number {
    if (!this.isFast || !this.film) return 1;
    const {kind, big} = this.film.scenes[this.indexAt(this.at)];
    if (kind === 'end') return 1;
    if (kind !== 'point' || !big || big.what === 'deuce') return SPEED.fast;
    return big.what === 'break' ? SPEED.atBreak : 1;
  }

  private indexAt(at: number): number {
    return Math.max(
      0,
      this.starts.findLastIndex((start) => start <= at),
    );
  }

  seek(at: number): void {
    const {film} = this;
    if (!film) return;
    this.at = Math.max(0, Math.min(film.length - 0.5, at));
    this.isOver = false;
    this.last = performance.now();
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

  /////////////////////////////////////////////////////////////////////////////
  // The picture, at this second
  /////////////////////////////////////////////////////////////////////////////
  private draw(at: number): void {
    const {film, court, starts} = this;
    if (!film || !court) return;
    const index = this.indexAt(Math.min(at, film.length - 0.01));
    const scene = film.scenes[index];
    const into = at - starts[index];
    this.write(index, into);
    const built = FIRST + (BUILT * at) / film.length;
    const isIntro = scene.kind === 'intro';
    court.begin(
      this.view(scene, into),
      built,
      isIntro && !calm() ? Math.min(1, into / (COMES - 1)) : 1,
    );
    court.work(built, calm() ? 0 : at);
    if (isIntro && into < COMES - 1.5) return;

    const ball = scene.kind === 'point' ? ballAt(scene.legs, into) : null;
    const ran = scene.runs.map((steps) => runAt(steps, into));
    const bounce = bounceBefore(scene.legs, into);
    if (bounce) court.mark(bounce[1], bounce[2], (into - bounce[0]) / 0.9);
    for (const {x, y} of ran) court.shadow([x, y], 0.42);
    if (ball) court.shadow(ball, 0.1, 0.5);
    const players = ran.map((one, side) => () => {
      const isResting =
        scene.kind === 'break' && Math.hypot(one.dx, one.dy) < 0.05;
      const faces = figure(
        one,
        this.endOf(scene, side, into),
        HANDS[side],
        scene.hits,
        side,
        into,
        isResting && Math.abs(one.x) > 6,
        scene.winner === side && into > 3.2 && !calm(),
      );
      court.player(faces, side as 0 | 1);
    });
    // Whatever is behind the net first, and the ball with it.
    court.things(false);
    for (const side of [0, 1]) if (ran[side].y >= 0) players[side]();
    const trail = this.trail(scene, into);
    if (ball && ball[1] >= 0) court.ball(trail);
    court.net(this.shake(scene, into));
    court.things(true);
    const isBehind = ball && ball[1] < 0;
    const near = [0, 1].filter((side) => ran[side].y < 0);
    const isOver = near.some((side) => ball && ball[1] > ran[side].y);
    if (isBehind && isOver) court.ball(trail);
    for (const side of near) players[side]();
    if (isBehind && !isOver) court.ball(trail);
  }

  /** -1 for whoever looks away from the camera. On their way around the net they turn with it. */
  private endOf({runs}: Scene, side: number, into: number): number {
    return runAt(runs[side], into).y < 0 ? -1 : 1;
  }

  private trail({legs}: Scene, into: number): Spot[] {
    const found: Spot[] = [];
    for (let n = TRAIL; n >= 0; n -= 1) {
      const spot = ballAt(legs, into - n * 0.018);
      if (spot) found.push(spot);
    }
    return found;
  }

  /** The net moves a little after a ball in it. */
  private shake({legs}: Scene, into: number): number {
    for (const [start, lasts, , , , , y, z] of legs) {
      const age = into - start - lasts;
      if (Math.abs(y) < 0.1 && z < 0.9 && age > 0 && age < 0.9)
        return Math.sin(age * 22) * (1 - age / 0.9);
    }
    return 0;
  }

  /** Where we look from. Behind the near one while they play, and around the building site when
   * they don't. */
  private view(scene: Scene, into: number): View {
    if (calm()) return BEHIND;
    const {kind, lasts} = scene;
    if (kind === 'intro') {
      const part = 1 - soft(into / (COMES + 1));
      const turn = part * 1.5;
      return blend(
        BEHIND,
        {
          from: [Math.sin(turn) * 34, -Math.cos(turn) * 34, 24],
          to: [0, 0, 0],
          zoom: 0.9,
        },
        part,
      );
    }
    if (kind === 'break') {
      const away = Math.min(soft(into / 3), soft((lasts - into) / 2.4));
      const turn = -0.55 + (into / lasts) * 1.1;
      return blend(
        BEHIND,
        {
          from: [Math.sin(turn) * 25, -Math.cos(turn) * 25, 8.5],
          to: [0, 1, 1],
          zoom: 1.05,
        },
        away,
      );
    }
    if (kind === 'end')
      return blend(
        BEHIND,
        {from: [6.5, -9, 2.4], to: [0, 0.4, 1.5], zoom: 0.95},
        soft(into / 4),
      );
    return BEHIND;
  }

  /////////////////////////////////////////////////////////////////////////////
  // And what is written on it
  /////////////////////////////////////////////////////////////////////////////
  private write(index: number, into: number): void {
    const {film, host} = this;
    if (!film) return;
    const scene = film.scenes[index];
    const {kind, lasts, dead = 0} = scene;
    const isDead = kind === 'point' && into >= dead;
    const now = isDead ? film.scenes[index + 1] : scene;
    const isOver = now.winner !== null;
    const sinceCall = isDead
      ? into - dead
      : kind === 'intro'
        ? into - (lasts - SPOKEN)
        : Number.POSITIVE_INFINITY;
    let words = sinceCall >= 0 && sinceCall < SAID + 2 ? now.call : '';
    for (const [when, said] of isDead ? [] : scene.says)
      if (into >= when && into < when + SAID) words = said;
    const sign = scene.signs.findLast(
      ([when]) => into >= when && into < when + SIGN,
    );
    const page = scene.pages.findLast(
      ([, when]) => into >= when && into < when + PAGE,
    )?.[0];
    const isOpening =
      kind === 'intro' && into > COMES && into < lasts - SPOKEN - 0.3;
    const clock = Math.floor(this.at);
    const key = [
      index,
      isDead,
      words,
      sign?.[0],
      page,
      isOpening,
      clock,
    ].join();
    if (key === this.written) return;
    this.written = key;

    const big = now.big;
    host.dataset.state = isOver ? 'over' : 'play';
    writeBoard(host, now, {big: big?.side, isOver, winner: now.winner});
    const isResting = !big && (kind === 'break' || kind === 'turn');
    const rest = now.tag === 'SET' ? 'SET BREAK' : 'CHANGE OF ENDS';
    const isNews = ['GAME', 'BREAK', 'SET'].includes(now.tag);
    writeTag(
      host,
      isResting ? rest : big?.text || now.tag,
      big?.what || (isResting || isNews ? 'news' : 'tiebreak'),
    );
    this.say(words);
    this.toast(sign);
    all('[data-vm-page]', host).forEach((one, n) => {
      one.classList.toggle('is-on', n === page);
    });
    host.querySelector('[data-vm-intro]')?.classList.toggle('is-on', isOpening);
    const party = host.querySelector<HTMLElement>('[data-rp-party]');
    if (party) party.hidden = kind !== 'end' || into < 3;
    const minutes = `${Math.floor(clock / 60)}:${String(clock % 60).padStart(2, '0')}`;
    const time = host.querySelector('[data-rp-clock]');
    if (time) time.textContent = minutes;
    const built = host.querySelector('[data-vm-built]');
    if (built)
      built.textContent = `${Math.floor(100 * (FIRST + (BUILT * this.at) / film.length))}%`;
  }

  private say(words: string): void {
    const call = this.host.querySelector<HTMLElement>('[data-rp-says]');
    const span = call?.querySelector('span');
    if (!call || !span) return;
    if (!words) call.classList.add('is-quiet');
    else if (
      span.textContent !== words ||
      call.classList.contains('is-quiet')
    ) {
      span.textContent = words;
      call.classList.add('is-quiet');
      void call.offsetWidth; // so that it comes in again
      call.classList.remove('is-quiet');
    }
  }

  /** An ace, or how fast a serve was. */
  private toast(sign?: Scene['signs'][number]): void {
    const toast = this.host.querySelector<HTMLElement>('[data-vm-toast]');
    const [big, small] = ['b', 'span'].map((one) => toast?.querySelector(one));
    if (!toast || !big || !small) return;
    toast.hidden = !sign;
    if (!sign) return;
    const [, what, kmh] = sign;
    big.textContent = what || String(kmh);
    small.textContent = what ? '' : 'km/h';
    toast.classList.toggle('is-loud', Boolean(what));
  }
}
