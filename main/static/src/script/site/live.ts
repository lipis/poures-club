// Live matches (control/live.py): the broadcast, and the chair where the score is
// kept.
//
// Both pages ask /live/<ref>/live/?tag=... every few seconds. 204 means nothing has
// changed; anything else is the live part again, and morph() makes the page look like
// it. In between the clocks run here. A tap posts its button with fetch and gets the
// live part of the chair back. Taps go one after the other, each saying which score it
// saw, so that two phones never count the same point; with no signal the page says so
// and sends the tap again by itself, with the same mark, so it counts once.
import {all} from '../common/dom';
import {morph, parse} from '../common/morph';
import {visit} from '../common/nav';
import {every, later, pageSignal} from '../common/page';
import {send} from '../common/send';
import {applaud, hush, say, wakeHands} from './live-sound';
import {Stage} from './live-stage';
import {wakeSound} from './pock';

const EVERY = 3000;
const PATIENCE = 8000; // for one answer
const TAP_PATIENCE = 12_000;
const AGAIN = 2000; // before a lost tap is sent again
// Points can come as fast as somebody taps them, to catch up with the match. For the
// rest, the same button again within this is a slip of the finger.
const COUNTS = /^(point|game|ace|fault|undo)/;
const TWICE = 700;
const HOLD = 900; // the two halves don't change places under a finger that taps
const SCREEN = 9000; // how long each of the changing screens stays
const FIRST_SCREEN = 5000; // after they have walked to their benches
const VIEW = 2500; // of looking, and it counts as a view
const LAST_SECONDS = 10;
const QUIET = 'Quiet, please.';

interface Answer {
  status: number;
  html: string;
}

/** null when there is no signal. */
const ask = async (url: string, body?: FormData): Promise<Answer | null> => {
  const stop = new AbortController();
  const patience = window.setTimeout(
    () => stop.abort(),
    body ? TAP_PATIENCE : PATIENCE,
  );
  try {
    const response = await fetch(url, {
      method: body ? 'POST' : 'GET',
      body,
      credentials: 'same-origin',
      headers: {'X-Live': '1'},
      signal: AbortSignal.any?.([stop.signal, pageSignal()]) ?? stop.signal,
    });
    return {status: response.status, html: await response.text()};
  } catch {
    return null;
  } finally {
    window.clearTimeout(patience);
  }
};

const two = (value: number): string => String(value).padStart(2, '0');

const clockText = (seconds: number): string => {
  const hours = Math.floor(seconds / 3600);
  const rest = `${two(Math.floor(seconds / 60) % 60)}:${two(seconds % 60)}`;
  return hours ? `${hours}:${rest}` : rest;
};

const countText = (seconds: number): string =>
  `${Math.floor(seconds / 60)}:${two(seconds % 60)}`;

const write = (element: Element, text: string): void => {
  if (element.textContent !== text) element.textContent = text;
};

/** The live part of either page: its clocks, and the news from the server. */
class LivePart {
  readonly root: HTMLElement;
  part: HTMLElement;
  private offset = 0; // the server's clock minus this one's, in seconds
  private readonly timesUp = new Set<string>();

  constructor(root: HTMLElement) {
    this.root = root;
    this.part = root.querySelector<HTMLElement>('[data-tag]') as HTMLElement;
    this.setClock();
  }

  setClock(): void {
    this.offset = Number(this.part.dataset.now) - Date.now() / 1000;
  }

  now(): number {
    return Date.now() / 1000 + this.offset;
  }

