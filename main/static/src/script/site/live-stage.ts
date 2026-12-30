// The ball of a live match (templates/live/stage.html). It flies between the two
// players the way the point went: when somebody counts every point the rally is on
// before we hear who won it (live-director.ts), and otherwise the point gets a short one of
// its own before the score changes. The camera is the one of live_stage.py, from the page.
import {later, pageSignal} from '../common/page';
import {pock} from './pock';

const SVG = 'http://www.w3.org/2000/svg';

interface Point {
  x: number;
  y: number;
  z: number;
}

const SHOT_MS = 520;
const SERVE_MS = 430;
const LONGEST = 4; // shots in the rally of a point that is over already
const BASELINE = 11.9;
const SERVICE_BOX = 5.2;

const reduced = (): boolean =>
  window.matchMedia('(prefers-reduced-motion: reduce)').matches;

const random = (from: number, to: number): number =>
  from + Math.random() * (to - from);

export class Stage {
  private readonly root: HTMLElement;
  private readonly camera: number[];
  private ending: number | null = null; // who wins the point, once we know
  private playing: Promise<void> | null = null;
  sound = false;
  pace = 1; // how much faster everything goes, when a match is played again (tv-replay.ts)

  constructor(root: HTMLElement) {
    this.root = root;
    this.camera = (root.dataset.camera || '').split(',').map(Number);
  }

  private place({x, y, z}: Point): [number, number, number] {
    const [back, high, down, zoom, horizon] = this.camera;
    const turn = (down * Math.PI) / 180;
    const ahead = y + back;
    const up = high - z;
    const meter = zoom / (ahead * Math.cos(turn) + up * Math.sin(turn));
    const rise = ahead * Math.sin(turn) - up * Math.cos(turn);
    return [800 + x * meter, horizon - rise * meter, meter];
  }

  private draw(at: Point): void {
    const put = (id: string, point: Point): void => {
      const [x, y, meter] = this.place(point);
      const size = Math.max(0.55, meter / 62);
      this.root
        .querySelector(id)
        ?.setAttribute(
          'transform',
          `translate(${x.toFixed(1)} ${y.toFixed(1)}) scale(${size.toFixed(2)})`,
        );
    };
    put('#ct-ball', at);
    put('#ct-ball-shadow', {...at, z: 0});
  }

  private player(side: number): HTMLElement | null {
    return this.root.querySelector<HTMLElement>(`#ct-player-${side}`);
  }

  private spot(side: number): Point {
    const {x, y} = this.player(side)?.dataset ?? {};
    return {x: Number(x), y: Number(y), z: 1};
  }

  private server(): number {
    return this.player(1)?.classList.contains('is-serve') ? 1 : 0;
  }

  /** They are on court, even if nobody has said who serves. */
  private isOnCourt(): boolean {
    return Boolean(
      this.root.querySelector('.ct-player:is(.is-serve, .is-wait)'),
    );
  }

  /** A ball is in the air. */
  get isBusy(): boolean {
    return this.playing !== null;
  }

  /** The ball waits next to whoever serves, or goes away when nobody does. */
  rest(): void {
    if (this.playing) return;
    const serves = Boolean(this.root.querySelector('.ct-player.is-serve'));
    this.root.classList.toggle('has-ball', serves);
    if (!serves) return;
    const spot = this.spot(this.server());
    this.draw({x: spot.x + (spot.y < 0 ? 0.95 : 1.1), y: spot.y, z: 0.35});
  }

  private frames(time: number, step: (part: number) => void): Promise<void> {
    const ms = time / this.pace;
    return new Promise((resolve) => {
      const start = performance.now();
      const signal = pageSignal();
      const next = (now: number): void => {
        const part = Math.min(1, (now - start) / ms);
        if (signal.aborted) return;
        step(part);
        if (part < 1) requestAnimationFrame(next);
        else resolve();
      };
      requestAnimationFrame(next);
      // A tab in the background gets no frames: the score mustn't wait for it.
      later(resolve, ms + 400);
    });
  }

  /** One flight: up from the racket, down to where it bounces, up again. */
  private async fly(
    from: Point,
    bounce: Point | null,
    to: Point,
    ms: number,
  ): Promise<void> {
    if (this.sound) void pock();
    const half = bounce ? 0.68 : 1;
    await this.frames(ms, (part) => {
      const first = part <= half;
      const start = first ? from : (bounce as Point);
      const end = first && bounce ? bounce : to;
      const t = first ? part / half : (part - half) / (1 - half);
      const arc = first && bounce ? 1.3 * 4 * t * (1 - t) : 0;
      this.draw({
        x: start.x + (end.x - start.x) * t,
        y: start.y + (end.y - start.y) * t,
        z: Math.max(0, start.z + (end.z - start.z) * t + arc),
      });
    });
  }

  /** They run a little to where the ball comes. */
  private lean(side: number, by: number): void {
    const body = this.player(side)?.querySelector<SVGElement>('.ct-body');
    if (body) body.style.transform = by ? `translateX(${by * 40}px)` : '';
  }

