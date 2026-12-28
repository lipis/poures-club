// The teams: sending a contract, the suggestions one after the other, and the flags. The
// one they pick shows next to its list, and the names are in the language of whoever reads
// them: the server knows only what each country calls itself (flags.py).
import {all} from '../common/dom';
import {send} from '../common/send';

type Namer = (key: string) => string | undefined;

/** The name of each country in the language of the page, for as many as it knows. */
const namer = (): Namer => {
  const names = new Intl.DisplayNames([document.documentElement.lang], {
    type: 'region',
    fallback: 'none',
  });
  return (key) => (key.length === 2 ? names.of(key.toUpperCase()) : undefined);
};

const translate = (list: HTMLSelectElement, nameOf: Namer): void => {
  const {compare} = new Intl.Collator(document.documentElement.lang);
  const rows = [...list.options].map((option) => {
    const [flag] = option.text.split(' ');
    const translated = nameOf(option.value);
    if (translated) option.text = `${flag} ${translated}`;
    // Without the flag in front of it.
    return {option, name: option.text.replace(/^\P{L}+/u, '')};
  });
  rows.sort((a, b) => compare(a.name, b.name));
  const {value} = list;
  list.append(...rows.map((row) => row.option));
  list.value = value;
};

/** The next suggestion takes the place of the one they saw (scout.py). */
const initIdeas = (): void => {
  for (const button of all('[data-idea-next]')) {
    button.addEventListener('click', () => {
      const ideas = all('[data-idea]', button.closest('form') ?? document);
      const at = ideas.findIndex((idea) => !idea.hidden);
      ideas[at].hidden = true;
      const next = ideas[(at + 1) % ideas.length];
      next.hidden = false;
      next.querySelector<HTMLElement>('[data-idea-next]')?.focus();
    });
  }
};

export const initTeams = (): void => {
  const button = document.querySelector<HTMLElement>('[data-contract-send]');
  button?.addEventListener('click', () => {
    const {contractSend, text} = button.dataset;
    if (contractSend) send(button, contractSend, text);
  });
  initIdeas();
  const nameOf = namer();
  for (const nation of all('[data-nation]')) {
    const own = nation.textContent || '';
    const name = nameOf(nation.dataset.nation ?? '');
    nation.textContent = name ?? own;
    // What the country calls itself: the search over them all finds it too.
    if (name && name !== own) nation.title = own;
  }
  for (const list of all<HTMLSelectElement>('[data-flags]')) {
    const flag = list.closest('label')?.querySelector('[data-flag]');
    translate(list, nameOf);
    list.addEventListener('change', () => {
      if (flag)
        flag.className = flag.className.replace(/\bfi-\S+/, `fi-${list.value}`);
    });
  }
};