  /** Every clock of the page. Returns true when a break has just run out. */
  tick(): boolean {
    let isTime = false;
    for (const clock of all('[data-since]', this.part)) {
      const since = Number(clock.dataset.since);
      write(clock, clockText(Math.max(0, Math.floor(this.now() - since))));
    }
    for (const clock of all('[data-until]', this.part)) {
      const until = clock.dataset.until || '';
      const left = Math.ceil(Number(until) - this.now());
      const isServe = clock.dataset.serve !== undefined;
      const length = Number(clock.dataset.length) || 25;
      // The clock of the serve waits for the end of a break, and goes away a little
      // after its own.
      clock.hidden = isServe && (left > length || left < -4);
      write(
        clock,
        isServe ? String(Math.max(0, left)) : countText(Math.max(0, left)),
      );
      clock.classList.toggle('is-last', left <= (isServe ? 5 : LAST_SECONDS));
      clock.classList.toggle('is-out', left <= 0);
      clock.style.setProperty(
        '--left',
        String(Math.min(1, Math.max(0, left / length))),
      );
      if (!isServe && left <= 0 && !this.timesUp.has(until)) {
        this.timesUp.add(until);
        isTime = left > -2; // not for a break that was over before the page opened
      }
    }
    return isTime;
  }

  replace(fresh: HTMLElement): void {
    morph(this.part, fresh);
    this.setClock();
    this.tick();
  }
}

/** Keeps the screen on for as long as the page is open. */
const stayAwake = (): void => {
  const lock = async (): Promise<void> => {
    try {
      await navigator.wakeLock?.request('screen');
    } catch {
      // Not allowed now (battery saver, hidden tab): the screen may sleep.
    }
  };
  void lock();
  document.addEventListener(
    'visibilitychange',
    () => {
      if (!document.hidden) void lock();
    },
    {signal: pageSignal()},
  );
};

