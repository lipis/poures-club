// The films about space (family_space.html, far.ts, flight.ts): a canvas, the numbers of
// that moment over it, and its steps next to it with their words, which anybody can read
// without playing anything. On a phone the steps are a strip of cards under the canvas, and
// the film and the strip go together: whoever swipes to another card is there in the film.
//
// A film is drawn from nothing but its time, so it can stand still or go anywhere. It
// plays from a tap and so does its sound, and it waits when nobody can see it.
import {all} from '../common/dom';
import {musicStarts} from '../common/music';
import {later, pageSignal} from '../common/page';
import {found} from './family-mission';
import {animate, calm} from './my-runs';
import {type Colors, clamp, ocColors, sharpen} from './paint';

/** One moment of it, for whoever draws. */
export interface Shot {
  paint: CanvasRenderingContext2D;
  width: number;
  height: number;
  colors: Colors;
  step: string;
  at: number; // seconds into the step
  share: number; // of the step, from 0 to 1
  lasts: number; // seconds, all of the step
  from: number; // the step's own time: when it starts and when it ends
  to: number;
  now: number; // seconds that go by while it stands as well
  festive: boolean;
  word: string; // what is written big in this step
  names: Record<string, string>; // of what is in the picture
}

/** What is heard from there on. */
export type Heard = (
  context: BaseAudioContext,
  out: AudioNode,
  at: number,
) => void;
export type Cue = [step: string, at: number, heard: Heard];

export interface Film {
  draw: (shot: Shot) => void;
  numbers?: (shot: Shot) => Record<string, string>;
  cues?: (festive: boolean) => Cue[];
}

const SETTLED_MS = 140; // after the last move of the strip
const LOUD = 0.8;

