// Moving between pages without a full reload. The <body> is swapped in place
// (htmx does the swap), with a short crossfade where the browser has View
// Transitions.
//
// - Links: the page is fetched as soon as a link is pointed at or touched,
//   so it's usually there by the time the click lands.
// - Back and forward: the page comes back at once, from the copy kept in
//   memory, at the scroll position it was left at, with no fade.
// - Forms go through htmx (hx-boost on <body>).
//
// Opt out with hx-boost="false" (sign-in, downloads, forms with their own
// script).
import htmx from 'htmx.org';
import {leavePage} from './page';

type HtmxEvent = CustomEvent<{
  xhr: XMLHttpRequest;
  elt?: Element;
  target: Element;
  boosted?: boolean;
  shouldSwap?: boolean;
  isError?: boolean;
  requestConfig?: {path?: string; verb?: string};
  pathInfo?: {requestPath?: string; finalRequestPath?: string};
}>;

// A page as the server sent it. `path` is where it ended up (after redirects).
type Page = {html: string; path: string; at: number; ok: boolean};

// A link uses a page fetched this recently; back and forward use an older one.
const LINK_FRESH = 10 * 1000;
const BACK_FRESH = 5 * 60 * 1000;
const PAGES_KEPT = 12;
const SCROLLS_KEPT = 60;
const SCROLL_KEY = 'nav-scroll';
// How long the pointer rests on a link before its page is fetched.
const HOVER_MS = 65;
const AHEAD_AT_ONCE = 2;
// After a move, how long before the page we left is fetched for the way back.
const LEFT_PAGE_MS = 400;
// Photos asked for along with a page that is fetched: its first few.
const PHOTOS_AHEAD = 6;
const PHOTOS_KEPT = 40;
// Never fetched ahead: they do something (language, sign-in and out,
// cron) or are not ours to swap in (the old site, the API).
const NOT_AHEAD =
  /^\/(lang|signin|signout|user|verify|old|api|_ah|_s|admin\/cron)(\/|$)/;
// Answers that tell htmx to go somewhere else: load those the usual way.
const HX_ELSEWHERE = ['HX-Redirect', 'HX-Location', 'HX-Refresh'];
const LOADING = 'nav-loading';

const pages = new Map<string, Page>();
const loading = new Map<string, Promise<Page | null>>();
const stops = new Map<string, AbortController>();
let scrolls = new Map<string, number>();
let onPage = (): void => {};
// The page on screen: its path with the query, and the same with the hash.
let herePath = '';
let hereKey = '';
// Every move to another page takes a turn; a slow answer that lost its turn
// is dropped.
let turn = 0;
// Goes up when something changed on the server: pages fetched before it are
// not kept.
let changes = 0;
let htmxBusy: Element | null = null;
// The page htmx is about to swap in for a form, until its <html> classes
// are on.
let arriving: string | null = null;
// Where the old page was scrolled to, until that page is in.
let stood: number | null = null;
// The page a click is waiting for.
let waiting: string | null = null;
// The visitor asked the browser to save data: nothing is fetched ahead.
const frugal = Boolean(
  (navigator as {connection?: {saveData?: boolean}}).connection?.saveData,
);

// The classes the server put on <html> for the page (html_class), apart from
// the ones the scripts add (platform-ios, is-app...).
let pageClasses: string[] = [];

const htmlAttributes = (source: string): void => {
  const tag = /<html\b([^>]*)>/i.exec(source)?.[1] || '';
  const attr = (name: string): string =>
    new RegExp(`\\b${name}="([^"]*)"`).exec(tag)?.[1] || '';
  const html = document.documentElement;
  const next = attr('class').split(/\s+/).filter(Boolean);
  html.classList.remove(...pageClasses);
  html.classList.add(...next);
  pageClasses = next;
  const lang = attr('lang');
  if (lang) html.lang = lang;
};

const pathOf = (url: {pathname: string; search: string}): string =>
  url.pathname + url.search;

const arrived = (): void => {
  herePath = pathOf(location);
  hereKey = herePath + location.hash;
};

///////////////////////////////////////////////////////////////////////////////
// Scroll positions, by address. They outlive a full reload (sessionStorage).
///////////////////////////////////////////////////////////////////////////////
const rememberScroll = (): void => {
  scrolls.delete(hereKey);
  scrolls.set(hereKey, Math.round(window.scrollY));
  for (const key of scrolls.keys()) {
    if (scrolls.size <= SCROLLS_KEPT) break;
    scrolls.delete(key);
  }
};

