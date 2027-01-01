// Live matches (control/live.py): the broadcast. The page of the chair is in live-chair.ts.
//
// The page asks /live/<ref>/live/?tag=... every few seconds. 204 means nothing has changed, and
// 404 that the match is gone: somebody has deleted it. Anything else is the live part again, and
// morph() makes the page look like it. What has just happened is played on the court first, and
// then the score changes.
//
// Whoever may keep the score has the buttons right under it (live/strip.html), once they ask
// for them. Those change as soon as a tap has counted: they don't wait for the ball. On a
// phone the page of the chair is better for whoever keeps it, and whoever becomes the umpire
// while they watch goes there by themselves. Somebody who only helps goes on watching.
import {keepAwake} from '../common/awake';
import {all} from '../common/dom';
import {parse} from '../common/morph';
import {refresh, visit} from '../common/nav';
import {every, later, pageSignal} from '../common/page';
import {send} from '../common/send';
import {initChair} from './live-chair';
import {Claps} from './live-claps';
import {Director} from './live-director';
import {Pad} from './live-pad';
import {ask, change, LivePart} from './live-part';
import {applaud, clap, wakeHands} from './live-sound';
import {Stage} from './live-stage';
import {findVoices, hush, say} from './live-voice';
import {wakeSound} from './pock';
import {watchChannel} from './tv';
import {paintBells} from './tv-bells';
import {seatOf} from './tv-watching';
import {connect, isOut} from './tv-window';

const EVERY = 3000;
const ON_HOLD = 9000; // when it has closed by itself: they still have their seat in the stand
const VIEW = 2500; // of looking, and it counts as a view
const TIME_IS_UP = 1500; // after a break, before we ask how they stand now
const LINGER = 4 * 60_000; // on the channel, after the last point
const KEEP = 'live-keep'; // sessionStorage: whether the buttons are open, by match
const PHONE = '(max-width: 767px)';

