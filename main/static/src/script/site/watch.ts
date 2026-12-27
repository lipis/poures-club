// The file of an Apple Watch or of Strava (macro/watch.html), from the device of a
// member to the rankings. A worker reads it right here (script/watch) and only what it
// found goes to the site. Meanwhile the page stays, with a bar that moves and a screen
// that doesn't go dark.
import {fetchDocument, refresh} from '../common/nav';
import {pageSignal} from '../common/page';
import {askFirst} from '../common/util';
import type {Brought} from '../watch/track';
import type {Answer} from '../watch/worker';
import Reader from '../watch/worker?worker';
import {initOneOf} from './one-of';

const TRIES = 3;
const AGAIN_MS = 2000;

/** What is in the file, or why it can't tell. */
const readHere = (
  file: File,
  tell: (share: number) => void,
): Promise<Exclude<Answer, {share: number}>> =>
  new Promise((resolve) => {
    const reader = new Reader();
    const stop = (answer: Exclude<Answer, {share: number}>): void => {
      reader.terminate();
      resolve(answer);
    };
    reader.addEventListener('message', ({data}: MessageEvent<Answer>) => {
      if ('share' in data) tell(data.share);
      else stop(data);
    });
    // Not enough memory for it, or no signal to bring the reader itself.
    reader.addEventListener('error', () => stop({trouble: 'broken'}));
    pageSignal().addEventListener('abort', () => stop({trouble: 'broken'}));
    reader.postMessage(file);
  });

/** Whether it got there. With no signal it tries again: the reading took a while. */
const send = async (
  href = '',
  token = '',
  brought?: Brought,
): Promise<boolean> => {
  const data = new FormData();
  data.set('csrf_token', token);
  // As a file: a field of a form can't be as long as that.
  if (brought) data.set('log', new Blob([JSON.stringify(brought)]));
  for (let left = TRIES; left; left -= 1) {
    try {
      const response = await fetch(href, {
        method: 'POST',
        body: data,
        credentials: 'same-origin',
      });
      // A signed-out session redirects to the sign-in page: not saved.
      return response.ok && !response.redirected;
    } catch {
      await new Promise((done) => window.setTimeout(done, AGAIN_MS));
    }
  }
  return false;
};

/** The page again, with what came in or without what went. */
const settle = async (box: HTMLElement): Promise<void> => {
  const part = box.closest<HTMLElement>('#garmin-box');
  // On the profile only its part, so that nothing they were typing gets lost.
  const next = part
    ? (await fetchDocument(location.href))?.getElementById('garmin-box')
    : null;
  if (part && next) {
    part.replaceChildren(...next.childNodes);
    part.hidden = next.hidden;
    part.toggleAttribute('data-stays', 'stays' in next.dataset);
    initOneOf(part);
    initWatch(part);
    return;
  }
  await refresh();
  if (box.isConnected) location.reload();
  else document.getElementById('join')?.scrollIntoView();
};

export const initWatch = (root: ParentNode = document): void => {
  for (const box of root.querySelectorAll<HTMLElement>('[data-watch]')) {
    const find = <T extends HTMLElement>(name: string): T | null =>
      box.querySelector<T>(`[data-watch-${name}]`);
    const input = find<HTMLInputElement>('file');
    const buttons = find('do');
    const wait = find('wait');
    const bar = find<HTMLProgressElement>('bar');
    const share = find('share');
    const doing = find('doing');
    const trouble = find('trouble');
    if (!input || !buttons || !wait || !bar || !share || !doing || !trouble) {
      continue;
    }
    const reading = doing.textContent;
    const show = (busy: boolean, wrong = ''): void => {
      buttons.hidden = busy;
      wait.hidden = !busy;
      trouble.hidden = !wrong;
      trouble.textContent = wrong;
    };
    const tell = (now: number): void => {
      bar.value = now;
      share.textContent = `${now}%`;
    };

    input.addEventListener('change', async () => {
      const [file] = input.files ?? [];
      if (!file) return;
      const left = pageSignal();
      tell(0);
      doing.textContent = reading;
      show(true);
      // Not every browser has it, and a low battery says no.
      const light = navigator.wakeLock?.request('screen').catch(() => null);
      const answer = await readHere(file, tell);
      input.value = ''; // so that the same one can be picked again
      let wrong = '';
      if ('trouble' in answer) {
        wrong = box.dataset[answer.trouble] || '';
      } else {
        tell(100);
        doing.textContent = box.dataset.saving || '';
        const {watch, token, lost} = box.dataset;
        if (!(await send(watch, token, answer.brought))) wrong = lost || '';
      }
      void light?.then((lock) => lock?.release());
      if (left.aborted) return;
      if (wrong) show(false, wrong);
      else await settle(box);
    });

    const forget = find('forget');
    forget?.addEventListener('click', async () => {
      const {watchForget, message = '', yes} = forget.dataset;
      const left = pageSignal();
      if (!(await askFirst(message, yes, true)) || left.aborted) return;
      const gone = await send(watchForget, box.dataset.token);
      if (left.aborted) return;
      if (gone) await settle(box);
      else show(false, box.dataset.lost);
    });
  }
};
