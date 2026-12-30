// Plays the score of a match again (main/static/src/script/site/replay-clock.ts) without a
// screen, for tests/score_replay_test.py: each one of [its moments, only the key ones, how
// fast]. It says which of them were on the board, and the time that was left at each.
import {fileURLToPath} from 'node:url';
import {runnerImport} from 'vite';

const root = fileURLToPath(new URL('..', import.meta.url));
const {module} = await runnerImport(
  `${root}main/static/src/script/site/replay-clock.ts`,
  {root, configFile: false, logLevel: 'error'},
);

const play = ([moments, isKey, speed]) => {
  let at = module.firstOf(moments, isKey);
  const seen = [];
  const left = [];
  for (;;) {
    seen.push(at);
    left.push(module.clockText(module.leftAfter(moments, at, isKey, speed)));
    if (at === moments.length - 1) return {seen, left};
    at = module.nextOf(moments, at, isKey);
  }
};

console.log(JSON.stringify(JSON.parse(process.argv[2]).map(play)));
