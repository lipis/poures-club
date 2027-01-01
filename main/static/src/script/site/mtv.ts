// Poures MTV on a screen (templates/tv/show/mtv.html): one part of a song after the other, without
// an end. Whose turn it is goes by the clock (mtv-order.ts), so everybody hears the same. Whoever
// goes to the next one before its time is ahead of the others from then on.
//
// The songs are videos of the band, in the player of YouTube (tape.ts), and that has rules. Nothing
// of ours lies over its picture: the sign of the channel is above the set, and the whole picture
// rolls from one to the other, as on an old TV that has lost its hold. It plays only while
// somebody has it in front of them. There is one player for all of the songs, because a browser
// that has let it be heard once lets it for good.
//
// Whoever has turned the channel on with a tap hears it. A page that opens on it by itself has to
// keep quiet, as every browser wants it, and says so with one big button.
//
// Only one thing stops the music, once a year: a giant potato (mtv-drop.ts).
import {all} from '../common/dom';
import {musicStarts, onMusic} from '../common/music';
import {later} from '../common/page';
import {type Drop, dropAt, LONG} from './mtv-drop';
import {jingle, landing, tick} from './mtv-sound';
import {IDENT, type Turn, turnAt} from './mtv-order';
import {Tape} from './tape';

const HELLO = 2600; // ms of the sign, for whoever has just turned it on
const ROLL = 520; // from the sign to the set, as in mtv.css
const RISE = 1300; // ms until a song is as loud as it gets
const FALL = 1700; // and until nobody hears it any more
const LEAST = 14_000; // with less of a song to go, they begin with the next one
const PATIENCE = 4000; // it was told to play and doesn't: then without its sound
const LOST = 14_000; // nothing at all: there is no signal
const AGAIN = 40_000; // and then it tries again
const TIMES = 3; // so many songs in a row that don't play, and it isn't the songs
const FIRST = 5; // seconds of a song before anybody says a word about it
const FACT = 12; // from one thing that it says to the next, and
const READ = 9.5; // for so long is each of them there
const TALK = 15; // the two on the sofa, from one talk to the next
const BREATH = 2.8; // and from one line to the next
const SOON = 14; // before the end it says what comes

// What is around the video, on which side, and in what colours. Lists of different lengths, so
// that it takes hours until the same things are together again.
const FRAMES = ['stage', 'popup', 'sofa', 'big'];
const TALKS = ['popup', 'sofa']; // the ones with somebody who has something to say
const PAINTS = 5;
const SIDES = 2;
// The sign of the channel. Every second one is the sign alone, in another material.
const IDENTS = ['logo', 'moon', 'logo', 'host', 'logo', 'words', 'wall'];
// Each has its own way to play the five notes (mtv-sound.ts), in the same order.
const SKINS = [
  'fries',
  'neon',
  'checks',
  'court',
  'candy',
  'vinyl',
  'disco',
  'ice',
  'gold',
  'zebra',
];

const NUDGE = [0, -6, 6, -4, 4, 0].map((x) => ({
  transform: `translateX(${x}px)`,
}));
const NUDGES = 400; // ms

type Told = [text: string, source: string];
type Song = {
  key: string;
  s: number;
  video: string;
  title: string;
  band: number;
  record: string; // nothing when it came out alone
  year: number;
  about: Told[];
};
type Air = {
  bands: {name: string; stories: Told[]}[];
  songs: Song[];
  says: string[];
  sofa: string[][];
  midnight: string; // what the guide calls the potato
};
type Line = {title: string; done: number; next: string; at: number};

// What they have pressed last, from one page to the next. Nothing yet: whoever has touched the
// page at all gets the sound, and that is what the browsers say too.
let wish: boolean | null = null;
const wantsSound = (): boolean =>
  wish ?? navigator.userActivation?.hasBeenActive ?? false;

/** The TV has gone out of the browser, or it is back: it goes on as it was in the other place. */
export const want = (isLoud: boolean): void => {
  wish = isLoud;
};

let known: {json: string; air: Air} | null = null;
const airOf = (root: HTMLElement): Air => {
  const json = root.dataset.mtv || '';
  if (known?.json !== json) known = {json, air: JSON.parse(json)};
  return known.air;
};

