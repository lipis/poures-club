// A member's own poker place (control/poker_house.py). On its form a rule that is
// tapped moves into the house and is dealt on the next card of the hand, and tapped
// again it goes: one of each subject, and as many as the cards. On the page of the
// swap, what the hand would be with the two cards that are picked. Without scripts
// both forms work the same, only blind.
import {all} from '../common/dom';
import {becomePage} from '../common/nav';

const subject = (rule: string): string => rule.split('-')[0];

// The parts of the house that go with what is tapped (poker_home.shows()).
const build = (form: HTMLFormElement): void => {
  const tapped = '[name=rule]:checked, [name=has]:checked';
  const holds = new Set(
    all<HTMLInputElement>(tapped, form).map((box) => box.value),
  );
  if (form.querySelector('[name=fire]:checked')) holds.add('fire');
  for (const part of all<SVGGElement>('[data-home]')) {
    const words = (part.dataset.home || '').split(' ');
    const there = words.every(
      (word) => word.startsWith('!') !== holds.has(word.replace('!', '')),
    );
    part.classList.toggle('is-off', !there);
  }
};

const initRules = (form: HTMLFormElement): void => {
  const most = Number(form.dataset.house);
  const order = form.querySelector<HTMLInputElement>('[name=order]');
  const rules = all<HTMLInputElement>('[name=rule]', form);
  const cards = all('.house-card');
  if (!order) return;
  let picked = order.value.split(',').filter(Boolean);
  const shown = cards.map((_card, n) => picked[n]);

  // The button that was tapped has all that goes on the card.
  const deal = (card: HTMLElement, rule?: string): void => {
    const label = rules.find((box) => box.value === rule)?.nextElementSibling;
    const drawing = label?.querySelector('img');
    card.classList.toggle('is-bare', !drawing);
    card.classList.remove('is-dealt');
    if (!label || !drawing) return;
    const topic = document.createElement('small');
    topic.textContent =
      label.closest('.house-topic')?.firstElementChild?.textContent || '';
    const words = document.createElement('b');
    words.textContent = label.textContent?.trim() || '';
    card
      .querySelector('.house-card-rule')
      ?.replaceChildren(drawing.cloneNode(), topic, words);
    void card.offsetWidth; // so that the animation starts again
    card.classList.add('is-dealt');
  };
  const update = (): void => {
    order.value = picked.join(',');
    const taken = picked.map(subject);
    for (const box of rules) {
      box.checked = picked.includes(box.value);
      box.disabled =
        picked.length >= most && !taken.includes(subject(box.value));
    }
    cards.forEach((card, n) => {
      if (shown[n] === picked[n]) return;
      shown[n] = picked[n];
      deal(card, picked[n]);
    });
  };
  // The photo comes from another page, and then this one loads again. What is
  // tapped and not saved yet is in the address, so that it is still here.
  const keepTaps = (): void => {
    const {hash, href} = window.location;
    const url = new URL(href);
    url.searchParams.set('order', order.value);
    url.searchParams.delete('has');
    url.searchParams.delete('fire');
    const more = '[name=has]:checked, [name=fire]:checked';
    for (const box of all<HTMLInputElement>(more, form)) {
      url.searchParams.append(box.name, box.value);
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
    if (box.name === 'rule') {
      const at = picked.findIndex((key) => subject(key) === subject(box.value));
      if (!box.checked) picked = picked.filter((key) => key !== box.value);
      else if (at < 0) picked.push(box.value);
      else picked[at] = box.value;
      update();
    }
    build(form);
    keepTaps();
  });
  update();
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

export const initHouse = (): void => {
  const rules = document.querySelector<HTMLFormElement>('[data-house]');
  if (rules) initRules(rules);
  const swap = document.querySelector<HTMLFormElement>('[data-house-swap]');
  if (swap) initSwap(swap);
};
