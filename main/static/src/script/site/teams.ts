// The teams: sending a contract, and the lists of flags. The one they pick shows next to
// its list, and the names are in the language of whoever reads them: the server knows
// only what each country calls itself (flags.py).
import {all} from '../common/dom';
import {send} from '../common/send';

const translate = (list: HTMLSelectElement): void => {
  const {lang} = document.documentElement;
  const names = new Intl.DisplayNames([lang], {
    type: 'region',
    fallback: 'none',
  });
  const {compare} = new Intl.Collator(lang);
  const rows = [...list.options].map((option) => {
    const [flag] = option.text.split(' ');
    const known = option.value.length === 2;
    const translated = known && names.of(option.value.toUpperCase());
    if (translated) option.text = `${flag} ${translated}`;
    // Without the flag in front of it.
    return {option, name: option.text.replace(/^\P{L}+/u, '')};
  });
  rows.sort((a, b) => compare(a.name, b.name));
  const {value} = list;
  list.append(...rows.map((row) => row.option));
  list.value = value;
};

export const initTeams = (): void => {
  const button = document.querySelector<HTMLElement>('[data-contract-send]');
  button?.addEventListener('click', () => {
    const {contractSend, text} = button.dataset;
    if (contractSend) send(button, contractSend, text);
  });
  for (const list of all<HTMLSelectElement>('[data-flags]')) {
    const flag = list.closest('label')?.querySelector('[data-flag]');
    translate(list);
    list.addEventListener('change', () => {
      if (flag)
        flag.className = flag.className.replace(/\bfi-\S+/, `fi-${list.value}`);
    });
  }
};