  /** Whoever hits it swings. */
  private swing(side: number): void {
    const player = this.player(side);
    player?.classList.add('is-hitting');
    later(() => player?.classList.remove('is-hitting'), 220);
  }

  /** isExact: so many shots, and not one more. */
  private async rally(shots: number, isExact = false): Promise<void> {
    this.root.classList.add('has-ball');
    const server = this.server();
    const serve = this.spot(server);
    const away = Math.sign(serve.y);
    const across = -Math.sign(serve.x || 1);
    let hitter = server;
    let from: Point = {x: serve.x, y: serve.y, z: 2.6};
    for (let shot = 0; ; shot++) {
      const other = 1 - hitter;
      this.swing(hitter);
      const stands = this.spot(other);
      const isServe = shot === 0;
      const end = this.ending;
      // The last one: whoever won the point hits it past the other, or the other
      // puts theirs in the net. Never the serve.
      const isLast =
        end !== null &&
        !isServe &&
        shot >= shots - 1 &&
        (end === hitter || isExact || Math.random() < 0.6);
      const ms = isServe ? SERVE_MS : SHOT_MS;
      if (isLast && end !== hitter) {
        await this.fly(from, null, {x: from.x * 0.6, y: 0, z: 0.35}, ms * 0.6);
        await this.frames(260, (part) =>
          this.draw({x: from.x * 0.6, y: away * 0.3, z: 0.35 * (1 - part)}),
        );
        break;
      }
      // A winner goes to the corner they are not in.
      const past = 3.5 * (stands.x > 0 ? -1 : 1);
      const target: Point = {
        x: isLast ? past : isServe ? stands.x : random(-3.2, 3.2),
        y: Math.sign(stands.y) * (isLast ? BASELINE + 5 : BASELINE + 0.6),
        z: 1,
      };
      const bounce: Point = isServe
        ? {
            x: across * random(0.8, 3.2),
            y: -away * SERVICE_BOX,
            z: 0,
          }
        : {x: target.x * 0.86, y: Math.sign(stands.y) * random(8, 10.8), z: 0};
      if (!isLast) this.lean(other, isServe ? 0 : target.x - stands.x);
      await this.fly(from, bounce, target, isLast ? ms * 1.15 : ms);
      if (isLast) break;
      from = {...target, z: 0.9};
      hitter = other;
    }
    this.lean(0, 0);
    this.lean(1, 0);
  }

  /** Keeps the ball going until finish(). */
  play(): void {
    if (this.playing || reduced() || document.hidden) return;
    this.ending = null;
    this.playing = this.rally(1).then(() => {
      this.playing = null;
    });
  }

  /** The point is over. Resolves when it is also over on the court. shots: how many it took,
   * when somebody knows. */
  async finish(side: number, shots = 0): Promise<void> {
    if (reduced() || document.hidden) return;
    this.ending = side;
    if (this.playing) {
      await this.playing;
      return;
    }
    if (!this.isOnCourt()) return;
    this.playing = shots
      ? this.rally(shots, true)
      : this.rally(Math.ceil(random(1, LONGEST)));
    await this.playing;
    this.playing = null;
  }

  /** A rally that counts for nothing, while nobody counts. */
  async knock(): Promise<void> {
    if (this.playing || reduced() || document.hidden) return;
    if (!this.isOnCourt()) return;
    this.ending = Math.random() < 0.5 ? 0 : 1;
    this.playing = this.rally(Math.ceil(random(2, 9)));
    await this.playing;
    this.playing = null;
    this.rest();
  }

  /** The point never happened: the ball goes back to the server. */
  stop(): void {
    if (this.playing) this.ending = this.server();
  }

  /** The whole stand claps, once and together (live-claps.ts), and here and there one can
   * read it. */
  clap(people: number): void {
    const words = this.root.querySelector<SVGElement>('#ct-claps');
    if (!words || reduced() || document.hidden) return;
    this.root
      .querySelector('#ct-stand')
      ?.animate([{translate: '0'}, {translate: '0 -11px'}, {translate: '0'}], {
        duration: 240,
        easing: 'ease-out',
      });
    for (let word = 0; word < Math.min(5, 1 + people / 3); word++) {
      const text = document.createElementNS(SVG, 'text');
      text.textContent = words.dataset.word ?? '';
      text.setAttribute('x', random(500, 1100).toFixed(0));
      text.setAttribute('y', random(92, 128).toFixed(0));
      words.append(text);
      const turn = `${random(-14, 14).toFixed(0)}deg`;
      text.animate(
        [
          {opacity: 0, translate: '0 16px', rotate: '0deg'},
          {opacity: 1, translate: '0 0', rotate: turn, offset: 0.25},
          {opacity: 0, translate: '0 -34px', rotate: turn},
        ],
        {duration: random(700, 1100), easing: 'ease-out'},
      ).onfinish = () => text.remove();
    }
  }
}
