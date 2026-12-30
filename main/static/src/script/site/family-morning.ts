// The good morning of the small ones (macro/family_morning.html). One tap on the bell, the
// phone asks once, and from then on it rings every day at ten (family_morning.py). The page
// says which phones ring for whoever is looking, and only the browser knows which one this
// is. In their room the bell is there to be turned off again.
//
// data-state is what the bell says: off, ios (outside the app of an iPhone nothing rings),
// denied, on, and done right after the tap. It stays hidden where nothing ever rings.
//
// The keeper of the house can have the next one ring here too, right away. That leaves
// nothing behind: a phone that rang for nothing else before doesn't after it.
import {all} from '../common/dom';
import {pageSignal} from '../common/page';
import {savedNote} from '../common/saved';
import {chime, fly, middle} from './family-toys';
import {calm} from './my-runs';
import {drop, inTheWay, subscribe, subscription, tell} from './push';

const BITS = '☀️ 🔔 ⭐ 💛 🎈 ✨'.split(' ');
const ARRIVES_MS = 20000; // the push service takes a second or two

/** What the server calls a phone (push.subscription_id). */
const idOf = async (sub: PushSubscription): Promise<string> => {
  const text = new TextEncoder().encode(sub.endpoint);
  const hash = await crypto.subtle.digest('SHA-256', text);
  return Array.from(new Uint8Array(hash), (byte) =>
    byte.toString(16).padStart(2, '0'),
  ).join('');
};

const initBell = (bell: HTMLElement): void => {
  const signal = pageSignal();
  const say = savedNote(bell);
  const {morning: url = '', key = '', failed = ''} = bell.dataset;
  const buttons = all<HTMLButtonElement>('button', bell);

  const show = (state: string): void => {
    bell.dataset.state = state;
    bell.hidden = false;
  };
  const busy = (is: boolean): void => {
    for (const button of buttons) button.disabled = is;
  };

  const look = async (): Promise<void> => {
    const way = inTheWay();
    if (way === null) return;
    if (way) {
      show(way);
      return;
    }
    const sub = await subscription();
    const phones = (bell.dataset.phones || '').split(' ');
    const rings = sub && phones.includes(await idOf(sub));
    if (!signal.aborted) show(rings ? 'on' : 'off');
  };

  const turnOn = async (): Promise<void> => {
    busy(true);
    try {
      const sub = await subscribe(key);
      await tell(url, {on: true, subscription: sub.toJSON()});
      bell.dataset.phones += ` ${await idOf(sub)}`;
      if (signal.aborted) return;
      show('done');
      void chime('C5 E5 G5 C6', 0.13);
      const who = bell.querySelector('.morning-who');
      if (who && !calm()) fly([...BITS, ...BITS], ...middle(who), 160);
    } catch {
      if (signal.aborted) return;
      // They may have said no just now.
      if (inTheWay()) show('denied');
      else if (window.Notification.permission === 'granted') say(failed, true);
    } finally {
      busy(false);
    }
  };

  const turnOff = async (): Promise<void> => {
    busy(true);
    try {
      await drop(url);
      if (!signal.aborted) show('off');
    } catch {
      if (!signal.aborted) say(failed, true);
    } finally {
      busy(false);
    }
  };

  bell
    .querySelector('[data-morning-on]')
    ?.addEventListener('click', () => void turnOn());
  bell
    .querySelector('[data-morning-off]')
    ?.addEventListener('click', () => void turnOff());
  // Allowed or not in the settings of the phone meanwhile.
  document.addEventListener(
    'visibilitychange',
    () => {
      const asked = ['denied', 'ios'].includes(bell.dataset.state || '');
      if (asked && document.visibilityState === 'visible') void look();
    },
    {signal},
  );
  look().catch(() => {});
};

/** The next morning of one of them, on the phone of the keeper. */
const tryOut = async (button: HTMLButtonElement): Promise<void> => {
  const {morningTry: url = '', key = '', person} = button.dataset;
  const before = inTheWay() === '' ? await subscription() : null;
  const sub = before || (await subscribe(key));
  const arrived = new Promise((resolve) => {
    navigator.serviceWorker.addEventListener('message', resolve, {once: true});
    window.setTimeout(resolve, ARRIVES_MS);
  });
  const {rang} = await tell(url, {
    subscription: sub.toJSON(),
    person: Number(person),
  });
  if (!before) void arrived.then(() => sub.unsubscribe());
  if (!rang) throw new Error('not rung');
};

export const initFamilyMorning = (): void => {
  for (const bell of all('[data-morning]')) initBell(bell);

  const panel = document.querySelector<HTMLElement>('.family-mornings');
  if (!panel) return;
  const say = savedNote(panel);
  const signal = pageSignal();
  for (const button of all<HTMLButtonElement>('[data-morning-try]', panel)) {
    button.addEventListener('click', async () => {
      button.disabled = true;
      try {
        await tryOut(button);
      } catch {
        if (!signal.aborted) say(panel.dataset.failed || '', true);
      } finally {
        button.disabled = false;
      }
    });
  }
};
