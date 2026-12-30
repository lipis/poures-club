// The old things on the cards of the generations (family_cohorts.html). A tap plays one for a
// while: how each of them moves meanwhile is in family-cohorts.css, and here is how it
// sounded, made on the spot like the songs of the toys (family-toys.ts), and the word for it.
import {all} from '../common/dom';
import {later, pageSignal} from '../common/page';
import {fly, hertz, middle} from './family-toys';
import type {Heard} from './film';
import {DANUBE, ring, roar, speaker, tune} from './film-sound';
import {calm} from './my-runs';

interface Thing {
  lasts: number; // ms
  heard: Heard;
  flies?: string; // out of it
}

// The first few bars of a waltz, once the needle has found it, and no more of them than a
// small wooden box lets through.
const radio: Heard = (context, out, at) => {
  const box = context.createBiquadFilter();
  box.type = 'highpass';
  box.frequency.value = 380;
  const top = context.createBiquadFilter();
  top.type = 'lowpass';
  top.frequency.value = 2800;
  box.connect(top).connect(out);
  roar(4.9, [0, 0.3, 0.34, 0.12, 0.05, 0.05, 0.05, 0.05, 0.04, 0], 5000)(
    context,
    box,
    at,
  );
  ring(context, box, at + 0.1, {
    from: 2600,
    to: 480,
    seconds: 0.8,
    loud: 0.06,
  });
  tune(DANUBE.split(' ').slice(0, 12).join(' '), 0.31, 0.22)(
    context,
    box,
    at + 0.95,
  );
};

const RINGS = [0, 1.25]; // seconds: when it starts to
/** Two bells, and a clapper that goes from the one to the other. */
const bell: Heard = (context, out, at) => {
  for (const starts of RINGS) {
    for (let n = 0; n < 18; n++) {
      const from = n % 2 ? 1180 : 1480;
      const when = at + starts + n * 0.05;
      ring(context, out, when, {from, seconds: 0.36, loud: 0.13});
      ring(context, out, when, {from: from * 2.76, seconds: 0.12, loud: 0.04});
    }
  }
};

/** The teeth of its wheel on the pencil, faster and faster, and the lid. */
const rewind: Heard = (context, out, at) => {
  let when = at;
  for (let n = 0; n < 44; n++) {
    ring(context, out, when, {
      from: 700 + n * 18,
      to: 420,
      seconds: 0.035,
      loud: 0.16,
      wave: 'square',
    });
    when += 0.02 + 0.05 * (1 - Math.sin((n / 44) * Math.PI));
  }
  for (const [from, to, seconds] of [
    [2100, 400, 0.05],
    [190, 70, 0.14],
  ]) {
    ring(context, out, when + 0.08, {from, to, seconds, loud: 0.28});
  }
};

/** One for each turn of the snake, and two when it has eaten. */
const beeps: Heard = (context, out, at) => {
  for (const [late, note] of [
    [0, 'A5'],
    [0.5, 'A5'],
    [1, 'A5'],
    [1.5, 'A5'],
    [2.05, 'E6'],
    [2.17, 'A6'],
  ] as const) {
    ring(context, out, at + late, {
      from: hertz(note),
      seconds: 0.11,
      loud: 0.12,
      wave: 'square',
    });
  }
};

const pops: Heard = (context, out, at) => {
  for (const [n, late] of [0, 0.17, 0.3, 0.62, 0.8, 1.15, 1.3, 1.75].entries())
    ring(context, out, at + late, {
      from: 340 + 60 * (n % 3),
      to: 1300 + 160 * (n % 4),
      seconds: 0.09,
      loud: 0.42,
    });
};

const BLOCKS = 8;
/** Wood on wood, when each block lands (block-falls). */
const tocks: Heard = (context, out, at) => {
  for (let n = 0; n < BLOCKS; n++) {
    const when = at + 0.17 * n + 0.28;
    const from = [420, 470, 380, 560, 520, 620, 700, 840][n];
    ring(context, out, when, {
      from,
      to: from * 0.7,
      seconds: 0.12,
      loud: 0.42,
      wave: 'triangle',
    });
    ring(context, out, when, {from: from * 3.1, seconds: 0.03, loud: 0.12});
  }
};

