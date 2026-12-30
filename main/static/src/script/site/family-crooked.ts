// The crooked house (family_crooked.py, macro/family_crooked.html): the clock on its tower,
// how many times the bats still have to flap, and who wakes up when somebody taps them. How
// each of them moves is in family-crooked.css, for as long as it has the class.
import {all} from '../common/dom';
import {every, later} from '../common/page';
import type {Heard} from './film';
import {speaker} from './film-sound';
import {calm, lang} from './my-runs';
import {
  blown,
  bubbles,
  caws,
  chomps,
  creak,
  fingers,
  hoots,
  howl,
  meow,
  organ,
  puffs,
  strikes,
  TOCCATA,
  visor,
  zip,
} from './spooky-sound';

type Wakes = [ms: number, heard: Heard];

// What is around the house, and the things that stand in it.
const SECRETS: Record<string, Wakes> = {
  moon: [2600, howl],
  cat: [1100, meow],
  owl: [1800, hoots],
  spider: [2400, zip],
  chimney: [2600, puffs],
  door: [3200, creak],
};
const ODD: Record<string, Wakes> = {
  armour: [1900, visor],
  plant: [1600, chomps],
  candles: [3600, blown],
  jar: [2400, bubbles],
  raven: [1300, caws],
  glove: [1000, fingers],
};
const ORGAN = 900; // ms after the last one
const PARTY = 9000; // when there is nothing left to find
const NEW_YEAR = 60_000;
const RINGS = 10_000; // ms that twelve strikes take
const DARK = 750; // ms after the glove is tapped
const LIGHT = 4300;
const LOOKERS = 11; // pairs of eyes

// Until the next full load they stay found.
const found = new Set<string>();

/** The hour and the minute there. */
const clock = (): [hour: number, minute: number] => {
  const [hour, minute] = new Date()
    .toLocaleTimeString('en-GB', {
      timeZone: 'Europe/Athens',
      hour: '2-digit',
      minute: '2-digit',
    })
    .split(':')
    .map(Number);
  return [hour, minute];
};

const sleeps = new WeakMap<HTMLElement, Record<string, number>>();

/** It has that class for so long, and from the start when it is tapped again. */
const wake = (element: HTMLElement, name: string, ms: number): void => {
  const timers = sleeps.get(element) || {};
  sleeps.set(element, timers);
  window.clearTimeout(timers[name]);
  element.classList.remove(name);
  void element.offsetWidth; // so that it starts over
  element.classList.add(name);
  timers[name] = later(() => element.classList.remove(name), ms);
};

/** The lights go out, and it turns out who was looking all along. */
const lightsOut = (): void => {
  const dark = document.createElement('div');
  dark.className = 'crooked-dark';
  dark.setAttribute('aria-hidden', 'true');
  for (let n = 0; n < LOOKERS; n++) {
    const eyes = document.createElement('i');
    // One in each part of the screen, or they would be on top of each other.
    const x = 6 + ((n * 37) % 82) + Math.random() * 6;
    const y = 8 + (n / LOOKERS) * 80 + Math.random() * 5;
    eyes.style.setProperty('--x', x.toFixed(1));
    eyes.style.setProperty('--y', y.toFixed(1));
    eyes.style.setProperty('--big', (18 + Math.random() * 26).toFixed(0));
    eyes.style.setProperty('--late', (0.3 + Math.random() * 1.5).toFixed(2));
    // They all look at whoever is in the middle.
    eyes.style.setProperty('--to', x < 40 ? '66%' : x > 60 ? '34%' : '50%');
    eyes.append(document.createElement('b'), document.createElement('b'));
    dark.append(eyes);
  }
  document.body.append(dark);
  later(() => dark.remove(), LIGHT - DARK);
};

export const initFamilyCrooked = (): void => {
  const view = document.querySelector<HTMLElement>('.crooked-view');
  if (!view) return;
  const hear = speaker();

  const turn = (): void => {
    const [hour, minute] = clock();
    view.style.setProperty('--hour', String((hour % 12) + minute / 60));
    view.style.setProperty('--minute', String(minute));
  };
  turn();
  every(turn, 5000);

  const news = document.querySelector<HTMLElement>('.crooked-news');
  const flaps = news?.querySelector<HTMLElement>('[data-flaps-left]');
  const hero = view.closest<HTMLElement>('.family-hero');
  if (news && flaps && hero) {
    const at = Number(news.dataset.flaps) * 1000;
    const per = Number(news.dataset.per);
    const flap = (): void => {
      const left = at - Date.now();
      flaps.textContent = Math.max(
        Math.ceil((left / 1000) * per),
        0,
      ).toLocaleString(lang());
      // He is here, for whoever is looking when the year changes.
      if (left > 0 || hero.classList.contains('is-here')) return;
      hero.classList.add('is-here');
      wake(view, 'is-party', NEW_YEAR);
      // The tower strikes twelve, on the dot or not at all, and never over the sounds of the
      // film or of the countdown. Where nobody has tapped anything yet the browser holds a
      // sound back, and it must not come out with their first tap.
      if (left > -RINGS && !document.querySelector('dialog[open]')) {
        later(hear([0, strikes(12)]), RINGS);
      }
    };
    flap();
    every(flap, calm() ? 1000 : 1000 / per);
  }

  const secrets = document.querySelector<HTMLElement>('.crooked-secrets');
  const keys = secrets ? all('.secrets-keys i', secrets) : [];
  const show = (): void => {
    for (const [n, key] of keys.entries()) {
      key.classList.toggle('is-found', n < found.size);
    }
    const said = secrets?.lastElementChild;
    if (said && found.size >= keys.length) {
      said.textContent = secrets?.dataset.all || '';
    }
  };
  if (found.size) show();
  for (const spot of all<HTMLButtonElement>('[data-secret]', view)) {
    const key = spot.dataset.secret || '';
    spot.addEventListener('click', () => {
      const hour = clock()[0] % 12 || 12;
      const [ms, heard] = SECRETS[key] || [2600, strikes(hour)];
      wake(view, `is-${key}`, ms);
      const last = !found.has(key) && found.size === keys.length - 1;
      found.add(key);
      show();
      if (!last) {
        hear([0, heard]);
        return;
      }
      hear([0, heard], [ORGAN, organ(TOCCATA, 0.13)]);
      later(() => wake(view, 'is-party', PARTY), ORGAN);
    });
  }

  for (const odd of all<HTMLButtonElement>('[data-odd]')) {
    const key = odd.dataset.odd || '';
    odd.addEventListener('click', () => {
      const [ms, heard] = ODD[key];
      wake(odd, 'is-awake', ms);
      if (key !== 'glove') {
        hear([0, heard]);
        return;
      }
      hear([0, heard], [DARK + 900, hoots]);
      later(lightsOut, DARK);
    });
  }
};
