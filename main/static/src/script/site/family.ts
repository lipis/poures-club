// The family (family.html). The clocks (family_clock.py): the time left, digit
// by digit, so that each of them can turn its own way (family-clock.css). The
// server has drawn it all, and draws it again when a day goes by or the moment
// comes. And the lift of the house, that goes down through the years.
import {all, isCovered} from '../common/dom';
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
    // Not under a film that is still playing, or a countdown: once they are closed.
    if (chapter() !== drawn && !isCovered()) {
      drawn = chapter();
      // A moment later, for the server to be there too.
      later(() => {
        void refresh(false, () => {
          if (isCovered()) drawn = '';
          return !isCovered();
        });
      }, 1000);
    }
  };
  tick();
  every(tick, 250);
  document.addEventListener('visibilitychange', tick, {signal: pageSignal()});
};

/** The happy buttons call on WhatsApp. A computer can't do that from a link, so
 *  there they open the chat. */
export const initFamilyCalls = (): void => {
  if (window.matchMedia('(pointer: coarse)').matches) return;
  for (const call of all<HTMLAnchorElement>('a[data-chat]')) {
    call.href = call.dataset.chat || call.href;
  }
};

/** What most of a new house are is one tap over the list of all that there is, and then
 *  comes the name. */
export const initFamilyRelations = (): void => {
  const picks = document.querySelector<HTMLElement>('[data-relations]');
  const form = picks?.closest('form');
  const list = form?.querySelector<HTMLSelectElement>('[name=relation]');
  if (!picks || !form || !list) return;
  const buttons = all<HTMLButtonElement>('button', picks);
  const show = (): void => {
    for (const button of buttons) {
      button.setAttribute('aria-pressed', String(button.value === list.value));
    }
  };
  for (const button of buttons) {
    button.addEventListener('click', () => {
      list.value = button.value;
      show();
      form.querySelector<HTMLInputElement>('[name=nickname]')?.focus();
    });
  }
  list.addEventListener('change', show);
  show();
};

const between = (low: number, value: number, high: number): number =>
  Math.max(low, Math.min(value, high));

const STANDS = 180; // ms at everyone's year, and less when it is late
const BEFORE = 9; // it starts from so many years before the oldest

// Until the next full load it stays where it is, and whoever has come out too.
let at = 0; // from the top of the house to its middle
const out = new Set<string>();

/** It goes down as far as the screen shows, the years go by in it, and everyone
 *  comes out at theirs. Whoever asked for less motion finds them all there. */
export const initFamilyLift = (): void => {
  const house = document.querySelector<HTMLElement>('[data-lift]');
  const lift = house?.querySelector<HTMLElement>('.family-lift');
  const floors = house ? all('.family-floor', house) : [];
  if (!house || !lift || !floors.length) return;
  const people = all('.family-stop', house).map((stop) => ({
    stop,
    name: stop.dataset.name || '',
    year: Number(stop.querySelector('.family-born')?.textContent),
    at: 0,
  }));
  // It needs somebody's year to start from.
  if (!people.some((person) => person.year)) return;
  const calm = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const signal = pageSignal();
  const letOut = (person: (typeof people)[number]): void => {
    person.stop.classList.add('is-out');
    out.add(person.name);
  };
  for (const person of people) {
    if (calm || out.has(person.name)) letOut(person);
  }
  lift.hidden = false;
  house.classList.add('has-lift');

  let standing = 0; // until when it stands
  let before = 0; // the last frame
  let going = false;
  const frame = (now: number): void => {
    if (signal.aborted) return;
    const top = house.getBoundingClientRect().top;
    const height = house.offsetHeight;
    const half = lift.offsetHeight / 2;
    const first = floors[0].offsetTop + half + 6;
    const last = height - half - 14;
    for (const person of people) {
      // As high as the year is on the card.
      person.at = person.stop.getBoundingClientRect().top - top + 36;
    }
    const shows = innerHeight - top;
    const to =
      shows >= height ? last : between(first, innerHeight * 0.86 - top, last);
    // Never where nobody can see it.
    at = between(Math.min(-top, to), at || first, Math.max(shows, to));
    const step = Math.min(now - before, 50) / 1000;
    before = now;
    if (now >= standing) {
      const way = to - at;
      const speed = between(320, Math.abs(way) * 4, 4000);
      let next = at + between(-speed * step, way, speed * step);
      const met = people.find(
        (person) =>
          !person.stop.classList.contains('is-out') &&
          person.at > at &&
          person.at <= next,
      );
      if (met) {
        next = met.at;
        standing = now + (way > innerHeight / 3 ? STANDS / 3 : STANDS);
      }
      at = calm ? to : next;
    }
    for (const person of people) {
      if (person.at <= at && !person.stop.classList.contains('is-out'))
        letOut(person);
    }
    lift.style.setProperty('--down', `${at - half}px`);
    // Between two of them all the years between.
    const dated = people.filter((person) => person.year);
    const older = dated.filter((person) => person.at <= at).pop();
    const younger = dated.find((person) => person.at > at);
    const from = older || {at: first, year: (dated[0]?.year || 0) - BEFORE};
    const until = younger || {at: last, year: Number(house.dataset.lift)};
    const share = between(0, (at - from.at) / (until.at - from.at || 1), 1);
    lift.textContent = String(
      Math.floor(from.year + (until.year - from.year) * share),
    );
    going = at !== to || now < standing;
    if (going) requestAnimationFrame(frame);
  };
  const go = (): void => {
    if (going) return;
    going = true;
    before = performance.now();
    requestAnimationFrame(frame);
  };
  go();
  addEventListener('scroll', go, {passive: true, signal});
  addEventListener('resize', go, {passive: true, signal});
};