/** Three syllables: a small voice with its mouth that opens, and a chirp. */
const babble: Heard = (context, out, at) => {
  for (const [n, pitch] of [300, 340, 410].entries()) {
    const when = at + 0.1 + n * 0.34;
    const voice = context.createOscillator();
    voice.type = 'sawtooth';
    voice.frequency.setValueAtTime(pitch, when);
    voice.frequency.linearRampToValueAtTime(pitch * 1.14, when + 0.12);
    voice.frequency.linearRampToValueAtTime(pitch * 0.92, when + 0.28);
    const gain = context.createGain();
    gain.gain.setValueCurveAtTime([0, 0.5, 0.6, 0.5, 0.25, 0], when, 0.28);
    for (const [shut, open] of [
      [280, 900],
      [900, 1500],
    ]) {
      const mouth = context.createBiquadFilter();
      mouth.type = 'bandpass';
      mouth.Q.value = 5;
      mouth.frequency.setValueAtTime(shut, when);
      mouth.frequency.exponentialRampToValueAtTime(open, when + 0.08);
      voice.connect(mouth).connect(gain);
    }
    gain.connect(out);
    voice.start(when);
    voice.stop(when + 0.29);
  }
  ring(context, out, at + 1.25, {
    from: 900,
    to: 1900,
    seconds: 0.22,
    loud: 0.2,
  });
};

// By the key of the generation (family_cohorts.py).
const THINGS: Record<string, Thing> = {
  silent: {lasts: 4900, heard: radio, flies: '🎵 🎶 🎵 🎶'},
  boomers: {lasts: 2300, heard: bell},
  x: {lasts: 2400, heard: rewind},
  millennials: {lasts: 2600, heard: beeps},
  z: {lasts: 2700, heard: pops, flies: '❤️ 😂 ❤️ 🔥 ❤️ 😭'},
  alpha: {lasts: 2300, heard: tocks},
  beta: {lasts: 2200, heard: babble, flies: '💛 ✨ 💛 ✨'},
};

/** The card in the address of the page, for a moment. */
const find = (): void => {
  const key = location.hash.slice(1);
  const card = key && document.querySelector(`.cohort[data-cohort='${key}']`);
  for (const one of all('.cohort.is-found')) one.classList.remove('is-found');
  if (!card) return;
  card.classList.add('is-found');
  later(() => card.classList.remove('is-found'), 2600);
};

export const initFamilyCohorts = (): void => {
  const cards = all('.cohort');
  if (!cards.length) return;
  const hear = speaker();
  for (const card of cards) {
    const button = card.querySelector<HTMLElement>('.cohort-thing');
    const thing = THINGS[card.dataset.cohort || ''];
    if (!button || !thing) continue;
    let hush = (): void => {};
    let ends = 0;
    const play = (): void => {
      // Again from the start.
      hush();
      window.clearTimeout(ends);
      button.classList.remove('is-heard');
      button.querySelector('.thing-word')?.remove();
      void button.offsetWidth;
      button.classList.add('is-heard');
      hush = hear([0, thing.heard]);
      navigator.vibrate?.(12);
      const word = document.createElement('b');
      word.className = 'thing-word';
      word.setAttribute('aria-hidden', 'true');
      word.textContent = button.dataset.says || '';
      button.append(word);
      if (thing.flies && !calm())
        fly(thing.flies.split(' '), ...middle(button), 110);
      ends = later(() => {
        button.classList.remove('is-heard');
        word.remove();
      }, thing.lasts);
    };
    button.addEventListener('click', play);
    card.querySelector('.voice-play')?.addEventListener('click', play);
  }
  find();
  window.addEventListener('hashchange', find, {signal: pageSignal()});
};
