// The ads of Poures TV (control/tv_spots.py). They come as a list of links, already in the
// order that suits whoever is watching, and here they go on a screen one after the other:
// between the shows (tv-programme.ts), on the small TV next to a live match and on half of
// the match's own screen (live-director.ts). What somebody skips comes later the next time and
// what they open comes sooner: that is kept in their own browser, and nowhere else. How many did
// goes to the numbers of the channel (tv-tally.ts).
import {siteNow} from '../common/clock';
import {all} from '../common/dom';
import {ledDigit, lightLeds} from '../common/led';
import {musicStarts} from '../common/music';
import {every, later, pageSignal} from '../common/page';
import {runClubsMidnight} from './clubs-midnight';
import {openGallery} from './tv-gallery';
import {openSegment} from './tv-segments';
import {hush, toggle} from './tv-sound';
import {tap} from './tv-tally';
import {Turns} from './tv-turns';

const FEW = 12; // left in the queue, and it is time to ask for more
const AGAIN = 20_000; // when there was no answer
const FADE = 500;
const NOW_EVERY = 15_000;
const STEP = 1400; // from one move on the chessboard to the next
const TASTE = 'tv-taste';
const COOL = -2; // skipped so many times more than opened
const STAY = 5; // seconds more of an ad whose song somebody has stopped
const TO_GO = 7; // seconds of a race that its clock still runs
const PATIENCE = 4000; // for the pictures of a film

export const isStill = (): boolean =>
  window.matchMedia('(prefers-reduced-motion: reduce)').matches;

const two = (value: number): string => String(value).padStart(2, '0');

export const clockText = (at: Date): string =>
  [at.getHours(), at.getMinutes()].map(two).join(':');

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
  tap(kind, by);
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
// Which of the real news this screen has had, from one page to the next, the last one at the
// end. The server has many of them for one turn (control/tv_real.py), and picks another one.
const had: string[] = [];

const remember = (spot: HTMLElement | null): void => {
  const {item} = spot?.dataset ?? {};
  if (!item) return;
  if (had.includes(item)) had.splice(had.indexOf(item), 1);
  had.push(item);
};

export class Spots {
  readonly queue: HTMLElement[] = [];
  private readonly turns = new Turns<HTMLElement>(({dataset}) => ({
    kind: dataset.kind || '',
    isSale: 'sale' in dataset,
    isSoon: 'soon' in dataset,
    isOver: Date.parse(dataset.until || '') < siteNow(),
  }));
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
    this.turns.add(
      this.queue,
      spots.map(({spot}) => spot),
    );
  }

  /** Asks for more when there are few left, or for all of them again when the ones that wait
   * may not be true any more. */
  async fill(isAll = false): Promise<void> {
    const isEnough = this.queue.length >= FEW;
    const isEarly = isEnough || Date.now() < this.askAt;
    if (!this.url || this.isAsking || (isEarly && !isAll)) return;
    this.isAsking = true;
    this.askAt = Date.now() + AGAIN;
    const url = new URL(this.url, location.href);
    if (had.length) url.searchParams.set('had', had.join());
    try {
      const response = await fetch(url, {
        credentials: 'same-origin',
        signal: pageSignal(),
      });
      if (response.ok) {
        const template = document.createElement('template');
        template.innerHTML = await response.text();
        if (isAll) this.queue.length = 0;
        this.add(template.content);
      }
    } catch {
      // No signal: the channel waits.
    } finally {
      this.isAsking = false;
    }
  }

  /** The next one. isTold: whether a show has that kind already. */
  next(isTold: (kind: string) => boolean = () => false): HTMLElement | null {
    const spot = this.turns.next(this.queue, isTold);
    remember(spot);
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
  // A small screen of the control room is hidden from a screen reader as a whole.
  const words = all('p, li, figcaption', inside).filter(
    (text) => !inside.contains(text.closest('[aria-hidden]')),
  );
  for (let size = 1; size > 0.45; size -= 0.05) {
    inside.style.setProperty('--fit', size.toFixed(2));
    if (!words.some(isOut)) return;
  }
};

/** The last moves of the game on the board, one by one. Some of them wait for somebody to say
 * them first. */
const playChess = (board: HTMLElement): void => {
  const wait = Number(board.dataset.wait) * 1000 || 0;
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
    if (wait) later(move, wait + STEP * index);
    else if (isStill()) move();
    else later(move, STEP * (index + 1));
  });
};

/** The end of a race. When its clock stops, whoever ran it is in (tv-crazy.css). */
const finish = (clock: HTMLElement, spot: HTMLElement): void => {
  const digits = all('[data-led]', clock);
  const show = (left: number): void => {
    const time = Number(clock.dataset.finish) - left;
    const text = `${Math.floor(time / 3600)}${two(Math.floor(time / 60) % 60)}${two(time % 60)}`;
    digits.forEach((digit, index) => {
      digit.innerHTML = ledDigit(Number(text[index]));
    });
    spot.classList.toggle('is-in', !left);
  };
  const from = isStill() ? 0 : TO_GO;
  show(from);
  for (let left = from - 1; left >= 0; left--)
    later(() => show(left), (from - left) * 1000);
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
  for (const clock of all('[data-finish]', spot)) finish(clock, spot);
  for (const clubs of all('[data-midnight]', spot)) runClubsMidnight(clubs);
  openGallery(spot);
  openSegment(spot);
};

/** Some ads are filmed (tv-number-one.css). A film stands still until all of its pictures are here,
 * or until everybody has waited for long enough. */
const roll = async (
  spot: HTMLElement,
  shots: HTMLImageElement[],
): Promise<void> => {
  spot.classList.add('is-waiting');
  await Promise.race([
    Promise.allSettled(shots.map((shot) => shot.decode())),
    new Promise((resolve) => later(() => resolve(null), PATIENCE)),
  ]);
  spot.classList.remove('is-waiting');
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
    remember(spot); // a show has some of them too
    if (this.why) this.why.textContent = spot.dataset.why || '';
    this.glass.append(spot);
    lightLeds(spot);
    fit(spot);
    // The pictures of the ad have no size before they are here.
    for (const image of all<HTMLImageElement>('img', spot))
      image.addEventListener('load', () => fit(spot), {once: true});
    void spot.offsetWidth; // so that it fades in
    // Nor have the words, when nothing was written in these letters before.
    void document.fonts?.ready.then(() => {
      if (this.spot === spot) fit(spot);
    });
    if (spot.querySelector('.fi-shot')) void roll(spot, all('img', spot));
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
  musicStarts();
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
