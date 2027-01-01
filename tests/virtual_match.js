// Where the ball and the players of the match under construction are
// (main/static/src/script/site/virtual-ball.ts), for tests/virtual_match_test.py: for each one of
// [legs, steps, when] the ball and the player at that second.
import {fileURLToPath} from 'node:url';
import {runnerImport} from 'vite';

const root = fileURLToPath(new URL('..', import.meta.url));
const {module} = await runnerImport(
  `${root}main/static/src/script/site/virtual-ball.ts`,
  {root, configFile: false, logLevel: 'error'},
);

console.log(
  JSON.stringify(
    JSON.parse(process.argv[2]).map(([legs, steps, at]) => {
      const {x, y} = module.runAt(steps, at);
      return {ball: module.ballAt(legs, at), player: [x, y]};
    }),
  ),
);
