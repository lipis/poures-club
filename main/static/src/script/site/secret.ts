// The bar on top of a personal page (macro/secret.html). Share opens the page to
// whoever has its address and sends it; whoever changes their mind on the share
// sheet leaves it as it was.
import {on} from '../common/dom';
import {visit} from '../common/nav';

const COPIED_MS = 1600;
let busy = false;

const save = async (form: HTMLFormElement, open: boolean): Promise<boolean> => {
  const body = new FormData(form);
  body.set('open', open ? '1' : '0');
  try {
    const response = await window.fetch(form.action, {
      method: 'POST',
      credentials: 'same-origin',
      body,
    });
    return response.ok && !response.redirected;
  } catch {
    return false;
  }
};

const again = (): Promise<void> => visit(window.location.pathname);

// Whether it went out. The browser wants the share sheet right at the tap, so
// this can't wait for the page to open first.
const send = async (button: HTMLElement): Promise<boolean> => {
  const url = window.location.origin + window.location.pathname;
  if (navigator.share) {
    try {
      await navigator.share({title: document.title, url});
      return true;
    } catch (error) {
      if ((error as Error).name === 'AbortError') return false;
    }
  }
  try {
    await navigator.clipboard.writeText(url);
  } catch {
    return false;
  }
  const label = button.querySelector('span:last-child');
  if (label) label.textContent = button.dataset.copied || '';
  await new Promise((done) => window.setTimeout(done, COPIED_MS));
  return true;
};

const once = async (run: () => Promise<void>): Promise<void> => {
  if (busy) return;
  busy = true;
  try {
    await run();
  } finally {
    busy = false;
  }
};

const formOf = (button: Element): HTMLFormElement | null =>
  button.closest<HTMLFormElement>('[data-secret-page]');

// Admin > Hidden pages: every roll of the dice is another address. Nothing changes
// until they save it.
let rolls = 0;
const otherWords = (button: HTMLElement): void => {
  const ideas = button.closest<HTMLElement>('[data-ideas]')?.dataset.ideas;
  const words = button.closest('form')?.querySelector('input[name=words]');
  const dice = button.querySelector<HTMLElement>('.bi');
  if (!ideas || !dice || !(words instanceof HTMLInputElement)) return;
  const all = ideas.split(' ');
  words.value = all[rolls % all.length];
  rolls += 1;
  dice.className = `bi bi-dice-${(rolls % 6) + 1}`;
  dice.style.rotate = `${rolls * 90}deg`;
};

export const initSecretPages = (): void => {
  on('click', '[data-secret-share]', (_event, button) => {
    const form = formOf(button);
    if (!form) return;
    void once(async () => {
      const wasOpen = 'open' in form.dataset;
      const opening = wasOpen ? Promise.resolve(true) : save(form, true);
      const sent = await send(button);
      const opened = await opening;
      // Changed their mind, or the signal was lost for a moment.
      if (!wasOpen && !sent) await save(form, false);
      else if (!opened) await save(form, true);
      await again();
    });
  });
  on('click', '[data-secret-close]', (_event, button) => {
    const form = formOf(button);
    if (!form) return;
    void once(async () => {
      await save(form, false);
      await again();
    });
  });
  on('click', '[data-other-words]', (_event, button) => otherWords(button));
};
