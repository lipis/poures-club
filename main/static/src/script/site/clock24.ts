// The clock of 24: yellow digits in a black box that tick once a second (macro/clock24.html,
// clock24.css). Most of them tick by themselves. A show with a time of its own, like the one
// before a poker night on Poures TV, draws on it with showClock().
import {ledDigit} from '../common/led';
import {every} from '../common/page';

const two = (n: number): string => String(Math.floor(n)).padStart(2, '0');

/** Shows so many seconds, as hours, minutes and seconds. Only what changed is drawn again. */
export const showClock = (clock: HTMLElement, seconds: number): void => {
  const left = Math.max(0, Math.floor(seconds));
  const hours =
    'short' in clock.dataset && left < 3600 ? '' : `${two(left / 3600)}:`;
  const text = `${hours}${two((left % 3600) / 60)}:${two(left % 60)}`;
  const old = clock.dataset.shows ?? '';
  if (text === old) return;
  const fresh = text.length !== old.length;
  if (fresh)
    clock.innerHTML = text
      .replace(/\d/g, '<span></span>')
      .replace(/:/g, '<i></i>');
  [...text].forEach((one, n) => {
    if (one !== ':' && (fresh || one !== old[n]))
      clock.children[n].innerHTML = ledDigit(Number(one));
  });
  clock.dataset.shows = text;
  clock.setAttribute('aria-label', text);
  if (!matchMedia('(prefers-reduced-motion: reduce)').matches)
    clock.animate({opacity: [0.72, 1]}, 260);
};

/** What a second of it sounds like: a low knock and a high one. audio comes from whoever
 * turned the sound on. */
export const beep = (audio: AudioContext): void => {
  for (const [after, hertz, loud] of [
    [0, 98, 0.5],
    [0.17, 932, 0.1],
  ]) {
    const tone = audio.createOscillator();
    const gain = audio.createGain();
    const at = audio.currentTime + after;
    tone.frequency.value = hertz;
    gain.gain.setValueAtTime(loud, at);
    gain.gain.exponentialRampToValueAtTime(0.001, at + 0.1);
    tone.connect(gain).connect(audio.destination);
    tone.start(at);
    tone.stop(at + 0.11);
  }
};

const tick = (clock: HTMLElement): void => {
  const {until, since, left} = clock.dataset;
  if (until) showClock(clock, (Date.parse(until) - Date.now()) / 1000);
  else if (since) showClock(clock, (Date.now() - Date.parse(since)) / 1000);
  else if (left) showClock(clock, Number(left));
  if (until || since || left) return;
  const now = new Date().toLocaleTimeString('en-GB', {
    timeZone: clock.dataset.zone,
  });
  const [hours, minutes, seconds] = now.split(':').map(Number);
  showClock(clock, (hours % 24) * 3600 + minutes * 60 + seconds);
};

const clocks = document.getElementsByClassName('clock24');

/** The ones that tick by themselves: they count down to data-until or up from data-since, or say
 * what time it is in data-zone. One with only data-left stands still. */
export const tickClocks = (): void => {
  for (const clock of clocks)
    if (clock.hasAttribute('data-clock24')) tick(clock as HTMLElement);
};

/** Any of them may come on the page later, as in the header (tune-in.ts). */
export const initClock24 = (): void => {
  tickClocks();
  every(tickClocks, 200); // so that no second is ever skipped
};
