// The way to the app on an iPhone (iphone.py). Its page (/app/, bit/iphone_guide.html)
// comes ready from the server. Here is what only the phone knows:
// - an iPad says that it is a Mac, so its page opens from here;
// - the potato points at a button of Safari, so it goes when the bar isn't the usual one;
// - what is left in the app itself (bit/app_last.html) opens over the page: to turn on the
//   notifications if they are off, or to sign in. "Later" is an answer: it comes back
//   once, after a week, and from then on the bell in the header is enough.
import {on} from '../common/dom';
import {onPush, pushOn} from './push';

const AGAIN_MS = 7 * 24 * 60 * 60 * 1000;
const TIMES = 2;
const DONE_MS = 1800;

const nav = window.navigator;
const isPad = nav.platform === 'MacIntel' && nav.maxTouchPoints > 1;
const isIOS = isPad || /iPhone|iPad|iPod/.test(nav.userAgent);

const inApp = (): boolean =>
  window.matchMedia('(display-mode: standalone)').matches ||
  nav.standalone === true;

const last = (): HTMLDialogElement | null =>
  document.querySelector<HTMLDialogElement>('#app-last');

// When they said "later", each time, for each of the two.
const laterKey = (box: HTMLElement) => `app-later-${box.dataset.left}`;
let saidNow = false;

const saidLater = (box: HTMLElement): boolean => {
  if (saidNow) return true;
  try {
    const said = window.localStorage.getItem(laterKey(box))?.split(',') ?? [];
    const latest = Number(said.at(-1) ?? 0);
    return said.length >= TIMES || Date.now() - latest < AGAIN_MS;
  } catch {
    return false; // private mode: it asks once per visit
  }
};

const later = (): void => {
  const box = last();
  if (!box) return;
  saidNow = true;
  try {
    const said = window.localStorage.getItem(laterKey(box));
    const now = String(Date.now());
    window.localStorage.setItem(laterKey(box), said ? `${said},${now}` : now);
  } catch {
    // Private mode.
  }
  box.close();
};

const open = (box: HTMLDialogElement): void => {
  if (box.open || saidLater(box)) return;
  box.addEventListener('cancel', later, {once: true});
  box.showModal();
};

/** Once per visit. */
export const initAppGuideOnce = (): void => {
  on('click', '[data-copy-address]', (_event, button) => {
    const {copyAddress = '', copied = ''} = button.dataset;
    void nav.clipboard?.writeText(copyAddress).then(() => {
      button.textContent = copied;
    });
  });
  on('click', '[data-last-on]', pushOn);
  on('click', '[data-last-later]', later);
  onPush((now, busy) => {
    const box = last();
    if (!box || !isIOS || !inApp() || box.dataset.left !== 'push') return;
    if (now === 'off' && !busy) open(box);
    if (!box.open) return;
    box.dataset.state = now;
    box.classList.toggle('busy', busy);
    if (now === 'on') window.setTimeout(() => box.close(), DONE_MS);
  });
};

/** On every page. */
export const initAppGuide = (): void => {
  const guide = document.querySelector<HTMLElement>('[data-guide]');
  if (guide) {
    if (isPad) guide.hidden = false;
    guide.classList.toggle(
      'guide-usual',
      window.innerWidth === window.screen.width &&
        window.innerHeight > window.innerWidth,
    );
  }
  const box = last();
  if (box?.dataset.left === 'signin' && isIOS && inApp()) open(box);
};
