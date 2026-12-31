// A member's own poker place (control/poker_house.py). On its form a rule that is
// tapped moves into the house and is dealt on a card of the hand, or around the table
// when it isn't one of the first five, and tapped again it goes. On the page of the
// swap, what the hand would be with the two cards that are picked. Without scripts
// both forms work the same, only blind.
import {all} from '../common/dom';
import {becomePage} from '../common/nav';

const ON_BALCONY = 'smoke-out';
// They hang around the table themselves.
const PETS = ['pets-dog', 'pets-cat', 'pets-guinea'];

const subject = (rule: string): string => rule.split('-')[0];

// The parts of the house that go with what is tapped (poker_home.shows()).
const build = (form: HTMLFormElement): void => {
  const tapped = all<HTMLInputElement>(':checked', form);
  const holds = new Set(
    tapped.flatMap((box) => [box.value, subject(box.value)]),
  );
  // What the house covers is there until they say that there is none.
  for (const none of all<HTMLInputElement>('[value=none]', form)) {
    if (!none.checked) holds.add(none.name);
  }
  for (const part of all<SVGGElement>('[data-home]')) {
    const words = (part.dataset.home || '').split(' ');
    const there = words.every(
      (word) => word.startsWith('!') !== holds.has(word.replace('!', '')),
    );
    part.classList.toggle('is-off', !there);
  }
};

const initRules = (form: HTMLFormElement): void => {
  const rules = all<HTMLInputElement>('[name=rule]', form);
  const balcony = form.querySelector<HTMLInputElement>('[name=balcony]');
  const cards = all('.house-card');
  const rows = all('.house-around');

  // What goes on a card: the button that was tapped has all of it.
  const said = (box: HTMLInputElement): (Node | string)[] => {
    const label = box.nextElementSibling;
    const topic = document.createElement('small');
    topic.textContent =
      box.closest('.house-topic')?.firstElementChild?.textContent || '';
    const words = document.createElement('b');
    words.textContent = label?.textContent?.trim() || '';
    return [label?.querySelector('img')?.cloneNode() || '', topic, words];
  };
  const deal = (card: HTMLElement, box?: HTMLInputElement): void => {
    const rule = box?.value || '';
    if (card.dataset.rule === rule) return;
    card.dataset.rule = rule;
    card.classList.toggle('is-bare', !box);
    card.classList.remove('is-dealt');
    if (!box) return;
    card.querySelector('.house-card-rule')?.replaceChildren(...said(box));
    void card.offsetWidth; // so that the animation starts again
    card.classList.add('is-dealt');
  };
  // A small one, for around the table.
  const small = (box: HTMLInputElement): HTMLElement => {
    const [drawing, ...text] = said(box);
    const words = document.createElement('span');
    words.className = 'house-words';
    words.append(...text);
    const card = document.createElement('li');
    card.className = 'house-mini is-dealt';
    card.dataset.rule = box.value;
    card.tabIndex = 0;
    card.append(drawing, words);
    return card;
  };
  // What is on the cards and what is around them, as in house_rules.laid(). The pets come
  // and go with the parts of the house.
  const lay = (): void => {
    const first = new Map<string, HTMLInputElement>();
    const tapped = rules.filter(
      (box) => box.checked && !PETS.includes(box.value),
    );
    for (const box of tapped) {
      const topic = subject(box.value);
      if (topic !== 'pets' && !first.has(topic)) first.set(topic, box);
    }
    const best = [...first.values()].slice(0, cards.length);
    cards.forEach((card, n) => {
      deal(card, best[n]);
    });
    const there = new Map<string | undefined, HTMLElement>();
    for (const card of all('.house-mini')) {
      card.classList.remove('is-dealt');
      there.set(card.dataset.rule, card);
      card.remove();
    }
    const rest = tapped.filter((box) => !best.includes(box));
    rest.forEach((box, n) => {
      rows[n % 2].append(there.get(box.value) || small(box));
    });
  };
  // The photo comes from another page, and then this one loads again. What is
  // tapped and not saved yet is in the address, so that it is still here.
  const keepTaps = (): void => {
    const {hash, href} = window.location;
    const url = new URL(href);
    const boxes = all<HTMLInputElement>('[type=checkbox], [type=radio]', form);
    for (const box of boxes) url.searchParams.delete(box.name);
    for (const box of boxes) {
      if (box.checked) url.searchParams.append(box.name, box.value);
    }
    const here = url.pathname + url.search;
    becomePage(here + hash);
    for (const next of all<HTMLInputElement>('.house-photo-edit [name=next]')) {
      next.value = here + new URL(next.value, href).hash;
    }
  };
  form.addEventListener('change', (event) => {
    const box = event.target;
    if (!(box instanceof HTMLInputElement)) return;
    // Two answers to the same question would fight, but for those that go along.
    if (box.name === 'rule' && box.checked && !('along' in box.dataset)) {
      for (const other of rules) {
        if (other === box || 'along' in other.dataset) continue;
        if (subject(other.value) === subject(box.value)) other.checked = false;
      }
    }
    // Whoever smokes on the balcony needs one.
    if (balcony && box.value === ON_BALCONY && box.checked) {
      balcony.checked = true;
    } else if (box === balcony && !box.checked) {
      for (const rule of rules) {
        if (rule.value === ON_BALCONY) rule.checked = false;
      }
    }
    lay();
    build(form);
    keepTaps();
  });
};

const initSwap = (form: HTMLFormElement): void => {
  const text = form.querySelector<HTMLElement>('[data-house-makes]');
  if (!text) return;
  const makes: {names: string[]; by: Record<string, number[]>} = JSON.parse(
    text.dataset.houseMakes || '{}',
  );
  const deck = all<HTMLInputElement>('[name=card]', form);
  form.addEventListener('change', () => {
    const out = form.querySelector<HTMLInputElement>('[name=out]:checked');
    const card = deck.findIndex((box) => box.checked);
    if (!out || card < 0) return;
    const hand = makes.names[makes.by[out.value][card]];
    text.textContent = (text.dataset.with || '').replace('{hand}', hand);
    text.classList.add('is-new');
  });
};

// The street of all the places (macro/poker_street.html) starts from its next stop, or
// from one's own. A tap on a house opens its line in the table.
const initStreet = (view: HTMLElement): void => {
  const first =
    view.querySelector('.is-stop') || view.querySelector('.is-mine');
  if (first) {
    const at = first.getBoundingClientRect();
    const {left, width} = view.getBoundingClientRect();
    view.scrollLeft += at.left + at.width / 2 - left - width / 2;
  }
  view.addEventListener('click', (event) => {
    const link = (event.target as Element).closest('[href^="#"]');
    if (!link) return;
    const line = document.querySelector(link.getAttribute('href') || '');
    const details = line?.querySelector('details');
    if (details) details.open = true;
  });
};

export const initHouse = (): void => {
  const street = document.querySelector<HTMLElement>('[data-street]');
  if (street) initStreet(street);
  const rules = document.querySelector<HTMLFormElement>('[data-house]');
  if (rules) initRules(rules);
  const swap = document.querySelector<HTMLFormElement>('[data-house-swap]');
  if (swap) initSwap(swap);
};
