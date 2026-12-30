// Phone notifications (push.py) for this device: the bell in the header, on
// every page until they are on, and the box with the switch on /profile/ and the Admin home.
// - Android and computers: one tap, the browser asks, done.
// - iPhone/iPad: only once the site is on the Home Screen (iOS 16.4+), so outside
//   the app the box says how and the bell opens /app/.
// - Turning them on saves this device (POST /app/push/) and the server sends a first
//   notification right away; turning them off deletes this device only.
// - The bell only turns them on: it swings once to say so and leaves the header.
//   Turning them off is in the box.
// - A notification that arrives while the site is open (sw.js) makes the "pock" of
//   a tennis ball where the browser allows sound (pock.ts).
// The states (data-state): ios, denied, off, on; .busy while it works. Not
// supported: no box and no bell.
import {pock, wakeSound} from './pock';

type State = 'ios' | 'denied' | 'off' | 'on';

const RING_MS = 1200;

// What this device was last found to be, so that the bell is right at once on
// every page htmx swaps in.
let state: State | null = null;
let busy = false;
// The bell has just turned them on and is still swinging.
let ringing = false;
// The device is saved again once per visit, so that "on" is true on the server too.
let kept = false;
// It rings for something else of theirs, and not for this. The browser remembers it by itself:
// the server forgets a device once the match that it rang for is over (tv_follows.py), and it
// mustn't be taken for one that rings for the club then.
const ELSEWHERE = 'push-elsewhere'; // in localStorage
let elsewhere = false;
try {
  elsewhere = localStorage.getItem(ELSEWHERE) !== null;
} catch {
  // Private mode: nothing rings there.
}
const keepElsewhere = (is: boolean): void => {
  elsewhere = is;
  try {
    if (is) localStorage.setItem(ELSEWHERE, '1');
    else localStorage.removeItem(ELSEWHERE);
  } catch {
    // The same.
  }
};

// They have said yes in this page. Safari 27 can go on reading "denied" in it after that.
let saidYes = false;

const nav = window.navigator;

// Who else shows how it stands on this device: the last step in the app (app-guide.ts).
type Show = (now: State, busy: boolean) => void;
const others: Show[] = [];
export const onPush = (show: Show): void => {
  others.push(show);
};

const parts = (): HTMLElement[] =>
  ['push', 'push-bell']
    .map((id) => document.getElementById(id))
    .filter((part) => part !== null);

const paint = (): void => {
  if (!state) return;
  for (const part of parts()) {
    const arriving = part.hidden && window.location.hash === `#${part.id}`;
    part.dataset.state = state;
    if (part.id === 'push') part.hidden = false;
    // The page couldn't open at #push while the box was still hidden.
    if (arriving && window.scrollY === 0) part.scrollIntoView();
    part.classList.toggle('busy', busy);
    const button = part.querySelector<HTMLButtonElement>('[data-push-toggle]');
    if (button) button.disabled = busy;
  }
  for (const show of others) show(state, busy);
  const bell = document.getElementById('push-bell');
  if (!bell) return;
  const label = bell.getAttribute(`data-label-${state}`) || '';
  bell.title = label;
  bell.setAttribute('aria-label', label);
  bell.hidden = state === 'on' && !ringing;
  if (state === 'ios') bell.setAttribute('href', '/app/');
};

const set = (next: State): void => {
  state = next;
  busy = false;
  paint();
};

/** They are on: the bell says so and goes. */
const ringOut = (): void => {
  ringing = true;
  set('on');
  document.getElementById('push-bell')?.classList.add('ringing');
  window.setTimeout(() => {
    ringing = false;
    document.getElementById('push-bell')?.classList.remove('ringing');
    paint();
  }, RING_MS);
  pock();
};

const serverKey = (raw: string) =>
  Uint8Array.from(
    window.atob(
      raw.replace(/-/g, '+').replace(/_/g, '/') +
        '='.repeat((4 - (raw.length % 4)) % 4),
    ),
    (c) => c.charCodeAt(0),
  );

/** on: whether this device rings for what was asked. keeps: whether it still does for
 *  something else. rang: whether it does right now. follows and club: see tv-bells.ts. */
type Answer = {
  on?: boolean;
  keeps?: boolean;
  rang?: boolean;
  follows?: string[];
  club?: boolean;
};

/** Tells the server about this device, or something else. A signed-out session answers with
 *  the sign-in page. */
export const tell = <T = Answer>(url: string, body: object): Promise<T> =>
  window
    .fetch(url, {
      method: 'POST',
      credentials: 'same-origin',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(body),
    })
    .then((response) => {
      if (!response.ok || response.redirected) {
        throw new Error(String(response.status));
      }
      return response.json();
    });

const save = (body: object): Promise<Answer> => tell('/app/push/', body);