export const playFilm = (root: HTMLElement, film: Film): void => {
  const canvas = root.querySelector('canvas');
  const button = root.querySelector<HTMLButtonElement>('.film-play');
  const strip = root.querySelector<HTMLElement>('.film-steps');
  if (!canvas || !button || !strip) return;
  const signal = pageSignal();
  const colors = ocColors();
  const festive = 'festive' in root.dataset;
  const names = JSON.parse(root.dataset.names || '{}');
  const still = calm();
  let total = 0;
  const steps = all('[data-step]', strip).map((item) => {
    const starts = total;
    total += Number(item.dataset.lasts);
    return {
      item,
      step: item.dataset.step || '',
      from: Number(item.dataset.from || 0),
      to: Number(item.dataset.to || 0),
      word: item.dataset.word || '',
      lasts: Number(item.dataset.lasts),
      starts,
    };
  });
  const numbers = new Map(
    all('[data-number]', root).map((one) => [one.dataset.number || '', one]),
  );
  const cues = (film.cues?.(festive) || []).map(([step, at, heard]) => ({
    at: (steps.find((one) => one.step === step)?.starts || 0) + at,
    heard,
  }));

  let at = 0; // seconds into the film
  let now = 0;
  let playing = false;
  let on = -1; // the step

  // The sound -------------------------------------------------------------------
  let context: AudioContext | null = null;
  let out: GainNode | null = null;
  /** Everything that is still heard goes, and the rest can start. */
  const hush = (): void => {
    if (!context) return;
    out?.disconnect();
    out = context.createGain();
    out.gain.value = LOUD;
    out.connect(context.destination);
  };
  const wake = (): void => {
    try {
      if (!context) {
        context = new AudioContext();
        hush();
        signal.addEventListener('abort', () => void context?.close());
      }
      void context.resume().catch(() => {});
    } catch {
      // No sound here: it is all in the picture and in the words.
    }
  };
  const hear = (since: number, until: number): void => {
    if (!context || !out) return;
    for (const cue of cues) {
      if (cue.at >= since && cue.at < until) {
        cue.heard(context, out, context.currentTime + 0.02);
      }
    }
  };

  // The strip -------------------------------------------------------------------
  let byHand = false;
  const placeOf = (item: HTMLElement): number =>
    item.offsetLeft - steps[0].item.offsetLeft;
  const isStrip = (): boolean => strip.scrollWidth > strip.clientWidth + 4;
  const turnTo = (index: number): void => {
    steps.forEach(({item}, i) => {
      item.classList.toggle('is-on', i === index);
      item.classList.toggle('is-past', i < index);
    });
    on = index;
    if (byHand) return;
    const {item} = steps[index];
    const behavior = still ? 'auto' : 'smooth';
    if (isStrip()) {
      strip.scrollTo({left: placeOf(item), behavior});
      return;
    }
    // On a computer it is a list, with the one that is on in the middle of it.
    const above = item.offsetTop - steps[0].item.offsetTop;
    strip.scrollTo({
      top: above - (strip.clientHeight - item.offsetHeight) / 2,
      behavior,
    });
  };

  const show = (): void => {
    const index = Math.max(
      steps.findLastIndex((one) => one.starts <= at),
      0,
    );
    if (index !== on) turnTo(index);
    const {step, from, to, word, lasts, starts} = steps[index];
    const [paint, width, height] = sharpen(canvas, 3e6);
    if (!paint || !width) return;
    const share = clamp((at - starts) / lasts);
    const shot: Shot = {
      paint,
      width,
      height,
      colors,
      step,
      at: at - starts,
      share,
      lasts,
      from,
      to,
      now,
      festive,
      word,
      names,
    };
    film.draw(shot);
    root.style.setProperty('--share', String(at / total));
    for (const [name, text] of Object.entries(film.numbers?.(shot) || {})) {
      const number = numbers.get(name);
      if (!number || number.textContent === text) continue;
      // The same node goes on, or the browser looks at the whole page again.
      if (number.firstChild) number.firstChild.nodeValue = text;
      else number.textContent = text;
    }
  };

  // Playing -------------------------------------------------------------------------
  const stand = (state: '' | 'playing' | 'paused' | 'over'): void => {
    root.dataset.state = state;
    playing = state === 'playing';
    button.setAttribute(
      'aria-label',
      (playing ? button.dataset.pause : button.dataset.play) || '',
    );
  };
  const pause = (): void => {
    stand('paused');
    void context?.suspend().catch(() => {});
  };
  const play = (): void => {
    musicStarts();
    wake();
    stand('playing');
  };
  const jump = (index: number): void => {
    at = steps[index].starts;
    hush();
    play();
  };
  button.addEventListener('click', () => {
    if (playing) return pause();
    if (at >= total) {
      at = 0;
      hush();
    }
    play();
  });
  steps.forEach(({item}, i) => {
    item.addEventListener('click', () => {
      byHand = false;
      jump(i);
    });
  });
  // Once the hand is off it and it has stopped, the film goes on from where that is.
  let settling = 0;
  const settle = (): void => {
    window.clearTimeout(settling);
    settling = later(() => {
      if (!byHand) return;
      byHand = false;
      if (!isStrip()) return;
      const far = steps.map(({item}) =>
        Math.abs(placeOf(item) - strip.scrollLeft),
      );
      const nearest = far.indexOf(Math.min(...far));
      if (nearest !== on) jump(nearest);
    }, SETTLED_MS);
  };
  for (const touched of ['pointerdown', 'wheel', 'touchstart']) {
    strip.addEventListener(
      touched,
      () => {
        byHand = true;
      },
      {passive: true},
    );
  }
  for (const moved of ['scroll', 'wheel', 'pointerup', 'touchend']) {
    strip.addEventListener(moved, settle, {passive: true});
  }

  // The picture ---------------------------------------------------------------------
  let seen = false;
  let running = false;
  const frame = (ms: number): boolean => {
    if (!still || playing) now += ms / 1000;
    if (playing) {
      const before = at;
      at = Math.min(at + ms / 1000, total);
      hear(before, at);
      if (at >= total) {
        stand('over');
        found(root.dataset.film || '')();
      }
    }
    show();
    running = seen;
    return seen;
  };
  const watch = new IntersectionObserver(
    (entries) => {
      seen = entries[entries.length - 1].isIntersecting;
      if (!seen && playing) pause();
      if (!seen || running) return;
      running = true;
      animate(frame);
    },
    {threshold: 0.05},
  );
  watch.observe(canvas);
  document.addEventListener(
    'visibilitychange',
    () => {
      if (document.hidden && playing) pause();
    },
    {signal},
  );
  signal.addEventListener('abort', () => watch.disconnect());
  stand('');
  root.classList.add('is-ready');
};
