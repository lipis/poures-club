// Leaves Poures MTV on (main/static/src/script/site/mtv-order.ts) without a TV, for
// tests/mtv_order_test.py: for each one of {songs: [{key, s, band, isTwice}], at: when it goes on in
// ms, turns: how many of them, premiere: {key, at}} it says what was on, one after the other.
import {fileURLToPath} from 'node:url';
import {runnerImport} from 'vite';

const root = fileURLToPath(new URL('..', import.meta.url));
const {module} = await runnerImport(
  `${root}main/static/src/script/site/mtv-order.ts`,
  {root, configFile: false, logLevel: 'error'},
);

const play = ({songs, at, turns, premiere}) => {
  const on = [];
  let now = at;
  while (on.length < turns) {
    const turn = module.turnAt(songs, now, premiere);
    on.push(turn);
    now = turn.ends;
  }
  return on;
};

process.stdout.write(JSON.stringify(JSON.parse(process.argv[2]).map(play)));
