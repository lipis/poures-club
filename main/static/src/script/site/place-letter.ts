// Where a night really is, as a letter (macro/place_letter.html). The first time that this
// device has it in front of it the wax breaks, and that is all it remembers: which night it
// was. Also when the page of the night changes by itself after a yes. A tap copies it, for
// the taxi, and another one opens the map, without anybody else hearing where to.
import {all} from '../common/dom';
import {later, pageSignal} from '../common/page';

const OPENED = 'place-letter'; // the last night whose letter was opened here
const OUT = 1100; // how long it takes, in place-letter.css
const SAID = 2000;

/** Whether there is an open one on the page. */
const open = (): boolean => {
  const letter = document.querySelector<HTMLElement>('[data-place-letter]');
  if (!letter) return false;
  const night = letter.dataset.placeLetter || '';
  try {
    if (localStorage.getItem(OPENED) !== night) {
      letter.classList.add('is-opening');
      // Not before it is out: right after a yes the whole page comes again.
      later(() => localStorage.setItem(OPENED, night), OUT);
    }
  } catch {
    // Nothing is kept here, and it would break open every time.
  }
  return true;
};

const copy = async (button: HTMLElement): Promise<void> => {
  const letter = button.closest('.place-letter');
  const words = button.lastElementChild;
  if (!letter || !words || 'was' in button.dataset) return;
  const lines = all('.place-letter-street, .place-letter-bell', letter).map(
    (line) => line.textContent.trim(),
  );
  try {
    await navigator.clipboard.writeText(
      button.dataset.placeLetterCopy || lines.join('\n'),
    );
  } catch {
    return; // no clipboard here: a tap on the street picks all of it
  }
  button.dataset.was = words.textContent;
  words.textContent = button.dataset.done || '';
  later(() => {
    words.textContent = button.dataset.was || '';
    delete button.dataset.was;
  }, SAID);
};

/** Once per visit, before anything else listens. What counts our visitors
 * (bit/analytics.html) also notes the links that they follow to other sites, and these ones
 * have somebody's address in them. The window is the first to hear of a tap, and here the
 * last one too. The link opens all the same. */
export const keepUncounted = (): void => {
  for (const tap of ['click', 'auxclick']) {
    window.addEventListener(
      tap,
      (event) => {
        const link =
          event.target instanceof Element &&
          event.target.closest('[data-uncounted]');
        if (link) event.stopImmediatePropagation();
      },
      true,
    );
  }
};

export const initPlaceLetter = (): void => {
  // The parts that change by themselves: of a night, and of its lobby.
  const live = document.querySelector('[data-poker-live], [data-lounge-part]');
  if (!live && !document.querySelector('[data-place-letter]')) return;
  const left = pageSignal();
  document.addEventListener(
    'click',
    (event) => {
      const button = (event.target as Element).closest<HTMLElement>(
        '[data-place-letter-copy]',
      );
      if (button) void copy(button);
    },
    {signal: left},
  );
  if (open() || !live) return;
  const watch = new MutationObserver(() => {
    if (open()) watch.disconnect();
  });
  watch.observe(live, {childList: true, subtree: true});
  left.addEventListener('abort', () => watch.disconnect());
};
