// The dinosaurs under the oldest year of a family (macro/family_deep.html). A tap wakes one of
// them: it stomps as heavily as it is long, and calls. Nobody knows what they sounded like, so
// the bigger, the deeper, and the bird sings.
import {all} from '../common/dom';
import {fly, middle} from './family-toys';
import type {Heard} from './film';
import {ring, roar, speaker} from './film-sound';
import {calm} from './my-runs';

// How deep each is, in hertz, and for how many seconds.
const CALLS: Record<string, [number, number]> = {
  't-rex': [92, 1.3],
  triceratops: [130, 0.9],
  stegosaurus: [165, 0.8],
  brachiosaurus: [62, 1.8],
  eoraptor: [520, 0.4],
};
const BITS = ['🌿', '🍃', '🥚', '🦴', '🌿', '🍃'];

const call =
  (hertz: number, seconds: number): Heard =>
  (context, out, at) => {
    for (const [times, loud] of [
      [1, 0.34],
      [1.49, 0.16],
      [2.02, 0.1],
    ]) {
      ring(context, out, at, {
        from: hertz * times * 1.5,
        to: hertz * times * 0.7,
        seconds,
        loud,
        wave: 'sawtooth',
      });
    }
  };

const song: Heard = (context, out, at) => {
  for (const [n, from] of [2300, 2900, 2500, 3300].entries()) {
    ring(context, out, at + n * 0.13, {
      from,
      to: from * 1.25,
      seconds: 0.11,
      loud: 0.2,
    });
  }
};

export const initDinosaurs = (): void => {
  const ones = all<HTMLButtonElement>('[data-dinosaur]');
  if (!ones.length) return;
  const hear = speaker();
  for (const one of ones) {
    one.addEventListener('click', () => {
      const [hertz, seconds] = CALLS[one.dataset.dinosaur || ''] || [0, 0.6];
      const picture = one.querySelector('img');
      if (hertz) {
        hear(
          [0, call(hertz, seconds)],
          [0, roar(seconds, [0, 1.2, 1.5, 0.8, 0], hertz * 4)],
        );
        navigator.vibrate?.(Math.round(seconds * 90));
      } else {
        hear([0, song]);
      }
      if (!picture || calm()) return;
      picture.animate(
        [
          {},
          {rotate: '-5deg', translate: '0 -3%', offset: 0.25},
          {rotate: '2deg', translate: '0 0', scale: '1.02 0.96', offset: 0.55},
          {rotate: '-3deg', offset: 0.75},
          {},
        ],
        {duration: seconds * 700 + 200, easing: 'ease-in-out'},
      );
      fly(BITS, ...middle(picture), 90);
    });
  }
};