const of = <One>(list: One[], count: number): One => list[count % list.length];

/** The same of the potato. */
const lineOfDrop = ({songs, midnight}: Air, drop: Drop, at: number): Line => ({
  title: midnight,
  done: (at - drop.starts) / (drop.ends - drop.starts),
  next: songs[turnAt(songs, drop.ends).song].title,
  at: drop.ends,
});

/** What the guide says of the channel, for whoever has another one on. */
export const lineOf = (root: HTMLElement, at = Date.now()): Line => {
  const {songs} = airOf(root);
  const drop = dropAt(at);
  if (at >= drop.starts) return lineOfDrop(airOf(root), drop, at);
  const {song, starts, ends} = turnAt(songs, at);
  return {
    title: songs[song].title,
    done: (at - starts) / (ends - starts),
    next: songs[turnAt(songs, ends).song].title,
    at: ends,
  };
};

// There is one TV on a page. Whatever else starts to play there, the music gets silent.
let current: Mtv | null = null;
onMusic(() => current?.hush());

/** sign: the one of the channel. set: a song is on. tuning: there is no signal. drop: the year is
 * about to change, or it has just done it. */
type Phase = 'sign' | 'set' | 'tuning' | 'drop';

export class Mtv {
  isLoud = wantsSound();
  private readonly root: HTMLElement;
  private readonly air: Air;
  private readonly tell: () => void; // something under the screen has changed
  private readonly broken = new Set<string>();
  private readonly box: HTMLElement;
  private tape: Tape | null = null;
  private phase: Phase = 'sign';
  private turn: Turn;
  private ahead = 0; // ms, of everybody else
  private opens = 0; // when the set comes
  private opened = 0; // since when it is there
  private told = 0; // since when its video knows that it should play
  private last = Date.now(); // the last tick
  private hasPlayed = false; // this song
  private needsTap = false; // on the video itself: this browser wants it from nobody else
  private isAway = false;
  private isGone = false;
  private fails = 0;
  private much = 100; // how loud it is now
  private left = 0; // seconds until the potato is down
  private isOurs = false; // the music that has just started is this one

  constructor(root: HTMLElement, tell: () => void) {
    this.root = root;
    this.tell = tell;
    this.air = airOf(root);
    this.box = root.querySelector('[data-mtv-video]') as HTMLElement;
    this.turn = turnAt(this.air.songs, Date.now());
    current = this;
    this.start();
  }

  /////////////////////////////////////////////////////////////////////////////
  // What is on, for the rest of the page
  /////////////////////////////////////////////////////////////////////////////
  private get song(): Song {
    return this.air.songs[this.turn.song];
  }

  private get next(): Song {
    const {songs} = this.air;
    return songs[turnAt(songs, this.turn.ends).song];
  }

  /** By the clock of this screen, which may be ahead. */
  private get now(): number {
    return Date.now() + this.ahead;
  }

  get title(): string {
    return this.phase === 'drop' ? this.air.midnight : this.song.title;
  }

  /** Whose it is. The record that it is on is in the picture. */
  get about(): string {
    if (this.phase === 'drop') return 'Poures MTV';
    const {band, year} = this.song;
    return `${this.air.bands[band].name}, ${year}`;
  }

  get line(): Line {
    const {title, turn, next, now, ahead} = this;
    if (this.phase === 'drop')
      return lineOfDrop(this.air, dropAt(Date.now()), Date.now());
    const {starts, ends} = turn;
    const done = Math.max(0, (now - starts) / (ends - starts));
    return {title, done, next: next.title, at: ends - ahead};
  }

  /////////////////////////////////////////////////////////////////////////////
  // What they press
  /////////////////////////////////////////////////////////////////////////////
  /** Another song, now. Nobody gets past the end of a year. */
  skip(): void {
    if (this.phase === 'drop') return;
    this.ahead += this.turn.ends - this.now;
    this.show(turnAt(this.air.songs, this.turn.ends));
  }

  /** With its sound, or without it. */
  press(): void {
    if (this.needsTap) {
      // Only the video itself can do that here, and the page says so.
      this.root.querySelector('.mtv-hear.is-tap')?.animate(NUDGE, NUDGES);
      return;
    }
    wish = !this.isLoud;
    this.hear(wish);
  }

