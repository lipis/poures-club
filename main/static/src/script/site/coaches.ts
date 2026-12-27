// The coaches: sending an invitation, and the flag a coach picks, which shows big next to
// the list as they go through it.
import {all} from '../common/dom';
import {send} from '../common/send';

export const initCoaches = (): void => {
  const button = document.querySelector<HTMLElement>('[data-coach-send]');
  button?.addEventListener('click', () => {
    const {coachSend, text} = button.dataset;
    if (coachSend) send(button, coachSend, text);
  });
  const list = document.querySelector<HTMLSelectElement>('[data-coach-flags]');
  list?.addEventListener('change', () => {
    for (const flag of all('[data-coach-flag]')) {
      flag.className = flag.className.replace(/\bfi-\S+/, `fi-${list.value}`);
    }
  });
};
