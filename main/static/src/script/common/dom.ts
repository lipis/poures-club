// Small DOM helpers in place of jQuery.

/** Runs fn once the page is parsed (at once if it already is). */
export const ready = (fn: () => void): void => {
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', fn, {once: true});
  } else {
    fn();
  }
};

/** Every element under root that matches selector, as an array. */
export const all = <T extends Element = HTMLElement>(
  selector: string,
  root: ParentNode = document,
): T[] => Array.from(root.querySelectorAll<T>(selector));

/** Whether something is open over the page: not the time to change what is under it. */
export const isCovered = (): boolean =>
  document.querySelector('dialog[open]') !== null;

/** As tall as what is in it, where the browser doesn't do that by itself (field-sizing). */
export const fit = (text: HTMLTextAreaElement): void => {
  if (CSS.supports('field-sizing', 'content')) return;
  text.style.height = 'auto';
  const border = text.offsetHeight - text.clientHeight;
  text.style.height = `${text.scrollHeight + border}px`;
};

/**
 * Calls handler for clicks (or another event) on elements that match
 * selector, also ones added to the page later.
 */
export const on = <K extends keyof DocumentEventMap>(
  type: K,
  selector: string,
  handler: (event: DocumentEventMap[K], target: HTMLElement) => void,
): void => {
  document.addEventListener(type, (event) => {
    const start = event.target as Element | null;
    const target = start?.closest?.<HTMLElement>(selector);
    if (target) handler(event, target);
  });
};