const saveScrolls = (): void => {
  rememberScroll();
  try {
    sessionStorage.setItem(SCROLL_KEY, JSON.stringify([...scrolls]));
  } catch {
    // Private mode: positions last until the next full reload.
  }
};

const loadScrolls = (): void => {
  try {
    scrolls = new Map(JSON.parse(sessionStorage.getItem(SCROLL_KEY) || '[]'));
  } catch {
    scrolls = new Map();
  }
};

// Back where the page was left; a page seen for the first time starts at its
// #anchor, or at the top.
const restoreScroll = (): void => {
  const y = scrolls.get(hereKey);
  if (y !== undefined) {
    window.scrollTo(0, y);
    return;
  }
  const id = decodeURIComponent(location.hash.slice(1));
  const anchor = id ? document.getElementById(id) : null;
  if (anchor) anchor.scrollIntoView();
  else window.scrollTo(0, 0);
};

///////////////////////////////////////////////////////////////////////////////
// Pages kept in memory
///////////////////////////////////////////////////////////////////////////////
const keep = (path: string, page: Page): void => {
  pages.delete(path);
  pages.set(path, page);
  for (const key of pages.keys()) {
    if (pages.size <= PAGES_KEPT) break;
    pages.delete(key);
  }
};

const kept = (path: string, fresh: number): Page | undefined => {
  const page = pages.get(path);
  return page && Date.now() - page.at < fresh ? page : undefined;
};

// Something changed on the server: the pages kept in memory are out of date.
const forgetPages = (): void => {
  changes += 1;
  pages.clear();
  loading.clear();
};

// A script that saves with its own fetch() (a poker action, a profile field,
// a photo) changes other pages too.
const watchSaves = (): void => {
  const plain = window.fetch.bind(window);
  window.fetch = (input, init) => {
    const method =
      init?.method || (input instanceof Request ? input.method : '');
    if (!/^(get|head|)$/i.test(method)) {
      forgetPages();
      return plain(input, init).finally(forgetPages);
    }
    return plain(input, init);
  };
};

// The first photos of a page that is on its way are asked for with it, so
// they are there when it shows and don't pop in a moment later. (A photo's
// address differs by size, so the big one on the next page is often not the
// small one already on screen.)
const warm = new Map<string, HTMLImageElement>();
const warmPhotos = (html: string): void => {
  if (frugal) return;
  const onScreen = new Set(Array.from(document.images, (img) => img.src));
  let found = 0;
  for (const [, src] of html.matchAll(/<img\b[^>]*?\ssrc="([^"]+)"/g)) {
    if (found >= PHOTOS_AHEAD) break;
    const url = new URL(src.replaceAll('&amp;', '&'), location.href);
    // Ours under /p/ are icons and logos, on every page already.
    if (url.origin === location.origin && url.pathname.startsWith('/p/')) {
      continue;
    }
    found += 1;
    if (onScreen.has(url.href) || warm.has(url.href)) continue;
    const img = new Image();
    img.src = url.href;
    warm.set(url.href, img);
  }
  // Held for a while so the browser keeps them at hand, not for ever.
  for (const key of warm.keys()) {
    if (warm.size <= PHOTOS_KEPT) break;
    warm.delete(key);
  }
};

const fetchPage = (path: string): Promise<Page | null> => {
  const pending = loading.get(path);
  if (pending) return pending;
  const asOf = changes;
  const stop = new AbortController();
  const request = fetch(path, {
    credentials: 'same-origin',
    headers: {
      'HX-Request': 'true',
      'HX-Boosted': 'true',
      'HX-Current-URL': location.href,
    },
    signal: stop.signal,
  })
    .then(async (response): Promise<Page | null> => {
      const url = new URL(response.url);
      const type = response.headers.get('Content-Type') || '';
      if (
        url.origin !== location.origin ||
        response.status === 204 ||
        !type.includes('text/html') ||
        HX_ELSEWHERE.some((name) => response.headers.has(name))
      ) {
        return null;
      }
      const page = {
        html: await response.text(),
        path: pathOf(url),
        at: Date.now(),
        ok: response.ok,
      };
      warmPhotos(page.html);
      // Error pages (404, 500) are shown, never kept.
      if (page.ok && asOf === changes) {
        keep(path, page);
        keep(page.path, page);
      }
      return page;
    })
    .catch(() => null)
    .finally(() => {
      if (loading.get(path) === request) loading.delete(path);
      if (stops.get(path) === stop) stops.delete(path);
    });
  loading.set(path, request);
  stops.set(path, stop);
  return request;
};

