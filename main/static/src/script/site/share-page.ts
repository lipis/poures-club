// The admins' Share in the phones' bottom bar (bit/header.html): it opens the
// phone's own share sheet with the address of the page they are on. The
// address is read at the tap, because pages change it as they go (filters,
// a #section). A page whose own address is no use to others says what to send
// instead ([data-share-link] and [data-share-text]: an invitation only poker
// night, a private personal page). A browser that can't share copies it, and
// the icon says so with a tick.
//
// A button with an address of its own sends that one ([data-send-link]).
//
// Held down, it fills the screen with the page's QR code instead
// (bit/page_qr.html), for somebody standing next to them. The code is asked
// for as soon as the finger is down, so it is there when the screen opens. A
// page with a code of its own to hand out opens that box ([data-share-code]):
// the invitation of a night, or the card that a page has for its own member
// (macro/qr_card.html), who has a button for it too.
import {on} from '../common/dom';
import {send} from '../common/send';

const HOLD_MS = 450;
const MOVED_PX = 12; // a finger that goes this far is not holding
const TWICE_MS = 400; // the second tap of two on the button doesn't close it again

let timer = 0;
let start = {x: 0, y: 0};
// The finger that opened the screen is still down, or just left: its click
// neither shares nor closes what it opened.
let held = false;

const drop = (): void => window.clearTimeout(timer);

// What the app starts with (control/pwa.py), and is no use to anybody else.
const APP_START = ['utm_source', 'in'];

// What the page wants sent, or the page itself.
const toShare = (): {url: string; text?: string} => {
  const own = document.querySelector<HTMLElement>('[data-share-link]')?.dataset;
  if (own?.shareLink) return {url: own.shareLink, text: own.shareText};
  const here = new URL(window.location.href);
  for (const name of APP_START) here.searchParams.delete(name);
  return {url: here.href};
};

const ownCode = (): HTMLDialogElement | null =>
  document.querySelector<HTMLDialogElement>('dialog[data-share-code]');

const openOwnCode = (box: HTMLDialogElement): void => {
  if (box.open) return;
  held = true;
  navigator.vibrate?.(15);
  box.showModal();
};

const openCode = (code: HTMLImageElement): void => {
  const box = document.querySelector<HTMLDialogElement>('#page-qr');
  if (!box || box.open) return;
  held = true;
  navigator.vibrate?.(15);
  const {host, pathname} = new URL(toShare().url);
  const title = box.querySelector('h2');
  // "Poker | Poures Club" is Poker: the potato says the rest.
  if (title) title.textContent = document.title.split(' | ')[0].trim();
  const link = box.querySelector('.page-qr-link');
  const address = `${host}${decodeURI(pathname)}`.replace(/\/$/, '');
  if (link) link.textContent = address;
  code.decode().then(
    () => box.style.setProperty('--code', `url("${code.src}")`),
    () => {
      if (link) link.textContent = `${address} (no connection for the code)`;
    },
  );
  box.showModal();
};

export const initSharePage = (): void => {
  on('pointerdown', '[data-share-page]', (event) => {
    if (!event.isPrimary || event.button !== 0) return;
    start = {x: event.clientX, y: event.clientY};
    drop();
    const own = ownCode();
    if (own) {
      timer = window.setTimeout(() => openOwnCode(own), HOLD_MS);
      return;
    }
    const {pathname, search, hash} = new URL(toShare().url);
    const code = new Image();
    code.src = `/admin/page-qr.svg?page=${encodeURIComponent(pathname + search + hash)}`;
    timer = window.setTimeout(() => openCode(code), HOLD_MS);
  });
  // A new touch is a new story.
  document.addEventListener(
    'pointerdown',
    () => {
      held = false;
    },
    {capture: true},
  );
  // Its click would also close a box of the page's own, being outside it.
  document.addEventListener(
    'click',
    (event) => {
      if (held && event.target === ownCode()) event.stopPropagation();
    },
    {capture: true},
  );
  document.addEventListener('pointerup', drop);
  document.addEventListener('pointercancel', drop);
  document.addEventListener('pointermove', (event) => {
    const far = Math.hypot(event.clientX - start.x, event.clientY - start.y);
    if (far > MOVED_PX) drop();
  });
  on('contextmenu', '[data-share-page], #page-qr, .qr-card', (event) =>
    event.preventDefault(),
  );
  on('click', '[data-share-page]', (_event, button) => {
    drop();
    if (held) return;
    const {url, text} = toShare();
    void send(button, url, text);
  });
  on('click', '[data-send-link]', (_event, button) => {
    void send(button, button.dataset.sendLink ?? '');
  });
  let opened = 0;
  on('click', '[data-ask="qr-card"]', (event) => {
    opened = event.timeStamp;
  });
  on('click', '#page-qr, .qr-card', (event, box) => {
    if (held || event.timeStamp - opened < TWICE_MS) return;
    (box as HTMLDialogElement).close();
  });
};
