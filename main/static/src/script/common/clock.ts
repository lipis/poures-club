// What time it is on the site, for what begins at the same moment on every screen (site/mtv.ts).
// The clock of a device can be wrong, on an old TV by whole minutes. Every answer of the server
// says what time it was there when it left.
const SLOW = 10_000; // ms for an answer. One that took longer says nothing any more
const CLOSE = 3000; // ms. It says only the second, and it was on its way for a moment
const HALF = 500; // of a second, so that it is as often too early as too late

let ahead = 0; // ms, of the clock of this device

/** From an answer that has just come. asked: when they asked, by the clock of this device. */
export const hearTime = (response: Response, asked: number): void => {
  const now = Date.now();
  const left = Date.parse(response.headers.get('Date') ?? '') + HALF - now;
  if (Number.isNaN(left) || now - asked > SLOW) return;
  // A clock that is right stays as it is, and no answer moves it a little.
  if (Math.abs(left - ahead) > CLOSE) ahead = Math.abs(left) > CLOSE ? left : 0;
};

export const siteNow = (): number => Date.now() + ahead;
