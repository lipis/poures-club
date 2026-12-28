// The live part of a page of a live match, that of the match and that of its chair: asking
// for it (control/live.part()), putting it in place of the one before, and its clocks,
// which run here in between.
import {all} from '../common/dom';
import {morph} from '../common/morph';
import {pageSignal} from '../common/page';

const PATIENCE = 8000; // for one answer
const TAP_PATIENCE = 12_000;
const LAST_SECONDS = 10;
// The numbers that somebody waits for. A new one rolls into its place.
const NUMBERS = '.pad-number, .lb-points, .lb-set.is-now';

export interface Answer {
  status: number;
  html: string;
  claps: number; // of the stand, while nobody counts (live-claps.ts)
}

const isStill = matchMedia('(prefers-reduced-motion: reduce)');

/** null when there is no signal. */
export const ask = async (
  url: string,
  body?: FormData,
): Promise<Answer | null> => {
  const stop = new AbortController();
  const patience = window.setTimeout(
    () => stop.abort(),
    body ? TAP_PATIENCE : PATIENCE,
  );
  try {
    const response = await fetch(url, {
      method: body ? 'POST' : 'GET',
      body,
      credentials: 'same-origin',
      headers: {'X-Live': '1'},
      signal: AbortSignal.any?.([stop.signal, pageSignal()]) ?? stop.signal,
    });
    return {
      status: response.status,
      html: await response.text(),
      claps: Number(response.headers.get('X-Claps')),
    };
  } catch {
    return null;
  } finally {
    window.clearTimeout(patience);
  }
};

const two = (value: number): string => String(value).padStart(2, '0');

const clockText = (seconds: number): string => {
  const hours = Math.floor(seconds / 3600);
  const rest = `${two(Math.floor(seconds / 60) % 60)}:${two(seconds % 60)}`;
  return hours ? `${hours}:${rest}` : rest;
};

const countText = (seconds: number): string =>
  `${Math.floor(seconds / 60)}:${two(seconds % 60)}`;

const write = (element: Element, text: string): void => {
  if (element.textContent !== text) element.textContent = text;
};

/** Why a tap didn't count stays until they have read it, whatever comes in the meantime. */
const keepError = (old: Element, fresh: Element): void => {
  const error = old.querySelector('.pad-error');
  const isRead = error
    ?.getAnimations()
    .every(({playState}) => playState === 'finished');
  if (!error || isRead || fresh.querySelector('.pad-error')) return;
  fresh.querySelector('.pad-form')?.append(error.cloneNode(true));
};

/** Makes a part of the page look like a new one. What stays doesn't even blink. */
export const change = (old: Element, fresh: Element): void => {
  const was = new Map(all(NUMBERS, old).map((one) => [one, one.textContent]));
  keepError(old, fresh);
  morph(old, fresh);
  if (isStill.matches) return;
  for (const [one, text] of was) {
    if (one.textContent === text || !one.isConnected) continue;
    one.animate(
      [
        {opacity: 0, translate: '0 30%'},
        {opacity: 1, translate: '0'},
      ],
      {
        duration: 220,
        easing: 'ease-out',
      },
    );
  }
};

/** The live part of either page: its clocks, and the news from the server. */
export class LivePart {
  readonly root: HTMLElement;
  part: HTMLElement;
  private offset = 0; // the server's clock minus this one's, in seconds
  private readonly timesUp = new Set<string>();

  constructor(root: HTMLElement) {
    this.root = root;
    this.part = root.querySelector<HTMLElement>('[data-tag]') as HTMLElement;
    this.setClock();
  }

  setClock(): void {
    this.offset = Number(this.part.dataset.now) - Date.now() / 1000;
  }

  now(): number {
    return Date.now() / 1000 + this.offset;
  }

  /** Whoever counts has been away for so long that the stand claps. */
  get isSilent(): boolean {
    const from = Number(this.part.dataset.silent);
    return from > 0 && this.now() >= from;
  }

  /** Every clock of the page. Returns true when a break has just run out. */
  tick(): boolean {
    let isTime = false;
    for (const clock of all('[data-since]', this.part)) {
      const since = Number(clock.dataset.since);
      write(clock, clockText(Math.max(0, Math.floor(this.now() - since))));
    }
    for (const clock of all('[data-until]', this.part)) {
      const until = clock.dataset.until || '';
      const left = Math.ceil(Number(until) - this.now());
      const length = Number(clock.dataset.length);
      write(clock, countText(Math.max(0, left)));
      clock.classList.toggle('is-last', left <= LAST_SECONDS);
      clock.classList.toggle('is-out', left <= 0);
      const part = length ? Math.min(1, Math.max(0, left / length)) : 1;
      clock.style.setProperty('--left', String(part));
      if (left <= 0 && !this.timesUp.has(until)) {
        this.timesUp.add(until);
        isTime = left > -2; // not for a break that was over before the page opened
      }
    }
    return isTime;
  }

  replace(fresh: HTMLElement): void {
    change(this.part, fresh);
    this.setClock();
    this.tick();
  }
}

/** Keeps the screen on for as long as the page is open. */
export const stayAwake = (): void => {
  const lock = async (): Promise<void> => {
    try {
      await navigator.wakeLock?.request('screen');
    } catch {
      // Not allowed now (battery saver, hidden tab): the screen may sleep.
    }
  };
  void lock();
  document.addEventListener(
    'visibilitychange',
    () => {
      if (!document.hidden) void lock();
    },
    {signal: pageSignal()},
  );
};