  /** Something else plays now. */
  hush(): void {
    if (!this.isOurs && this.isLoud) this.hear(false);
  }

  private hear(isLoud: boolean): void {
    this.isLoud = isLoud;
    if (isLoud) this.claim();
    this.much = 100;
    this.tape?.loud(isLoud);
    this.paint();
  }

  /** Whatever else plays on this page stops. */
  private claim(): void {
    this.isOurs = true;
    musicStarts();
    this.isOurs = false;
  }

  /////////////////////////////////////////////////////////////////////////////
  // One song after the other
  /////////////////////////////////////////////////////////////////////////////
  /** From where everybody else is. */
  private start(): void {
    const {songs} = this.air;
    this.ahead = 0;
    const turn = turnAt(songs, this.now);
    const left = turn.ends - this.now;
    if (left < LEAST) {
      this.ahead = left;
      this.show(turnAt(songs, turn.ends));
    } else this.show(turn, HELLO);
    if (this.isLoud) this.claim();
  }

  /** The sign of the channel comes, and in the meantime the next video gets ready. */
  private show(first: Turn, least = 0): void {
    const {songs} = this.air;
    let turn = first;
    // One that can't be played has no turn.
    for (let n = 0; n < songs.length; n += 1) {
      if (!this.broken.has(songs[turn.song].key)) break;
      this.ahead += turn.ends - Math.max(turn.starts, this.now);
      turn = turnAt(songs, turn.ends);
    }
    const {starts, count} = turn;
    const wait = Math.max(least, starts + IDENT * 1000 - this.now);
    this.turn = turn;
    this.phase = 'sign';
    this.hasPlayed = false;
    this.opens = Date.now() + wait;
    this.get(this.now + wait);
    this.dressSign(count);
    this.root.dataset.on = 'sign';
    if (this.isLoud && !this.needsTap) jingle(count);
    // The set changes where nobody sees it.
    later(() => this.dressSet(), ROLL);
    this.tell();
  }

  /** The video of this turn, from the second that is on at that time. */
  private get(at: number): void {
    const {video, title} = this.song;
    const {from, starts} = this.turn;
    const second = from + Math.max(0, (at - starts) / 1000 - IDENT);
    if (this.tape) {
      this.tape.pause();
      this.tape.cue(video, second);
      return;
    }
    this.tape = new Tape(video, title, second, this.isLoud, true);
    this.box.replaceChildren(this.tape.player);
  }

  /** The set, and its video plays once more than half of it is there. */
  private open(): void {
    this.phase = 'set';
    this.opened = Date.now();
    this.told = this.opened;
    this.root.dataset.on = 'set';
    later(() => this.play(), ROLL * 0.6);
  }

  private play(): void {
    const {tape, phase, isAway, isGone} = this;
    if (!tape || phase !== 'set' || isAway || isGone) return;
    if (this.needsTap) return; // that is theirs to do
    if (this.isLoud) {
      this.much = 0;
      tape.volume(0);
    }
    this.told = Date.now();
    tape.play();
  }

  /** Many times a second: a song comes from nothing, and goes there again. */
  roll(): void {
    const {tape, turn, phase, hasPlayed} = this;
    if (!tape || !this.isLoud || phase !== 'set' || !hasPlayed) return;
    const up = (Date.now() - this.opened) / RISE;
    const midnight = dropAt(Date.now()).starts - Date.now();
    const down = Math.min(turn.ends - this.now, midnight) / FALL;
    const much = Math.round(Math.max(0, Math.min(1, up, down)) * 25) * 4;
    if (much === this.much) return;
    this.much = much;
    tape.volume(much);
  }

  /** Four times a second. */
  tick(): void {
    const now = Date.now();
    const gone = now - this.last;
    this.last = now;
    if (this.isAway) return;
    const drop = dropAt(now);
    if (now >= drop.starts) {
      this.fall(drop, now);
      return;
    }
    if (this.phase !== 'set') {
      if (now < this.opens) return;
      if (this.phase === 'sign') this.open();
      else this.start();
      return;
    }
    this.watch(gone);
    if (this.phase !== 'set') return;
    if (this.now >= this.turn.ends)
      this.show(turnAt(this.air.songs, this.turn.ends));
    else this.talk((now - this.opened) / 1000);
  }

