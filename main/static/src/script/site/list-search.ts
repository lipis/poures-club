// The search over a list of people (#ul-search): Admin > Members, and Google Contacts,
// on a page of their own or in the sheet of a form (site/contact-pick.ts). Accents don't
// matter, and Greek and Russian letters find Latin ones.
import {all} from '../common/dom';
import {pageSignal} from '../common/page';

const OTHERS = 'αβγδεζηθικλμνξοπρσςτυφχψωабвгдежзиклмнопрстуфхцчшщыэюя';
const LATIN = [
  'a v g d e z i th i k l m n x o p r s s t y f ch ps o',
  'a b v g d e zh z i k l m n o p r s t u f kh ts ch sh sch y e yu ya',
]
  .join(' ')
  .split(' ');

const plain = (text: string): string =>
  text.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();

const latin = (text: string): string =>
  Array.from(
    text.replace(/[ъь]/g, ''),
    (c) => LATIN[OTHERS.indexOf(c)] ?? c,
  ).join('');

/** Which of the rows have a word in them, as it is or in Latin letters. */
export const finds = (search: string): ((typed: string) => boolean) => {
  const text = plain(search);
  return (typed) => {
    const word = plain(typed);
    return text.includes(word) || text.includes(latin(word));
  };
};

export const initListSearch = (root: ParentNode = document): void => {
  const input = root.querySelector<HTMLInputElement>('#ul-search');
  if (!input) return;
  const rows = all('#ul-list .ul-row', root).map((row) => ({
    row,
    has: finds(row.dataset.search || ''),
  }));
  const groups = all('#ul-list .ul-group', root);
  const none = root.querySelector<HTMLElement>('#ul-none');
  const total = root.querySelector<HTMLElement>('#ul-total');

  const filter = (): void => {
    const words = input.value.split(/\s+/).filter(Boolean);
    let shown = 0;
    for (const {row, has} of rows) {
      row.hidden = !words.every(has);
      if (!row.hidden) shown += 1;
    }
    // A group heading hides when none of its members match.
    for (const group of groups) {
      let next = group.nextElementSibling as HTMLElement | null;
      while (next?.hidden && !next.classList.contains('ul-group')) {
        next = next.nextElementSibling as HTMLElement | null;
      }
      group.hidden = !next || next.classList.contains('ul-group');
    }
    if (none) none.hidden = shown > 0;
    if (total) {
      const {total: count, text = ''} = total.dataset;
      total.textContent = words.length ? `${shown} of ${count}` : text;
    }
  };
  input.addEventListener('input', filter);
  // Back in the box, what they type next takes the place of the last name.
  input.addEventListener('focus', () => input.select());
  if (input.value) filter();
  if (root !== document) return;

  // "/" jumps to the search, like on GitHub.
  document.addEventListener(
    'keydown',
    (event) => {
      const target = event.target as HTMLElement;
      if (
        event.key === '/' &&
        !target.matches('input, textarea, select') &&
        !target.isContentEditable
      ) {
        event.preventDefault();
        input.focus();
      }
    },
    {signal: pageSignal()},
  );
};
