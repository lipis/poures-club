// Poures TV (control/tv.py). Its ads come as a list of links, already in the order that
// suits whoever is watching, and here they go on a screen one after the other: the
// programme of the channel, the small TV next to a live match and half of the match's own
// screen (live-director.ts). What somebody skips comes later the next time and what they
// open comes sooner: that is kept in their own browser, and nowhere else.
import {all} from '../common/dom';
import {refresh} from '../common/nav';
import {every, later, pageSignal} from '../common/page';
import {hush, playIn, toggle} from './tv-sound';

const FEW = 12; // left in the queue, and it is time to ask for more
const AGAIN = 20_000; // when there was no answer
const FADE = 500;
const IDENT = 2200; // the name of the channel, between two ads
const IDENTS = 4; // after so many
const GUIDE = 14; // ads in the programme, as many as fit next to the biggest screen
const NOW_EVERY = 15_000;
const STEP = 1400; // from one move on the chessboard to the next
const TASTE = 'tv-taste';
const COOL = -2; // skipped so many times more than opened
const STAY = 5; // seconds more of an ad whose song somebody has stopped

export const isStill = (): boolean =>
  window.matchMedia('(prefers-reduced-motion: reduce)').matches;

const two = (value: number): string => String(value).padStart(2, '0');

const clockText = (at: Date, isLong = false): string =>
  [at.getHours(), at.getMinutes(), ...(isLong ? [at.getSeconds()] : [])]
    .map(two)
    .join(':');

///////////////////////////////////////////////////////////////////////////////
// What they like
///////////////////////////////////////////////////////////////////////////////
const taste = (): Record<string, number> => {
  try {
    return JSON.parse(localStorage.getItem(TASTE) || '{}');
  } catch {
    return {};
  }
};

export const learn = (spot: HTMLElement | null, by: 1 | -1): void => {
  const kind = spot?.dataset.kind;
  if (!kind) return;
  const known = taste();
  known[kind] = Math.max(-4, Math.min(4, (known[kind] || 0) + by));
  try {
    localStorage.setItem(TASTE, JSON.stringify(known));
  } catch {
    // Private mode: the server's order stays.
  }
};

///////////////////////////////////////////////////////////////////////////////
// The queue
///////////////////////////////////////////////////////////////////////////////
export class Spots {
  readonly queue: HTMLElement[] = [];
  private readonly url: string;
  private isAsking = false;
  private askAt = 0;

  constructor(url: string, first?: ParentNode) {
    this.url = url;
    if (first) this.add(first);
  }

  private add(from: ParentNode): void {
    const known = taste();
    const spots = all('.tv-spot', from).map((spot, index) => {
      const likes = known[spot.dataset.kind || ''] || 0;
      return {spot, at: index - 2 * likes + (likes <= COOL ? 100 : 0)};
    });
    spots.sort((one, other) => one.at - other.at);
    this.queue.push(...spots.map(({spot}) => spot));
  }

  /** Asks for more when there are few left. */
  async fill(): Promise<void> {
    const isEnough = this.queue.length >= FEW;
    if (!this.url || isEnough || this.isAsking || Date.now() < this.askAt)
      return;
    this.isAsking = true;
    this.askAt = Date.now() + AGAIN;
    try {
      const response = await fetch(this.url, {
        credentials: 'same-origin',
        signal: pageSignal(),
      });
      if (response.ok) {
        const template = document.createElement('template');
        template.innerHTML = await response.text();
        this.add(template.content);
      }
    } catch {
      // No signal: the channel waits.
    } finally {
      this.isAsking = false;
    }
  }

  next(): HTMLElement | null {
    const spot = this.queue.shift() ?? null;
    void this.fill();
    return spot;
  }
}

///////////////////////////////////////////////////////////////////////////////
// A screen
///////////////////////////////////////////////////////////////////////////////
/** Whether these words are out of what they are printed on. By where they are laid out:
 * half of them are still on their way in, or stand a little crooked. */
const isOut = (text: HTMLElement): boolean => {
  if (!text.offsetHeight) return false; // not on a screen of this size
  if (text.scrollWidth > text.clientWidth + 2) return true;
  const box = text.parentElement?.closest<HTMLElement>('.ts-box, .ts-in');
  if (!box) return false;
  let top = 0;
  let left = 0;
  let at: Element | null = text;
  while (at instanceof HTMLElement && at !== box) {
    top += at.offsetTop;
    left += at.offsetLeft;
    at = at.offsetParent;
  }
  // The bars and the stickers go up to the edge.
  const isFree = getComputedStyle(text).position === 'absolute';
  const edge = getComputedStyle(box);
  const pad = (side: string): number =>
    isFree ? 0 : Number.parseFloat(edge.getPropertyValue(`padding-${side}`));
  return (
    top < pad('top') - 2 ||
    left < pad('left') - 2 ||
    top + text.offsetHeight > box.clientHeight - pad('bottom') + 2 ||
    left + text.offsetWidth > box.clientWidth - pad('right') + 2
  );
};

