// The monitor of the studio (templates/tv/studio_band.html): the channel as it would be with only this
// band on it, small and silent. It goes from one of its songs to the next much faster than the
// channel does, and whatever they have just changed comes on at once. Only the videos aren't on:
// they play on the channel, where somebody watches them.
import {pageSignal} from '../common/page';
import {
  type Air,
  airOf,
  type Band,
  dressSet,
  dressSign,
  type Song,
  talk,
} from './mtv-air';
import {Clip} from './mtv-clip';
import {isStill} from './tv';

const SET = 11_000; // ms with a song on, and
const SIGN = 3800; // with the sign before it
const ROLL = 520; // from the one to the other, as in mtv.css
const PART = 60; // seconds of a song, for as long as it is on in here
const TALKS = 5; // seconds of the channel, and then somebody says something
const WIDE = 960; // pixels, before it gets smaller (.ms-monitor in mtv-studio.css)

export class Monitor {
  private readonly root: HTMLElement;
  private readonly air: Air;
  private readonly clip: Clip;
  private readonly standIn: HTMLElement | null;
  private count = 0;
  private isSet = false;
  private since = 0;

  /** screen: what it is in, with the picture that is there instead of a video. */
  constructor(root: HTMLElement, screen: HTMLElement) {
    this.root = root;
    this.standIn = screen.querySelector('[data-ms-stand-in]');
    // Where the player of YouTube would be.
    if (this.standIn)
      root.querySelector('[data-mtv-video]')?.append(this.standIn);
    const fit = new ResizeObserver(() => {
      const zoom = String(screen.clientWidth / WIDE);
      screen.style.setProperty('--zoom', zoom);
    });
    fit.observe(screen);
    this.air = structuredClone(airOf(root));
    this.clip = new Clip(root.querySelector('[data-mtv-clip]') as HTMLElement);
    this.put();
    this.open();
    pageSignal().addEventListener('abort', () => {
      fit.disconnect();
      this.clip.stop();
    });
  }

  /** Of the band. */
  get name(): string {
    return this.air.bands[0].name;
  }

  private get song(): Song {
    const {songs} = this.air;
    return songs[Math.floor(this.count / 2) % songs.length];
  }

  /** Something else about the band, and the picture that shows it. */
  change(what: Partial<Band>): void {
    Object.assign(this.air.bands[0], what);
    if ('line' in what) this.sign(1);
    else {
      this.put();
      this.open();
    }
  }

  /** The set of the song, where nobody sees it yet. */
  private put(): void {
    const {root, air, song, count, clip, standIn} = this;
    dressSet(root, air, song, count);
    const isOurs = Boolean(song.sound);
    if (isOurs) {
      const turn = {from: 0, seconds: PART, count};
      clip.cue(song, turn, 0);
    } else clip.hide();
    if (standIn) standIn.hidden = isOurs;
    root.dataset.sound = 'on';
  }

  private open(): void {
    this.isSet = true;
    this.since = Date.now();
    this.root.dataset.on = 'set';
    this.clip.play();
  }

  /** by: how many songs further. An odd one is where the presenter speaks. */
  private sign(by: number): void {
    const {root, air} = this;
    this.count += by;
    if (air.bands[0].line && !(this.count % 2)) this.count += 1;
    this.isSet = false;
    this.since = Date.now();
    dressSign(root, air, this.song, this.count);
    root.dataset.on = 'sign';
    window.setTimeout(() => {
      if (!this.isSet) this.put();
    }, ROLL);
  }

  /** A few times a second. */
  tick(): void {
    const {root, air, song, count, isSet, since} = this;
    const gone = Date.now() - since;
    if (isSet && gone > SET) this.sign(1);
    else if (!isSet && gone > SIGN) this.open();
    else if (isSet) {
      talk(root, air, song, count, TALKS + gone / 1000);
      root.style.setProperty('--done', (gone / SET).toFixed(3));
    }
  }

  /** Many times a second. */
  roll(): void {
    if (this.isSet && !isStill()) this.clip.roll();
  }
}
