// Google Contacts to tick: those of an admin for the members (control/google_contacts.py)
// and those of the family's keeper (control/family_contacts.py). The bar at the bottom
// says who, and what comes of it.
import {all} from '../common/dom';

/** The boxes under a heading, up to the next one. */
const under = (heading: Element | null): HTMLInputElement[] => {
  const boxes = [];
  let row = heading?.nextElementSibling;
  while (row && !row.classList.contains('ul-group')) {
    boxes.push(...all<HTMLInputElement>('input[name=id]:enabled', row));
    row = row.nextElementSibling;
  }
  return boxes;
};

const shows = (box: HTMLInputElement): boolean => !box.closest('[hidden]');

export const initContacts = (): void => {
  const form = document.querySelector<HTMLFormElement>('form#contacts');
  const bar = form?.querySelector('.ul-bulk');
  const who = bar?.querySelector('.ul-bulk-count');
  const button = bar?.querySelector('button');
  if (!form || !bar || !who || !button) return;
  const boxes = all<HTMLInputElement>('input[name=id]', form);
  // A heading with a box ticks everybody under it.
  const together = all<HTMLInputElement>('[data-all]', form).map((box) => ({
    box,
    those: under(box.closest('.ul-group')),
  }));
  const {add = '', fill = ''} = form.dataset;
  const words = (text: string, n: number | string): string =>
    text.replace('{n}', String(n)).trim();

  const update = (): void => {
    const ticked = boxes.filter((box) => box.checked);
    const old = ticked.filter((box) => 'member' in box.dataset).length;
    const fresh = ticked.length - old;
    bar.classList.toggle('hidden', !ticked.length);
    who.textContent = ticked.map((box) => box.dataset.name).join(', ');
    button.textContent =
      fresh && old
        ? `${words(add, fresh)}, ${words(fill, old).toLowerCase()}`
        : words(fresh ? add : fill, ticked.length > 1 ? ticked.length : '');
    for (const {box, those} of together) {
      const some = those.filter((one) => one.checked).length;
      box.checked = some === those.length;
      box.indeterminate = some > 0 && some < those.length;
    }
  };
  form.addEventListener('change', (event) => {
    const all = together.find(({box}) => box === event.target);
    if (all) {
      // Only those the search has left.
      const those = all.those.filter(shows);
      const tick = !those.every((one) => one.checked);
      for (const one of those) one.checked = tick;
    }
    update();
  });
  update();
};
