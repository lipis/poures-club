// A set of the page of a DJ (dj.ts, radio.ts), for as long as it plays. Its player isn't on that
// page but next to it: nav.ts swaps what is in the <body> and this is outside, so the music goes
// on while whoever listens walks around the site. It stops when they stop it there, when they put
// on something else with music, and when all of the page loads again (another language, the door).
//
// An <iframe> that is moved to another element starts again from the top, so it stays in this
// one, which looks as if it moves: on the page of the DJ it lies over the place that is kept
// for it there, and on the others it is a small bar at the bottom (style/dj.css).
import {onMusic} from '../common/music';
import {visit} from '../common/nav';

/** What the document hears when a set starts, and when it stops. */
export const SET = 'dj-set';

const {style} = document.documentElement;
let bar: HTMLElement | null = null;
let slot: HTMLElement | null = null; // the place for it on the page, if this is that one
let isComing = false; // they go to that page by the record in the bar

/** The address of the set that plays, or nothing. */
export const playing = (): string => bar?.dataset.set || '';

const place = (): void => {
  if (!bar) return;
  if (!slot) {
    // Whatever floats at the bottom of the screen moves up (style/header.css).
    const under = Number.parseFloat(getComputedStyle(bar).marginBottom);
    style.setProperty('--set-height', `${bar.offsetHeight + under}px`);
    return;
  }
  const {left, top, width, height} = slot.getBoundingClientRect();
  const at = {left: left + scrollX, top: top + scrollY, width, height};
  for (const [name, px] of Object.entries(at)) {
    bar.style.setProperty(`--${name}`, `${px}px`);
  }
};
const moved = new ResizeObserver(place);

/** On every page that comes: where the player goes there. */
export const settle = (): void => {
  if (!bar) return;
  const on = document.querySelector<HTMLAnchorElement>(
    '[data-dj-set][aria-current]',
  );
  slot =
    on?.href === playing() ? document.querySelector('[data-dj-player]') : null;
  bar.classList.toggle('is-home', Boolean(slot));
  style.removeProperty('--set-height');
  moved.disconnect();
  if (slot) {
    slot.hidden = false;
    slot.dataset.site = bar.dataset.site;
    // It goes where the words over it push it, and everything over those.
    for (const one of [slot, slot.parentElement, document.body]) {
      if (one) moved.observe(one);
    }
    if (isComing) slot.scrollIntoView({block: 'nearest'});
  } else {
    moved.observe(bar);
  }
  isComing = false;
  place();
};

export const stopSet = (): void => {
  if (!bar) return;
  moved.disconnect();
  bar.remove();
  bar = null;
  if (slot) slot.hidden = true;
  slot = null;
  style.removeProperty('--set-height');
  document.dispatchEvent(new Event(SET));
};
onMusic(stopSet);

const build = (): HTMLElement | null => {
  const bare = document.querySelector<HTMLTemplateElement>('[data-dj-bar]');
  const built = bare?.content.firstElementChild;
  if (!built) return bar;
  // It looks like the page that it came from, and leads back there.
  const home = (one: Element) => one.querySelector('a')?.getAttribute('href');
  if (bar && home(bar) === home(built)) return bar;
  stopSet();
  const made = document.importNode(built, true) as HTMLElement;
  made.querySelector('button')?.addEventListener('click', stopSet);
  const back = made.querySelector('a');
  back?.addEventListener('click', (event) => {
    if (event.metaKey || event.ctrlKey || event.shiftKey) return;
    event.preventDefault();
    isComing = true;
    void visit(back.href);
  });
  document.documentElement.append(made);
  return made;
};

/** Puts on a set of the page that they are on, in the bar of that page. */
export const playSet = (record: HTMLAnchorElement): void => {
  bar = build();
  if (!bar) return;
  const title = record.getAttribute('aria-label') || '';
  bar.dataset.set = record.href;
  bar.dataset.site = record.dataset.site;
  const written = bar.querySelector('[data-dj-title]');
  if (written) written.textContent = title;
  const number = bar.querySelector('[data-dj-number]');
  if (number) number.textContent = record.dataset.number || '';
  settle();
  const frame = document.createElement('iframe');
  frame.title = title;
  frame.allow = 'autoplay; encrypted-media; fullscreen; picture-in-picture';
  // YouTube doesn't play for a page that won't say where it is.
  frame.referrerPolicy = 'strict-origin-when-cross-origin';
  frame.src = record.dataset.djSet || '';
  bar.querySelector('div')?.replaceChildren(frame);
  document.dispatchEvent(new Event(SET));
};
