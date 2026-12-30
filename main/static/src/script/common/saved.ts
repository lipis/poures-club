// The note of a form that saves itself: it comes over the page for a moment.
import {later} from './page';

/** How long somebody needs for it. */
const timeFor = (text: string): number => Math.max(1800, 70 * text.length);

/** Puts one in a form, or what else saves, and answers with what shows a text in it. */
export const savedNote = (
  form: HTMLElement,
): ((text: string, failed?: boolean) => void) => {
  const note = document.createElement('div');
  note.className = 'auto-saved';
  note.setAttribute('role', 'status');
  note.hidden = true;
  form.append(note);
  let shown = 0;
  return (text, failed = false) => {
    shown += 1;
    const mine = shown;
    note.textContent = text;
    note.classList.toggle('is-failed', failed);
    note.hidden = false;
    later(
      () => {
        if (mine === shown) note.hidden = true;
      },
      failed ? 5000 : timeFor(text),
    );
  };
};
