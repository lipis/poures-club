// The search over a list of people (#ul-search): Admin > Members, and the Google
// Contacts of an admin. Accents don't matter, and Greek letters find Latin ones.
import {all} from '../common/dom';
import {pageSignal} from '../common/page';

const GREEK = 'αβγδεζηθικλμνξοπρσςτυφχψω';
const LATIN = 'a v g d e z i th i k l m n x o p r s s t y f ch ps o'.split(' ');

const plain = (text: string): string =>
  text.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase();

const latin = (text: string): string =>
  Array.from(text, (c) => LATIN[GREEK.indexOf(c)] ?? c).join('');

export const initListSearch = (): void => {
  const input = document.querySelector<HTMLInputElement>('#ul-search');
  if (!input) return;
  const rows = all('#ul-list .ul-row').map((row) => ({
    row,
    text: plain(row.dataset.search || ''),
  }));
  const groups = all('#ul-list .ul-group');
  const none = document.getElementById('ul-none');
  const total = document.getElementById('ul-total');

  const filter = (): void => {
    const words = plain(input.value).split(/\s+/).filter(Boolean);
    let shown = 0;
    for (const {row, text} of rows) {
      row.hidden = !words.every(
        (word) => text.includes(word) || text.includes(latin(word)),
      );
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
      const {total: count, noun} = total.dataset;
      total.textContent = words.length
        ? `${shown} of ${count}`
        : `${count} ${noun}${count === '1' ? '' : 's'}`;
    }
  };
  input.addEventListener('input', filter);
  // Back in the box, what they type next takes the place of the last name.
  input.addEventListener('focus', () => input.select());
  if (input.value) filter();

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
