// /profile/: what changes with a tap (clubs, country, race)
// saves itself and says so. What is typed waits for the Save button.
import {all} from '../common/dom';
import {savedNote} from '../common/saved';
import {askFirst} from '../common/util';

/** What /profile/auto/ answers: for a club also how they stand with it now
 * (invites.py): in, waits, locked, shut or out. */
interface Saved {
  club?: string;
}

export const initProfile = (): void => {
  const form = document.querySelector<HTMLFormElement>('form[data-auto]');
  if (!form) return;
  const token = form.querySelector<HTMLInputElement>('[name=csrf_token]');

  const say = savedNote(form);

  const save = async (
    input: HTMLInputElement,
    on: boolean,
  ): Promise<Saved | null> => {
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
      const saved = (await response.json()) as Saved;
      const waits = saved.club === 'waits';
      say(waits ? form.dataset.knocked || '' : `✓ ${form.dataset.saved}`);
      return saved;
    } catch {
      say(form.dataset.failed || '', true);
      return null;
    }
  };

  const standWith = (key: string): string =>
    form
      .querySelector(`[name=clubs][value="${key}"]`)
      ?.closest<HTMLElement>('[data-stand]')?.dataset.stand || '';

  // What a club asks for shows under it once they are in, and the Garmin also while
  // they wait: it opens the door.
  const showBoxes = (): void => {
    for (const box of all('[data-box-of]', form)) {
      const at = box.dataset.boxAt?.split(' ') || [];
      const keys = box.dataset.boxOf?.split(' ') || [];
      const was = box.hidden;
      box.hidden =
        box.dataset.boxStays === undefined &&
        !keys.some((key) => at.includes(standWith(key)));
      if (was && !box.hidden) {
        box.querySelector<HTMLInputElement>('input[type=text]')?.focus();
      }
    }
  };

  const settle = (input: HTMLInputElement, stand: string): void => {
    const chip = input.closest<HTMLElement>('[data-stand]');
    if (chip) chip.dataset.stand = stand;
    input.checked = stand === 'in' || stand === 'waits';
    // Out of a club that is locked or by invitation, only somebody else brings them
    // back.
    input.disabled =
      stand === 'shut' ||
      stand === 'locked' ||
      (stand === 'out' && input.dataset.gone !== undefined);
    showBoxes();
  };

  // One at a time, in the order they were tapped.
  let queue: Promise<void> = Promise.resolve();
  form.addEventListener('change', async (event) => {
    const input = event.target;
    if (!(input instanceof HTMLInputElement)) return;
    if (input.type !== 'checkbox' && input.type !== 'radio') return;
    // Says nothing without what goes with it (macro/one_of.html).
    if (input.dataset.waits !== undefined) return;
    const on = input.checked;
    const chip = input.closest<HTMLElement>('[data-stand]');
    const {leave, yes} = input.dataset;
    if (leave && !on && chip?.dataset.stand === 'in') {
      input.checked = !(await askFirst(leave, yes, true));
      if (input.checked) return;
    }
    queue = queue.then(async () => {
      const saved = await save(input, on);
      if (chip) settle(input, saved?.club || chip.dataset.stand || '');
    });
  });
};
