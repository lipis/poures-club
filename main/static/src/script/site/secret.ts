// Admin > Hidden pages: every roll of the dice is another address for a page
// (control/secret_page.py). Nothing changes until they save it.
import {on} from '../common/dom';

let rolls = 0;

const otherWords = (button: HTMLElement): void => {
  const ideas = button.closest<HTMLElement>('[data-ideas]')?.dataset.ideas;
  const words = button.closest('form')?.querySelector('input[name=words]');
  const dice = button.querySelector<HTMLElement>('.bi');
  if (!ideas || !dice || !(words instanceof HTMLInputElement)) return;
  const all = ideas.split(' ');
  words.value = all[rolls % all.length];
  rolls += 1;
  dice.className = `bi bi-dice-${(rolls % 6) + 1}`;
  dice.style.rotate = `${rolls * 90}deg`;
};

export const initSecretPages = (): void => {
  on('click', '[data-other-words]', (_event, button) => otherWords(button));
};
