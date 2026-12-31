// The court of Stoixismash (stoixismash.html): a tap on one of its halves says who wins, and
// what the other side puts in follows from the euros and the chances. The sums are the ones of
// stakes.py, and the server does them again. The chances follow the score of the live match,
// so the page asks for itself every few seconds, and changes only what has changed: the
// court, and the bets of everybody.
import {all} from '../common/dom';
import {morph} from '../common/morph';
import {every, pageSignal} from '../common/page';

const COIN = 5; // euros, as in control/slip.py
const CHIPS = [1000, 500, 100, 25]; // the poker chips, as in poker_tour.py
const CHIP = 25; // the smallest
const EVERY = 8000; // the next look at the score
const MOST_COINS = 20; // of a pile, also there
const MOST_CHIPS = 8; // the same for the chips

const against = (euros: number, percent: number): number =>
  Math.max(
    1,
    Math.floor((2 * euros * (100 - percent) + percent) / (2 * percent)),
  );

/** One euro at a time up to 10, and five after that. Or one chip. */
const step = (euros: number, by: number, inChips: boolean): number => {
  if (inChips) {
    const chips =
      by > 0 ? Math.floor(euros / CHIP) + 1 : Math.ceil(euros / CHIP) - 1;
    return Math.max(1, chips) * CHIP;
  }
  if (euros < 10 || (euros === 10 && by < 0)) return euros + by;
  return by > 0
    ? (Math.floor(euros / COIN) + 1) * COIN
    : (Math.ceil(euros / COIN) - 1) * COIN;
};

/** The chips of an amount, as pieces() in chips.py. */
const pieces = (amount: number): number[] => {
  const found: number[] = [];
  let left = amount;
  for (const value of CHIPS) {
    for (; left >= value; left -= value) found.push(value);
  }
  return left ? [...found, CHIP] : found;
};

/** The chip next to a number has the colour of the biggest that fits. */
const paint = (number: Element | null | undefined, amount: number): void => {
  const sign = number?.parentElement?.querySelector('.smash-chip');
  if (sign) sign.className = `smash-chip chip-${pieces(amount)[0]}`;
};

/** A pile grows and shrinks from the top. */
const heap = (box: Element, count: number): void => {
  while (box.childElementCount > count) box.lastElementChild?.remove();
  for (let n = 0; box.childElementCount < count; n += 1) {
    const coin = document.createElement('i');
    coin.style.animationDelay = `${n * 45}ms`;
    box.append(coin);
  }
};

const pile = (box: Element, euros: number): void =>
  heap(box, Math.min(Math.max(1, Math.round(euros / COIN)), MOST_COINS));

/** One pile for each of the poker chips, as piles() in stoixismash.html. */
const pileChips = (box: Element, amount: number): void => {
  const found = pieces(amount);
  for (const [n, value] of CHIPS.entries()) {
    const count = found.filter((one) => one === value).length;
    heap(box.children[n], Math.min(count, MOST_CHIPS));
  }
};

/** The buttons and the sums. */
const play = (form: HTMLFormElement): void => {
  const signal = pageSignal();
  const inChips = form.dataset.smash === 'chips';
  const input = form.querySelector<HTMLInputElement>('[name=euros]');
  const other = form.querySelector<HTMLInputElement>('[name=percent]');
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
    other.value = String(percent);
    pot.textContent = String(euros + theirs);
    if (inChips) {
      paint(input, euros);
      paint(pot, euros + theirs);
    }
    for (const one of picks) {
      const half = one.closest('.smash-half');
      const puts = one === pick ? euros : theirs;
      const text = half?.querySelector('[data-puts]');
      const coins = half?.querySelector('.smash-coins');
      if (text) text.textContent = String(puts);
      if (coins) (inChips ? pileChips : pile)(coins, puts);
      if (inChips) paint(text, puts);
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

  /** Free chips on anybody: one of the two, and up to half of what there is. */
  const random = (): void => {
    const pick = picks[Math.floor(Math.random() * picks.length)];
    pick.checked = true;
    const half = Math.floor(Number(pick.dataset.most) / 2 / CHIP);
    input.value = String(
      CHIP * (1 + Math.floor(Math.random() * Math.max(1, half))),
    );
    show();
  };

  form.addEventListener('input', show, {signal});
  form.addEventListener(
    'change',
    () => {
      ask();
      if (!input.value) input.value = inChips ? String(CHIP) : '1';
      show();
    },
    {signal},
  );
  input.addEventListener('blur', show, {signal});
  form.addEventListener(
    'click',
    ({target}) => {
      if (target instanceof Element && target.closest('[data-random]')) {
        random();
        return;
      }
      const button = target instanceof Element && target.closest('[data-by]');
      if (!(button instanceof HTMLElement)) return;
      const euros = Math.round(Number(input.value)) || 1;
      input.value = String(
        Math.max(1, step(euros, Number(button.dataset.by), inChips)),
      );
      show();
    },
    {signal},
  );
  ask();
  show();
};

/** The chances of a new page, in the form as they have filled it in. */
const follow = (form: HTMLFormElement, fresh: Element): void => {
  for (const pick of all<HTMLInputElement>('[name=pick]', form)) {
    const now = fresh.querySelector<HTMLInputElement>(
      `[name=pick][value="${CSS.escape(pick.value)}"]`,
    );
    const said = pick.closest('.smash-half')?.querySelector('[data-chance]');
    const says = now?.closest('.smash-half')?.querySelector('[data-chance]');
    if (!now || !said || !says) continue;
    Object.assign(pick.dataset, now.dataset);
    said.textContent = says.textContent;
  }
  const score = form.querySelector('[data-score]');
  const news = fresh.querySelector('[data-score]')?.textContent;
  if (score && news) score.textContent = news;
  form.dispatchEvent(new Event('input'));
};

const formIn = (box: Element): HTMLFormElement | null =>
  box.querySelector<HTMLFormElement>('form[data-smash]');

const look = async (till: HTMLElement): Promise<void> => {
  if (document.hidden) return;
  let page: Document;
  try {
    // The page says what it is for, so it stays on that when a match starts or ends.
    const response = await fetch(till.dataset.till || location.href, {
      signal: pageSignal(),
    });
    if (!response.ok) return;
    page = new DOMParser().parseFromString(await response.text(), 'text/html');
  } catch {
    return; // no signal: the next one
  }
  const fresh = page.querySelector('[data-till]');
  if (!fresh) return;
  const news = Array.from(page.querySelectorAll('[data-coupons]'));
  for (const [n, coupons] of all('[data-coupons]').entries()) {
    // A button that they are on stays where it is.
    if (news[n] && coupons.textContent !== news[n].textContent) {
      morph(coupons, news[n]);
    }
  }
  const [form, newForm] = [formIn(till), formIn(fresh)];
  const isSame =
    form &&
    newForm &&
    ['player1', 'player2'].every((name) => {
      const names = all<HTMLInputElement>('[name^=player]', newForm);
      const mine = form.querySelector<HTMLInputElement>(`[name=${name}]`);
      return names.some((one) => one.value === mine?.value);
    });
  if (isSame) {
    follow(form, fresh);
  } else if (!form && !newForm) {
    morph(till, fresh);
  } else if (till.textContent !== fresh.textContent) {
    till.replaceChildren(...fresh.childNodes);
    all<HTMLFormElement>('form[data-smash]', till).forEach(play);
  }
};

export const initSmash = (): void => {
  all<HTMLFormElement>('form[data-smash]').forEach(play);
  const till = document.querySelector<HTMLElement>('[data-till]');
  if (till) every(() => void look(till), EVERY);
};
