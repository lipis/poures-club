// The admins' Share in the phones' bottom bar (bit/header.html): it opens the
// phone's own share sheet with the address of the page they are on. The
// address is read at the tap, because pages change it as they go (filters,
// a #section). A page whose own address is no use to others says what to send
// instead ([data-share-link] and [data-share-text]: an invitation only poker
// night). A browser that can't share copies it, and the icon says so with a
// tick.
//
// Held down, it fills the screen with the page's QR code instead
// (bit/page_qr.html), for somebody standing next to them. The code is asked
// for as soon as the finger is down, so it is there when the screen opens. A
// page with a code of its own to hand out opens that box ([data-share-code]).
import {on} from '../common/dom';

const HOLD_MS = 450;
const MOVED_PX = 12; // a finger that goes this far is not holding

let timer = 0;
let start = {x: 0, y: 0};
// The finger that opened the screen is still down, or just left: its click
// neither shares nor closes what it opened.
let held = false;

const drop = (): void => window.clearTimeout(timer);

// What the page wants sent, or the page itself.
const toShare = (): {url: string; text?: string} => {
  const own = document.querySelector<HTMLElement>('[data-share-link]')?.dataset;
  return own?.shareLink
    ? {url: own.shareLink, text: own.shareText}
    : {url: window.location.href};
};

const share = (button: HTMLElement): void => {
  const {url, text} = toShare();
  if (navigator.share) {
    // Closing the share sheet is no error.
    navigator
      .share(text ? {text, url} : {title: document.title, url})
      .catch(() => undefined);
    return;
  }
  const icon = button.querySelector('.bi');
  const tick = (copied: boolean): void => {
    icon?.classList.toggle('bi-check-lg', copied);
    icon?.classList.toggle('bi-share', !copied);
  };
  void navigator.clipboard?.writeText(text ? `${text} ${url}` : url).then(
    () => {
      tick(true);
      window.setTimeout(() => tick(false), 1600);
    },
    () => undefined,
  );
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
  on('contextmenu', '[data-share-page], #page-qr', (event) =>
    event.preventDefault(),
  );
  on('click', '[data-share-page]', (_event, button) => {
    drop();
    if (!held) share(button);
  });
  on('click', '#page-qr', (_event, box) => {
    if (!held) (box as HTMLDialogElement).close();
  });
};
