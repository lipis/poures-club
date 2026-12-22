import {setLoading} from './bootstrap';
import {all, on} from './dom';
import {visit} from './nav';
import {every} from './page';

const initLoadingButton = (): void =>
  on('click', '.btn-loading', (_event, button) => setLoading(button));

// The site's own "are you sure?" (bit/confirm.html), never the system's.
export const askFirst = (
  message: string,
  yes = '',
  danger = false,
): Promise<boolean> => {
  const box = document.getElementById('ask');
  if (!(box instanceof HTMLDialogElement)) return Promise.resolve(false);
  if (box.open) return Promise.resolve(false);
  const text = box.querySelector('#ask-text');
  const button = box.querySelector<HTMLElement>('[data-ask-yes]');
  if (text) text.textContent = message;
  if (button) {
    button.textContent = yes || button.dataset.label || '';
    button.classList.toggle('btn-danger', danger);
    button.classList.toggle('btn-primary', !danger);
  }
  box.returnValue = '';
  box.showModal();
  return new Promise((resolve) => {
    // A tap outside the box is a no.
    const outside = (event: MouseEvent): void => {
      if (event.target === box) box.close('no');
    };
    box.addEventListener('click', outside);
    box.addEventListener(
      'close',
      () => {
        box.removeEventListener('click', outside);
        resolve(box.returnValue === 'yes');
      },
      {once: true},
    );
  });
};

const initConfirmButton = (): void =>
  on('click', '.btn-confirm', (event, button) => {
    if (button.dataset.asked) {
      delete button.dataset.asked;
      return;
    }
    event.preventDefault();
    void askFirst(
      button.dataset.message || 'Are you sure?',
      button.dataset.yes,
      button.matches('.btn-danger, .text-danger'),
    ).then((yes) => {
      if (!yes) return;
      button.dataset.asked = '1';
      button.click();
    });
  });

// A question with its own choices, already in the page as a <dialog>: the
// button with data-ask="<its id>" opens it. A choice sends its form;
// data-ask-close or a tap outside the box leaves things as they are.
const initAskBox = (): void => {
  on('click', '[data-ask]', (_event, button) => {
    const box = document.getElementById(button.dataset.ask || '');
    if (box instanceof HTMLDialogElement && !box.open) box.showModal();
  });
  on('click', '[data-ask-close]', (_event, button) =>
    button.closest('dialog')?.close(),
  );
  on('click', 'dialog.ask:not(#ask)', (event, box) => {
    if (event.target === box) (box as HTMLDialogElement).close();
  });
  // Closed as it's sent, so the copy kept for "back" isn't left open.
  on('submit', 'dialog.ask:not(#ask) form', (_event, form) =>
    form.closest('dialog')?.close(),
  );
};

// <time datetime="..."> shows "3 days ago", or the date once it's older.
const DAY = 24 * 60 * 60 * 1000;
const relative = new Intl.RelativeTimeFormat('en', {numeric: 'always'});
const longDate = new Intl.DateTimeFormat('en', {
  dateStyle: 'full',
  timeStyle: 'long',
});

const ago = (date: Date): string => {
  const seconds = Math.round((date.getTime() - Date.now()) / 1000);
  const units: [Intl.RelativeTimeFormatUnit, number][] = [
    ['year', 365 * 86400],
    ['month', 30 * 86400],
    ['day', 86400],
    ['hour', 3600],
    ['minute', 60],
  ];
  for (const [unit, size] of units) {
    if (Math.abs(seconds) >= size) {
      return relative.format(Math.round(seconds / size), unit);
    }
  }
  return seconds > 0 ? 'in a few seconds' : 'a few seconds ago';
};

const isoDate = (date: Date): string =>
  `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;

const initTime = (): void => {
  const times = all<HTMLTimeElement>('time[datetime]');
  if (!times.length) return;
  const recalculate = (): void => {
    for (const time of times) {
      // Datetimes without a zone are UTC.
      const raw = time.dateTime.trim().replace(' ', 'T');
      const zoned = /[zZ]|[+-]\d\d:?\d\d$/.test(raw) || !raw.includes('T');
      const date = new Date(zoned ? raw : `${raw}Z`);
      if (Number.isNaN(date.getTime())) continue;
      const days = (Date.now() - date.getTime()) / DAY;
      time.textContent = days > 25 ? isoDate(date) : ago(date);
      time.title = longDate.format(date);
    }
  };
  recalculate();
  every(recalculate, 45 * 1000);
};

const initAnnouncement = (): void => {
  // Closed banners stay closed on this device until they're edited.
  const KEY = 'poures-announcements-closed';
  let closed: string[] = [];
  try {
    closed = JSON.parse(localStorage.getItem(KEY) || '[]');
  } catch {
    closed = [];
  }
  for (const banner of all('.announce-dismissible')) {
    if (!closed.includes(banner.dataset.seen || '')) {
      banner.classList.add('in');
    }
  }
  for (const button of all('.announce-close')) {
    button.addEventListener('click', () => {
      const banner = button.closest<HTMLElement>('.announce');
      if (!banner) return;
      banner.classList.remove('in');
      closed = closed.concat([banner.dataset.seen || '']).slice(-30);
      try {
        localStorage.setItem(KEY, JSON.stringify(closed));
      } catch {
        // Private mode: it's closed for this page only.
      }
    });
  }
};

const initRowLink = (): void => {
  on('click', '.row-link', (event, row) => {
    const target = event.target as Element | null;
    if (target?.closest('.not-link')) return;
    const href = row.dataset.href;
    if (href) void visit(href);
  });
};

// Once per visit: these listen on the document.
export const initCommon = (): void => {
  initLoadingButton();
  initConfirmButton();
  initAskBox();
  initRowLink();
};

// For every page.
export const initCommonPage = (): void => {
  initTime();
  initAnnouncement();
};

export const clearNotifications = (): void => {
  const box = document.getElementById('notifications');
  if (box) box.innerHTML = '';
};

export const showNotification = (
  message: string,
  category = 'warning',
): void => {
  clearNotifications();
  const box = document.getElementById('notifications');
  if (!message || !box) return;
  box.insertAdjacentHTML(
    'beforeend',
    `<div class="alert alert-dismissable alert-${category}"><button type="button" class="close" data-dismiss="alert" aria-hidden="true">&times;</button>${message}</div>`,
  );
};
