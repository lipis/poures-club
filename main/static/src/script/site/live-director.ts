// What is on the screen of a live match while nothing moves on the court: the ads of
// Poures TV (tv.ts), its statistics (.ls) and the court again. As on TV, the ads go on in
// the breaks and the match comes first: whatever happens on the court takes the screen
// back at once, and a big point has it to itself.
//
// With an umpire in the chair there is something new every few seconds, so in play there
// is only a small TV in the corner, now and then. With nobody in it the score takes its
// time, a whole game or a few: the small TV is always on, half of the screen goes to an ad
// every now and then, and the two keep playing rallies that count for nothing.
//
// Tennis has no half-time, so the break after the first set has a show, when there is one
// (gigs.py): all of the court's place is its stage.
//
// When somebody counts every point, the next rally starts by itself about when they must be
// playing it, and it goes on until we hear who won.
import {all} from '../common/dom';
import {later} from '../common/page';
import {isCinema} from './cinema';
import type {Stage} from './live-stage';
import {learn, Spots, sing, Tube} from './tv';
import {see} from './tv-tally';

type Shot = 'court' | 'scene' | 'spot';

const COURT = 24_000;
const SCENE = 9000;
const RESTING: Shot[] = ['spot', 'scene', 'scene', 'spot', 'scene', 'court'];
const ORDERS: Record<string, Shot[]> = {
  play: ['spot', 'court', 'scene', 'court'],
  over: ['scene', 'scene', 'spot', 'court'],
  hold: ['court'], // everybody forgot about it: whoever still plays says so there
};
const FIRST: Record<string, number> = {
  play: COURT,
  rest: 5000, // after they have walked to their benches
  over: 14_000, // the winner, and the confetti
};
const LAST_SECONDS = 4; // of a break: the court is back for them
const SHORT = 9; // seconds of a break that are too few for an ad
const SHOW = 45; // seconds of the show at half-time, and with its song all of the song
const SHOW_SHORT = 20;

const SET_FIRST = 6000; // before the small TV comes on
const SET_EVERY = 40_000; // with an umpire
const SET_AGAIN = 2500; // after something else had the screen

const NARROW = '(max-width: 991px)';
const UPRIGHT = '(orientation: portrait)';

const SLOW = 40; // seconds from one tap to the next, and the score takes its time
const SILENT = 60_000; // nobody has counted for so long
const KNOCK = [1800, 5200]; // between two rallies that count for nothing
const RALLY = 8; // seconds that a point lasts, more or less
const READY = 2.5; // and the least between two of them

export class Director {
  private readonly root: HTMLElement;
  private readonly clock: () => number; // the server's, in seconds
  private readonly stage: Stage;
  private readonly spots: Spots;
  private set: Tube | null = null;
  private half: Tube | null = null;
  private show: Spots | null = null;
  private shot: Shot = 'court';
  private state = '';
  private until = 0;
  private turn = 0;
  private scene = -1;
  private newsAt = Date.now();
  private setAt = Date.now() + SET_FIRST;
  private knockAt = 0;

  constructor(root: HTMLElement, stage: Stage, clock: () => number) {
    this.root = root;
    this.stage = stage;
    this.clock = clock;
    const url = root.dataset.spots || '';
    this.spots = new Spots(url);
    // Somebody who looks up an old match gets no ads with it.
    if (!url) return;
    const set = root.querySelector<HTMLElement>('#tv-set');
    const half = root.querySelector<HTMLElement>('#tv-half');
    if (set) this.set = new Tube(set);
    if (half) this.half = new Tube(half);
    this.playSet(false);
    set?.removeAttribute('hidden');
    half?.removeAttribute('hidden');
    root.addEventListener('click', (event) => this.click(event));
    later(() => void this.spots.fill(), SET_FIRST / 2);
  }

  private get part(): HTMLElement {
    return this.root.querySelector<HTMLElement>('[data-tag]') as HTMLElement;
  }

