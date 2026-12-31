// Poures TV out of the browser: a small window that stays on top of everything else, for whoever
// has something else to do in the meantime (Lipis, 2026-12-30: "like in a Google Hangouts", "have
// it always on while you're working or while you're coding").
//
// Chrome, Edge, Opera and Firefox give a tab one window like that (Document Picture-in-Picture),
// only after a tap, and open it again where it was left. Safari has none, and neither has an older
// one: there it is an ordinary small window, which the others may cover. In both is the same page
// (/tv/window/, templates/tv/window.html), so it goes on while they move around the site in the
// tab. It closes with the tab that it came out of.
//
// While it is out, the screen on the page is empty (isOut()): nobody is counted twice, and nothing
// is heard twice. The two talk to each other. The small one says what is on, so that the page
// goes on from there when it is back. The list of the channels on the page turns the small one,
// and a link that they tap in there opens in the tab.
import {visit} from '../common/nav';
import {every, pageSignal} from '../common/page';
import {seatOf} from './tv-watching';

const NAME = 'poures-tv'; // of the window, and of what the two say
export const ZAPPING = 'zapping'; // what the page says instead of a channel, for that key
const SIZE = {width: 432, height: 270};
const EDGE = 24; // from the corner of the screen, for an ordinary window
const TELL_EVERY = 1000;
const LOOK_EVERY = 500; // whether it has closed

/** What it is on: the channel, when it is an old match that they came to see again how many
 * seconds of it they have seen, whether it turns by itself (tv-zapping.ts), and whether somebody
 * hears its music (mtv.ts). */
type On = {
  channel: string;
  at?: number;
  isZapping?: boolean;
  isLoud?: boolean;
};
/** The screen of the page: what is on it, and what to do when something happens to the other. */
type Here = {
  on: () => On;
  left?: () => void; // it has just gone out
  follow?: (on: On) => void; // what is on in there
  back?: (on: On) => void; // it is back, and that was on by then
  turn?: (channel: string) => void; // in the small one: the page asks for this channel
};
type Said = {from: string; on?: On; href?: string; turn?: string};
type Pip = {requestWindow: (size: typeof SIZE) => Promise<Window>};

let small: Window | null = null; // for as long as it is out
let last: On | null = null; // what is on in there
let looking = 0;
let here: Here | null = null;

/** Whether this page is the one in the small window. */
export const isWindow = (): boolean =>
  document.documentElement.classList.contains('tv-window');

/** Whether the TV of this tab is out in its window. */
export const isOut = (): boolean => small !== null;

const rootOf = (): HTMLElement | null =>
  document.querySelector('[data-live=watch], [data-tv]');

const linkTo = (channel: string): HTMLAnchorElement | null =>
  document.querySelector(`[data-tv-list] [data-tv-channel="${channel}"]`);

/** A page of a match has no set to turn: another channel is another page. */
const open = (channel: string): void => {
  const link = channel === here?.on().channel ? null : linkTo(channel);
  if (link) void visit(link.href);
};

/** A screen has something to say, for as long as its page is there. */
export const connect = (one: Here): void => {
  here = one;
  pageSignal().addEventListener('abort', () => {
    if (here === one) here = null;
  });
  if (!isWindow()) return;
  tell();
  every(tell, TELL_EVERY);
};

const show = (): void => {
  rootOf()?.classList.toggle('is-out', isOut());
};

///////////////////////////////////////////////////////////////////////////////
// In the tab
///////////////////////////////////////////////////////////////////////////////
const say = (to: Window, said: Omit<Said, 'from'>): void =>
  to.postMessage({...said, from: NAME}, location.origin);

/** The small one turns. Whether it is out. */
const ask = (turn: string): boolean => {
  if (small) say(small.frames[0] ?? small, {turn});
  return small !== null;
};

const forget = (): void => {
  if (!small) return;
  window.clearInterval(looking);
  small = null;
  show();
  if (!last) return;
  if (here?.back) here.back(last);
  else open(last.channel);
};

const keep = (one: Window): void => {
  small = one;
  window.clearInterval(looking);
  looking = window.setInterval(() => {
    if (small?.closed) forget();
  }, LOOK_EVERY);
  show();
};

