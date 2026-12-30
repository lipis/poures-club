// Puts the ads of an evening on the screen (main/static/src/script/site/tv-turns.ts) without one,
// for tests/tv_turns_test.py: each one of [the ads as they come, which of them are for sale, which
// of them the shows have already, how many breaks take one]. It says which of them were on.
import {fileURLToPath} from 'node:url';
import {runnerImport} from 'vite';

const root = fileURLToPath(new URL('..', import.meta.url));
const {module} = await runnerImport(
  `${root}main/static/src/script/site/tv-turns.ts`,
  {root, configFile: false, logLevel: 'error'},
);
const FEW = 12; // left, and more of them come (tv.ts)

const play = ([ads, sale, told, times]) => {
  const turns = new module.Turns((kind) => ({
    kind,
    isSale: sale.includes(kind),
  }));
  const queue = [];
  let longest = 0;
  const seen = Array.from({length: times}, () => {
    if (queue.length < FEW) turns.add(queue, ads);
    longest = Math.max(longest, queue.length);
    return turns.next(queue, (kind) => told.includes(kind));
  });
  return {seen, longest};
};

console.log(JSON.stringify(JSON.parse(process.argv[2]).map(play)));
