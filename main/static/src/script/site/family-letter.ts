// The desk of the family's keeper (family_letter.html). Their line in a letter
// is kept as they write it, and a button that takes the letter to somebody
// writes down that it went: WhatsApp, or the link for any other app.
import {refresh} from '../common/nav';
import {later, pageSignal} from '../common/page';
import {savedNote} from '../common/saved';

const STOPS = 700; // ms without a key

export const initFamilyLetter = (): void => {
  const form = document.querySelector<HTMLFormElement>('form[data-letter]');
  const line = form?.querySelector<HTMLTextAreaElement>('[name=line]');
  if (!form || !line) return;
  const say = savedNote(form);

  // As tall as what is in it: it is a letter, not a box.
  const fit = (): void => {
    line.style.height = 'auto';
    const border = line.offsetHeight - line.clientHeight;
    line.style.height = `${line.scrollHeight + border}px`;
  };
  fit();
  // Again once the handwriting is here.
  void document.fonts?.ready.then(fit);
  addEventListener('resize', fit, {passive: true, signal: pageSignal()});

  let kept = line.value;
  let waits = 0;
  let going: AbortController | null = null;
  const keep = async (sent = false): Promise<boolean> => {
    window.clearTimeout(waits);
    if (line.value === kept && !sent) return true;
    // What is on its way is older than this.
    going?.abort();
    const mine = new AbortController();
    going = mine;
    const text = line.value;
    const data = new FormData(form);
    if (sent) data.set('sent', '1');
    try {
      const response = await fetch(form.action, {
        method: 'POST',
        body: data,
        credentials: 'same-origin',
        keepalive: true, // the chat that opens takes the screen
        signal: mine.signal,
      });
      // A signed-out session redirects to the sign-in page: not kept.
      if (!response.ok || response.redirected) {
        throw new Error(String(response.status));
      }
      kept = text;
      return true;
    } catch {
      if (!mine.signal.aborted) say(form.dataset.failed || '', true);
      return false;
    }
  };
  const keepAndSay = async (): Promise<void> => {
    if (line.value === kept) return;
    if (await keep()) say(`✓ ${form.dataset.saved}`);
  };
  line.addEventListener('input', () => {
    fit();
    window.clearTimeout(waits);
    waits = later(() => void keepAndSay(), STOPS);
  });
  line.addEventListener('change', () => void keepAndSay());
  // It is one line, however many it takes on a phone.
  line.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter' || event.isComposing) return;
    event.preventDefault();
    line.blur();
  });
  form.addEventListener('submit', (event) => event.preventDefault());

  const gone = async (then: number): Promise<void> => {
    if (await keep(true)) later(() => void refresh(), then);
  };
  form
    .querySelector('[data-letter-chat]')
    ?.addEventListener('click', () => void gone(600));
  const button = form.querySelector<HTMLElement>('[data-letter-link]');
  button?.addEventListener('click', async () => {
    const {letterLink: url = '', text, done = ''} = button.dataset;
    const phone = window.matchMedia('(pointer: coarse)').matches;
    try {
      if (phone && navigator.share) {
        await navigator.share({text, url});
        void gone(600);
        return;
      }
      await navigator.clipboard.writeText(url);
      button.textContent = done;
      void gone(1500); // time to read that
    } catch (error) {
      // They closed the list of apps. Without a clipboard the link is there to copy.
      if ((error as Error).name !== 'AbortError') window.prompt('', url);
    }
  });
};
