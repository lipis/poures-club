import {all} from './dom';
import {every} from './page';
import {wordFor} from './plural';

// A digit of the LED clock: seven segments (top, top right, bottom right,
// bottom, bottom left, top left, middle), and which ones each number lights.
const LED_DIGIT = `<svg class="led-digit" viewBox="0 0 24 42" aria-hidden="true">${[
  'M5 1h14l2 2-3 3H6L3 3z',
  'M22 4l1 1v13l-2 2-2-2V7z',
  'M21 22l2 2v13l-1 1-3-3V24z',
  'M6 36h12l3 3-2 2H5l-2-2z',
  'M3 22l2 2v11l-3 3-1-1V24z',
  'M2 4l3 3v11l-2 2-2-2V5z',
  'M6 18.5h12l2 2.5-2 2.5H6L4 21z',
]
  .map((d) => `<path d="${d}"/>`)
  .join('')}</svg>`;
const LED_LIT = [
  [0, 1, 2, 3, 4, 5],
  [1, 2],
  [0, 1, 3, 4, 6],
  [0, 1, 2, 3, 6],
  [1, 2, 5, 6],
  [0, 2, 3, 5, 6],
  [0, 2, 3, 4, 5, 6],
  [0, 1, 2],
  [0, 1, 2, 3, 4, 5, 6],
  [0, 1, 2, 3, 5, 6],
];

/** One digit with its segments lit, for a clock that is laid out another way. */
export const ledDigit = (digit: number): string => {
  let segment = 0;
  return LED_DIGIT.replace(/<path/g, (path) =>
    LED_LIT[digit].includes(segment++) ? `${path} class="led-on"` : path,
  );
};

/** The numbers in here that light up. One that did already has no text left. */
export const lightLeds = (root: ParentNode = document): void => {
  for (const number of all('[data-led]', root)) {
    const digits = number.textContent?.trim() ?? '';
    if (digits)
      number.innerHTML = [...digits].map((d) => ledDigit(Number(d))).join('');
  }
};

/** Those of the page, and the countdowns that have nothing else to do at the end than to say
 * so, with their own text. */
export const initLeds = (): void => {
  lightLeds();
  for (const clock of all('[data-counts]')) {
    const {className, textContent} = clock;
    ledCountdown(clock, () => {
      clock.className = className;
      clock.textContent = textContent;
      clock.removeAttribute('role');
      clock.removeAttribute('aria-label');
    });
  }
};

const pad = (n: number): string => (n < 10 ? '0' : '') + n;

/** An LED clock counting down to data-countdown: only the days while there are
 * any, then hours, minutes and seconds. The digits stay in the page and only
 * their segments change, so that each one fades on and off. */
export const ledCountdown = (
  countdown: HTMLElement,
  done: () => void = () => {},
): void => {
  const at = Date.parse(countdown.dataset.countdown || '');
  // The words for days, hours, minutes and seconds (plural.ts).
  const words: string[][] = JSON.parse(countdown.dataset.units || '[]');
  let layout = '';
  const draw = (parts: [number, string[]][]): void => {
    const texts = parts.map(([n]) => (parts.length > 1 ? pad(n) : String(n)));
    const shape = texts.map((text) => text.length).join(':');
    if (shape !== layout) {
      layout = shape;
      countdown.innerHTML = texts
        .map(
          (text) =>
            `<span class="led-part"><span class="led-digits">${LED_DIGIT.repeat(text.length)}</span><small></small></span>`,
        )
        .join('<span class="led-colon"><i></i><i></i></span>');
      countdown.classList.add('led-clock');
      countdown.classList.toggle('led-days', parts.length === 1);
      countdown.setAttribute('role', 'img');
    }
    const digits = countdown.querySelectorAll('.led-digit');
    [...texts.join('')].forEach((digit, i) => {
      digits[i].querySelectorAll('path').forEach((segment, s) => {
        segment.classList.toggle('led-on', LED_LIT[Number(digit)].includes(s));
      });
    });
    const names = parts.map(([n, some]) => wordFor(n, some));
    countdown.querySelectorAll('small').forEach((small, i) => {
      if (small.textContent !== names[i]) small.textContent = names[i];
    });
    countdown.setAttribute(
      'aria-label',
      parts.map(([n], i) => `${n} ${names[i]}`).join(' '),
    );
  };
  const tick = () => {
    const left = Math.floor((at - Date.now()) / 1000);
    if (left <= 0) {
      done();
      return false;
    }
    const days = Math.floor(left / 86400);
    if (days) draw([[days, words[0]]]);
    else
      draw([
        [Math.floor(left / 3600), words[1]],
        [Math.floor((left % 3600) / 60), words[2]],
        [left % 60, words[3]],
      ]);
    return true;
  };
  if (tick()) {
    const timer = every(() => {
      if (!tick()) clearInterval(timer);
    }, 1000);
  }
};