const initWatch = (root: HTMLElement): void => {
  const live = new LivePart(root);
  const stage = new Stage(root);
  // For a browser that keeps no cookies, and so never shows its ticket again.
  const visitor = Math.random().toString(36).slice(2, 12);
  let isCounted = false;
  let isAsking = false;
  let isLoud = false;

  // The changing screens of a break, and then the court again.
  let screen = -1;
  let turnAt = 0;
  const showScreen = (): void => {
    all('.ls', live.part).forEach((element, index) => {
      element.classList.toggle('is-on', index === screen);
    });
  };
  const turn = (): void => {
    const state =
      live.part.querySelector<HTMLElement>('.live-screen')?.dataset.state;
    const count = all('.ls', live.part).length;
    if (state === 'play' || !count) {
      screen = -1;
      turnAt = Date.now() + FIRST_SCREEN;
    } else if (Date.now() >= turnAt) {
      screen = screen + 1 >= count ? -1 : screen + 1;
      turnAt = Date.now() + SCREEN;
    }
    showScreen();
  };

  const news = async (html: string): Promise<void> => {
    const fresh = parse(html);
    if (!fresh) return;
    const before = Number(live.part.dataset.number);
    const after = Number(fresh.dataset.number);
    const {event, side, ace, double, rally, over} = fresh.dataset;
    const isPoint =
      ['point', 'game', 'set', 'match'].includes(event || '') && side !== '';
    if (after > before && isPoint && rally === undefined) {
      await stage.finish({
        side: Number(side),
        ace: ace !== undefined,
        double: double !== undefined,
      });
    } else if (after !== before && rally === undefined) stage.stop();
    live.replace(fresh);
    showScreen();
    stage.rest();
    if (rally !== undefined) stage.play();
    if (after === before || !isLoud || rally !== undefined) return;
    if (after < before) say(`Correction. ${fresh.dataset.spoken}`);
    else say(fresh.dataset.spoken || '');
    if (after > before && isPoint) {
      applaud(
        over !== undefined || event === 'match'
          ? 0.6
          : event === 'point'
            ? 0.14
            : 0.32,
      );
    }
  };

  const poll = async (): Promise<void> => {
    if (isAsking || document.hidden) return;
    if (live.part.dataset.over !== undefined) return;
    isAsking = true;
    const {tag = ''} = live.part.dataset;
    const who = isCounted ? `&v=${visitor}` : '';
    const answer = await ask(
      `${root.dataset.part}?tag=${encodeURIComponent(tag)}${who}`,
    );
    root.classList.toggle('is-lost', !answer);
    if (answer?.status === 200) await news(answer.html);
    isAsking = false;
  };

  // The view counts once somebody has really looked, and brings a fan's ticket.
  let seconds = 0;
  const lookId = window.setInterval(async () => {
    if (document.hidden) return;
    seconds += 500;
    if (seconds < VIEW) return;
    window.clearInterval(lookId);
    const body = new FormData();
    const token = root.querySelector<HTMLInputElement>('#live-csrf')?.value;
    body.set('csrf_token', token || '');
    const answer = await ask(root.dataset.watch || '', body);
    isCounted = true;
    const slot = root.querySelector('[data-live-ticket]');
    if (answer?.status === 200 && slot) {
      const isNew = !slot.childElementCount;
      slot.innerHTML = answer.html;
      slot.firstElementChild?.classList.toggle('is-new', isNew);
    }
    void poll();
  }, 500);
  pageSignal().addEventListener('abort', () => {
    window.clearInterval(lookId);
    hush();
  });

  const dialog = document.querySelector<HTMLDialogElement>('#live-share');
  const setSound = (button: HTMLElement): void => {
    isLoud = !isLoud;
    stage.sound = isLoud;
    button.setAttribute('aria-pressed', String(isLoud));
    const icon = button.querySelector('.bi');
    icon?.classList.toggle('bi-volume-mute-fill', !isLoud);
    icon?.classList.toggle('bi-volume-up-fill', isLoud);
    if (!isLoud) {
      hush();
      return;
    }
    wakeSound();
    wakeHands();
    say(QUIET);
  };
  const setFull = async (): Promise<void> => {
    const board = live.part.querySelector<HTMLElement>('.live-screen');
    if (!board) return;
    if (document.fullscreenElement) await document.exitFullscreen();
    else if (board.requestFullscreen) await board.requestFullscreen();
    // An iPhone gives the whole screen only to films: the page makes room itself.
    else document.documentElement.classList.toggle('live-cinema');
  };
  document.addEventListener(
    'fullscreenchange',
    () => {
      const isFull = Boolean(document.fullscreenElement);
      document.documentElement.classList.toggle('live-cinema', isFull);
    },
    {signal: pageSignal()},
  );
  document.addEventListener(
    'click',
    (event) => {
      const target = event.target as Element;
      const button = target.closest<HTMLElement>('button, .live-code');
      if (target === dialog || button?.matches('[data-live-close]')) {
        dialog?.close();
      } else if (button?.matches('[data-live-share], .live-code')) {
        if (!document.fullscreenElement) dialog?.showModal();
      } else if (button?.matches('[data-live-full]')) void setFull();
      else if (button?.matches('[data-live-sound]')) setSound(button);
      else if (button?.matches('[data-live-send]')) {
        void send(button, button.dataset.liveSend || '', button.dataset.text);
      }
    },
    {signal: pageSignal()},
  );
  pageSignal().addEventListener('abort', () =>
    document.documentElement.classList.remove('live-cinema'),
  );

  initChances(root);
  turnAt = Date.now() + FIRST_SCREEN;
  live.tick();
  stage.rest();
  if (live.part.dataset.rally !== undefined) stage.play();
  stayAwake();
  every(() => {
    if (live.tick() && isLoud) say('Time.');
    turn();
  }, 250);
  every(() => void poll(), EVERY);
  document.addEventListener('visibilitychange', () => void poll(), {
    signal: pageSignal(),
  });
};

