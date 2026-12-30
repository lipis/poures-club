// The clock of a score that is played again (score-replay.ts), with nothing of the page in it,
// so that tests/replay_clock.js can run it.

/** The seconds that a board stays: in the whole match, and in its key moments, where it has none
 * when it isn't one of them (control/score_replay.py). */
export type Timed = {lasts: number; key: number};

export const SPEEDS = [1, 2, 4];

export const seconds = ({lasts, key}: Timed, isKey: boolean): number =>
  isKey ? key : lasts;

/** The one that comes after this. The last one is always there. */
export const nextOf = (all: Timed[], at: number, isKey: boolean): number => {
  const next = all.findIndex((one, n) => n > at && seconds(one, isKey) > 0);
  return next < 0 ? all.length - 1 : next;
};

export const firstOf = (all: Timed[], isKey: boolean): number =>
  seconds(all[0], isKey) > 0 ? 0 : nextOf(all, 0, isKey);

/** The seconds until the last one, at this speed. */
export const leftAfter = (
  all: Timed[],
  at: number,
  isKey: boolean,
  speed: number,
): number =>
  all.slice(at, -1).reduce((sum, one) => sum + seconds(one, isKey), 0) / speed;

/** '1:05' */
export const clockText = (left: number): string => {
  const whole = Math.round(left);
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, '0')}`;
};
