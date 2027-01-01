// The clip of a song that is only an MP3 (templates/macro/mtv.html, clip()). The band has given it to
// Poures MTV, and the channel draws what goes with it: the sleeve with its record, the band, fries
// that jump, a tunnel of potatoes and the words of the title, one after the other, as in every clip.
// All of them move with the song itself, from how loud it is at every moment (loud.ts).
//
// It takes the same orders as the player of YouTube (tape.ts), so whoever plays the channel (mtv.ts)
// doesn't have to know which of the two is on. Without its sound it doesn't need the MP3 at all: the
// clip goes by the clock.
import {all} from '../common/dom';
import {loudAt} from './loud';
import type {Song} from './mtv-air';
import type {Turn} from './mtv-order';
import {isStill} from './tv';

/** How whoever plays the channel talks to a player, whichever it is. */
export type Deck = {
  isReady: boolean; // it has answered
  isStuck: boolean; // the browser lets it play only once somebody has tapped
  isBroken: boolean; // there is no such song any more
  isRefused: boolean; // its sound is only for whoever taps on the picture itself
  readonly isPlaying: boolean;
  readonly isPaused: boolean;
  readonly isOver: boolean;
  readonly isIdle: boolean;
  readonly second: number | null;
  loud(isLoud: boolean): void;
  volume(much: number): void;
  play(): void;
  pause(): void;
  stop(): void;
};

// The first one says which record it is. The others come in another order every time.
const FIRST = 'sleeve';
const SHOTS = ['band', 'fries', 'rings', 'spelled', 'fries', 'band', 'rings'];
const CUT = 8; // seconds from one to the next
const LAG = 0.055; // seconds, and the next fry does what this one has done
const WORD = 1.1; // seconds of a word
const MORE = 2; // seconds of the MP3 after its part, so that it never ends before the clock says so
// Nothing at all, for the first tap.
const SILENCE =
  'data:audio/wav;base64,UklGRiQAAABXQVZFZm10IBAAAAABAAEARKwAAIhYAQACABAAZGF0YQAAAAA=';

// One for all of the songs: a phone lets a script play only what a finger has started once.
const audio = new Audio();
let isFree = false;

/** Somebody has just asked for the sound. From now on a script may put on a song too. */
export const free = (): void => {
  if (isFree) return;
  isFree = true;
  if (!audio.paused) return;
  audio.src = SILENCE;
  audio.play().catch(() => {});
};

/** How loud every song is, for as long as the page is open. */
const known = new Map<string, string>();

/** Two beats in a second, for a song that nobody has listened to. */
const guess = (second: number): number =>
  0.4 + 0.35 * Math.abs(Math.sin(second * 6.3)) + 0.15 * Math.sin(second * 2.7);

export class Clip implements Deck {
  isReady = true;
  isStuck = false;
  isBroken = false;
  isRefused = false;
  private readonly box: HTMLElement;
  private readonly fries: HTMLElement[][];
  private readonly over = new AbortController();
  private song: Song | null = null;
  private count = 0; // of the turn
  private part = 0; // the second that its part begins at
  private isLoud = false;
  private isOn = false; // it has been told to play
  private isSinging = false; // the MP3 of this song is in the player
  private first = 0; // the second of the song that the MP3 begins at
  private last = 0;
  private from = 0; // where it is while it doesn't play, and where it was when
  private began = 0; // it began

  constructor(box: HTMLElement) {
    this.box = box;
    this.fries = all('.mtv-fries', box).map((one) => all('i', one));
    const {signal} = this.over;
    audio.addEventListener(
      'error',
      () => {
        if (this.isSinging) this.isBroken = true;
      },
      {signal},
    );
  }

  /** Another song, from this second of it on. It waits for play(). */
  cue(
    song: Song,
    {from, seconds, count}: Pick<Turn, 'from' | 'seconds' | 'count'>,
    second: number,
  ): void {
    this.pause();
    this.song = song;
    this.count = count;
    this.part = from;
    this.isStuck = false;
    this.isBroken = false;
    this.from = second;
    this.last = Math.ceil(from + seconds) + MORE;
    this.box.hidden = false;
    for (const one of all<HTMLImageElement>('[data-mtv-cover]', this.box)) {
      one.hidden = !song.cover;
      if (song.cover) one.src = song.cover;
    }
    void this.listen(song.sound ?? '');
    if (this.isLoud) this.load();
    this.roll();
  }

  /** Its picture makes room for a video. */
  hide(): void {
    this.pause();
    this.box.hidden = true;
  }