const initWatch = (root: HTMLElement): void => {
  const live = new LivePart(root);
  const stage = new Stage(root);
  // For a browser that keeps no cookies, and so never shows its ticket again.
  const visitor = seatOf();
  let isCounted = false;
  let isAsking = false;
  let askedAt = 0;
  let isGone = false;
  let isLoud = false;
  let wasSilent = false;
  let turn = 0; // the answers so far: a new one takes the place of what is still on its way

  const director = new Director(root, stage, () => live.now());

  // Whoever counts has gone quiet: the stand claps, and so can everybody who watches.
  const claps = new Claps((people) => {
    if (isLoud) clap(people);
    stage.clap(people);
  });
  const listen = (): void => {
    const {isSilent} = live;
    if (root.classList.toggle('is-silent', isSilent) !== wasSilent) {
      wasSilent = isSilent;
      root.querySelector('#live-silent')?.toggleAttribute('hidden', !isSilent);
      // They are back, and everybody is glad.
      if (!isSilent && isLoud) applaud();
    }
    claps.set(isSilent);
  };

  const news = async (html: string): Promise<void> => {
    const fresh = parse(html);
    const strip = root.querySelector('.live-strip');
    const step = Number(fresh?.dataset.step);
    // Asked before the last tap, and answered after it.
    if (!fresh || step < Number(strip?.getAttribute('data-step') ?? 0)) return;
    const {chair} = fresh.dataset;
    if (chair && live.part.dataset.chair === undefined) {
      // Somebody has just put them in it.
      void visit(chair);
      return;
    }
    turn += 1;
    const mine = turn;
    const buttons = fresh.querySelector('.live-strip');
    if (strip && buttons) {
      change(strip, buttons);
      pad.changed();
    }
    const before = Number(live.part.dataset.number);
    const after = Number(fresh.dataset.number);
    const {event, side, over} = fresh.dataset;
    const isPoint =
      ['point', 'game', 'set', 'match'].includes(event || '') && side !== '';
    if (after !== before) director.news();
    // More taps are on their way: the score has to catch up with the match.
    const isBehind = pad.waiting.length > 1;
    if (after > before && isPoint && !isBehind) {
      await stage.finish(Number(side));
      if (mine !== turn) return;
    } else if (after !== before) stage.stop();
    live.replace(fresh);
    paintBells();
    listen();
    director.again();
    stage.rest();
    if (after === before || !isLoud || isBehind) return;
    if (after > before) say(fresh, 'call', 'mash');
    else say(fresh, 'wrong', 'call');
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

  /** The match is gone. Its own page goes to the channel, and the channel to what else there
   * is: with no signal right now, a little later (watchChannel() below). */
  const leave = (): void => {
    if (isGone) return;
    isGone = true;
    if (root.dataset.gone) void visit(root.dataset.gone);
    else void refresh(true);
  };

  const poll = async (isNew = false): Promise<void> => {
    if (isGone || isAsking || pad.isBusy || document.hidden) return;
    const {over, closed} = live.part.dataset;
    if (over !== undefined && !isNew) return;
    const isEarly = Date.now() - askedAt < ON_HOLD - EVERY / 2;
    if (closed !== undefined && isEarly && !isNew) return;
    isAsking = true;
    askedAt = Date.now();
    const url = new URL(root.dataset.part || '', window.location.href);
    url.searchParams.set('tag', isNew ? '' : live.part.dataset.tag || '');
    if (isCounted) url.searchParams.set('v', visitor);
    const answer = await ask(url.href);
    root.classList.toggle('is-lost', !answer);
    if (answer) claps.hear(answer.claps);
    if (answer?.status === 200) await news(answer.html);
    if (answer?.status === 404) leave();
    isAsking = false;
  };

  const pad = new Pad({
    root,
    show: (html) => void news(html),
    leave: (status) => {
      if (status === 404) leave();
      else window.location.reload();
    },
    again: () => void poll(true),
  });

  /** The buttons that keep the score, open or not: as they left them in this tab. */
  const key = `${KEEP}:${root.dataset.part}`;
  const keep = (isOn: boolean): void => {
    root.classList.toggle('is-keeping', isOn);
    sessionStorage.setItem(key, isOn ? 'on' : 'off');
  };
  const kept = sessionStorage.getItem(key);
  if (kept) keep(kept === 'on');
  const toggleKeep = (): void => {
    keep(!root.classList.contains('is-keeping'));
    // The screen makes room for them, and on a small phone that may not be enough.
    root
      .querySelector('.live-strip')
      ?.scrollIntoView({block: 'end', behavior: 'smooth'});
  };

  const token = (): string =>
    root.querySelector<HTMLInputElement>('#live-csrf')?.value ?? '';

  // The view counts once somebody has really looked, and brings a fan's ticket.
  let seconds = 0;
  const lookId = window.setInterval(async () => {
    if (document.hidden) return;
    seconds += 500;
    if (seconds < VIEW) return;
    window.clearInterval(lookId);
    const body = new FormData();
    body.set('csrf_token', token());
    // In the small window they are the same one as on the page that it came out of.
    const answer = root.dataset.watch
      ? await ask(root.dataset.watch, body)
      : null;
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
    say(live.part, 'quiet');
  };
  connect({
    on: () => ({channel: 'tennis'}),
    left: () => {
      const button = root.querySelector<HTMLElement>('[data-live-sound]');
      if (isLoud && button) setSound(button);
    },
  });
  document.addEventListener(
    'click',
    (event) => {
      const target = event.target as Element;
      const button = target.closest<HTMLElement>('button, .live-code, a');
      if (target === dialog || button?.matches('[data-live-close]')) {
        dialog?.close();
      } else if (button?.matches('[data-live-keep]')) {
        const isPage = !(button.getAttribute('href') ?? '#').startsWith('#');
        if (isPage && window.matchMedia(PHONE).matches) return;
        event.preventDefault();
        toggleKeep();
      } else if (button?.matches('[data-live-write]')) {
        // Nobody has counted for a while, and they know how it stands.
        keep(true);
        pad.open('pad-fix');
      } else if (button?.matches('[data-live-share], .live-code')) {
        dialog?.showModal();
      } else if (button?.matches('[data-live-clap]')) {
        wakeHands();
        stage.clap(1);
        claps.join(root.dataset.claps || '', token());
      } else if (button?.matches('[data-live-sound]')) setSound(button);
      else if (button && dialog?.contains(button)) {
        void send(button, button.dataset.liveSend || '', button.dataset.text);
      }
    },
    {signal: pageSignal()},
  );

  initChances(root);
  findVoices();
  live.tick();
  stage.rest();
  keepAwake();
  every(() => {
    listen();
    if (live.tick()) {
      if (isLoud) say(live.part, 'time');
      // For the stand the break is over, without a tap.
      later(() => void poll(true), TIME_IS_UP);
    }
    if (!isOut()) director.tick();
  }, 250);
  every(() => void poll(), EVERY);
  document.addEventListener('visibilitychange', () => void poll(), {
    signal: pageSignal(),
  });

  // On the channel the next match, or the programme, comes on by itself: a while after
  // the last point, and soon when this one has been called off.
  let turnsAt = 0;
  watchChannel(root, (on) => {
    const isOver = isGone || live.part.dataset.over !== undefined;
    if (!isOver && on) return; // more people are at another match, and we stay here
    turnsAt ||= Date.now() + (isOver ? LINGER : 2 * EVERY);
    if (isGone || Date.now() >= turnsAt || (isOver && on)) void refresh(true);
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

/** Off the tour the opponent is one of them or a guest, never both: whoever types a name lets
 * go of the one they had picked, and whoever picks somebody takes the name out. */
const initGuest = (guest: HTMLInputElement): void => {
  const rivals = all<HTMLInputElement>('[name=with]', guest.form || document);
  guest.addEventListener('input', () => {
    if (guest.value.trim()) for (const rival of rivals) rival.checked = false;
  });
  for (const rival of rivals)
    rival.addEventListener('change', () => {
      guest.value = '';
    });
};

export const initLive = (): void => {
  const form = document.querySelector<HTMLFormElement>('[data-live-pick]');
  if (form) initPick(form);
  const guest = document.querySelector<HTMLInputElement>('[data-live-guest]');
  if (guest) initGuest(guest);
  // Whoever comes with the code of the chair and has an account sits down at once
  // (live/seat.html): a page that is only looked at changes nothing.
  document.querySelector<HTMLFormElement>('[data-live-sit]')?.requestSubmit();
  const root = document.querySelector<HTMLElement>('[data-live]');
  if (!root?.querySelector('[data-tag]')) return;
  if (root.dataset.live === 'chair') initChair(root);
  else initWatch(root);
};