///////////////////////////////////////////////////////////////////////////////
// Showing a page
///////////////////////////////////////////////////////////////////////////////
const busy = (on: boolean): void => {
  document.body.classList.toggle(LOADING, on);
};

// A new move: whatever is still on its way for an older one is dropped.
const takeTurn = (): number => {
  turn += 1;
  waiting = null;
  busy(false);
  if (htmxBusy) htmx.trigger(htmxBusy, 'htmx:abort');
  htmxBusy = null;
  return turn;
};

// htmx says goodbye to every element it takes out, one event each: thousands
// on a long page, a pause you can feel on a phone. Nothing listens (we only
// use hx-boost), so the old page is taken out here in one go. What is marked
// hx-preserve stays, for htmx to carry over to the next page.
const dropOldPage = (): void => {
  for (const child of Array.from(document.body.children)) {
    if (
      !child.matches('[hx-preserve]') &&
      !child.querySelector('[hx-preserve]')
    ) {
      child.remove();
    }
  }
};

const show = (page: Page, fade: boolean, scroll: () => void): void => {
  leavePage();
  arrived();
  htmx.swap(
    document.body,
    page.html,
    {swapStyle: 'innerHTML', swapDelay: 0, settleDelay: 0, transition: fade},
    {
      contextElement: document.body,
      // With the <body>, not before: a fade first takes a picture of the old
      // page, which is styled by the old page's classes.
      beforeSwapCallback: () => {
        htmlAttributes(page.html);
        dropOldPage();
      },
      afterSettleCallback: () => {
        scroll();
        onPage();
      },
    },
  );
};

/** Opens a page of the site in place, like a click on a link to it. */
export const visit = async (href: string): Promise<void> => {
  const url = new URL(href, location.href);
  const path = pathOf(url);
  if (url.origin !== location.origin || NOT_AHEAD.test(url.pathname)) {
    window.location.href = url.href;
    return;
  }
  // Another #anchor of the page on screen: the browser jumps there.
  if (path === herePath && url.hash) {
    window.location.href = url.href;
    return;
  }
  const mine = takeTurn();
  let page: Page | null | undefined = kept(path, LINK_FRESH);
  if (!page) {
    busy(true);
    waiting = path;
    page = await fetchPage(path);
    if (mine !== turn) return;
    waiting = null;
    busy(false);
  }
  // Offline, or the answer is not a page of ours: load it the usual way.
  if (!page) {
    window.location.href = url.href;
    return;
  }
  rememberScroll();
  const left = herePath;
  // The state htmx looks for when the back button comes through here.
  history.replaceState({htmx: true}, '', location.href);
  history.pushState({htmx: true}, '', page.path + url.hash);
  show(page, true, () => {
    const id = decodeURIComponent(url.hash.slice(1));
    const anchor = id ? document.getElementById(id) : null;
    if (anchor) anchor.scrollIntoView();
    else window.scrollTo(0, 0);
  });
  // The page we left is the likeliest next stop (back). If we hold no copy
  // of it (it was the first page of the visit, or a form changed things),
  // get one now, so going back doesn't wait.
  if (!frugal && !kept(left, BACK_FRESH) && !NOT_AHEAD.test(left)) {
    window.setTimeout(() => {
      if (!kept(left, BACK_FRESH)) void fetchPage(left);
    }, LEFT_PAGE_MS);
  }
};

/** Loads the page on screen again, in place, where it is scrolled to (or from
 * its top). Nothing happens if it can't be had, if the visitor is on their way
 * elsewhere, or if it isn't `wanted` any more once it is here. */
export const refresh = async (
  top = false,
  wanted = (): boolean => true,
): Promise<void> => {
  const path = herePath;
  const mine = turn;
  if (waiting || htmxBusy) return;
  pages.delete(path);
  const page = await fetchPage(path);
  if (!page?.ok || mine !== turn || path !== herePath || !wanted()) return;
  takeTurn();
  if (page.path !== path) {
    history.replaceState({htmx: true}, '', page.path + location.hash);
  }
  rememberScroll();
  show(page, false, top ? () => window.scrollTo(0, 0) : restoreScroll);
};