  /** How loud the song is, from its start to its end. */
  private async listen(sound: string): Promise<void> {
    // In the studio there may be none yet.
    if (!sound.startsWith('/') || known.has(sound)) return;
    known.set(sound, '');
    try {
      const response = await fetch(`${sound}loud.txt`, {
        credentials: 'same-origin',
        signal: this.over.signal,
      });
      if (response.ok) known.set(sound, await response.text());
      else known.delete(sound); // nobody hears it yet
    } catch {
      known.delete(sound); // no signal: the next time
    }
  }

  /** The seconds that are still to come of it. */
  private load(): void {
    const sound = this.song?.sound;
    if (!sound) return;
    this.first = Math.floor(this.from);
    this.isSinging = true;
    audio.preload = 'auto';
    audio.src = `${sound}${this.first}-${this.last}.mp3`;
  }

  /////////////////////////////////////////////////////////////////////////////
  // The orders
  /////////////////////////////////////////////////////////////////////////////
  loud(isLoud: boolean): void {
    this.from = this.second ?? this.from;
    this.began = performance.now();
    this.isLoud = isLoud;
    if (isLoud) {
      this.load();
      if (this.isOn) this.sing();
    } else {
      this.isSinging = false;
      audio.pause();
    }
  }

  volume(much: number): void {
    audio.volume = Math.max(0, Math.min(1, much / 100));
  }

  play(): void {
    this.isOn = true;
    this.began = performance.now();
    if (!this.isLoud) return;
    if (!this.isSinging) this.load();
    this.sing();
  }

  private sing(): void {
    audio.play().catch((error: DOMException) => {
      if (error.name === 'NotAllowedError' && this.isLoud) this.isStuck = true;
    });
  }

  pause(): void {
    this.from = this.second ?? this.from;
    this.isOn = false;
    if (this.isSinging) audio.pause();
    this.isSinging = false;
  }

  stop(): void {
    this.hide();
    this.over.abort();
  }

  /////////////////////////////////////////////////////////////////////////////
  // How it goes
  /////////////////////////////////////////////////////////////////////////////
  get second(): number | null {
    if (!this.isOn) return null;
    if (this.isLoud && this.isSinging) return this.first + audio.currentTime;
    return this.from + (performance.now() - this.began) / 1000;
  }

  get isPlaying(): boolean {
    if (!this.isOn) return false;
    return !this.isLoud || (!audio.paused && audio.currentTime > 0);
  }

  /** Somebody has stopped it from the keys of their phone. */
  get isPaused(): boolean {
    return this.isOn && this.isLoud && audio.paused && audio.currentTime > 0;
  }

  get isOver(): boolean {
    return this.isLoud && this.isSinging && audio.ended;
  }

  get isIdle(): boolean {
    return this.isOn && this.isLoud && audio.paused && !audio.currentTime;
  }

  /////////////////////////////////////////////////////////////////////////////
  // The picture
  /////////////////////////////////////////////////////////////////////////////
  private loudness(second: number): number {
    const loud = known.get(this.song?.sound ?? '');
    return loud ? loudAt(loud, second) : guess(second);
  }

  /** Many times a second. */
  roll(): void {
    const {box, song, count, from, part} = this;
    if (!song || box.hidden) return;
    const second = this.second ?? from;
    const nth = Math.floor((second - part) / CUT);
    const shot = nth <= 0 ? FIRST : SHOTS[(count * 3 + nth) % SHOTS.length];
    if (box.dataset.shot !== shot) box.dataset.shot = shot;
    if (shot === 'spelled') this.spell(song.title, second);
    if (isStill()) return;
    box.style.setProperty('--loud', this.loudness(second).toFixed(3));
    for (const fries of this.fries) {
      const middle = (fries.length - 1) / 2;
      for (const [n, fry] of fries.entries()) {
        const past = second - Math.abs(n - middle) * LAG;
        // Each has notes that it likes more, and they are never the same for long.
        const taste = 0.55 + 0.45 * Math.sin(n * 2.4 + second * 1.9) ** 2;
        fry.style.setProperty('--h', (this.loudness(past) * taste).toFixed(3));
      }
    }
  }

  private spell(title: string, second: number): void {
    const words = title.split(/\s+/);
    const word = words[Math.floor(second / WORD) % words.length];
    for (const one of all('[data-mtv-word]', this.box)) {
      if (one.textContent === word) continue;
      one.textContent = word;
      one.style.setProperty('--letters', String(word.length));
    }
  }
}