const registration = () =>
  nav.serviceWorker
    .register('/sw.js', {scope: '/'})
    .then(() => nav.serviceWorker.ready);

/** What is in the way of notifications here: an iPhone outside the app, or a no in the
 *  settings. '' when nothing is, and null where they never come. */
export const inTheWay = (): 'ios' | 'denied' | '' | null => {
  const isIOS =
    /iphone|ipad|ipod/i.test(nav.userAgent) ||
    (nav.platform === 'MacIntel' && nav.maxTouchPoints > 1);
  const standalone =
    window.matchMedia('(display-mode: standalone)').matches ||
    nav.standalone === true;
  const supported =
    'serviceWorker' in nav &&
    'PushManager' in window &&
    'Notification' in window;
  if (!supported) return isIOS && !standalone ? 'ios' : null;
  return window.Notification.permission === 'denied' && !saidYes
    ? 'denied'
    : '';
};

/** What the browser has given to this device, if it rings for anything. */
export const subscription = (): Promise<PushSubscription | null> =>
  registration().then((reg) => reg.pushManager.getSubscription());

/** Asks for one. In the tap itself: Safari doesn't ask at any other time. The message of the
 *  error is their answer, when that isn't a yes. */
export const subscribe = (key: string): Promise<PushSubscription> =>
  window.Notification.requestPermission()
    .then((permission) => {
      saidYes = permission === 'granted';
      if (!saidYes) throw new Error(permission);
      return registration();
    })
    .then(async (reg) => {
      // A new one is for something else, until turnOn() says that it is for this.
      if (!(await reg.pushManager.getSubscription())) keepElsewhere(true);
      return reg.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey: serverKey(key),
      });
    });

/** The server knows of nothing that this device rings for. The browser lets go of it, unless it
 *  is one of the club's that only got lost there. */
export const letGo = async (sub: PushSubscription): Promise<void> => {
  if (elsewhere) await sub.unsubscribe();
};

/** Turns off what that address turned on. The browser lets go of the device only when it
 *  rings for nothing else. */
export const drop = async (url: string): Promise<boolean> => {
  const sub = await subscription();
  if (!sub) return false;
  const {keeps} = await tell(url, {on: false, endpoint: sub.endpoint});
  if (!keeps) await sub.unsubscribe();
  return Boolean(keeps);
};

const look = (): void => {
  const way = inTheWay();
  if (way === null) return;
  if (way) {
    set(way);
    return;
  }
  subscription()
    .then((sub) => {
      if (busy) return;
      if (sub && !kept && !elsewhere) {
        kept = true;
        save({on: true, subscription: sub.toJSON(), quiet: true})
          .then(({on}) => {
            elsewhere = !on;
            if (elsewhere && !busy) set('off');
          })
          .catch(() => {
            kept = false;
          });
      }
      set(sub && !elsewhere ? 'on' : 'off');
    })
    .catch(() => {
      if (!busy) set('off');
    });
};

const turnOn = (key: string): void => {
  wakeSound();
  busy = true;
  paint();
  subscribe(key)
    .then((sub) => save({on: true, subscription: sub.toJSON()}))
    .then(() => {
      kept = true;
      keepElsewhere(false);
      ringOut();
    })
    // What they answered, and not Notification.permission: Safari 27 can go on reading
    // "denied" in the page where they have just said yes.
    .catch((error: Error) =>
      set(error.message === 'denied' ? 'denied' : 'off'),
    );
};

const turnOff = (): void => {
  busy = true;
  paint();
  drop('/app/push/')
    .then((keeps) => {
      keepElsewhere(keeps);
      set('off');
    })
    .catch(() => set('on'));
};

/** Once per visit. */
export const initPushOnce = (): void => {
  // Allowed or blocked in the browser's settings meanwhile.
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible' && !busy && parts().length)
      look();
  });
  nav.serviceWorker?.addEventListener('message', (event) => {
    if (event.data === 'push' && parts().length) pock();
  });
};

export const initPush = (): void => {
  if (!parts().length) return;
  paint();
  if (!state) look();

  const box = document.getElementById('push');
  box?.querySelector('[data-push-toggle]')?.addEventListener('click', () => {
    if (state === 'on') turnOff();
    else turnOn(box.dataset.key || '');
  });

  const bell = document.getElementById('push-bell');
  bell?.addEventListener(
    'click',
    (event) => {
      if (!busy && state !== 'off') return; // a link: to the box, or to /app/
      event.preventDefault();
      event.stopImmediatePropagation(); // before htmx follows the link
      if (!busy) turnOn(bell.dataset.key || '');
    },
    true,
  );
};

/** Turns them on from another button than the bell. In the tap itself. */
export const pushOn = (): void => {
  const key = document.getElementById('push-bell')?.dataset.key;
  if (key && !busy) turnOn(key);
};
