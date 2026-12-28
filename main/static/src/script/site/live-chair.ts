// The page of the chair of a live match (live/chair.html), where the score is kept with two
// halves as big as the phone: they change places when the players do, and the phone itself
// calls the score out loud while nobody else sits in the chair.
import {all} from '../common/dom';
import {parse} from '../common/morph';
import {visit} from '../common/nav';
import {every, pageSignal} from '../common/page';
import {Claps} from './live-claps';
import {Pad} from './live-pad';
import {ask, LivePart, stayAwake} from './live-part';
import {applaud, clap, hush, say, wakeHands} from './live-sound';
import {wakeSound} from './pock';

const EVERY = 3000;
const HOLD = 900; // the two halves don't change places under a finger that taps
const TURN = 620; // and how long they take
const SOUND = 'live-sound';
export const QUIET = 'Quiet, please.';

const isStill = matchMedia('(prefers-reduced-motion: reduce)');

export const initChair = (root: HTMLElement): void => {
  const live = new LivePart(root);
  const silent = root.querySelector<HTMLElement>('.chair-silent');
  let isAsking = false;
  let turnId = 0;

  // Whose voice it is: the phone's own while nobody sits in the chair, unless they
  // have said otherwise on this phone.
  const isLoud = (): boolean =>
    (localStorage.getItem(SOUND) ?? live.part.dataset.voice) === 'on';

  /** When they change ends, so do their halves: one passes in front of the other, and
   * nothing else on the page moves. Not under a finger that taps. */
  const turnEnds = (): void => {
    window.clearTimeout(turnId);
    const {left} = live.part.dataset;
    const halves = all('.pad-side', live.part);
    const atOf = (half: HTMLElement): string =>
      half.dataset.side === left ? 'left' : 'right';
    if (halves.every((half) => half.dataset.at === atOf(half))) return;
    const wait = pad.countedAt + HOLD - Date.now();
    if (pad.waiting.length > 1 || wait > 0) {
      turnId = window.setTimeout(turnEnds, Math.max(100, wait));
      return;
    }
    const before = halves.map((half) => half.getBoundingClientRect().left);
    for (const half of halves) half.dataset.at = atOf(half);
    if (isStill.matches) return;
    halves.forEach((half, index) => {
      const by = before[index] - half.getBoundingClientRect().left;
      const isFront = index === 0;
      half.animate(
        [
          {translate: `${by}px`, zIndex: Number(isFront)},
          {scale: isFront ? '1.03' : '0.9', offset: 0.5},
          {translate: '0', zIndex: Number(isFront)},
        ],
        {duration: TURN, easing: 'cubic-bezier(0.45, 0, 0.2, 1)'},
      );
    });
  };

  // The crowd claps for whoever has forgotten to count, on their own phone too.
  const claps = new Claps((people) => {
    navigator.vibrate?.(70);
    if (localStorage.getItem(SOUND) !== 'off') clap(people);
    silent?.animate([{scale: '1.02'}, {scale: '1'}], 180);
  });
  const listen = (): void => {
    const {isSilent} = live;
    if (silent && silent.hidden === isSilent) {
      silent.hidden = !isSilent;
      if (!isSilent) applaud();
    }
    claps.set(isSilent);
  };

  const show = (html: string): void => {
    const fresh = parse(html);
    if (!fresh) return;
    const before = Number(live.part.dataset.number);
    for (const half of all('.pad-side', fresh)) {
      const {side} = half.dataset;
      const now = live.part.querySelector<HTMLElement>(
        `.pad-side[data-side="${side}"]`,
      );
      if (now) half.dataset.at = now.dataset.at;
    }
    live.replace(fresh);
    pad.changed();
    listen();
    turnEnds();
    const after = Number(fresh.dataset.number);
    if (after === before || pad.waiting.length > 1 || !isLoud()) return;
    const {spoken = ''} = fresh.dataset;
    say(after < before ? `Correction. ${spoken}` : spoken);
  };

  const leave = (status: number): void => {
    if (status === 403) void visit(root.dataset.watch || '/');
    else window.location.reload();
  };

  const poll = async (isNew = false): Promise<void> => {
    if (isAsking || pad.isBusy || document.hidden) return;
    isAsking = true;
    const tag = isNew ? '' : live.part.dataset.tag || '';
    const answer = await ask(
      `${root.dataset.part}?as=chair&tag=${encodeURIComponent(tag)}`,
    );
    isAsking = false;
    root.classList.toggle('is-lost', !answer);
    if (pad.waiting.length || !answer) return;
    claps.hear(answer.claps);
    if (answer.status === 200) show(answer.html);
    else if (answer.status !== 204) leave(answer.status);
  };

  const pad = new Pad({
    root,
    show,
    leave,
    again: () => void poll(true),
    tapped: () => {
      wakeHands();
      if (isLoud()) wakeSound();
    },
  });

  root.addEventListener('click', (event) => {
    const button = (event.target as Element).closest('button');
    if (button?.matches('[data-live-share]')) {
      root.querySelector<HTMLDialogElement>('#live-share')?.showModal();
    } else if (button?.matches('[data-live-here]')) pad.press('here');
    else if (button?.matches('[data-live-voice]')) {
      const isOn = !isLoud();
      localStorage.setItem(SOUND, isOn ? 'on' : 'off');
      root.classList.toggle('is-loud', isOn);
      if (isOn) say(QUIET);
      else hush();
    }
  });

  // From a notification: whoever has forgotten to count says how they stand.
  const openHash = (): void => {
    if (window.location.hash === '#pad-fix') pad.open('pad-fix');
  };
  openHash();
  window.addEventListener('hashchange', openHash, {signal: pageSignal()});

  root.classList.toggle('is-loud', isLoud());
  live.tick();
  stayAwake();
  every(() => {
    listen();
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
