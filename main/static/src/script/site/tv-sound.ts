// The songs of the band on Poures TV (tracks.py), from the button of whatever is on
// (macro/tracks.html). One plays at a time. Everything around its button, the .sg-host, knows
// how far it is (--at) and how loud it is right now (--loud), both from 0 to 1: so the
// record turns, the drawing fills and the lights of the stage go with the music.
//
// The channel is silent until somebody taps a song. From then on the sound of their TV is
// on, and the next song that comes plays by itself, until they stop one.
import {musicStarts} from '../common/music';
import {pageSignal} from '../common/page';
import {playing} from './dj-player';

const EVERY = 8; // values of the loudness in a second (tracks.py)
const TOP = 35; // the loudest of them, a z
const FADE = 700;

// One for all of them: a phone lets a script play only what a finger has started once.
const audio = new Audio();
let button: HTMLElement | null = null;
let isOn = false;
let fading = 0;

const hostOf = (from: HTMLElement): HTMLElement =>
  from.closest<HTMLElement>('.sg-host, .tv-spot') ?? from;

const show = (of: HTMLElement, isPlaying: boolean): void => {
  hostOf(of).classList.toggle('is-singing', isPlaying);
  of.setAttribute('aria-pressed', String(isPlaying));
  const icon = of.querySelector('.bi');
  icon?.classList.toggle('bi-play-fill', !isPlaying);
  icon?.classList.toggle('bi-pause-fill', isPlaying);
};

/** Between one value and the next, so that nothing jumps. */
const loudAt = (loud: string, seconds: number): number => {
  const at = seconds * EVERY;
  const value = (n: number): number =>
    Number.parseInt(loud[Math.min(n, loud.length - 1)] ?? '0', TOP + 1) / TOP;
  const from = Math.floor(at);
  return value(from) + (value(from + 1) - value(from)) * (at - from);
};

const follow = (of: HTMLElement): void => {
  if (of !== button) return;
  const {style} = hostOf(of);
  const {loud = '', seconds} = of.dataset;
  style.setProperty('--at', (audio.currentTime / Number(seconds)).toFixed(4));
  style.setProperty('--loud', loudAt(loud, audio.currentTime).toFixed(3));
  requestAnimationFrame(() => follow(of));
};

const silence = (): void => {
  window.clearInterval(fading);
  audio.pause();
};

/** The song stops, and what is around it as well. */
const stop = (): void => {
  if (!button) return;
  const {style} = hostOf(button);
  show(button, false);
  style.removeProperty('--at');
  style.removeProperty('--loud');
  button = null;
};

const start = (from: HTMLElement): number => {
  stop();
  silence();
  button = from;
  isOn = true;
  audio.volume = 1;
  audio.src = from.dataset.src || '';
  audio.play().catch(() => {
    // The browser won't have it without a tap, or there is no signal.
    if (button === from) stop();
  });
  show(from, true);
  follow(from);
  pageSignal().addEventListener('abort', () => hush(), {once: true});
  return Number(from.dataset.seconds);
};

audio.addEventListener('ended', stop);
audio.addEventListener('error', stop);

/** The song of a button, or an end to it when it is the one that plays. How many seconds
 * it takes, 0 when it has stopped. */
export const toggle = (from: HTMLElement): number => {
  if (from !== button) {
    musicStarts();
    return start(from);
  }
  isOn = false;
  hush();
  return 0;
};

/** Something comes on: it plays its song when the sound is on, and nothing else plays. */
export const playIn = (spot: HTMLElement): number => {
  const from =
    isOn && !playing()
      ? spot.querySelector<HTMLElement>('[data-src]:not([data-src=""])')
      : null;
  return from && spot.classList.contains('tv-track') ? start(from) : 0;
};

/** Lower and lower, and then nothing: all of it, or only what plays in here. */
export const hush = (inside?: HTMLElement): void => {
  if (!button || (inside && !inside.contains(button))) return;
  stop();
  window.clearInterval(fading);
  const step = audio.volume / (FADE / 50);
  fading = window.setInterval(() => {
    audio.volume = Math.max(0, audio.volume - step);
    if (audio.volume <= 0.01) silence();
  }, 50);
};
