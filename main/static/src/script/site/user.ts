// Admin > Members: select rows, delete or merge them.
import {apiCall} from '../common/api';
import {all} from '../common/dom';
import {askFirst, clearNotifications, showNotification} from '../common/util';

const boxes = (filter = ''): HTMLInputElement[] =>
  all<HTMLInputElement>(`input[name=user_db]${filter}`);
/** Those on the screen: "Select all" is never for somebody that the search hides. */
const shownBoxes = (): HTMLInputElement[] =>
  boxes().filter((input) => !input.closest<HTMLElement>('.ul-row')?.hidden);
const selectAll = (): HTMLInputElement | null =>
  document.querySelector<HTMLInputElement>('#select-all');

const updateUserSelections = (): void => {
  const selected = boxes(':checked').length;
  const count = document.getElementById('ul-selected');
  if (count) count.textContent = String(selected);
  document
    .getElementById('user-actions')
    ?.classList.toggle('hidden', selected === 0);
  document
    .getElementById('user-merge')
    ?.classList.toggle('hidden', selected < 2);
  const box = selectAll();
  if (!box) return;
  box.indeterminate =
    selected > 0 && shownBoxes().some((input) => !input.checked);
  box.checked = selected > 0 && !box.indeterminate;
};

const userSelectRow = (input: HTMLInputElement): void => {
  updateUserSelections();
  document
    .getElementById(input.value)
    ?.classList.toggle('warning', input.checked);
};

const initUserSelections = (): void => {
  for (const input of boxes()) {
    userSelectRow(input);
    input.addEventListener('change', () => userSelectRow(input));
  }
  const box = selectAll();
  box?.addEventListener('change', () => {
    const checked = box.checked;
    for (const input of checked ? shownBoxes() : boxes()) {
      input.checked = checked;
      userSelectRow(input);
    }
  });
  // What is on the screen changed, after list-search.ts has hidden the rest.
  document.getElementById('ul-search')?.addEventListener('input', () => {
    requestAnimationFrame(updateUserSelections);
  });
};

const fadeOut = (el: HTMLElement): Promise<void> =>
  el
    .animate([{opacity: 1}, {opacity: 0}], {duration: 400})
    .finished.then(() => el.remove());

const initUserDeleteBtn = (): void => {
  const button = document.getElementById('user-delete');
  button?.addEventListener('click', async (event) => {
    clearNotifications();
    event.preventDefault();
    const checked = boxes(':checked');
    const count = String(checked.length);
    const message = (button.dataset.confirm || '').replace('{users}', count);
    if (!(await askFirst(message, '', true))) return;
    for (const input of checked) input.disabled = true;
    const userKeys = checked.map((input) => input.value);
    apiCall<string[]>(
      'DELETE',
      button.dataset.apiUrl || '',
      {user_keys: userKeys.join(',')},
      (error, result) => {
        if (error || !result) {
          for (const input of boxes(':disabled')) input.disabled = false;
          // 409: the site says why, like when it would leave one admin.
          const refused = error as {error_code?: number; description?: string};
          showNotification(
            (refused?.error_code === 409 && refused.description) ||
              (button.dataset.error || '').replace('{users}', count),
            'danger',
          );
          return;
        }
        const rows = result
          .map((key) => document.getElementById(key))
          .filter((row): row is HTMLElement => row !== null);
        Promise.all(rows.map(fadeOut)).then(() => {
          updateUserSelections();
          showNotification(
            (button.dataset.success || '').replace('{users}', count),
            'success',
          );
        });
      },
    );
  });
};

const initUserMergeBtn = (): void => {
  const button = document.getElementById('user-merge');
  button?.addEventListener('click', (event) => {
    event.preventDefault();
    const userKeys = boxes(':checked').map((input) => input.value);
    window.location.href = `${button.dataset.userMergeUrl}?user_keys=${userKeys.join(',')}`;
  });
};

export const initUserList = (): void => {
  initUserSelections();
  initUserDeleteBtn();
  initUserMergeBtn();
};

interface MergeUser {
  key: string;
  name: string;
  email: string;
}

export const initUserMerge = (): void => {
  let users: MergeUser[] = [];
  const keys = document.querySelector<HTMLInputElement>('#user_keys')?.value;
  const apiUrl =
    document.querySelector<HTMLElement>('.api-url')?.dataset.apiUrl || '';
  apiCall<MergeUser[]>('GET', apiUrl, {user_keys: keys}, (error, result) => {
    if (error || !result) {
      console.log('Something went terribly wrong');
      return;
    }
    users = result;
    for (const input of boxes()) input.disabled = false;
  });
  const setField = (name: string, value: string): void => {
    const field = document.querySelector<HTMLInputElement>(
      `input[name=${name}]`,
    );
    if (field) field.value = value;
  };
  for (const input of boxes()) {
    input.addEventListener('change', () => {
      for (const row of all('.user-row')) {
        row.classList.remove('success');
        row.classList.add('danger');
      }
      const row = document.getElementById(input.value);
      row?.classList.remove('danger');
      row?.classList.add('success');
      const user = users.find((u) => u.key === input.value);
      if (!user) return;
      setField('user_key', user.key);
      setField('name', user.name);
      setField('email', user.email);
    });
  }
};