/** The page at `href` as a document, for a script that takes a part of it.
 * Null when it can't be had (offline, an error page). */
export const fetchDocument = async (href: string): Promise<Document | null> => {
  const page = await fetchPage(pathOf(new URL(href, location.href)));
  return page?.ok
    ? new DOMParser().parseFromString(page.html, 'text/html')
    : null;
};

/** The page on screen has become the one at `href` (more of it was loaded in
 * place): back and reload bring that one, at the same scroll position. */
export const becomePage = (href: string): void => {
  history.replaceState({htmx: true}, '', href);
  arrived();
};

// Back and forward. The address has changed already; the page has not.
const traverse = async (): Promise<void> => {
  const path = pathOf(location);
  rememberScroll();
  // The same page, another #anchor: nothing to load.
  if (path === herePath) {
    arrived();
    restoreScroll();
    return;
  }
  const mine = takeTurn();
  let page: Page | null | undefined = kept(path, BACK_FRESH);
  if (!page) {
    busy(true);
    page = await fetchPage(path);
    if (mine !== turn) return;
    busy(false);
  }
  if (!page) {
    window.location.reload();
    return;
  }
  if (page.path !== path) {
    history.replaceState({htmx: true}, '', page.path + location.hash);
  }
  show(page, false, restoreScroll);
};

///////////////////////////////////////////////////////////////////////////////
// Fetching a page ahead of the click
///////////////////////////////////////////////////////////////////////////////
// The address a pointer or a finger on `target` is about to open, if it is a
// page we may fetch ahead.
const aheadPath = (target: EventTarget | null): string | null => {
  if (!(target instanceof Element)) return null;
  const link = target.closest<HTMLAnchorElement>('a[href]');
  const row = link ? null : target.closest<HTMLElement>('.row-link[data-href]');
  if (row && target.closest('.not-link')) return null;
  const href = link ? link.href : row?.dataset.href;
  if (!href) return null;
  if (link) {
    if (link.target && link.target !== '_self') return null;
    if (link.hasAttribute('download')) return null;
    // Loads in place (site/matches.ts).
    if (link.hasAttribute('data-matches-more')) return null;
    if (link.closest('[hx-boost="false"], [data-hx-boost="false"]')) {
      return null;
    }
  }
  let url: URL;
  try {
    url = new URL(href, location.href);
  } catch {
    return null;
  }
  if (url.origin !== location.origin || NOT_AHEAD.test(url.pathname)) {
    return null;
  }
  const path = pathOf(url);
  return path === herePath ? null : path;
};

const fetchAhead = (path: string): void => {
  if (kept(path, LINK_FRESH) || loading.has(path)) return;
  if (loading.size >= AHEAD_AT_ONCE) return;
  void fetchPage(path);
};

const initAhead = (): void => {
  if (frugal) return;

  let hover = 0;
  let touched: string | null = null;
  document.addEventListener('mouseover', (event) => {
    const path = aheadPath(event.target);
    window.clearTimeout(hover);
    if (path) hover = window.setTimeout(() => fetchAhead(path), HOVER_MS);
  });
  document.addEventListener('mousedown', (event) => {
    const path = aheadPath(event.target);
    if (path && event.button === 0) fetchAhead(path);
  });
  document.addEventListener(
    'touchstart',
    (event) => {
      touched = aheadPath(event.target);
      if (touched) fetchAhead(touched);
    },
    {passive: true},
  );
  // The finger moved: it was a scroll, not a tap.
  document.addEventListener(
    'touchmove',
    () => {
      if (touched && touched !== waiting) stops.get(touched)?.abort();
      touched = null;
    },
    {passive: true},
  );
};

