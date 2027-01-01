// The search over a list of people (#ul-search): Admin > Members, and Google Contacts,
// on a page of their own or in the sheet of a form (site/contact-pick.ts). A name is found
// in Greek, in English and in Greeklish (site/greeklish.ts).
//
// Whoever isn't in the view that is open is in the list too, hidden (data-elsewhere), so
// that what somebody types goes through everybody at once.
import {all} from '../common/dom';
import {pageSignal} from '../common/page';
import {finds} from './greeklish';

export const initListSearch = (root: ParentNode = document): void => {
  const input = root.querySelector<HTMLInputElement>('#ul-search');
  if (!input) return;
  const rows = all('#ul-list .ul-row', root).map((row) => ({
    row,
    has: finds(row.dataset.search || ''),
    isElsewhere: 'elsewhere' in row.dataset,
    box: row.querySelector<HTMLInputElement>('input[name=user_db]'),
  }));
  const groups = all('#ul-list .ul-group', root);
  const none = root.querySelector<HTMLElement>('#ul-none');
  const total = root.querySelector<HTMLElement>('#ul-total');
  const empty = root.querySelector<HTMLElement>('#ul-empty');
  const view = root.querySelector<HTMLElement>('.ul-chip.is-on');

  const filter = (): void => {
    const words = input.value.split(/\s+/).filter(Boolean);
    let shown = 0;
    for (const {row, has, isElsewhere, box} of rows) {
      // Whoever is ticked stays in sight: Delete and Merge are for them too.
      row.hidden = words.length
        ? !words.every(has)
        : isElsewhere && !box?.checked;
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
    if (none) none.hidden = shown > 0 || !words.length;
    if (empty) empty.hidden = words.length > 0;
    view?.classList.toggle('is-on', !words.length);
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
