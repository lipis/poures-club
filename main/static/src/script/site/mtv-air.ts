// What there is to play on Poures MTV, as the server says it (tv_mtv.air()), and how it looks on the
// screen (templates/tv/show/mtv.html): the sign of the channel, and the set around a song. Whoever
// plays it (mtv.ts) and the monitor of the studio (mtv-monitor.ts) dress it with the same words.
import {all} from '../common/dom';
import type {Long, Premiere} from './mtv-order';

export type Told = [text: string, source: string];
export type Song = Long & {
  video: string; // of the band, on YouTube. Nothing when it is only an MP3
  sound?: string; // its MP3, without the seconds. With one the picture is ours (mtv-clip.ts)
  cover?: string;
  title: string;
  band: number;
  record: string; // nothing when it came out alone
  year: number; // 0 when nobody knows
  about: Told[];
};
/** look: the set that it always has. line: what the presenter says before its songs. often: it is
 * on twice as often. */
export type Band = {
  name: string;
  stories: Told[];
  look: string;
  line: string;
  url: string;
  often: boolean;
};
export type Air = {
  bands: Band[];
  songs: Song[];
  says: string[];
  sofa: string[][];
  midnight: string; // what the guide calls the potato (mtv-drop.ts)
  premiere?: Premiere;
};

// What is around the video, on which side, and in what colours. Lists of different lengths, so
// that it takes hours until the same things are together again.
export const FRAMES = ['stage', 'popup', 'sofa', 'big'];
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
const FIRST = 5; // seconds of a song before anybody says a word about it
const FACT = 12; // from one thing that it says to the next, and
const READ = 9.5; // for so long is each of them there
const TALK = 15; // the two on the sofa, from one talk to the next
const BREATH = 2.8; // and from one line to the next

export const of = <One>(list: One[], count: number): One =>
  list[count % list.length];

let known: {json: string; air: Air} | null = null;
export const airOf = (root: HTMLElement): Air => {
  const json = root.dataset.mtv || '';
  if (known?.json !== json) {
    const air: Air = JSON.parse(json);
    for (const song of air.songs) song.isTwice = air.bands[song.band].often;
    known = {json, air};
  }
  return known.air;
};

/** Writes it wherever it goes. Long ones have smaller letters (mtv.css). */
export const write = (root: HTMLElement, name: string, text: string): void => {
  for (const one of all(`[data-mtv-${name}]`, root)) {
    if (one.textContent === text) continue;
    one.textContent = text;
    one.style.setProperty('--letters', String(Math.max(1, text.length)));
  }
};

/** The sign before a song. Of a band with something to say the presenter says it, every second
 * time. */
export const dressSign = (
  root: HTMLElement,
  air: Air,
  song: Song,
  count: number,
  isPremiere = false,
): void => {
  const {dataset} = root;
  const {name, line} = air.bands[song.band];
  const ident = line && count % 2 ? 'host' : of(IDENTS, count);
  dataset.ident = isPremiere ? 'curtain' : ident;
  dataset.skin = of(SKINS, count);
  write(root, 'next', song.title);
  write(root, 'by', name);
  write(root, 'say', line || of(air.says, count));
  // So that it moves again, even when it is the same one.
  const sign = root.querySelector<HTMLElement>('.mtv-sign');
  sign?.classList.remove('is-new');
  void sign?.offsetWidth;
  sign?.classList.add('is-new');
};

/** On the sofa whoever sits on the left has the first word, and the third. Of a story the second
 * line is who tells it. */
export const say = (root: HTMLElement, lines: string[]): void => {
  const isTalk = root.dataset.frame === 'sofa';
  const [first, second, third] = lines;
  write(root, 'left', isTalk ? (third ?? first ?? '') : '');
  write(root, 'right', isTalk && !third ? (second ?? '') : '');
  write(root, 'fact', isTalk ? '' : (first ?? ''));
  write(root, 'source', isTalk ? '' : (second ?? ''));
};

/** The set around a song, in the one that the band wants, or in the next one. */
export const dressSet = (
  root: HTMLElement,
  air: Air,
  song: Song,
  count: number,
  isPremiere = false,
): void => {
  const {dataset} = root;
  const {name, look, url} = air.bands[song.band];
  dataset.frame = look || of(FRAMES, count);
  dataset.paint = String(count % PAINTS);
  dataset.side = String(Math.floor(count / FRAMES.length) % SIDES);
  dataset.premiere = String(isPremiere);
  write(root, 'title', song.title);
  write(root, 'band', name);
  write(root, 'record', [song.record, song.year].filter(Boolean).join(', '));
  write(root, 'then', '');
  say(root, []);
  // One tap away from the whole song, where the band has put it, or from the band.
  const watch = `https://www.youtube.com/watch?v=${song.video}`;
  for (const [what, href] of [
    ['whole', song.video && watch],
    ['find', song.video ? '' : url],
  ]) {
    for (const link of all<HTMLAnchorElement>(`[data-mtv-${what}]`, root)) {
      link.hidden = !href;
      if (href) link.href = href;
    }
  }
};

/** What the potatoes or the bubbles say at this second of the song. */
export const talk = (
  root: HTMLElement,
  air: Air,
  song: Song,
  count: number,
  second: number,
): void => {
  const at = second - FIRST;
  const {frame} = root.dataset;
  if (at < 0 || !TALKS.includes(frame ?? '')) {
    say(root, []);
    return;
  }
  if (frame === 'sofa') {
    const nth = Math.floor(at / TALK);
    const lines = of(air.sofa, count + nth * FRAMES.length);
    const said = Math.floor((at % TALK) / BREATH) + 1;
    const isOver = at % TALK > lines.length * BREATH + 3;
    say(root, isOver ? [] : lines.slice(0, said));
    return;
  }
  const {stories} = air.bands[song.band];
  const n = Math.floor(at / FACT);
  // What is about the song comes first, and then what is about the band.
  const told =
    song.about[n] ?? (stories.length ? of(stories, count + n) : null);
  say(root, told && at % FACT < READ ? told : []);
};