/** The chart of the chances says what the score was wherever somebody points. */
const initChances = (root: HTMLElement): void => {
  const show = (plot: HTMLElement, at: number): void => {
    const figure = plot.closest<HTMLElement>('.lc');
    const steps: [number, string][] = JSON.parse(figure?.dataset.steps || '[]');
    const step = Math.min(steps.length - 1, Math.max(0, at));
    const cross = plot.querySelector<HTMLElement>('.lc-cross');
    const tip = plot.querySelector<HTMLElement>('.lc-tip');
    if (!cross || !tip || !steps[step]) return;
    const [chance, score] = steps[step];
    const names = all('figcaption span', figure ?? plot).map(
      (name) => name.childNodes[1]?.textContent?.trim() ?? '',
    );
    const value = document.createElement('strong');
    value.textContent = `${names[0]} ${chance}% · ${names[1]} ${100 - chance}%`;
    const when = document.createElement('span');
    when.textContent = score;
    tip.replaceChildren(value, when);
    const left = (100 * step) / (steps.length - 1);
    cross.hidden = tip.hidden = false;
    cross.style.left = `${left}%`;
    const half = (50 * tip.offsetWidth) / plot.offsetWidth;
    tip.style.left = `${Math.min(100 - half, Math.max(half, left))}%`;
    plot.dataset.at = String(step);
  };
  const hide = (plot: Element): void => {
    for (const element of all('.lc-cross, .lc-tip', plot))
      element.hidden = true;
  };
  const plotOf = (event: Event): HTMLElement | null =>
    (event.target as Element).closest('.lc-plot');
  const point = (event: PointerEvent): void => {
    const plot = plotOf(event);
    for (const other of all('.lc-plot', root)) if (other !== plot) hide(other);
    if (!plot) return;
    const box = plot.getBoundingClientRect();
    const steps = JSON.parse(
      plot.closest<HTMLElement>('.lc')?.dataset.steps || '[]',
    );
    const part = (event.clientX - box.left) / box.width;
    show(plot, Math.round(part * (steps.length - 1)));
  };
  root.addEventListener('pointermove', point);
  root.addEventListener('pointerdown', point);
  root.addEventListener('keydown', (event) => {
    const plot = plotOf(event);
    const by = {ArrowLeft: -1, ArrowRight: 1}[event.key];
    if (!plot || !by) return;
    event.preventDefault();
    show(plot, Number(plot.dataset.at || 0) + by);
  });
  root.addEventListener('focusout', (event) => {
    const plot = plotOf(event);
    if (plot) hide(plot);
  });
};

