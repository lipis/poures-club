// The reading, away from the page: a big file takes a while, and the page has to
// move meanwhile. It is loaded only when somebody picks a file (site/watch.ts).
import type {Brought} from './track';
import {Nothing, read, type Trouble} from './read';

export type Answer =
  {share: number} | {brought: Brought} | {trouble: Trouble | 'old' | 'broken'};

const say = (answer: Answer): void => postMessage(answer);

addEventListener('message', async ({data}: MessageEvent<File>) => {
  // Phones from before 2023 can't open a zip.
  if (!('DecompressionStream' in globalThis)) return say({trouble: 'old'});
  let last = 0;
  try {
    const brought = await read(data, (share) => {
      const now = Math.floor(share * 100);
      if (now > last) say({share: now});
      last = Math.max(last, now);
    });
    say({brought});
  } catch (error) {
    say({trouble: error instanceof Nothing ? error.trouble : 'broken'});
  }
});
