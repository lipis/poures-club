// The club's own chips on their page (poures_chips.html): a tap tosses one like a coin, and it
// lands on the potato or on the puree. When all of them are puree there is some for everybody.
import {all} from '../common/dom';
import {later, pageSignal} from '../common/page';
import {calm} from './my-runs';
import {pock} from './pock';

// A chip on a chip.
const CLACK = {high: 2600, low: 1500, felt: 5200, length: 0.07};
const AIR_MS = 1050;
const SAYS_MS = 1600;

export const initPouresChips = (): void => {
  const table = document.querySelector<HTMLElement>('[data-toss]');
  if (!table) return;
  const {potato = '', puree = '', all: everybody = ''} = table.dataset;
  const title = table.querySelector('h2');
  const asks = title?.textContent ?? '';
  const chips = all<HTMLButtonElement>('.toss', table).map((button) => ({
    button,
    // Half turns so far: an odd one shows the puree.
    turns: 0,
    busy: false,
  }));

  const toss = (chip: (typeof chips)[number], halves: number): void => {
    const {button} = chip;
    const up = button.querySelector<HTMLElement>('.toss-up');
    const turn = button.querySelector<HTMLElement>('.toss-turn');
    const says = button.querySelector<HTMLElement>('.toss-says');
    if (!up || !turn || !says) return;
    const from = `rotateX(${chip.turns * 180}deg)`;
    chip.turns += halves;
    chip.busy = true;
    says.textContent = '';
    const to = `rotateX(${chip.turns * 180}deg)`;
    turn.style.transform = to;
    const ms = calm() ? 0 : AIR_MS;
    turn.animate([{transform: from}, {transform: to}], {
      duration: ms,
      easing: 'cubic-bezier(.2,.55,.45,1)',
    });
    up.animate(
      [
        {transform: 'none', easing: 'cubic-bezier(.15,.65,.45,1)'},
        {
          transform: 'translateY(-130px) scale(1.12)',
          easing: 'cubic-bezier(.55,0,.85,.4)',
          offset: 0.45,
        },
        {transform: 'none', easing: 'ease-out', offset: 0.86},
        {transform: 'translateY(-9px)', easing: 'ease-in', offset: 0.93},
        {transform: 'none'},
      ],
      {duration: ms},
    );
    // What it stands on gets lighter as it goes up.
    button.animate(
      [
        {opacity: 1, scale: 1},
        {opacity: 0.35, scale: 0.7, offset: 0.45},
        {opacity: 1, scale: 1, offset: 0.86},
        {opacity: 1, scale: 1},
      ],
      {duration: ms, pseudoElement: '::before'},
    );
    later(() => pock(CLACK), ms * 0.86);
    later(() => {
      chip.busy = false;
      says.textContent = chip.turns % 2 ? puree : potato;
      later(() => {
        if (!chip.busy) says.textContent = '';
      }, SAYS_MS);
      tell();
    }, ms);
  };

  const tell = (): void => {
    if (!title || chips.some((chip) => chip.busy)) return;
    const full = chips.every((chip) => chip.turns % 2);
    const before = title.textContent;
    title.textContent = full ? everybody : asks;
    // All of them jump for joy, once.
    if (full && before !== everybody) for (const chip of chips) toss(chip, 4);
  };

  for (const chip of chips) {
    chip.button.addEventListener(
      'click',
      () => {
        if (!chip.busy) toss(chip, 6 + Math.round(Math.random()));
      },
      {signal: pageSignal()},
    );
  }
};
