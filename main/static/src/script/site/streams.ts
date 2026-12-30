// The pictures on a string (control/stream.py). On the wall a name is saved as soon as it is
// written, and the picture over it comes out of the dark. And wherever a photo of somebody is
// asked for, a tap copies what they are called in the albums, ready for the search of Google's
// own page.
import htmx from 'htmx.org';
import {all} from '../common/dom';

/** Saves the name under a picture. What comes back takes its place on the wall. */
const develop = async (form: HTMLFormElement): Promise<void> => {
  if (form.classList.contains('is-busy')) return;
  const body = new FormData(form);
  body.set('card', '1');
  form.classList.remove('is-failed');
  form.classList.add('is-busy');
  const holder = document.createElement('template');
  try {
    const response = await fetch(form.action, {body, method: 'POST'});
    if (response.ok) holder.innerHTML = await response.text();
  } catch {
    // No signal.
  }
  const card = holder.content.querySelector('.stream-card');
  if (card) {
    form.closest('.stream-card')?.replaceWith(card);
    htmx.process(card);
  }
  form.classList.toggle('is-failed', !card);
  form.classList.remove('is-busy');
};

const initWall = (): void => {
  const nameIn = (form: HTMLFormElement | undefined) =>
    form?.querySelector<HTMLInputElement>('[name="name"]');
  for (const form of all<HTMLFormElement>('form[data-stream]')) {
    const name = nameIn(form);
    form.addEventListener('submit', (event) => {
      event.preventDefault();
      // Whoever is writing goes on to the next one, with the keyboard still up.
      if (document.activeElement === name) {
        const forms = all<HTMLFormElement>('form[data-stream]');
        nameIn(forms[forms.indexOf(form) + 1])?.focus();
      }
      void develop(form);
    });
    // Leaving it is as good as the tick, once there is something in it.
    name?.addEventListener('change', () => {
      if (name.value.trim()) void develop(form);
    });
  }
};

const initNames = (): void => {
  const buttons = all('[data-called-there]');
  for (const button of buttons) {
    button.addEventListener('click', async () => {
      const name = button.dataset.calledThere || '';
      try {
        await navigator.clipboard.writeText(name);
      } catch {
        return; // no clipboard here: the name is there to read
      }
      for (const one of buttons) {
        const copied = one.dataset.calledThere === name;
        const icon = one.querySelector('.bi-copy, .bi-check-lg');
        if (icon) icon.className = `bi bi-${copied ? 'check-lg' : 'copy'}`;
      }
    });
  }
};

export const initStreams = (): void => {
  initWall();
  initNames();
};
