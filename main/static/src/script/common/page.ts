// A page's lifetime. With htmx the document stays and only the <body> is
// swapped, so anything a page starts (timers, listeners on window or
// document) must stop when the next page comes in. Pages start them through
// these helpers, and leavePage() stops them all.
let controller = new AbortController();

/** Aborts when the page is left: pass it to addEventListener. */
export const pageSignal = (): AbortSignal => controller.signal;

/** setInterval that stops when the page is left. */
export const every = (fn: () => void, ms: number): number => {
  const id = window.setInterval(fn, ms);
  controller.signal.addEventListener('abort', () => window.clearInterval(id));
  return id;
};

/** setTimeout that is dropped when the page is left. */
export const later = (fn: () => void, ms = 0): number => {
  const id = window.setTimeout(fn, ms);
  controller.signal.addEventListener('abort', () => window.clearTimeout(id));
  return id;
};

export const leavePage = (): void => {
  controller.abort();
  controller = new AbortController();
};
