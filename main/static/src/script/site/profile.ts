// /profile/: what changes with a tap (clubs, country, race)
// saves itself and says so. What is typed waits for the Save button.
import {later} from '../common/page';
import {askFirst} from '../common/util';

export const initProfile = (): void => {
  const form = document.querySelector<HTMLFormElement>('form[data-auto]');
  if (!form) return;
  const token = form.querySelector<HTMLInputElement>('[name=csrf_token]');

  const note = document.createElement('div');
  note.className = 'auto-saved';
  note.setAttribute('role', 'status');
  note.hidden = true;
  form.append(note);
  let shown = 0;
  const say = (text: string, failed = false): void => {
    shown += 1;
    const mine = shown;
    note.textContent = text;
    note.classList.toggle('is-failed', failed);
    note.hidden = false;
    later(
      () => {
        if (mine === shown) note.hidden = true;
      },
      failed ? 5000 : 1800,
    );
  };

  const save = async (
    input: HTMLInputElement,
    on: boolean,
  ): Promise<boolean> => {
    const data = new FormData();
    data.set('csrf_token', token?.value || '');
    data.set('name', input.name);
    data.set('value', input.value);
    data.set('on', on ? '1' : '');
    say(form.dataset.saving || '');
    try {
      const response = await fetch(form.dataset.auto || '', {
        method: 'POST',
        body: data,
        credentials: 'same-origin',
      });
      // A signed-out session redirects to the sign-in page: not saved.
      if (!response.ok || response.redirected) {
        throw new Error(String(response.status));
      }
      say(`✓ ${form.dataset.saved}`);
      return true;
    } catch {
      say(form.dataset.failed || '', true);
      return false;
    }
  };

  // One at a time, in the order they were tapped.
  let queue: Promise<void> = Promise.resolve();
  form.addEventListener('change', async (event) => {
    const input = event.target;
    if (!(input instanceof HTMLInputElement)) return;
    if (input.type !== 'checkbox' && input.type !== 'radio') return;
    const on = input.checked;
    // A club by invitation: once out, only somebody else brings them back.
    const {leave, yes} = input.dataset;
    if (leave && !on) {
      input.checked = !(await askFirst(leave, yes, true));
      if (input.checked) return;
      input.disabled = true;
    }
    queue = queue.then(async () => {
      if ((await save(input, on)) || !leave) return;
      // Still in: the Save button doesn't do it, so they tap again.
      input.checked = true;
      input.disabled = false;
    });
  });
};