  /** The potato comes down, and then the music goes on from where it would be. */
  private fall(drop: Drop, now: number): void {
    const {root, phase, isLoud, needsTap} = this;
    const {starts, lands, ends, year, isThere} = drop;
    const left = Math.ceil((lands - now) / 1000);
    if (phase !== 'drop') {
      this.phase = 'drop';
      this.opens = ends;
      this.tape?.pause();
      root.dataset.on = 'sign';
      root.dataset.ident = 'drop';
      root.dataset.skin = 'neon';
      this.tell();
    }
    root.dataset.drop = left <= 0 ? 'down' : isThere ? 'there' : 'here';
    root.style.setProperty(
      '--fall',
      Math.min(1, (now - starts) / LONG).toFixed(4),
    );
    this.write('count', String(left > 0 ? left : year));
    if (left === this.left) return;
    this.left = left;
    if (!isLoud || needsTap) return;
    if (left > 0) tick(left);
    else if (left === 0) landing();
  }

  /** How the video is. gone: ms since the last time. */
  private watch(gone: number): void {
    const {tape, hasPlayed, needsTap} = this;
    if (!tape) return;
    if (tape.isRefused) {
      this.askForTap();
      return;
    }
    if (tape.isPlaying) {
      if (!hasPlayed) this.opened = Date.now(); // it had to come first
      this.hasPlayed = true;
      this.fails = 0;
      if (!needsTap) return;
      this.needsTap = false; // they have done it
      this.isLoud = true;
      this.claim();
      this.paint();
      return;
    }
    if (!tape.isReady) this.told = Date.now(); // its page is still on its way
    const waited = Date.now() - this.told;
    const isStill = tape.isIdle || tape.isPaused;
    if (tape.isBroken) this.miss();
    else if (tape.isOver) this.skip();
    // They are on their way to it, or they have stopped it themselves: the clock waits.
    else if (needsTap || (hasPlayed && tape.isPaused)) this.ahead -= gone;
    else if (hasPlayed)
      return; // the rest of the video is on its way
    else if (tape.isStuck || (isStill && waited > PATIENCE)) this.calm();
    else if (Date.now() - this.opened > LOST) this.tune();
  }

  /** The browser doesn't want any sound that nobody has asked for, or doesn't want anything at
   * all: on a phone that saves its battery nothing plays without a tap. */
  private calm(): void {
    if (this.isLoud) {
      this.isLoud = false;
      this.told = Date.now();
      this.tape?.loud(false);
      this.tape?.play();
      this.paint();
    } else this.askForTap();
  }

  /** It gives its sound only to whoever taps on the video. So it stands there, with its own
   * button on it, until they do. */
  private askForTap(): void {
    const {tape, song, turn} = this;
    if (!tape || this.needsTap) return;
    const second = tape.second ?? turn.from;
    this.needsTap = true;
    this.isLoud = false;
    tape.loud(true);
    tape.cue(song.video, second);
    this.paint();
  }

  /** This one doesn't play. One can be gone, but not all of them. */
  private miss(): void {
    this.broken.add(this.song.key);
    this.fails += 1;
    if (this.fails < TIMES) this.skip();
    else this.tune();
  }

  /** There is no signal. The band tunes its guitars, and in a while it tries again. */
  private tune(): void {
    this.phase = 'tuning';
    this.root.dataset.on = 'sign';
    this.root.dataset.ident = 'tuning';
    this.opens = Date.now() + AGAIN;
    this.fails = 0;
    this.broken.clear();
    this.tape?.stop();
    this.tape = null;
    this.tell();
  }

  /////////////////////////////////////////////////////////////////////////////
  // Nobody is in front of it
  /////////////////////////////////////////////////////////////////////////////
  /** Somebody has left, and YouTube plays only for whoever is there. */
  rest(): void {
    if (this.isAway) return;
    this.isAway = true;
    this.tape?.pause();
  }

