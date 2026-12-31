// The real news on Poures TV (control/tv_real.py). What happens out there is only an aside between
// what is ours: a browser has it once an hour, from one page to the next, and one that can't
// remember when that was has none.
export const REAL = 'real'; // the kind of ad
export const MARK = 'REAL LIFE'; // on all of them, and along the bottom too
const LAST = 'tv-real'; // in localStorage
const HOUR = 3_600_000;

/** Whether it is too early for an ad of this kind. */
export const isTooSoon = (kind: string): boolean => {
  if (kind !== REAL) return false;
  try {
    return Date.now() - Number(localStorage.getItem(LAST)) < HOUR;
  } catch {
    return true;
  }
};

/** An ad of this kind goes on the screen. */
export const wasOn = (kind?: string): void => {
  if (kind !== REAL) return;
  try {
    localStorage.setItem(LAST, String(Date.now()));
  } catch {
    // It has no room for anything.
  }
};
