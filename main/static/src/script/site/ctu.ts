// The control room of the owner of the Poker club (poker/cameras.html, ctu.css): the time on
// every camera, what the one on the line has to say, and the sound of the clock for whoever
// turns it on.
import {all} from '../common/dom';
import {every} from '../common/page';
import {beep} from './clock24';

const TYPES = 34; // milliseconds a letter

export const initCtu = (): void => {
  const times = all('[data-ctu-time]');
  if (!times.length) return;
  // Where the cameras are, it is still yesterday.
  const show = (): void => {
    const now = new Date().toLocaleTimeString('en-GB', {
      timeZone: 'America/New_York',
    });
    for (const time of times)
      if (time.textContent !== now) time.textContent = now;
  };
  show();
  every(show, 250);

  const says = document.querySelector('[data-ctu-says]');
  if (says && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
    const text = (says.textContent ?? '').trim().replace(/\s+/g, ' ');
    // What hasn't come yet keeps its place, and a screen reader has it all from the start.
    const [typed, rest] = [
      document.createElement('span'),
      document.createElement('span'),
    ];
    rest.style.visibility = 'hidden';
    says.setAttribute('aria-label', text);
    says.replaceChildren(typed, rest);
    const start = performance.now();
    const timer = every(() => {
      const count = Math.floor((performance.now() - start) / TYPES);
      typed.textContent = text.slice(0, count);
      rest.textContent = text.slice(count);
      if (count >= text.length) clearInterval(timer);
    }, TYPES);
  }

  const sound = document.querySelector('[data-ctu-sound]');
  let audio: AudioContext | undefined;
  sound?.addEventListener('click', () => {
    audio ??= new AudioContext();
    const on = sound.getAttribute('aria-pressed') !== 'true';
    sound.setAttribute('aria-pressed', String(on));
    if (on) {
      audio.resume();
      beep(audio);
    } else audio.suspend();
  });
  every(() => {
    if (audio?.state === 'running') beep(audio);
  }, 1000);
};