  /** They are back: where everybody else is by now. */
  wake(): void {
    if (!this.isAway) return;
    this.isAway = false;
    this.last = Date.now();
    const {tape, turn, phase} = this;
    const isSame = this.now < turn.ends - FALL;
    if (phase !== 'set' || !isSame || !tape) {
      if (phase !== 'tuning' && phase !== 'drop') this.start();
      return;
    }
    this.get(this.now);
    this.hasPlayed = false;
    this.opened = Date.now();
    this.play();
  }

  stop(): void {
    this.isGone = true;
    if (current === this) current = null;
    this.tape?.stop();
    this.tape = null;
  }

  /////////////////////////////////////////////////////////////////////////////
  // What is around it
  /////////////////////////////////////////////////////////////////////////////
  /** Writes it wherever it goes. Long ones have smaller letters (mtv.css). */
  private write(name: string, text: string): void {
    for (const one of all(`[data-mtv-${name}]`, this.root)) {
      if (one.textContent === text) continue;
      one.textContent = text;
      one.style.setProperty('--letters', String(Math.max(1, text.length)));
    }
  }

  private dressSign(count: number): void {
    const {dataset} = this.root;
    const {song, air} = this;
    dataset.ident = of(IDENTS, count);
    dataset.skin = of(SKINS, count);
    this.write('next', song.title);
    this.write('by', air.bands[song.band].name);
    this.write('say', of(air.says, count));
    // So that it moves again, even when it is the same one.
    const sign = this.root.querySelector<HTMLElement>('.mtv-sign');
    sign?.classList.remove('is-new');
    void sign?.offsetWidth;
    sign?.classList.add('is-new');
  }

  private dressSet(): void {
    if (this.isGone || this.phase !== 'sign') return;
    const {song, air, turn} = this;
    const {dataset} = this.root;
    const {count} = turn;
    dataset.frame = of(FRAMES, count);
    dataset.paint = String(count % PAINTS);
    dataset.side = String(Math.floor(count / FRAMES.length) % SIDES);
    this.write('title', song.title);
    this.write('band', air.bands[song.band].name);
    this.write('record', [song.record, song.year].filter(Boolean).join(', '));
    this.write('then', '');
    this.say([]);
    for (const link of all<HTMLAnchorElement>('[data-mtv-whole]', this.root))
      link.href = `https://www.youtube.com/watch?v=${song.video}`;
    this.paint();
  }

  /** The sound: whether it is on, and what to do about it when it isn't. */
  private paint(): void {
    const {dataset} = this.root;
    dataset.sound = this.isLoud ? 'on' : this.needsTap ? 'tap' : 'off';
    this.tell();
  }

  /** What the potatoes or the bubbles say at this second of the song. */
  private talk(second: number): void {
    const {song, air, turn} = this;
    const at = second - FIRST;
    const {frame} = this.root.dataset;
    const left = (turn.ends - this.now) / 1000;
    this.write('then', left < SOON ? this.next.title : '');
    this.root.style.setProperty(
      '--done',
      Math.min(1, 1 - left / turn.seconds).toFixed(3),
    );
    if (at < 0 || left < 2 || !TALKS.includes(frame ?? '')) {
      this.say([]);
      return;
    }
    if (frame === 'sofa') {
      const talk = Math.floor(at / TALK);
      const lines = of(air.sofa, turn.count + talk * FRAMES.length);
      const said = Math.floor((at % TALK) / BREATH) + 1;
      const isOver = at % TALK > lines.length * BREATH + 3;
      this.say(isOver ? [] : lines.slice(0, said));
      return;
    }
    const {stories} = air.bands[song.band];
    const n = Math.floor(at / FACT);
    // What is about the song comes first, and then what is about the band.
    const told =
      song.about[n] ?? (stories.length ? of(stories, turn.count + n) : null);
    this.say(told && at % FACT < READ ? told : []);
  }

  /** On the sofa whoever sits on the left has the first word, and the third. Of a story the
   * second line is who tells it. */
  private say(lines: string[]): void {
    const isTalk = this.root.dataset.frame === 'sofa';
    const [first, second, third] = lines;
    this.write('left', isTalk ? (third ?? first ?? '') : '');
    this.write('right', isTalk && !third ? (second ?? '') : '');
    this.write('fact', isTalk ? '' : (first ?? ''));
    this.write('source', isTalk ? '' : (second ?? ''));
  }
}
