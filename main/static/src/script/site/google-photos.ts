// Photos from Google Photos (control/google_photos.py). They pick in Google's own
// page while this one waits; then it brings them in, one by one.
import {refresh} from '../common/nav';
import {every, pageSignal} from '../common/page';
import {addPhoto} from './photo';

const PICKING_MS = 5000;

interface Answer {
  error?: boolean;
  gone?: boolean;
  photo?: string;
  total?: number;
  waiting?: boolean;
}

// Also when they left the page for another while the photos were coming in: one
// at a time.
let busy = false;

export const initGooglePhotos = (): void => {
  const form = document.querySelector<HTMLFormElement>('form#google-photos');
  const label = form?.querySelector<HTMLElement>('[data-busy]');
  if (!form || !label) return;
  const signal = pageSignal();

  const ask = async (n?: number): Promise<Answer> => {
    const data = new FormData(form);
    if (n !== undefined) data.set('n', String(n));
    try {
      const response = await fetch(form.action, {body: data, method: 'POST'});
      return response.ok ? await response.json() : {error: true};
    } catch {
      return {error: true};
    }
  };

  const bringIn = async (total: number): Promise<void> => {
    form.classList.add('is-busy');
    for (let n = 0; n < total; n++) {
      const count = total > 1 ? ` ${n + 1}/${total}` : '';
      label.textContent = label.dataset.busy + count;
      let answer = await ask(n);
      // The same photo never goes in twice, so asking again is safe.
      if (answer.error) answer = await ask(n);
      if (answer.gone) break;
      if (answer.photo && !signal.aborted) {
        // The one of a profile isn't kept yet: they choose a square of it first.
        const bytes = Uint8Array.from(atob(answer.photo), (c) =>
          c.charCodeAt(0),
        );
        await addPhoto(new Blob([bytes], {type: 'image/jpeg'}));
      }
    }
    // They show over the button, in a part of the page with only such photos.
    const part = form.closest('[data-album]')?.id;
    if (!signal.aborted) {
      await refresh();
      if (part) document.getElementById(part)?.scrollIntoView();
    }
    form.classList.remove('is-busy');
  };

  const look = async (): Promise<void> => {
    if (busy || document.visibilityState !== 'visible') return;
    busy = true;
    const {error, total, waiting} = await ask();
    if (!signal.aborted && !waiting && !error) await bringIn(total || 0);
    busy = false;
  };
  every(look, PICKING_MS);
  // Back from Google's page: no need to wait for the next round.
  document.addEventListener('visibilitychange', look, {signal});
};
