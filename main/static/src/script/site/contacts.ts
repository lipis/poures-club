// Admin > Members > From Google Contacts (control/google_contacts.py): they tick, and
// the bar at the bottom says who and what comes of it.
import {all} from '../common/dom';

export const initContacts = (): void => {
  const form = document.querySelector<HTMLFormElement>('form#contacts');
  const bar = form?.querySelector('.ul-bulk');
  const who = bar?.querySelector('.ul-bulk-count');
  const button = bar?.querySelector('button');
  if (!form || !bar || !who || !button) return;
  const boxes = all<HTMLInputElement>('input[name=id]', form);
  const isMember = (box: HTMLInputElement): boolean => 'member' in box.dataset;
  // The box that ticks every member with something missing.
  const everyone = form.querySelector<HTMLInputElement>('[data-all]');
  const missing = boxes.filter((box) => isMember(box) && !box.disabled);

  const update = (): void => {
    const ticked = boxes.filter((box) => box.checked);
    const old = ticked.filter(isMember).length;
    const fresh = ticked.length - old;
    bar.classList.toggle('hidden', !ticked.length);
    who.textContent = ticked.map((box) => box.dataset.name).join(', ');
    button.textContent =
      fresh && old
        ? `Add ${fresh}, fill in ${old}`
        : `${fresh ? 'Add' : 'Fill in'}${ticked.length > 1 ? ` ${ticked.length}` : ''}`;
    if (everyone) {
      everyone.checked = old === missing.length;
      everyone.indeterminate = old > 0 && old < missing.length;
    }
  };
  form.addEventListener('change', (event) => {
    if (everyone && event.target === everyone) {
      for (const box of missing) box.checked = everyone.checked;
    }
    update();
  });
  update();
};
