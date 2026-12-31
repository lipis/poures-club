// Poures MTV on a screen (templates/tv/show/mtv.html): one part of a song after the other, without
// an end. Whose turn it is goes by the clock of the site (mtv-order.ts, common/clock.ts), and so
// everybody hears the same. Whoever
// goes to the next one before its time is ahead of the others from then on, until a song has its
// premiere: that one is for everybody at the same moment.
//
// Most songs are videos of the bands, in the player of YouTube (tape.ts), and that has rules. Nothing
// of ours lies over its picture: the sign of the channel is above the set, and the whole picture
// rolls from one to the other, as on an old TV that has lost its hold. It plays only while
// somebody has it in front of them. There is one player for all of the songs, because a browser
// that has let it be heard once lets it for good. The others are MP3s that the bands have given,
// and the channel draws a clip for each (mtv-clip.ts), in the same place.
//
// Whoever has turned the channel on with a tap hears it. A page that opens on it by itself has to
// keep quiet, as every browser wants it, and says so with one big button.
//
// Only one thing stops the music, once a year: a giant potato (mtv-drop.ts).
import {siteNow} from '../common/clock';
import {musicStarts, onMusic} from '../common/music';
import {later} from '../common/page';
import {
  type Air,
  airOf,
  dressSet,
  dressSign,
  type Song,
  say,
  talk,
  write,
} from './mtv-air';
import {Clip, type Deck, free} from './mtv-clip';
import {type Drop, dropAt, LONG} from './mtv-drop';
import {LEAST, type Turn, turnAt} from './mtv-order';
import {jingle, landing, tick} from './mtv-sound';
import {Tape} from './tape';

const HELLO = 2600; // ms of the sign, for whoever has just turned it on
const ROLL = 520; // from the sign to the set, as in mtv.css
const RISE = 1300; // ms until a song is as loud as it gets
const FALL = 1700; // and until nobody hears it any more
const PATIENCE = 4000; // it was told to play and doesn't: then without its sound
const LOST = 14_000; // nothing at all: there is no signal
const AGAIN = 40_000; // and then it tries again
const TIMES = 3; // so many songs in a row that don't play, and it isn't the songs
const SOON = 14; // before the end it says what comes
const TOGETHER = 1500; // ms, and nobody can tell the difference

const NUDGE = [0, -6, 6, -4, 4, 0].map((x) => ({
  transform: `translateX(${x}px)`,
}));
const NUDGES = 400; // ms

type Line = {title: string; done: number; next: string; at: number};

// What they have pressed last, from one page to the next. Nothing yet: whoever has touched the
// page at all gets the sound, and that is what the browsers say too.
let wish: boolean | null = null;
const wantsSound = (): boolean => wish ?? isPressed();

// On a huge screen (control/big_screen.py) nobody can press anything on the channel. There is one
// button, on the page around this one, and whoever has pressed that wants the music too.
const isHuge = document.documentElement.classList.contains('is-big');
const isPressed = (): boolean =>
  (isHuge ? window.parent : window).navigator.userActivation?.hasBeenActive ??
  false;

/** The TV has gone out of the browser, or it is back: it goes on as it was in the other place. */
export const want = (isLoud: boolean): void => {
  wish = isLoud;
};

/** The potato that is on at this moment or comes next. A song that has its premiere at that time
 * comes before it. */
const dropOf = ({songs, premiere}: Air, at: number): Drop | null => {
  const drop = dropAt(at);
  if (!premiere) return drop;
  const star = turnAt(songs, premiere.at, premiere);
  const isFree = star.ends <= drop.starts || star.starts >= drop.ends;
  return star.isPremiere && !isFree ? null : drop;
};

/** What the guide says while it is on. */
const lineOfDrop = (air: Air, drop: Drop, at: number): Line => ({
  title: air.midnight,
  done: (at - drop.starts) / (drop.ends - drop.starts),
  next: air.songs[turnAt(air.songs, drop.ends, air.premiere).song].title,
  at: drop.ends,
});

/** What the guide says of the channel, for whoever has another one on. */
export const lineOf = (root: HTMLElement, at = siteNow()): Line => {
  const air = airOf(root);
  const {songs, premiere} = air;
  const drop = dropOf(air, at);
  if (drop && at >= drop.starts) return lineOfDrop(air, drop, at);
  const {song, starts, ends} = turnAt(songs, at, premiere);
  return {
    title: songs[song].title,
    done: (at - starts) / (ends - starts),
    next: songs[turnAt(songs, ends, premiere).song].title,
    at: ends,
  };
};

