// The box of the ten thoughts (thoughts.html). What somebody has written and not sent is there
// when they come back, also if their phone has closed the app in the meantime. And so is what
// they took back with the Undo, or what didn't go through.
import {fit} from '../common/dom';

const KEPT = 'thought:'; // localStorage, and then whose it is

// sent: how many thoughts there were when it was, '' until then.
type Kept = {text: string; sent: string};

const read = (key: string): Kept | null => {
  try {
    return JSON.parse(localStorage.getItem(key) || 'null');
  } catch {
    return null;
  }
};

const write = (key: string, kept: Kept | null): void => {
  try {
    if (kept?.text) localStorage.setItem(key, JSON.stringify(kept));
    else localStorage.removeItem(key);
  } catch {} // private mode
};

export const initThoughts = (): void => {
  const box = document.querySelector<HTMLFormElement>('[data-thoughts]');
  const text = box?.querySelector('textarea');
  if (!box || !text) return;
  const key = KEPT + box.dataset.thoughts;
  const said = box.dataset.said || '';
  const kept = read(key);
  const isThere = Boolean(kept?.sent) && kept?.sent !== said; // it went through
  if (kept && !isThere) text.value ||= kept.text;
  if (isThere && !document.querySelector('.alert-undo')) write(key, null);
  fit(text);
  text.addEventListener('input', () => {
    write(key, {text: text.value, sent: ''});
    fit(text);
  });
  box.addEventListener('submit', () =>
    write(key, {text: text.value, sent: said}),
  );
};