/** Every ad is made for a screen of any size, and the names in it are as long as they
 * are: its letters get smaller until all of it is in. */
export const fit = (spot: HTMLElement): void => {
  const inside = spot.querySelector<HTMLElement>('.ts-in');
  if (!inside?.clientWidth) return;
  const words = all('p, li, figcaption', inside).filter(
    (text) => !text.closest('[aria-hidden]'),
  );
  for (let size = 1; size > 0.45; size -= 0.05) {
    inside.style.setProperty('--fit', size.toFixed(2));
    if (!words.some(isOut)) return;
  }
};

/** The last moves of the game on the board, one by one. */
const playChess = (board: HTMLElement): void => {
  const steps: {
    walks: [number, number, number][];
    gone: number | null;
    new: string | null;
  }[] = JSON.parse(board.dataset.steps || '[]');
  const pieces = all('img', board) as HTMLImageElement[];
  steps.forEach((step, index) => {
    const move = (): void => {
      if (step.gone !== null) pieces[step.gone].classList.add('is-gone');
      for (const [piece, row, column] of step.walks) {
        pieces[piece].style.setProperty('--row', String(row));
        pieces[piece].style.setProperty('--column', String(column));
        if (step.new) pieces[piece].src = `/p/img/chess/${step.new}.svg`;
      }
      for (const piece of pieces) piece.classList.remove('is-last');
      pieces[step.walks[0][0]].classList.add('is-last');
    };
    if (isStill()) move();
    else later(move, STEP * (index + 1));
  });
};

const start = (spot: HTMLElement): void => {
  const now = new Date();
  for (const clock of all('[data-clock]', spot))
    clock.textContent = clockText(now);
  const hands = spot.querySelector<SVGElement>('[data-hands]');
  if (hands) {
    const minutes = now.getMinutes() + now.getSeconds() / 60;
    const turns = {
      '--hour': `${(now.getHours() % 12) * 30 + minutes / 2}deg`,
      '--minute': `${minutes * 6}deg`,
      '--second': `${-now.getSeconds()}s`,
    };
    for (const [name, value] of Object.entries(turns))
      hands.style.setProperty(name, value);
  }
  for (const board of all('[data-steps]', spot)) playChess(board);
};

/** Something that plays one ad at a time, with the reason for it under it. */
export class Tube {
  readonly host: HTMLElement;
  spot: HTMLElement | null = null;
  private readonly glass: HTMLElement;
  private readonly why: HTMLElement | null;

  constructor(host: HTMLElement) {
    this.host = host;
    this.glass = host.querySelector<HTMLElement>(
      '[data-tv-tube]',
    ) as HTMLElement;
    this.why = host.querySelector('[data-tv-why]');
    const watch = new ResizeObserver(() => {
      if (this.spot) fit(this.spot);
    });
    watch.observe(this.glass);
    pageSignal().addEventListener('abort', () => watch.disconnect());
  }

  play(spot: HTMLElement | null): void {
    const old = this.spot;
    this.spot = spot;
    this.host.classList.toggle('is-on', Boolean(spot));
    if (old) {
      hush(old);
      old.classList.remove('is-on');
      // Only once it has faded away.
      later(() => old.remove(), FADE);
    }
    if (!spot) return;
    if (this.why) this.why.textContent = spot.dataset.why || '';
    this.glass.append(spot);
    fit(spot);
    // The pictures of the ad have no size before they are here.
    for (const image of all<HTMLImageElement>('img', spot))
      image.addEventListener('load', () => fit(spot), {once: true});
    void spot.offsetWidth; // so that it fades in
    spot.classList.add('is-on');
    start(spot);
  }
}

/** The song of a button, and how many seconds it takes. It is an MP3 of the band
 * (tv-sound.ts) or, for the show at half-time, their video on YouTube, which hears of nobody
 * before they want to listen: that one comes in the place of the button. */
export const sing = (button: HTMLElement): number => {
  const {src, tvSong, seconds} = button.dataset;
  if (src) return toggle(button) || STAY;
  const player = document.createElement('iframe');
  player.className = 'th-song';
  player.src = `https://www.youtube-nocookie.com/embed/${tvSong}?autoplay=1&playsinline=1&rel=0`;
  player.title = button.textContent.trim();
  player.allow = 'autoplay; encrypted-media; picture-in-picture';
  player.allowFullscreen = true;
  // It doesn't play for a page that won't say where it is.
  player.referrerPolicy = 'strict-origin-when-cross-origin';
  button.replaceWith(player);
  return Number(seconds);
};

