// The lobby (control/lobby.py), and the same room on a special night (control/lounge.py). Under
// the room is what is tapped in it and who is there, that asks for itself every now and then. On
// the night there is also the champagne, that pours in everybody's room when somebody opens it,
// and the fireworks in the window at midnight. On the page of the night: its list, that asks for
// itself and changes only itself, so whatever plays there isn't touched.
import {all} from '../common/dom';
import {morph} from '../common/morph';
import {every, later, pageSignal} from '../common/page';
import {ask} from './live-part';

const EVERY = 20_000; // between two looks at who came
const OPEN = 2800; // how long the bottle takes, in lounge.css
const FIREWORKS = 20 * 60_000; // after midnight

const parse = (html: string): Element | null =>
  new DOMParser().parseFromString(html, 'text/html').body;

/** The list and the page never change under somebody who writes in them. */
const isBusy = (root: Element): boolean => {
  const field = document.activeElement;
  return (
    field instanceof HTMLInputElement &&
    root.contains(field) &&
    field.value !== ''
  );
};

// A cork, made here: a short thump, and then the bubbles. A tap comes before it, so
// every phone plays it, unless it is on silent.
let speaker: AudioContext | null = null;
const pop = (): void => {
  try {
    speaker ??= new AudioContext();
    void speaker.resume();
    const now = speaker.currentTime;
    const thump = speaker.createOscillator();
    const loud = speaker.createGain();
    thump.frequency.setValueAtTime(620, now);
    thump.frequency.exponentialRampToValueAtTime(90, now + 0.09);
    loud.gain.setValueAtTime(0.5, now);
    loud.gain.exponentialRampToValueAtTime(0.001, now + 0.13);
    thump.connect(loud).connect(speaker.destination);
    thump.start(now);
    thump.stop(now + 0.14);

    const length = speaker.sampleRate * 1.6;
    const hiss = speaker.createBuffer(1, length, speaker.sampleRate);
    const drops = hiss.getChannelData(0);
    for (let n = 0; n < length; n++) {
      drops[n] = (Math.random() * 2 - 1) * (1 - n / length) ** 2;
    }
    const bubbles = speaker.createBufferSource();
    const high = speaker.createBiquadFilter();
    const soft = speaker.createGain();
    high.type = 'highpass';
    high.frequency.value = 5200;
    soft.gain.value = 0.09;
    bubbles.buffer = hiss;
    bubbles.connect(high).connect(soft).connect(speaker.destination);
    bubbles.start(now + 0.07);
  } catch {
    // No sound here: the cork flies all the same.
  }
};

/** Asks for the news while somebody looks, and at once when they are back. */
const follow = (send: () => Promise<void>): void => {
  const look = (): void => {
    if (!document.hidden) void send();
  };
  every(look, EVERY);
  document.addEventListener('visibilitychange', look, {signal: pageSignal()});
};

const initRoom = (root: HTMLElement): void => {
  const url = root.dataset.lounge || '';
  const part = root.querySelector<HTMLElement>('[data-lounge-part]');
  const bottle = root.querySelector<SVGElement>('[data-lounge-pop]');
  if (!part) return;
  let taps = 0;

  const put = (html: string): void => {
    const fresh = parse(html);
    if (!fresh) return;
    const next = part.cloneNode(false) as HTMLElement;
    next.append(...fresh.childNodes);
    morph(part, next);
  };
  // mustArrive: without a signal the page loads again, and the browser says it. The cork
  // has flown anyway, so nobody misses a toast that wasn't counted.
  const send = async (
    body?: FormData,
    mustArrive = Boolean(body),
  ): Promise<void> => {
    if (body) taps++;
    const mine = taps;
    const answer = await ask(url, body);
    if (answer?.status !== 200) {
      if (mustArrive) location.reload();
      return;
    }
    // Something was tapped in the meantime, so this is old by now.
    if (mine !== taps || (!body && isBusy(part))) return;
    const before = toasts();
    put(answer.html);
    if (!body && toasts() > before) pour(); // somebody else did, in their own room
  };

  const toasts = (): number =>
    Number(part.querySelector('[data-lounge-count]')?.textContent || 0);
  const pour = (): boolean => {
    if (root.classList.contains('is-open')) return false;
    root.classList.add('is-open');
    later(() => root.classList.remove('is-open'), OPEN);
    return true;
  };
  const open = (): void => {
    if (!pour()) return;
    pop();
    const form = part.querySelector<HTMLFormElement>('[data-lounge-toast]');
    const button = form?.querySelector('button');
    if (!form || !button || button.disabled) return;
    const body = new FormData(form);
    body.set('do', 'toast');
    void send(body, false);
  };
  bottle?.addEventListener('click', open);
  bottle?.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter' && event.key !== ' ') return;
    event.preventDefault();
    open();
  });
  part.addEventListener('submit', (event) => {
    const form = event.target as HTMLFormElement;
    event.preventDefault();
    if (form.matches('[data-lounge-toast]')) {
      open();
      return;
    }
    void send(new FormData(form, event.submitter));
  });

  const midnight = Number(root.dataset.midnight);
  const look = (): void => {
    const since = Date.now() - midnight;
    root.classList.toggle('is-new-year', since >= 0 && since < FIREWORKS);
  };
  look();
  every(look, 1000);
  follow(send);
};

const initBox = (box: HTMLElement): void => {
  const send = async (body?: FormData): Promise<void> => {
    const answer = await ask(box.dataset.loungeBox || '', body);
    if (answer?.status !== 200) {
      if (body) location.reload();
      return;
    }
    if (!body && isBusy(box)) return;
    const fresh = parse(answer.html)?.querySelector('[data-lounge-box]');
    if (!fresh) return;
    const field = box.querySelector<HTMLInputElement>('[name="name"]');
    const wasIn = field !== null && document.activeElement === field;
    morph(box, fresh);
    // The next name goes in the same box.
    if (field && body?.has('name')) {
      field.value = '';
      if (wasIn) field.focus();
    }
  };
  box.addEventListener('submit', (event) => {
    event.preventDefault();
    const form = event.target as HTMLFormElement;
    void send(new FormData(form, event.submitter));
  });
  box.addEventListener('click', async (event) => {
    const button = (event.target as Element).closest<HTMLElement>(
      '[data-lounge-copy]',
    );
    if (!button) return;
    try {
      await navigator.clipboard.writeText(button.dataset.loungeCopy || '');
      const label = button.querySelector('span:last-child');
      if (label) label.textContent = button.dataset.done || '';
    } catch {
      // No clipboard here: WhatsApp and the code are next to it.
    }
  });
  follow(send);
};

export const initLounge = (): void => {
  const root = document.querySelector<HTMLElement>('[data-lounge]');
  if (root) initRoom(root);
  all('[data-lounge-box]').forEach(initBox);
};
