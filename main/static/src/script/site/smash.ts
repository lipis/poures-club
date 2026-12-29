// The court of Stoixismash (stoixismash.html): a tap on one of its halves says who wins, and
// what the other side puts in follows from the euros and the chances. The sums are the ones of
// stakes.py, and the server does them again.
import {all} from '../common/dom';
import {pageSignal} from '../common/page';

const COIN = 5; // euros, as in control/slip.py

const against = (euros: number, percent: number): number =>
  Math.max(
    1,
    Math.floor((2 * euros * (100 - percent) + percent) / (2 * percent)),
  );

/** One euro at a time up to 10, and five after that. */
const step = (euros: number, by: number): number => {
  if (euros < 10 || (euros === 10 && by < 0)) return euros + by;
  return by > 0
    ? (Math.floor(euros / COIN) + 1) * COIN
    : (Math.ceil(euros / COIN) - 1) * COIN;
};

/** The pile grows and shrinks from the top. */
const pile = (box: Element, euros: number): void => {
  const coins = Math.max(1, Math.round(euros / COIN));
  while (box.childElementCount > coins) box.lastElementChild?.remove();
  for (let n = 0; box.childElementCount < coins; n += 1) {
    const coin = document.createElement('i');
    coin.style.animationDelay = `${n * 45}ms`;
    box.append(coin);
  }
};

const play = (form: HTMLFormElement): void => {
  const signal = pageSignal();
  const input = form.querySelector<HTMLInputElement>('[name=euros]');
  const other = form.querySelector<HTMLInputElement>('[name=against]');
  const pot = form.querySelector('[data-pot]');
  const picks = all<HTMLInputElement>('[name=pick]', form);
  if (!input || !other || !pot) return;

  const show = (): void => {
    const pick = picks.find((one) => one.checked) ?? picks[0];
    const {percent, most} = pick.dataset;
    input.max = String(most);
    const wanted = Math.round(Number(input.value)) || 1;
    const euros = Math.min(Math.max(wanted, 1), Number(most));
    // Half a number that they are typing stays as it is.
    if (input.value && document.activeElement !== input) {
      input.value = String(euros);
    }
    const theirs = against(euros, Number(percent));
    other.value = String(theirs);
    pot.textContent = String(euros + theirs);
    for (const one of picks) {
      const half = one.closest('.smash-half');
      const puts = one === pick ? euros : theirs;
      const text = half?.querySelector('[data-puts]');
      const coins = half?.querySelector('.smash-coins');
      if (text) text.textContent = String(puts);
      if (coins) pile(coins, puts);
    }
  };

  /** The friend is on both halves, and only the one across the net shows. */
  const ask = (): void => {
    const friend = form
      .querySelector('[name=with]:checked')
      ?.closest('.smash-friend');
    if (!friend) return;
    for (const place of all('[data-friend]', form)) {
      const face = friend.querySelector('img')?.cloneNode();
      const name = friend.querySelector('span')?.cloneNode(true);
      if (face && name) place.replaceChildren(face, name);
    }
  };

  form.addEventListener('input', show, {signal});
  form.addEventListener(
    'change',
    () => {
      ask();
      if (!input.value) input.value = '1';
      show();
    },
    {signal},
  );
  input.addEventListener('blur', show, {signal});
  form.addEventListener(
    'click',
    ({target}) => {
      const button = target instanceof Element && target.closest('[data-by]');
      if (!(button instanceof HTMLElement)) return;
      const euros = Math.round(Number(input.value)) || 1;
      input.value = String(Math.max(1, step(euros, Number(button.dataset.by))));
      show();
    },
    {signal},
  );
  ask();
  show();
};

export const initSmash = (): void =>
  all<HTMLFormElement>('form[data-smash]').forEach(play);
