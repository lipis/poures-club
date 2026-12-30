// A form with a username (macro/forms.html). Under it is the address of the page that comes
// out of it: the site works it out as they type, and says at once when somebody else has it.
// The card next to the form follows what they type too.
import {all} from '../common/dom';
import {later, pageSignal} from '../common/page';

const PAUSE = 300; // ms without a key, and then it asks

/** What /profile/username/ answers. */
interface Answer {
  link: string;
  problem: string;
}

/** The card shows what is in the field, or what they have saved when it's empty. */
const follow = (input: HTMLInputElement): void => {
  const target = document.querySelector(
    `[data-preview="${input.dataset.previewInput}"]`,
  );
  if (!target) return;
  const saved = target.textContent;
  input.addEventListener('input', () => {
    target.textContent = input.value.trim() || saved;
  });
};

const watch = (input: HTMLInputElement): void => {
  const group = input.closest('.form-group');
  const wrong = group?.querySelector<HTMLElement>('[data-username-problem]');
  const page = group?.querySelector<HTMLElement>('[data-username-page]');
  if (!group || !wrong || !page) return;
  const under = page.querySelector('[data-username-link]');
  const card = document.querySelector('.account-card [data-username-link]');
  const saved = card?.textContent || '';

  const say = ({link, problem}: Answer): void => {
    group.classList.toggle('has-error', !!problem);
    wrong.textContent = problem;
    wrong.hidden = !problem;
    page.hidden = !!problem;
    if (under) under.textContent = link || '…';
    if (card) card.textContent = (!problem && link) || saved;
  };

  let turn = 0;
  const ask = async (): Promise<void> => {
    const mine = ++turn;
    const name = encodeURIComponent(input.value);
    try {
      const response = await fetch(`${input.dataset.username}&name=${name}`, {
        signal: pageSignal(),
      });
      if (!response.ok || response.redirected) return;
      const answer = (await response.json()) as Answer;
      if (mine === turn) say(answer);
    } catch {
      // No signal: they hear it when they save.
    }
  };

  let typed = 0;
  input.addEventListener('input', () => {
    window.clearTimeout(typed);
    typed = later(() => void ask(), PAUSE);
  });
};

export const initUsername = (): void => {
  for (const input of all<HTMLInputElement>('[data-preview-input]')) {
    follow(input);
    if (input.dataset.username) watch(input);
  }
};