  /** Somebody in the chair, and awake (live-claps.ts). */
  private get hasUmpire(): boolean {
    const isSilent = this.root.classList.contains('is-silent');
    return this.part.dataset.umpire !== undefined && !isSilent;
  }

  /** Nobody in the chair, and nothing new for a while. */
  private isSlow(): boolean {
    if (this.hasUmpire) return false;
    const pace = Number(this.part.dataset.pace);
    return pace > SLOW || Date.now() - this.newsAt > SILENT;
  }

  /** The seconds left of the break they are in, or null without one. */
  private breakLeft(): number | null {
    const clock = this.root.querySelector<HTMLElement>('.lb-count[data-until]');
    return clock && this.state === 'rest'
      ? Number(clock.dataset.until) - this.clock()
      : null;
  }

  /** Something happened on the court: that is what everybody sees now. */
  news(): void {
    this.newsAt = Date.now();
    this.cut('court', COURT);
  }

  /** After the live part has changed: what is on stays on. */
  again(): void {
    this.showScene();
    this.writeBoards();
  }

  tick(): void {
    const {
      state = '',
      big = '',
      show,
    } = this.root.querySelector<HTMLElement>('.live-screen')?.dataset ?? {};
    if (state !== this.state) {
      this.state = state;
      this.turn = 0;
      this.cut('court', FIRST[state] ?? FIRST.rest);
    }
    if (show && this.half && !this.show) {
      this.show = new Spots(show);
      void this.show.fill();
    }
    const isBig = ['break', 'set', 'match'].includes(big) && state === 'play';
    const left = this.breakLeft();
    const isTime = left !== null && left < LAST_SECONDS;
    const isBusy = state === 'play' && !this.isSlow();
    if (this.shot !== 'court' && (isBig || isTime || isBusy)) {
      this.cut('court', COURT);
    } else if (Date.now() >= this.until && !isBig && !isTime && !isBusy) {
      this.next(left);
    }
    this.playSet(isBig);
    this.countBack();
    this.knock();
    this.rally();
    if (['play', 'rest'].includes(state)) this.count();
  }

  /** What the numbers of the channel say of it (tv_ratings.py). */
  private count(): void {
    const kind = this.spot?.dataset.kind;
    const names = ['channel:tennis', 'show:live'];
    see(this.root.dataset.tally, kind ? [...names, `spot:${kind}`] : names);
  }

  /** The ad that is on, big or small. */
  private get spot(): HTMLElement | null {
    return this.half?.spot ?? this.set?.spot ?? null;
  }

  private cut(shot: Shot, ms: number, spot: HTMLElement | null = null): void {
    this.shot = shot;
    this.until = Date.now() + ms;
    if (shot !== 'spot' && this.half?.spot) {
      this.setAt = Date.now() + SET_AGAIN;
      this.half.play(null);
    }
    if (spot) this.half?.play(spot);
    this.showScene();
    this.writeBoards();
  }

  private next(left: number | null): void {
    // Once in a match, and only when there is time for it.
    if (left !== null && left > SHOW_SHORT) {
      const show = this.show?.queue.shift();
      if (show) {
        this.turn = 1; // and the statistics after it
        this.cut('spot', Math.min(SHOW, left - LAST_SECONDS) * 1000, show);
        return;
      }
    }
    const order = ORDERS[this.state] ?? RESTING;
    let shot = order[this.turn % order.length];
    this.turn += 1;
    const scenes = all('.ls', this.root).length;
    if (shot === 'scene' && !scenes)
      shot = this.state === 'play' ? 'court' : 'spot';
    if (shot === 'spot' && (!this.half || (left !== null && left < SHORT)))
      shot = 'court';
    const spot = shot === 'spot' ? this.spots.next() : null;
    if (spot) this.cut('spot', Number(spot.dataset.seconds) * 1000, spot);
    else if (shot === 'scene') {
      this.scene = (this.scene + 1) % scenes;
      this.cut('scene', SCENE);
    } else this.cut('court', this.state === 'play' ? COURT : SCENE);
  }

