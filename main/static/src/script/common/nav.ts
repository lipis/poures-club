// htmx: links and forms load the next page in the background and swap the
// <body> in place, with a short crossfade (a View Transition, where the
// browser has them). No full reloads, and the back button still works.
// Opt out with hx-boost="false" (sign-in, downloads, forms with their own
// script).
import htmx from 'htmx.org';
import {leavePage} from './page';

type HtmxEvent = CustomEvent<{
  xhr: XMLHttpRequest;
  target: Element;
  boosted?: boolean;
  shouldSwap?: boolean;
  isError?: boolean;
  requestConfig?: {path?: string; verb?: string};
  pathInfo?: {requestPath?: string; finalRequestPath?: string};
}>;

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

export const initNav = (onPage: () => void): void => {
  pageClasses = Array.from(document.documentElement.classList);
  Object.assign(htmx.config, {
    globalViewTransitions: true,
    // Back and forward ask the server again: pages are live (ranking, draws).
    historyCacheSize: 0,
    refreshOnHistoryMiss: false,
    includeIndicatorStyles: false,
    scrollBehavior: 'instant',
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
      leavePage();
      htmlAttributes(detail.xhr.responseText);
    }
  });

  document.body.addEventListener('htmx:afterSettle', (event) => {
    const {detail} = event as HtmxEvent;
    if (detail.boosted && detail.target === document.body) onPage();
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

  // Back and forward: htmx fetches the page again and swaps it in.
  window.addEventListener('popstate', leavePage);
  document.body.addEventListener('htmx:historyCacheMissLoad', (event) => {
    const {detail} = event as HtmxEvent;
    htmlAttributes(detail.xhr.responseText);
  });
  document.body.addEventListener('htmx:historyRestore', onPage);
};