///////////////////////////////////////////////////////////////////////////////
// Start-up
///////////////////////////////////////////////////////////////////////////////
export const initNav = (pageReady: () => void): void => {
  onPage = pageReady;
  pageClasses = Array.from(document.documentElement.classList);
  arrived();

  // We put the scroll back ourselves: the browser would do it before the
  // page it belongs to is swapped in.
  history.scrollRestoration = 'manual';
  loadScrolls();
  const [entry] = performance.getEntriesByType('navigation') as
    | PerformanceNavigationTiming[]
    | [];
  if (entry && (entry.type === 'back_forward' || entry.type === 'reload')) {
    restoreScroll();
  }
  window.addEventListener('pagehide', saveScrolls);
  watchSaves();

  Object.assign(htmx.config, {
    globalViewTransitions: true,
    historyCacheSize: 0,
    refreshOnHistoryMiss: false,
    includeIndicatorStyles: false,
    scrollBehavior: 'instant',
  });

  document.body.addEventListener('htmx:beforeRequest', (event) => {
    const {detail} = event as HtmxEvent;
    if (!detail.boosted) return;
    // A link: we open it ourselves, from the page fetched ahead if we can.
    if (
      detail.requestConfig?.verb === 'get' &&
      detail.elt instanceof HTMLAnchorElement
    ) {
      event.preventDefault();
      void visit(detail.elt.href);
      return;
    }
    // A form: htmx sends it. A saved form changes other pages too.
    if (detail.requestConfig?.verb !== 'get') forgetPages();
    takeTurn();
    htmxBusy = detail.elt || null;
  });

  document.body.addEventListener('htmx:beforeSwap', (event) => {
    const {detail} = event as HtmxEvent;
    if (!detail.boosted) return;
    // Error pages (404, 500) are pages too: show them.
    if (detail.xhr.status >= 400) {
      detail.shouldSwap = true;
      detail.isError = false;
    }
    if (detail.shouldSwap) {
      htmxBusy = null;
      rememberScroll();
      leavePage();
      arriving = detail.xhr.responseText;
      stood = window.scrollY;
      // A page a form asked for (a filter, a search) is kept like any other.
      if (detail.requestConfig?.verb === 'get' && detail.xhr.status === 200) {
        const path = pathOf(new URL(detail.xhr.responseURL));
        keep(path, {
          html: detail.xhr.responseText,
          path,
          at: Date.now(),
          ok: true,
        });
      }
    }
  });

  // The new page's <html> classes go on with its <body>, not before: a fade
  // first takes a picture of the old page, which is styled by its own
  // classes. htmx tells us twice inside the swap: just before it (when the
  // address changes, as it does for every form) and right after.
  const dressHtml = (): void => {
    if (arriving !== null) htmlAttributes(arriving);
    arriving = null;
  };
  document.body.addEventListener('htmx:beforeHistoryUpdate', dressHtml);
  document.body.addEventListener('htmx:afterSwap', dressHtml);

  // It starts where the old page stood, and htmx then goes to its top unless
  // the form asks to stay (show:none). Left alone it can end up a whole page
  // further down: the pressed button still has the focus when htmx takes it
  // out, and with that the browser may lay out both pages, one above the
  // other, and scroll to keep its place in the old one.
  document.body.addEventListener('htmx:afterSwap', () => {
    if (stood !== null) window.scrollTo(0, stood);
    stood = null;
  });

  document.body.addEventListener('htmx:afterSettle', (event) => {
    const {detail} = event as HtmxEvent;
    if (detail.boosted && detail.target === document.body) {
      arrived();
      onPage();
    }
  });

  // Offline, or a redirect to another site (sign-in): load it the usual way.
  const fallBack = (event: Event): void => {
    const {detail} = event as HtmxEvent;
    if (!detail.boosted) return;
    const path = detail.pathInfo?.requestPath || detail.requestConfig?.path;
    if (path && detail.requestConfig?.verb === 'get') {
      window.location.href = path;
    }
  };
  document.body.addEventListener('htmx:sendError', fallBack);

  // Back and forward. htmx asks for the page when the entry is one it made
  // (we answer instead); entries made by #anchor links come straight to us.
  document.body.addEventListener('htmx:historyCacheMiss', (event) => {
    event.preventDefault();
    void traverse();
  });
  window.addEventListener('popstate', (event) => {
    const state = event.state as {htmx?: boolean} | null;
    if (!state?.htmx) void traverse();
  });
  // A click on an #anchor of this page: note where we were before the jump,
  // then where we are.
  document.addEventListener(
    'click',
    (event) => {
      const target = event.target as Element | null;
      const link = target?.closest?.<HTMLAnchorElement>('a[href]');
      if (link?.hash && pathOf(link) === herePath) rememberScroll();
    },
    true,
  );
  window.addEventListener('hashchange', arrived);

  initAhead();
};
