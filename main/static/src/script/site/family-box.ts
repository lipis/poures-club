// The box of a Sunday (macro/family_box.html). A tap folds the paper and drops it in the
// slot, once the server has what is on it. For a minute it can come out again, with the
// words still there (family_box.py). In the one that is only to try out nothing is sent.
//
// data-state is what is in front of them: asks (a paper), in (it has just gone in) and full
// (that was the last one). data-left is how many papers there still are.
import {all} from '../common/dom';
import {later} from '../common/page';
import {savedNote} from '../common/saved';
import {chime, fly, middle} from './family-toys';
import {calm} from './my-runs';
import {tell} from './push';

type Dropped = {note: number; text: string; button: HTMLButtonElement};

const OUT_MS = 55000; // a little before the server says no (family_box.SLIP)
const BITS = '💡 ⭐ ✨ 💛'.split(' ');
const FLAT: Keyframe = {rotate: '0deg', scale: '1 0.55', translate: '0 8%'};

/** Until it is over, or something else has come in its place. */
const play = async (
  element: Element | null,
  frames: Keyframe[],
  options: KeyframeAnimationOptions,
): Promise<void> => {
  if (!element || calm()) return;
  await element.animate(frames, options).finished.catch(() => undefined);
};

const initBox = (box: HTMLElement): void => {
  const say = savedNote(box);
  const {
    familyBox: url = '',
    failed = '',
    closed = '',
    late = '',
  } = box.dataset;
  const text = box.querySelector('textarea');
  const paper = box.querySelector<HTMLElement>('.box-paper');
  const out = box.querySelector<HTMLButtonElement>('[data-box-out]');
  const more = box.querySelector<HTMLButtonElement>('[data-box-more]');
  if (!text || !paper || !out || !more) return;
  const front = box.querySelector('.box-front');
  const who = box.querySelector('.box-who');
  const sparks = all('[data-spark]', box);
  const drops = all<HTMLButtonElement>('[data-drop]', box);
  let last: Dropped | null = null;
  let busy = false;
  let hides = 0;

  /** One paper less, or one more, for whoever wrote it. */
  const count = (button: HTMLButtonElement, change: number): void => {
    const left = Number(button.dataset.left) + change;
    button.dataset.left = String(left);
    button.disabled = left < 1;
    box.dataset.left = String(Number(box.dataset.left) + change);
  };
  /** What the next paper asks, or the one before. */
  const turn = (by: number): void => {
    const at = sparks.findIndex((one) => !one.hidden);
    sparks[at].hidden = true;
    sparks[(at + by + sparks.length) % sparks.length].hidden = false;
  };
  /** One thing at a time. over: what it says when the server finds that it is too late. */
  const once = async (
    act: () => Promise<void>,
    over = closed,
  ): Promise<void> => {
    if (busy) return;
    busy = true;
    try {
      await act();
    } catch (error) {
      say((error as Error).message === '409' ? over : failed, true);
    } finally {
      busy = false;
    }
  };

  const drop = async (button: HTMLButtonElement): Promise<void> => {
    const wrote = text.value.trim();
    if (!wrote) {
      text.focus();
      await play(
        paper,
        [{}, {rotate: '3deg'}, {rotate: '-5deg'}, {rotate: '2deg'}, {}],
        {duration: 380},
      );
      return;
    }
    text.blur();
    const spark = sparks.find((one) => !one.hidden)?.dataset.spark;
    const folds = play(paper, [{}, FLAT], {
      duration: 280,
      easing: 'ease-in-out',
      fill: 'forwards',
    });
    try {
      const sent = url
        ? tell<{note: number}>(url, {
            person: Number(button.dataset.drop),
            spark,
            text: wrote,
          })
        : {note: 0};
      const [{note}] = await Promise.all([sent, folds]);
      last = {note, text: wrote, button};
      await play(paper, [FLAT, {...FLAT, translate: '0 130%'}], {
        duration: 420,
        easing: 'cubic-bezier(0.6, 0, 0.9, 0.5)',
        fill: 'forwards',
      });
      box.dataset.state = 'in';
    } finally {
      for (const one of paper.getAnimations()) one.cancel();
    }
    text.value = '';
    count(button, -1);
    turn(1);
    out.hidden = false;
    // For whoever has a real keyboard.
    more.focus({preventScroll: true});
    window.clearTimeout(hides);
    hides = later(() => {
      out.hidden = true;
    }, OUT_MS);
    void chime('G4 C5 E5 G5', 0.1);
    navigator.vibrate?.(30);
    if (calm() || !front || !who) return;
    void play(front, [{}, {translate: '0 5px', scale: '1.03 0.95'}, {}], {
      duration: 300,
      easing: 'ease-out',
    });
    void play(who, [{}, {translate: '0 -28%', rotate: '9deg'}, {}], {
      duration: 460,
      iterations: 2,
      easing: 'ease-out',
    });
    const [x] = middle(front);
    fly([...BITS, ...BITS], x, front.getBoundingClientRect().top, 120);
  };

  /** Up it comes, or a new one. */
  const show = (written: string): void => {
    text.value = written;
    box.dataset.state = 'asks';
    void play(paper, [{translate: '0 110%'}, {}], {
      duration: 380,
      easing: 'cubic-bezier(0.2, 1.4, 0.5, 1)',
    });
  };
  const takeOut = async (): Promise<void> => {
    if (!last) return;
    if (url) await tell(`${url}${last.note}/out/`, {});
    count(last.button, 1);
    turn(-1);
    show(last.text);
    last = null;
  };

  for (const button of drops) {
    button.addEventListener('click', () => void once(() => drop(button)));
  }
  out.addEventListener('click', () => void once(takeOut, late));
  more.addEventListener('click', () => {
    if (busy) return;
    show('');
    // In the tap itself, or the keyboard of a phone stays down.
    text.focus({preventScroll: true});
  });
  // The key that would start a new line says "send". With more of them on one page it only
  // puts the keyboard away: they still have to say who it is.
  text.addEventListener('beforeinput', (event) => {
    if (event.inputType !== 'insertLineBreak') return;
    event.preventDefault();
    if (drops.length > 1) text.blur();
    else void once(() => drop(drops[0]));
  });
};

export const initFamilyBox = (): void => {
  for (const box of all('[data-family-box]')) initBox(box);
};
