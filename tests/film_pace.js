// Plays the film of the family while a year ends (main/static/src/script/site/family-midnight.ts)
// without a screen, for tests/family_midnight_test.py: each one of [ms until the ten seconds,
// how many photos, how fast, how late each photo comes]. It says what is left when the last
// round is over, which photos were in it, and how fast every round went.
import {fileURLToPath} from 'node:url';
import {runnerImport} from 'vite';

const root = fileURLToPath(new URL('..', import.meta.url));
const {module} = await runnerImport(
  `${root}main/static/src/script/site/family-midnight.ts`,
  {root, configFile: false, logLevel: 'error'},
);
// A photo with the name of its year now and then, what it is expected to be late by, and all
// the faces (summit-film.ts).
const PHOTO_MS = 5500;
const LATE_MS = 300;
const FACES_MS = 18_000;
// The large clock after them, and it stays when there is no time for photos any more.
const CLOCK_MS = 8000;
const SHORT_MS = 30_000;

const play = ([left, photos, speed, late]) => {
  const next = (at, stride) =>
    at < photos - 1 ? Math.min(at + stride, photos - 1) : photos;
  const takes = (from, stride) => {
    let total = FACES_MS;
    for (let at = from; at < photos; at = next(at, stride)) {
      total += PHOTO_MS + LATE_MS;
    }
    return total;
  };
  const rates = [[]];
  let round = [];
  let at = 0;
  let plan;
  for (;;) {
    const pace = module.paceOf(
      left,
      (stride) => takes(at, stride),
      takes(0, 1),
      photos,
      speed,
      at ? plan : undefined,
    );
    plan = pace.more;
    rates.at(-1).push(pace.rate);
    if (at < photos) {
      round.push(at);
      left -= PHOTO_MS / pace.rate + late;
      at = next(at, pace.stride);
      continue;
    }
    left -= FACES_MS / pace.rate;
    if (left < CLOCK_MS + SHORT_MS) return {left, round, rates};
    left -= CLOCK_MS;
    rates.push([]);
    [round, at] = [[], 0];
  }
};

console.log(JSON.stringify(JSON.parse(process.argv[2]).map(play)));