  private showScene(): void {
    all('.ls', this.root).forEach((element, index) => {
      element.classList.toggle(
        'is-on',
        this.shot === 'scene' && index === this.scene,
      );
    });
  }

  /** The small TV is there while the court is. On a phone and on a tablet it has a place of
   * its own by the scoreboard, where it is in nobody's way, and there it never stops. */
  private playSet(isBig: boolean): void {
    if (!this.set) return;
    const now = Date.now();
    const isAside = window.matchMedia(isCinema() ? UPRIGHT : NARROW).matches;
    this.set.host.classList.toggle('is-aside', isAside);
    const isHidden = isAside
      ? this.shot === 'spot'
      : this.shot !== 'court' || isBig;
    if (isHidden) {
      if (this.set.spot) this.set.play(null);
      this.setAt = Math.max(this.setAt, now + SET_AGAIN);
      this.writeBoards();
      return;
    }
    if (now < this.setAt) return;
    const wasOn = Boolean(this.set.spot);
    const isPause = wasOn && this.hasUmpire && !isAside;
    const spot = isPause ? null : this.spots.next();
    this.set.play(spot);
    this.setAt = now + (spot ? Number(spot.dataset.seconds) * 1000 : SET_EVERY);
    this.writeBoards();
  }

  /** The boards behind the court have the name of the ad that is on. */
  private writeBoards(): void {
    const board = this.root.querySelector<SVGGElement>(
      '#ct-board:not(.is-big)',
    );
    const texts = board ? all('text', board) : [];
    if (texts.length !== 3) return;
    const sign = this.spot?.dataset.sign || board?.dataset.sign || '';
    for (const text of [texts[0], texts[2]])
      if (text.textContent !== sign) {
        text.textContent = sign;
        // As in the template: many letters are smaller ones.
        text.style.fontSize = sign.length > 15 ? `${360 / sign.length}px` : '';
      }
  }

  /** "We'll be back in 0:08." */
  private countBack(): void {
    const back = this.root.querySelector<HTMLElement>('[data-tv-back]');
    if (!back || !this.half?.spot) return;
    const left = Math.max(0, Math.ceil((this.until - Date.now()) / 1000));
    const seconds = String(left % 60).padStart(2, '0');
    const text = `${Math.floor(left / 60)}:${seconds}`;
    if (back.textContent !== text) back.textContent = text;
  }

  private knock(): void {
    if (this.state !== 'play' || this.shot === 'scene' || !this.isSlow())
      return;
    if (Date.now() < this.knockAt) return;
    this.knockAt = Number.POSITIVE_INFINITY;
    const wait = KNOCK[0] + Math.random() * (KNOCK[1] - KNOCK[0]);
    void this.stage.knock().then(() => {
      this.knockAt = Date.now() + wait;
    });
  }

  private rally(): void {
    const {by, pace} = this.part.dataset;
    if (this.state !== 'play' || by !== 'point' || this.isSlow()) return;
    const quiet = Date.now() - this.newsAt;
    if (quiet > SILENT) this.stage.stop();
    else if (quiet > 1000 * Math.max(READY, Number(pace) - RALLY))
      this.stage.play();
  }

  private click(event: Event): void {
    const target = event.target as Element;
    const song = target.closest<HTMLElement>('[data-tv-song]');
    if (song) {
      event.preventDefault();
      const seconds = sing(song);
      const left = this.breakLeft() ?? Number.POSITIVE_INFINITY;
      if (song.closest('#tv-half'))
        this.until = Date.now() + Math.min(seconds, left - LAST_SECONDS) * 1000;
      else this.setAt = Date.now() + seconds * 1000;
      return;
    }
    const spot = target.closest<HTMLElement>('.tv-spot');
    if (!target.closest('[data-tv-skip]')) {
      if (spot) learn(spot, 1);
      return;
    }
    event.preventDefault();
    const isHalf = Boolean(target.closest('#tv-half'));
    if (!spot) learn((isHalf ? this.half : this.set)?.spot ?? null, -1);
    if (isHalf) this.cut('court', COURT);
    else this.setAt = 0;
  }
}
