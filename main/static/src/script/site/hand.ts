// The famous poker hand on a hidden tribute (/gus/): the page has every street
// (legends.Hand), this deals the cards one after the other.
import {all} from '../common/dom';

interface Street {
  name: string;
  cards: number;
  pot: string;
  chances: number[];
  text: string;
}

// How far apart the three cards of a flop turn over.
const DEAL_MS = 140;

const deal = (root: HTMLElement): void => {
  const streets: Street[] = JSON.parse(root.dataset.streets || '[]');
  const find = (name: string): HTMLElement | null =>
    root.querySelector<HTMLElement>(`[data-hand-${name}]`);
  const cards = all('.legend-community .legend-card', root);
  const seats = all('[data-hand-seat]', root);
  const back = root.querySelector<HTMLButtonElement>('[data-hand-back]');
  const next = find('next');
  const nextText = next?.querySelector<HTMLElement>('span:last-child');
  const nextWords = nextText?.textContent || '';
  const last = streets.length - 1;
  let at = Number(root.dataset.at);

  const put = (name: string, words: string): void => {
    const place = find(name);
    if (place) place.textContent = words;
  };
  const show = (value: number): void => {
    const before = streets[at].cards;
    at = value;
    const now = streets[at];
    for (const [index, card] of cards.entries()) {
      const wait = Math.max(index - before, 0) * DEAL_MS;
      card.style.transitionDelay = index < now.cards ? `${wait}ms` : '0ms';
      card.classList.toggle('is-down', index >= now.cards);
    }
    for (const [index, seat] of seats.entries()) {
      const chance = seat.querySelector('[data-hand-chance]');
      if (chance) chance.textContent = `${now.chances[index]}%`;
      seat.classList.toggle('is-ahead', now.chances[index] > 50);
    }
    put('pot', now.pot);
    put('name', now.name);
    put('text', now.text);
    if (back) back.disabled = at === 0;
    if (nextText) {
      nextText.textContent =
        at < last ? nextWords : next?.dataset.again || nextWords;
    }
  };
  back?.addEventListener('click', () => show(Math.max(at - 1, 0)));
  next?.addEventListener('click', () => show(at < last ? at + 1 : 0));
};

export const initHand = (): void => {
  for (const root of all('[data-hand]')) deal(root);
};