/** 9, 1:30 or 2:00:00, until something begins. */
const countdown = (ms: number): string => {
  const all = Math.max(0, Math.ceil(ms / 1000));
  const parts = [Math.floor(all / 3600), Math.floor(all / 60) % 60, all % 60];
  while (parts.length > 1 && !parts[0]) parts.shift();
  const [first, ...rest] = parts;
  return [first, ...rest.map((one) => String(one).padStart(2, '0'))].join(':');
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
  private air: Air;
  private readonly tell: () => void; // something under the screen has changed
  private readonly broken = new Set<string>();
  private readonly box: HTMLElement;
  private tape: Tape | null = null; // for the videos, and
  private clip: Clip | null = null; // for the MP3s
  private phase: Phase = 'sign';
  private turn: Turn;
  private ahead = 0; // ms, of everybody else
  private opens = 0; // when the set comes
  private opened = 0; // since when it is there
  private told = 0; // since when its video knows that it should play
  private last = Date.now(); // the last tick
  private hasPlayed = false; // this song
  private needsTap = false; // on the video itself: this browser wants it from nobody else
  private hasAsked = false; // on a huge screen, for its sound, after somebody has pressed there
  private isAway = false;
  private isGone = false;
  private fails = 0;
  private much = 100; // how loud it is now
  private midnight = Number.POSITIVE_INFINITY; // when the potato begins to come down, and
  private left = 0; // the seconds until it is there
  private isOurs = false; // the music that has just started is this one
  private been = 0; // the premiere that they have been to, and when it was

  constructor(root: HTMLElement, tell: () => void) {
    this.root = root;
    this.tell = tell;
    this.air = airOf(root);
    this.box = root.querySelector('[data-mtv-video]') as HTMLElement;
    this.turn = this.turnOf(siteNow());
    current = this;
    this.start();
  }

  /** The channel is not the same any more: one song more, or a premiere. Whatever is on goes on,
   * unless it is just that one that has gone. */
  take(root: HTMLElement): void {
    const {key} = this.song;
    this.air = airOf(root);
    const song = this.air.songs.findIndex((one) => one.key === key);
    if (song < 0) this.start();
    else this.turn = {...this.turn, song};
    this.tell();
  }

  /////////////////////////////////////////////////////////////////////////////
  // What is on, for the rest of the page
  /////////////////////////////////////////////////////////////////////////////
  private get song(): Song {
    return this.air.songs[this.turn.song];
  }

  private get next(): Song {
    return this.air.songs[this.turnOf(this.turn.ends).song];
  }

  /** The player of this song. */
  private get deck(): Deck | null {
    return this.song.sound ? this.clip : this.tape;
  }

  /** What time it is on this screen, which may be ahead. */
  private get now(): number {
    return siteNow() + this.ahead;
  }

  /** What is on at a time of that clock. Whoever isn't together with the others waits for a
   * premiere without hearing anything of it. */
  private turnOf(at: number): Turn {
    const {songs, premiere} = this.air;
    return turnAt(songs, at, premiere, Math.abs(this.ahead) > TOGETHER);
  }

  /** Its curtain goes up, and this screen is somewhere else. */
  private get isCalled(): boolean {
    const {songs, premiere} = this.air;
    if (!premiere || this.been === premiere.at) return false;
    const {isPremiere, starts, ends} = turnAt(songs, premiere.at, premiere);
    const now = siteNow();
    return Boolean(isPremiere) && now >= starts && now < ends - FALL;
  }

  get title(): string {
    return this.phase === 'drop' ? this.air.midnight : this.song.title;
  }

  /** Whose it is. The record that it is on is in the picture. */
  get about(): string {
    if (this.phase === 'drop') return 'Poures MTV';
    const {band, year} = this.song;
    return [this.air.bands[band].name, year].filter(Boolean).join(', ');
  }

  get line(): Line {
    const {title, turn, next, now, ahead} = this;
    if (this.phase === 'drop')
      return lineOfDrop(this.air, dropAt(siteNow()), siteNow());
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
    const {ends} = this.turn;
    this.ahead += ends - this.now;
    this.go(ends);
  }

  /** With its sound, or without it. */
  press(): void {
    if (this.needsTap) {
      // Only the video itself can do that here, and the page says so.
      this.root.querySelector('.mtv-hear.is-tap')?.animate(NUDGE, NUDGES);
      return;
    }
    wish = !this.isLoud;
    if (wish) free();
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
    this.deck?.volume(100);
    this.deck?.loud(isLoud);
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
    this.ahead = 0;
    this.go(this.now);
    if (this.isLoud) this.claim();
  }

  /** The song of that time. When there is hardly any of it left they begin with the next one. */
  private go(at: number): void {
    const turn = this.turnOf(at);
    if (turn.isPremiere || turn.starts > at - TOGETHER) {
      this.show(turn, turn.isPremiere && at > turn.opens ? HELLO : 0);
      return;
    }
    const left = turn.ends - at;
    if (left < LEAST * 1000) {
      this.ahead += left;
      this.show(this.turnOf(turn.ends));
    } else this.show(turn, HELLO);
  }

  /** The sign of the channel comes, and in the meantime the next song gets ready. */
  private show(first: Turn, least = 0): void {
    const {songs, premiere} = this.air;
    let turn = first;
    // One that can't be played has no turn.
    for (let n = 0; n < songs.length; n += 1) {
      if (!this.broken.has(songs[turn.song].key)) break;
      this.ahead += turn.ends - Math.max(turn.starts, this.now);
      turn = this.turnOf(turn.ends);
    }
    const {opens, count, isPremiere} = turn;
    if (isPremiere) this.been = premiere?.at ?? 0;
    const wait = Math.max(least, opens - this.now);
    this.turn = turn;
    this.phase = 'sign';
    this.hasPlayed = false;
    this.opens = Date.now() + wait;
    this.get(this.now + wait);
    const {root, air, song} = this;
    dressSign(root, air, song, count, isPremiere);
    root.dataset.on = 'sign';
    if (this.isLoud && !this.needsTap) jingle(count);
    // The set changes where nobody sees it.
    later(() => this.dressSet(), ROLL);
    this.tell();
  }

  /** The song of this turn, from the second that is on at that time. */
  private get(at: number): void {
    const {song, turn, isLoud} = this;
    const second = turn.from + Math.max(0, (at - turn.opens) / 1000);
    if (song.sound) {
      this.tape?.pause();
      if (this.tape) this.tape.player.hidden = true;
      // It is an MP3 of ours, and every button can put it on.
      this.needsTap = false;
      const box = this.box.querySelector<HTMLElement>('[data-mtv-clip]');
      if (!this.clip && box) this.clip = new Clip(box);
      this.clip?.loud(isLoud);
      this.clip?.cue(song, turn, second);
      return;
    }
    this.clip?.hide();
    const {tape} = this;
    if (tape) {
      tape.player.hidden = false;
      tape.pause();
      tape.loud(isLoud || this.needsTap);
      tape.cue(song.video, second);
      return;
    }
    this.tape = new Tape(song.video, song.title, second, isLoud, true);
    this.box.append(this.tape.player);
  }

  /** The set, and its song plays once more than half of it is there. */
  private open(): void {
    this.phase = 'set';
    this.opened = Date.now();
    this.told = this.opened;
    this.root.dataset.on = 'set';
    later(() => this.play(), ROLL * 0.6);
  }

  private play(): void {
    const {deck, phase, isAway, isGone} = this;
    if (!deck || phase !== 'set' || isAway || isGone) return;
    if (this.needsTap) return; // that is theirs to do
    if (this.isLoud) {
      this.much = 0;
      deck.volume(0);
    }
    this.told = Date.now();
    deck.play();
  }

  /** Many times a second: a song comes from nothing, and goes there again. */
  roll(): void {
    const {deck, turn, phase, hasPlayed} = this;
    if (!deck || phase === 'tuning') return;
    if (deck === this.clip) this.clip.roll();
    if (!this.isLoud || phase !== 'set' || !hasPlayed) return;
    const up = (Date.now() - this.opened) / RISE;
    const midnight = this.midnight - siteNow();
    const down = Math.min(turn.ends - this.now, midnight) / FALL;
    const much = Math.round(Math.max(0, Math.min(1, up, down)) * 25) * 4;
    if (much === this.much) return;
    this.much = much;
    deck.volume(much);
  }

  /** Four times a second. */
  tick(): void {
    const now = Date.now();
    const gone = now - this.last;
    this.last = now;
    if (this.isAway) return;
    if (isHuge && !this.isLoud && !this.hasAsked && isPressed()) {
      this.hasAsked = true;
      free();
      this.hear(true);
    }
    const drop = dropOf(this.air, siteNow());
    this.midnight = drop?.starts ?? Number.POSITIVE_INFINITY;
    if (drop && siteNow() >= drop.starts) {
      this.fall(drop);
      return;
    }
    if (this.isCalled) this.start();
    if (this.phase !== 'set') {
      if (now >= this.opens) {
        if (this.phase === 'sign') this.open();
        else this.start();
      } else if (this.turn.isPremiere)
        write(this.root, 'count', countdown(this.opens - now));
      return;
    }
    this.watch(gone);
    if (this.phase !== 'set') return;
    if (this.now >= this.turn.ends) this.go(this.turn.ends);
    else this.talk((now - this.opened) / 1000);
  }

  /** The potato comes down, and then the music goes on from where it would be. */
  private fall(drop: Drop): void {
    const {root, phase, isLoud, needsTap} = this;
    const {starts, lands, ends, year, isThere} = drop;
    const now = siteNow();
    const left = Math.ceil((lands - now) / 1000);
    if (phase !== 'drop') {
      this.phase = 'drop';
      this.opens = Date.now() + ends - now;
      this.deck?.pause();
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
    write(root, 'seconds', String(left > 0 ? left : year));
    if (left === this.left) return;
    this.left = left;
    if (!isLoud || needsTap) return;
    if (left > 0) tick(left);
    else if (left === 0) landing();
  }

  /** How the song is. gone: ms since the last time. */
  private watch(gone: number): void {
    const {deck, hasPlayed, needsTap} = this;
    if (!deck) return;
    if (deck.isRefused) {
      this.askForTap();
      return;
    }
    if (deck.isPlaying) {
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
    if (!deck.isReady) this.told = Date.now(); // its page is still on its way
    const waited = Date.now() - this.told;
    const isStill = deck.isIdle || deck.isPaused;
    if (deck.isBroken) this.miss();
    else if (deck.isOver) this.skip();
    // They are on their way to it, or they have stopped it themselves: the clock waits.
    else if (needsTap || (hasPlayed && deck.isPaused)) this.ahead -= gone;
    else if (hasPlayed)
      return; // the rest of it is on its way
    else if (deck.isStuck || (isStill && waited > PATIENCE)) this.calm();
    else if (Date.now() - this.opened > LOST) this.tune();
  }

  /** The browser doesn't want any sound that nobody has asked for, or doesn't want anything at
   * all: on a phone that saves its battery nothing plays without a tap. */
  private calm(): void {
    if (this.isLoud) {
      this.isLoud = false;
      this.told = Date.now();
      this.deck?.loud(false);
      this.deck?.play();
      this.paint();
    } else this.askForTap();
  }

  /** It gives its sound only to whoever taps on the video. So it stands there, with its own
   * button on it, until they do. */
  private askForTap(): void {
    const {tape, song, turn} = this;
    if (!tape || song.sound || this.needsTap) return;
    if (isHuge) {
      // There is no finger there: silent then, and what isn't even that comes again in a while.
      if (!this.isLoud) this.tune();
      else this.hear(false);
      return;
    }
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
    this.end();
    this.tell();
  }

  private end(): void {
    this.tape?.stop();
    this.clip?.stop();
    this.tape = null;
    this.clip = null;
  }

  /////////////////////////////////////////////////////////////////////////////
  // Nobody is in front of it
  /////////////////////////////////////////////////////////////////////////////
  /** Somebody has left, and YouTube plays only for whoever is there. */
  rest(): void {
    if (this.isAway) return;
    this.isAway = true;
    this.deck?.pause();
  }

  /** They are back: where everybody else is by now. */
  wake(): void {
    if (!this.isAway) return;
    this.isAway = false;
    this.last = Date.now();
    const {deck, turn, phase} = this;
    const isSame = this.now < turn.ends - FALL;
    if (phase !== 'set' || !isSame || !deck) {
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
    this.end();
  }

  /////////////////////////////////////////////////////////////////////////////
  // What is around it
  /////////////////////////////////////////////////////////////////////////////
  private dressSet(): void {
    if (this.isGone || this.phase !== 'sign') return;
    const {root, air, song, turn} = this;
    dressSet(root, air, song, turn.count, turn.isPremiere);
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
    const {root, song, air, turn} = this;
    const left = (turn.ends - this.now) / 1000;
    write(root, 'then', left < SOON ? this.next.title : '');
    const done = Math.min(1, 1 - left / turn.seconds);
    root.style.setProperty('--done', done.toFixed(3));
    if (left < 2) say(root, []);
    else talk(root, air, song, turn.count, second);
  }
}
