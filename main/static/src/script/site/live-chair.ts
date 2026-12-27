// The page of the chair of a live match (live/chair.html), where the score is kept with two
// halves as big as the phone: they change places when the players do, and the phone itself
// calls the score out loud while nobody else sits in the chair.
import {all} from '../common/dom';
import {parse} from '../common/morph';
import {visit} from '../common/nav';
import {every, pageSignal} from '../common/page';
import {Pad} from './live-pad';
import {ask, LivePart, stayAwake} from './live-part';
import {hush, say} from './live-sound';
import {wakeSound} from './pock';

const EVERY = 3000;
const HOLD = 900; // the two halves don't change places under a finger that taps
const SOUND = 'live-sound';
export const QUIET = 'Quiet, please.';

export const initChair = (root: HTMLElement): void => {
  const live = new LivePart(root);
  let isAsking = false;
  let turnId = 0;

  // Whose voice it is: the phone's own while nobody sits in the chair, unless they
  // have said otherwise on this phone.
  const isLoud = (): boolean =>
    (localStorage.getItem(SOUND) ?? live.part.dataset.voice) === 'on';

  /** When they change ends, so do their halves, but not under a finger that taps. */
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
    for (const half of all('.pad-side', fresh)) {
      const {side} = half.dataset;
      const now = live.part.querySelector<HTMLElement>(
        `.pad-side[data-side="${side}"]`,
      );
      if (now) half.dataset.at = now.dataset.at;
    }
    live.replace(fresh);
    turnEnds();
    const after = Number(fresh.dataset.number);
    if (after === before || pad.waiting.length > 1 || !isLoud()) return;
    const {spoken = ''} = fresh.dataset;
    say(after < before ? `Correction. ${spoken}` : spoken);
  };

  const leave = (status: number): void => {
    const watch = root.querySelector<HTMLAnchorElement>('.pad-top a')?.href;
    if (status === 403 && watch) void visit(watch);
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
    if (answer.status === 200) show(answer.html);
    else if (answer.status !== 204) leave(answer.status);
  };

  const pad = new Pad({
    root,
    show,
    leave,
    again: () => void poll(true),
    tapped: () => {
      if (isLoud()) wakeSound();
    },
  });

  root.addEventListener('click', (event) => {
    if (!(event.target as Element).closest('[data-live-voice]')) return;
    const isOn = !isLoud();
    localStorage.setItem(SOUND, isOn ? 'on' : 'off');
    root.classList.toggle('is-loud', isOn);
    if (isOn) say(QUIET);
    else hush();
  });

  root.classList.toggle('is-loud', isLoud());
  // From a notification: somebody counts for them, and one of the two says yes.
  if (window.location.hash === '#pad-umpire') pad.open('pad-umpire');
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