/** On top of everything, or null where that isn't possible. */
const float = async (url: string): Promise<Window | null> => {
  const pip = (window as {documentPictureInPicture?: Pip})
    .documentPictureInPicture;
  if (!pip) return null;
  try {
    const one = await pip.requestWindow(SIZE);
    const frame = one.document.createElement('iframe');
    frame.src = url;
    frame.title = 'Poures TV';
    frame.allow = 'autoplay; screen-wake-lock';
    frame.style.cssText =
      'position:fixed;inset:0;width:100%;height:100%;border:0';
    one.document.title = frame.title;
    one.document.body.style.cssText = 'margin:0;background:#000';
    one.document.body.append(frame);
    one.addEventListener('pagehide', () => {
      if (small === one) forget();
    });
    return one;
  } catch {
    return null; // turned off in the settings of the browser
  }
};

/** Like any other, on the top left. */
const popUp = (url: string): Window | null => {
  const {availLeft = 0, availTop = 0} = window.screen as {
    availLeft?: number;
    availTop?: number;
  };
  const at = `left=${availLeft + EDGE},top=${availTop + EDGE}`;
  const {width, height} = SIZE;
  return window.open(url, NAME, `popup,width=${width},height=${height},${at}`);
};

const goOut = async (href: string): Promise<void> => {
  const url = new URL(href, location.href);
  const on = here?.on() ?? {channel: rootOf()?.dataset.channel || 'tennis'};
  url.searchParams.set('c', on.channel);
  url.searchParams.set('v', seatOf());
  if (on.at === undefined) url.searchParams.delete('again');
  else url.searchParams.set('at', String(Math.floor(on.at)));
  if (on.isZapping !== undefined)
    url.searchParams.set('zap', String(Number(on.isZapping)));
  if (on.isLoud) url.searchParams.set('loud', '1');
  const one = (await float(url.href)) ?? popUp(url.href);
  if (!one) return; // the browser doesn't want any
  last = on;
  keep(one);
  here?.left?.();
};

const hear = ({origin, source, data}: MessageEvent<Said>): void => {
  if (origin !== location.origin || data?.from !== NAME) return;
  if (isWindow()) {
    if (data.turn && here?.turn) here.turn(data.turn);
    else if (data.turn) open(data.turn);
    return;
  }
  // An ordinary window is still there after the tab has loaded again, and here it says so.
  const from = source as Window;
  if (!small && from.parent === from) keep(from);
  if (!small) return; // the last words of one that has closed
  if (data.href) {
    window.focus();
    void visit(data.href);
  }
  if (!data.on) return;
  last = data.on;
  here?.follow?.(last);
};

///////////////////////////////////////////////////////////////////////////////
// In the small window
///////////////////////////////////////////////////////////////////////////////
/** The tab that it came out of, while that is open. */
const tab = (): Window | null => {
  const {opener} = window.parent;
  return opener && !opener.closed ? opener : null;
};

const tell = (): void => {
  const to = tab();
  if (to && here) say(to, {on: here.on()});
};

/** There is no room for another page in here. */
const lead = (event: MouseEvent, link: HTMLAnchorElement): void => {
  if (link.dataset.tvChannel) {
    event.preventDefault();
    void visit(link.href);
    return;
  }
  const to = tab();
  if (!to || link.origin !== location.origin) {
    link.target = '_blank';
    return;
  }
  event.preventDefault();
  to.focus();
  say(to, {href: link.href});
};

/** Once per visit. */
export const initTvWindowOnce = (): void => {
  window.addEventListener('message', hear);
  // A notification that they have tapped (templates/sw.js).
  navigator.serviceWorker?.addEventListener('message', ({data}) => {
    if (data?.open && !isWindow()) void visit(data.open);
  });
  // The tab goes, and its window with it: there is nothing to bring back.
  window.addEventListener('pagehide', () => {
    small = null;
  });
};

export const initTvWindow = (): void => {
  show();
  document.addEventListener(
    'click',
    (event) => {
      const {metaKey, ctrlKey, shiftKey} = event;
      const target = event.target as Element;
      const link = target.closest<HTMLAnchorElement>('a[href]');
      const button = target.closest<HTMLElement>('[data-tv-pop]');
      if (button) void goOut(button.dataset.tvPop || '');
      else if (target.closest('[data-tv-zapping]')) ask(ZAPPING);
      else if (target.closest('[data-tv-in]')) {
        small?.close();
        forget();
      }
      const isOwn = event.defaultPrevented || metaKey || ctrlKey || shiftKey;
      if (!link || isOwn) return;
      if (isWindow()) lead(event, link);
      else if (link.dataset.tvChannel && ask(link.dataset.tvChannel))
        event.preventDefault();
    },
    {signal: pageSignal()},
  );
};
