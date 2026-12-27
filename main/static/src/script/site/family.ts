// The clocks of the family (family_clock.py): the time left, digit by digit, so
// that each of them can turn its own way (family-clock.css). The server has
// drawn it all, and draws it again when a day goes by or the moment comes.
import {all} from '../common/dom';
import {ledDigit} from '../common/led';
import {refresh} from '../common/nav';
import {every, later, pageSignal} from '../common/page';

const DAY = 24 * 60 * 60;

export const initFamilyClocks = (): void => {
  const clocks = all('[data-clock]').map((clock) => {
    const look = clock.closest<HTMLElement>('[data-look]')?.dataset.look;
    const write = (digit: Element, text: string): void => {
      // The radio has red lights in place of digits.
      if (look === 'radio') digit.innerHTML = ledDigit(Number(text));
      else digit.textContent = text;
    };
    for (const digit of all('i', clock)) write(digit, digit.textContent || '');
    return {
      at: Number(clock.dataset.clock),
      digits: all('.clock-time i', clock),
      shown: '',
      write,
    };
  });
  if (!clocks.length) return;
  const left = (at: number): number => Math.floor((at - Date.now()) / 1000);
  // The words hold until one of them has a day less, or is there.
  const chapter = (): string =>
    clocks.map(({at}) => Math.floor(Math.max(left(at), -1) / DAY)).join();
  let drawn = chapter();
  const tick = (): void => {
    for (const clock of clocks) {
      const seconds = Math.max(left(clock.at), 0);
      const text = [
        Math.floor(seconds / 3600) % 24,
        Math.floor(seconds / 60) % 60,
        seconds % 60,
      ]
        .map((part) => String(part).padStart(2, '0'))
        .join('');
      clock.digits = clock.digits.map((digit, i) => {
        if (!clock.shown || clock.shown[i] === text[i]) return digit;
        // A new one each time, so that it moves in (.is-new).
        const next = document.createElement('i');
        next.className = 'is-new';
        clock.write(next, text[i]);
        digit.replaceWith(next);
        return next;
      });
      clock.shown = text;
    }
    if (chapter() !== drawn) {
      drawn = chapter();
      // A moment later, for the server to be there too.
      later(() => void refresh(), 1000);
    }
  };
  tick();
  every(tick, 250);
  document.addEventListener('visibilitychange', tick, {signal: pageSignal()});
};