///////////////////////////////////////////////////////////////////////////////
// Which match is on the channel
///////////////////////////////////////////////////////////////////////////////
/** Calls back when the channel shows something else than this page does: the number of the
 * match that is on now, or '' for the programme. */
export const watchChannel = (
  root: HTMLElement,
  turn: (on: string) => void,
): void => {
  const {tvNow, on = ''} = root.dataset;
  if (!tvNow) return;
  every(async () => {
    if (document.hidden) return;
    try {
      const response = await fetch(tvNow, {
        credentials: 'same-origin',
        signal: pageSignal(),
      });
      const now = response.ok ? (await response.text()).trim() : on;
      if (now !== on) turn(now);
    } catch {
      // No signal: whatever is on stays on.
    }
  }, NOW_EVERY);
};

///////////////////////////////////////////////////////////////////////////////
// The programme
///////////////////////////////////////////////////////////////////////////////
const initProgramme = (root: HTMLElement): void => {
  const first =
    root.querySelector<HTMLTemplateElement>('[data-tv-first]')?.content;
  const screen = root.querySelector<HTMLElement>('.tv-screen') as HTMLElement;
  const spots = new Spots(root.dataset.spots || '', first);
  const tube = new Tube(screen);
  const ident = root.querySelector('.tv-ident');
  const guide = root.querySelector<HTMLElement>('[data-tv-guide]');
  let until = 0;
  let count = 0;

  /** What is on, and when each of the next ones starts, to the second. */
  const writeGuide = (): void => {
    if (!guide) return;
    let at = until;
    const row = (spot: HTMLElement, when: string): HTMLElement => {
      const line = document.createElement('li');
      const button = document.createElement('button');
      const time = document.createElement('time');
      const title = document.createElement('span');
      time.textContent = when;
      title.textContent = spot.dataset.title || '';
      button.type = 'button';
      button.append(time, title);
      button.addEventListener('click', () => jump(spot));
      line.append(button);
      return line;
    };
    const rows = spots.queue.slice(0, GUIDE).map((spot, index) => {
      if ((count + index) % IDENTS === 0) at += IDENT;
      const line = row(spot, clockText(new Date(at), true));
      at += Number(spot.dataset.seconds) * 1000;
      return line;
    });
    if (tube.spot) {
      const now = row(tube.spot, guide.dataset.now || 'ON AIR');
      now.className = 'is-now';
      rows.unshift(now);
    }
    guide.replaceChildren(...rows);
  };

  /** What is on stays for so many seconds. */
  const keep = (seconds: number): void => {
    until = Date.now() + seconds * 1000;
    screen.style.setProperty('--seconds', `${seconds}s`);
    writeGuide();
  };

  const next = (): void => {
    const spot = spots.next();
    if (!spot) return;
    ident?.classList.remove('is-on');
    count += 1;
    tube.play(spot);
    keep(playIn(spot) || Number(spot.dataset.seconds));
  };

  const jump = (spot: HTMLElement): void => {
    const at = spots.queue.indexOf(spot);
    if (at < 0) return;
    spots.queue.splice(at, 1);
    spots.queue.unshift(spot);
    next();
  };

  const turn = (): void => {
    if (Date.now() < until) return;
    if (count && count % IDENTS === 0 && !ident?.classList.contains('is-on')) {
      ident?.classList.add('is-on');
      until = Date.now() + IDENT;
      return;
    }
    next();
  };

  root.addEventListener('click', (event) => {
    const target = event.target as Element;
    const spot = target.closest<HTMLElement>('.tv-spot');
    const song = target.closest<HTMLElement>('[data-tv-song]');
    if (song) {
      event.preventDefault();
      keep(sing(song));
    } else if (target.closest('[data-tv-skip]')) {
      if (!spot) learn(tube.spot, -1);
      next();
    } else if (spot) learn(spot, 1);
  });
  document.addEventListener(
    'keydown',
    (event) => {
      if (event.key !== 'ArrowRight') return;
      if ((event.target as Element).closest('input, select, textarea')) return;
      next();
    },
    {signal: pageSignal()},
  );

  const tick = (): void => {
    for (const clock of all('.tv-ticker [data-clock]', root))
      clock.textContent = clockText(new Date());
    void spots.fill();
    turn();
  };
  until = Date.now() + IDENT;
  tick();
  every(tick, 250);
  // Somebody plays: that comes first.
  watchChannel(root, () => void refresh(true));
};

export const initTv = (): void => {
  const root = document.querySelector<HTMLElement>('[data-tv]');
  if (root) initProgramme(root);
};