const initChair = (root: HTMLElement): void => {
  const live = new LivePart(root);
  let queue = Promise.resolve();
  const waiting: string[] = []; // the taps that haven't been answered yet
  let isAsking = false;
  let last = {value: '', at: 0};
  let countedAt = 0; // when a point or a game was last tapped
  let turnId = 0;

  /** How many taps of a button are still on their way: '+2' on the button itself. */
  const showWaiting = (): void => {
    for (const button of all('.pad-side', live.part)) {
      const value = button.getAttribute('value');
      const count = waiting.filter((one) => one === value).length;
      if (count > 1) button.dataset.more = `+${count}`;
      else delete button.dataset.more;
    }
  };

  /** When they change ends, so do their halves, but not under a finger that taps. */
  const turnEnds = (): void => {
    window.clearTimeout(turnId);
    const {left} = live.part.dataset;
    const halves = all('.pad-side', live.part);
    const atOf = (half: Element): string =>
      half.id === `pad-${left}` ? 'left' : 'right';
    if (halves.every((half) => half.dataset.at === atOf(half))) return;
    const wait = countedAt + HOLD - Date.now();
    if (waiting.length > 1 || wait > 0) {
      turnId = window.setTimeout(turnEnds, Math.max(100, wait));
      return;
    }
    const turn = (): void => {
      for (const half of halves) half.dataset.at = atOf(half);
    };
    if (document.startViewTransition) document.startViewTransition(turn);
    else turn();
  };

  const show = (html: string): void => {
    const fresh = parse(html);
    if (!fresh) return;
    const before = Number(live.part.dataset.number);
    for (const half of all('.pad-side', live.part)) {
      const again = fresh.querySelector<HTMLElement>(`#${half.id}`);
      if (again) again.dataset.at = half.dataset.at;
    }
    live.replace(fresh);
    turnEnds();
    const after = Number(fresh.dataset.number);
    if (after === before || waiting.length > 1 || !isLoud()) return;
    const {spoken = ''} = fresh.dataset;
    say(after < before ? `Correction. ${spoken}` : spoken);
  };

  // Whose voice it is: the phone's own while nobody sits in the chair, unless they
  // have said otherwise on this phone.
  const SOUND = 'live-sound';
  const isLoud = (): boolean =>
    (localStorage.getItem(SOUND) ?? live.part.dataset.voice) === 'on';

  /** Something else than the chair came back: it isn't theirs any more (403), or
   * the page is too old. */
  const leave = (status: number): void => {
    const watch = root.querySelector<HTMLAnchorElement>('.pad-top a')?.href;
    if (status === 403 && watch) void visit(watch);
    else window.location.reload();
  };

  const partUrl = (): string => {
    const {tag = ''} = live.part.dataset;
    return `${root.dataset.part}?as=chair&tag=${encodeURIComponent(tag)}`;
  };

  const poll = async (): Promise<void> => {
    if (isAsking || waiting.length || document.hidden) return;
    if (document.querySelector('dialog[open]')) return;
    isAsking = true;
    const answer = await ask(partUrl());
    isAsking = false;
    root.classList.toggle('is-lost', !answer);
    if (waiting.length || !answer) return;
    if (answer.status === 200) show(answer.html);
    else if (answer.status !== 204) leave(answer.status);
  };

  const tap = async (form: HTMLFormElement, value: string): Promise<void> => {
    const mark = Math.random().toString(36).slice(2, 14);
    for (let isLost = false; ; isLost = true) {
      if (pageSignal().aborted) return;
      const body = new FormData(form);
      body.set('do', value);
      body.set('mark', mark);
      if (!isLost) body.set('seen', live.part.dataset.step || '');
      const answer = await ask(form.action, body);
      if (answer && answer.status < 500) {
        root.classList.remove('is-lost');
        if (answer.status === 200) show(answer.html);
        else leave(answer.status);
        return;
      }
      root.classList.add('is-lost');
      await new Promise((resolve) => window.setTimeout(resolve, AGAIN));
    }
  };

  root.addEventListener('submit', (event) => {
    const form = event.target as HTMLFormElement;
    const button = event.submitter as HTMLButtonElement | null;
    if (!button || form.dataset.liveForm === undefined) return;
    event.preventDefault();
    const now = Date.now();
    const {value} = button;
    const isAgain = value === last.value && now - last.at < TWICE;
    if (isAgain && !COUNTS.test(value)) return;
    last = {value, at: now};
    if (COUNTS.test(value)) countedAt = now;
    navigator.vibrate?.(12);
    if (isLoud()) wakeSound();
    button.classList.add('is-tapped');
    later(() => button.classList.remove('is-tapped'), 250);
    button.closest('dialog')?.close();
    waiting.push(value);
    showWaiting();
    queue = queue
      .then(() => tap(form, value))
      .finally(() => {
        waiting.shift();
        showWaiting();
      });
  });

  const openBox = (id: string): void => {
    const box = document.querySelector<HTMLDialogElement>(`#${id}`);
    if (!box || box.open) return;
    // The code of the chair changes whenever somebody stands up.
    const code = box.querySelector<HTMLImageElement>('[data-fresh]');
    if (code) code.src = `${code.dataset.fresh}?at=${Date.now()}`;
    box.showModal();
  };

  // The score by hand: whoever types the games finds who serves after them, at 0–0.
  root.addEventListener('change', (event) => {
    const box = (event.target as Element).closest<HTMLElement>('.pad-fix');
    if (!(event.target as HTMLElement).matches('[data-games]') || !box) return;
    const typed = [
      ...box.querySelectorAll<HTMLSelectElement>('select[data-games]'),
    ];
    const was = typed.flatMap((select) =>
      [...select.options].filter((option) => option.defaultSelected),
    );
    const count = (values: {value: string}[]): number =>
      values.reduce((sum, one) => sum + Number(one.value), 0);
    const servers = [
      ...box.querySelectorAll<HTMLInputElement>('[name=server]'),
    ];
    const first = servers.findIndex((server) => server.defaultChecked);
    const next = (first + count(typed) - count(was)) % 2;
    servers[Math.abs(next)].checked = true;
    for (const points of box.querySelectorAll<HTMLSelectElement>(
      '[data-points]',
    ))
      points.value = '0';
  });

  document.addEventListener(
    'click',
    (event) => {
      const target = event.target as Element;
      const button = target.closest<HTMLElement>('button');
      if (target instanceof HTMLDialogElement) target.close();
      else if (target.closest('.pad .lb')) openBox('pad-fix');
      else if (button?.dataset.liveOpen) {
        button.closest('dialog')?.close();
        openBox(button.dataset.liveOpen);
      } else if (button?.matches('[data-live-close]')) {
        button.closest('dialog')?.close();
      } else if (button?.matches('[data-live-send]')) {
        void send(button, button.dataset.liveSend || '', button.dataset.text);
      } else if (button?.dataset.liveBy) {
        // For this match only, and control/live.py reads it.
        const path = new URL('..', window.location.href).pathname;
        // biome-ignore lint/suspicious/noDocumentCookie: the server reads it
        document.cookie = `live-by=${button.dataset.liveBy}; path=${path}; max-age=86400; samesite=lax`;
        live.part.dataset.tag = '';
        void poll();
      } else if (button?.matches('[data-live-voice]')) {
        const isOn = !isLoud();
        localStorage.setItem(SOUND, isOn ? 'on' : 'off');
        root.classList.toggle('is-loud', isOn);
        if (isOn) say(QUIET);
        else hush();
      }
    },
    {signal: pageSignal()},
  );

  root.classList.toggle('is-loud', isLoud());
  // From a notification: somebody counts for them, and one of the two says yes.
  if (window.location.hash === '#pad-umpire') openBox('pad-umpire');
  live.tick();
  stayAwake();
  every(() => {
    if (!live.tick()) return;
    navigator.vibrate?.([200, 100, 200]);
    if (isLoud()) say('Time.');
  }, 250);
  every(() => void poll(), EVERY);
  document.addEventListener('visibilitychange', () => void poll(), {
    signal: pageSignal(),
  });
  pageSignal().addEventListener('abort', hush);
};

