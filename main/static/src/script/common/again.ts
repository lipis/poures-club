import {later} from './page';

/** How long until a page asks again: `since` something last happened on it. Whoever leaves one
 *  open for hours isn't waiting for the next second. */
const pace = (since: number): number => {
  const minutes = (Date.now() - since) / 60_000;
  return minutes < 3 ? 3000 : minutes < 15 ? 10_000 : 30_000;
};

/** Calls it again and again for as long as the page is open. */
export const again = (ask: () => Promise<void>, since: () => number): void => {
  later(async () => {
    await ask();
    again(ask, since);
  }, pace(since()));
};
