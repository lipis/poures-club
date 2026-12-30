// The rockets that stand around the family pages (macro/family_space.html). A tap sends one
// off, and what comes after that is what Starship is about: the few that can come back do,
// and stand where they were, and every other is gone, and a new one has to be built.
import {all} from '../common/dom';
import {later, pageSignal} from '../common/page';
import {clank, roar} from './film-sound';
import {calm} from './my-runs';

const LEAVES = 700; // ms after its fire
const FLIES = 1900;
const AWAY = 900;
const LANDS = 2300;
const BUILDS = 1500;
const READS = 5200; // ms that the note stays for in the end

const PUFFS = 9;

/** Smoke to both sides of it, on the ground. */
const smoke = (pad: HTMLElement): void => {
  for (let i = 0; i < PUFFS; i++) {
    const puff = document.createElement('i');
    puff.className = 'pad-smoke';
    puff.setAttribute('aria-hidden', 'true');
    pad.append(puff);
    const side = (i % 2 ? 1 : -1) * (18 + Math.random() * 62);
    puff
      .animate(
        [
          {translate: '0 0', scale: 0.4, opacity: 0},
          {opacity: 0.95, offset: 0.2},
          {
            translate: `${side}px ${-Math.random() * 22}px`,
            scale: 1.5 + Math.random(),
            opacity: 0,
          },
        ],
        {
          duration: 1300 + Math.random() * 900,
          delay: i * 60,
          easing: 'cubic-bezier(0.1, 0.7, 0.4, 1)',
          fill: 'backwards',
        },
      )
      .finished.catch(() => {})
      .finally(() => puff.remove());
  }
};

export const initRockets = (): void => {
  const pads = all<HTMLButtonElement>('[data-rocket]');
  const note = document.querySelector<HTMLElement>('.rocket-note');
  if (!pads.length) return;
  const signal = pageSignal();
  let context: AudioContext | null = null;
  const hear = (
    ...sounds: [ms: number, sound: ReturnType<typeof roar>][]
  ): void => {
    try {
      context ||= new AudioContext();
      void context.resume().catch(() => {});
      for (const [ms, sound] of sounds)
        sound(
          context,
          context.destination,
          context.currentTime + 0.02 + ms / 1000,
        );
    } catch {
      // It flies all the same.
    }
  };
  signal.addEventListener('abort', () => void context?.close());

  let last: HTMLElement | null = null; // whose note is on
  const say = (pad: HTMLElement, ends = ''): void => {
    if (!note) return;
    const [name, text, end] = note.children;
    if (!ends) last = pad;
    else if (last !== pad) return;
    name.textContent = pad.getAttribute('aria-label');
    text.textContent = pad.dataset.text || '';
    end.textContent = ends;
    note.hidden = false;
  };

  const fly = async (pad: HTMLButtonElement): Promise<void> => {
    const rocket = pad.querySelector<HTMLElement>('.pad-rocket');
    if (!rocket || pad.classList.contains('is-flying')) return;
    const returns = 'back' in pad.dataset;
    const up = -(pad.getBoundingClientRect().top + pad.offsetHeight + 60);
    const [away, home] = [{translate: `0 ${up}px`}, {translate: '0 0'}];
    pad.classList.add('is-flying', 'is-lit');
    say(pad);
    hear([
      0,
      roar((LEAVES + FLIES) / 1000, [0, 1.4, 1.8, 1.5, 0.8, 0.2, 0], 260),
    ]);
    smoke(pad);
    if (calm()) {
      rocket.style.opacity = '0';
    } else {
      await rocket.animate([{rotate: '-0.8deg'}, {rotate: '0.8deg'}], {
        duration: 70,
        iterations: LEAVES / 70,
        direction: 'alternate',
      }).finished;
      await rocket.animate([home, away], {
        duration: FLIES,
        easing: 'cubic-bezier(0.6, 0, 0.9, 0.5)',
        fill: 'forwards',
      }).finished;
    }
    pad.classList.remove('is-lit');
    await new Promise<void>((resolve) => later(resolve, AWAY));
    for (const done of rocket.getAnimations()) done.cancel();
    rocket.style.opacity = '';
    if (returns) {
      pad.classList.add('is-lit');
      hear(
        [0, roar(LANDS / 1000, [0, 0.6, 1.3, 1.7, 1.2, 0], 300)],
        [LANDS, clank],
      );
      if (!calm()) {
        later(() => smoke(pad), LANDS * 0.6);
        await rocket.animate([away, home], {
          duration: LANDS,
          easing: 'cubic-bezier(0.1, 0.7, 0.3, 1)',
        }).finished;
      }
      pad.classList.remove('is-lit');
    } else {
      // From the ground up, piece by piece.
      hear(
        ...[0, 1, 2, 3].map((n): [number, typeof clank] => [
          n * (BUILDS / 4),
          clank,
        ]),
      );
      await rocket.animate(
        [{clipPath: 'inset(100% -20% 0)'}, {clipPath: 'inset(0 -20% 0)'}],
        {duration: calm() ? 1 : BUILDS, easing: 'steps(4)'},
      ).finished;
    }
    pad.classList.remove('is-flying');
    say(pad, (returns ? note?.dataset.back : note?.dataset.gone) || '');
    later(() => {
      if (note && last === pad && !pad.classList.contains('is-flying'))
        note.hidden = true;
    }, READS);
  };
  for (const pad of pads) {
    // Left in the middle of it: there is nothing to finish.
    pad.addEventListener('click', () => void fly(pad).catch(() => {}));
  }
};
