// What main/static/src/script/site/vo2.ts says of [[metres, seconds], ...], for
// tests/metrisis_test.py: of each the VO2 max, and the time that comes back out of that.
import {fileURLToPath} from 'node:url';
import {runnerImport} from 'vite';

const root = fileURLToPath(new URL('..', import.meta.url));
const {module} = await runnerImport(
  `${root}main/static/src/script/site/vo2.ts`,
  {root, configFile: false, logLevel: 'error'},
);
const {vo2Of, secondsFor, topSpeed, clock} = module;
console.log(
  JSON.stringify(
    JSON.parse(process.argv[2]).map(([meters, seconds]) => {
      const vo2 = vo2Of(meters, seconds);
      return [vo2, clock(secondsFor(vo2, meters)), topSpeed(vo2)];
    }),
  ),
);
