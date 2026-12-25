// Panta Rhei (/panta-rhei/): keeps the clock of a member's life and the way to
// the next numbers running, and goes from one of their clubs' worlds to the
// next. The server has drawn it all (control/world.py), and draws it again when
// a number comes.
import {all} from '../common/dom';
import {becomePage, refresh} from '../common/nav';
import {every, later, pageSignal} from '../common/page';

const DAY = 24 * 60 * 60 * 1000;

const calm = (): boolean =>
  window.matchMedia('(prefers-reduced-motion: reduce)').matches;

const initClock = (root: HTMLElement): void => {
  const start = Number(root.dataset.flow);
  const lang = document.documentElement.lang || 'el';
  const number = new Intl.NumberFormat(lang, {maximumFractionDigits: 0});
  const point = lang === 'en' ? '.' : ',';
  const counts = all('[data-flow-unit]', root).map((count) => ({
    size: Number(count.dataset.flowUnit) * 1000,
    decimals: Number(count.dataset.decimals),
    whole: count.querySelector('b'),
    part: count.querySelector('i'),
    bar: count.querySelector<HTMLElement>('.flow-bar > span'),
  }));
  const ways = all('[data-until]', root).map((way) => ({
    way,
    until: Number(way.dataset.until),
  }));
  // Only what changed: most numbers stay the same for a while.
  const write = (element: Element | null, text: string): void => {
    if (element && element.textContent !== text) element.textContent = text;
  };
  // What the page says in words holds until the days on the clock change, or
  // the days to a number: the last of these is the number itself.
  const chapter = (now: number): string =>
    [now - start, ...ways.map(({until}) => Math.max(until - now, -1))]
      .map((ms) => Math.floor(ms / DAY))
      .join();
  let drawn = chapter(Date.now());
  const tick = (): void => {
    const now = Date.now();
    const ms = Math.max(now - start, 0);
    for (const {size, decimals, whole, part, bar} of counts) {
      const count = Math.floor(ms / size);
      const fraction = ms / size - count;
      // Cut, not rounded: .999 is not the next one yet.
      const digits = String(Math.floor(fraction * 10 ** decimals));
      write(whole, number.format(count));
      write(part, point + digits.padStart(decimals, '0'));
      if (bar) bar.style.transform = `scaleX(${fraction})`;
    }
    for (const {way, until} of ways) {
      const seconds = Math.max(Math.floor((until - now) / 1000), 0);
      const parts = [
        Math.floor(seconds / 3600) % 24,
        Math.floor(seconds / 60) % 60,
        seconds % 60,
      ];
      write(way, parts.map((part) => String(part).padStart(2, '0')).join(':'));
    }
    if (chapter(now) !== drawn) {
      drawn = chapter(now);
      // A moment later, for the server to be there too.
      later(() => void refresh(), 1000);
    }
  };
  tick();
  // Whoever asked for less motion gets a tick a second.
  every(tick, calm() ? 1000 : 40);
  // Back from another tab: at once, not at the next tick.
  document.addEventListener('visibilitychange', tick, {signal: pageSignal()});
};

const initWorlds = (root: HTMLElement): void => {
  const tabs = all<HTMLButtonElement>('[data-world-tab]', root);
  const enter = (key: string): void => {
    root.dataset.world = key;
    for (const tab of tabs) {
      const here = tab.dataset.worldTab === key;
      tab.setAttribute('aria-selected', String(here));
      tab.tabIndex = here ? 0 : -1;
    }
    for (const part of all('[data-in-world]', root)) {
      part.hidden = part.dataset.inWorld !== key;
    }
    // The two forms of the page come back to the same world, and so do back
    // and reload.
    for (const club of all<HTMLInputElement>('input[name="club"]', root)) {
      club.value = key;
    }
    becomePage(`?club=${key}`);
  };
  const go = (tab: HTMLButtonElement | undefined): void => {
    const key = tab?.dataset.worldTab;
    if (!key || key === root.dataset.world) return;
    if (document.startViewTransition && !calm()) {
      document.startViewTransition(() => enter(key));
    } else {
      enter(key);
    }
  };
  tabs.forEach((tab, place) => {
    tab.addEventListener('click', () => go(tab));
    tab.addEventListener('keydown', (event) => {
      const step = {ArrowRight: 1, ArrowLeft: -1}[event.key];
      if (!step) return;
      event.preventDefault();
      const next = tabs.at((place + step) % tabs.length);
      next?.focus();
      go(next);
    });
  });
};

export const initPantaRhei = (): void => {
  const root = document.querySelector<HTMLElement>('[data-flow]');
  if (!root) return;
  initClock(root);
  initWorlds(root);
};
