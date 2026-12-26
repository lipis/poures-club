// A summit's page (/summits/<id>/): adding photos and looking at them. And the
// founders' vote for the next one (/summits/vote/), which follows along.
import htmx from 'htmx.org';
import {all} from '../common/dom';
import {ledCountdown} from '../common/led';
import {visit} from '../common/nav';
import {every, pageSignal} from '../common/page';

// The server keeps 1800px at most: sending more only makes the wait longer.
const LONGEST = 1800;
// Made smaller it no longer says when it was taken. The start of the file as
// it was does, and the server reads it from there (photo.taken).
const HEAD = 256 * 1024;

/** The photo made smaller, or as it is when the browser can't read it. */
const shrink = async (file: File): Promise<Blob> => {
  try {
    const bitmap = await createImageBitmap(file, {
      imageOrientation: 'from-image',
    });
    const scale = Math.min(1, LONGEST / Math.max(bitmap.width, bitmap.height));
    const canvas = document.createElement('canvas');
    canvas.width = Math.round(bitmap.width * scale);
    canvas.height = Math.round(bitmap.height * scale);
    const context = canvas.getContext('2d');
    if (!context) return file;
    context.fillStyle = '#fff';
    context.fillRect(0, 0, canvas.width, canvas.height);
    context.imageSmoothingQuality = 'high';
    context.drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    bitmap.close();
    return await new Promise((resolve) =>
      canvas.toBlob((blob) => resolve(blob || file), 'image/jpeg', 0.9),
    );
  } catch {
    return file;
  }
};

const initUpload = (form: HTMLFormElement): void => {
  const input = form.querySelector<HTMLInputElement>('input[type=file]');
  const label = form.querySelector<HTMLElement>('[data-summit-label]');
  if (!input || !label) return;
  const signal = pageSignal();
  input.addEventListener('change', async () => {
    const files = Array.from(input.files || []);
    if (!files.length) return;
    input.disabled = true;
    form.classList.add('is-busy');
    let failed = 0;
    for (const [i, file] of files.entries()) {
      label.textContent = `${label.dataset.busy} ${i + 1}/${files.length}`;
      const data = new FormData(form);
      data.set('photos', await shrink(file), 'photo.jpg');
      data.set('heads', file.slice(0, HEAD), file.name);
      try {
        const response = await fetch(form.action, {
          body: data,
          headers: {'X-Photo-Upload': '1'},
          method: 'POST',
        });
        const answer = response.ok ? await response.json() : {failed: 1};
        failed += answer.failed;
      } catch {
        failed += 1;
      }
    }
    // They left the page while the photos were going up: leave them there.
    if (signal.aborted) return;
    if (failed) {
      form.classList.remove('is-busy');
      input.disabled = false;
      input.value = '';
      label.textContent = label.dataset.failed || '';
      if (failed === files.length) return;
    }
    void visit(window.location.pathname);
  });
};

const PICKING_MS = 5000;

/** They pick in Google's own page; this one waits, then brings the photos in
one by one. */
const initGoogle = (form: HTMLFormElement): void => {
  const label = form.querySelector<HTMLElement>('[data-summit-label]');
  if (!label) return;
  const signal = pageSignal();
  let asking = false;
  const ask = async (
    n: number,
  ): Promise<{
    error?: boolean;
    gone?: boolean;
    total?: number;
    waiting?: boolean;
  }> => {
    const data = new FormData(form);
    data.set('n', String(n));
    try {
      const response = await fetch(form.action, {body: data, method: 'POST'});
      return response.ok ? await response.json() : {error: true};
    } catch {
      return {error: true};
    }
  };
  const look = async (): Promise<void> => {
    if (asking || document.visibilityState !== 'visible') return;
    asking = true;
    let answer = await ask(0);
    if (signal.aborted) return;
    if (answer.waiting || answer.error) {
      asking = false;
      return;
    }
    form.classList.add('is-busy');
    const total = answer.total || 0;
    for (let n = 1; n < total; n++) {
      label.textContent = `${label.dataset.busy} ${n + 1}/${total}`;
      answer = await ask(n);
      // The same photo never goes in twice, so asking again is safe.
      if (answer.error) await ask(n);
    }
    if (!signal.aborted) void visit(window.location.pathname);
  };
  every(look, PICKING_MS);
  // Back from Google's page: no need to wait for the next round.
  document.addEventListener('visibilitychange', look, {signal});
};

const initViewer = (box: HTMLDialogElement): void => {
  const links = all<HTMLAnchorElement>('[data-summit-photo]');
  const image = box.querySelector('img') as HTMLImageElement;
  const caption = box.querySelector('[data-viewer-when]') as HTMLElement;
  let at = 0;
  const show = (index: number): void => {
    at = (index + links.length) % links.length;
    image.src = links[at].href;
    image.alt = links[at].querySelector('img')?.alt || '';
    caption.textContent = links[at].dataset.summitPhoto || '';
  };
  links.forEach((link, index) => {
    link.addEventListener('click', (event) => {
      if (event.metaKey || event.ctrlKey || event.shiftKey) return;
      event.preventDefault();
      show(index);
      box.showModal();
    });
  });
  box.classList.toggle('is-single', links.length < 2);
  box.addEventListener('click', (event) => {
    const button = (event.target as Element).closest<HTMLElement>(
      '[data-viewer]',
    );
    const step = Number(button?.dataset.viewer);
    if (step) show(at + step);
    else if (button || event.target === box) box.close();
  });
  box.addEventListener('keydown', (event) => {
    if (event.key === 'ArrowLeft') show(at - 1);
    if (event.key === 'ArrowRight') show(at + 1);
  });
};

const VOTE_MS = 4000;

/** Brings in the others' votes; the server says 204 while nothing changed. */
const initVote = (live: HTMLElement): void => {
  const signal = pageSignal();
  let asking = false;
  every(async () => {
    if (asking || document.visibilityState !== 'visible') return;
    asking = true;
    const step = live.querySelector<HTMLElement>('[data-vote-step]');
    const url = `${live.dataset.voteLive}?step=${step?.dataset.voteStep || ''}`;
    try {
      const response = await fetch(url, {signal});
      // A redirect is the sign-in page: not something to put in here.
      if (response.status === 200 && !response.redirected) {
        const html = await response.text();
        if (!signal.aborted) {
          live.innerHTML = html;
          htmx.process(live);
        }
      }
    } catch {
      // No signal, or the page was left: the next one brings it.
    }
    asking = false;
  }, VOTE_MS);
};

export const initSummits = (): void => {
  all<HTMLElement>('[data-vote-live]').forEach(initVote);
  all<HTMLElement>('.vote-clock [data-countdown]').forEach((clock) => {
    ledCountdown(clock);
  });
  all<HTMLFormElement>('[data-summit-upload]').forEach(initUpload);
  all<HTMLFormElement>('[data-summit-google]').forEach(initGoogle);
  all<HTMLDialogElement>('[data-summit-viewer]').forEach(initViewer);
};