/** Opening a match: two of them play, so a third one takes the place of whoever was
 * picked first, but not of the one who opens it. */
const initPick = (form: HTMLFormElement): void => {
  const me = form.dataset.livePick || '';
  const boxes = [...form.querySelectorAll<HTMLInputElement>('[name=player]')];
  const button = form.querySelector<HTMLButtonElement>('.btn-primary');
  const picked = boxes.filter((box) => box.checked);
  const update = (): void => {
    if (button) button.disabled = picked.length !== 2;
  };
  form.addEventListener('change', (event) => {
    const box = event.target as HTMLInputElement;
    if (box.name !== 'player') return;
    const at = picked.indexOf(box);
    if (at >= 0) picked.splice(at, 1);
    if (box.checked) picked.push(box);
    if (picked.length > 2) {
      const [gone] = picked.splice(picked[0].value === me ? 1 : 0, 1);
      gone.checked = false;
    }
    update();
  });
  update();
};

export const initLive = (): void => {
  const form = document.querySelector<HTMLFormElement>('[data-live-pick]');
  if (form) initPick(form);
  const root = document.querySelector<HTMLElement>('[data-live]');
  if (!root?.querySelector('[data-tag]')) return;
  if (root.dataset.live === 'chair') initChair(root);
  else initWatch(root);
};
