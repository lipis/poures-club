// Puts the ads of an evening on the screen (main/static/src/script/site/tv-turns.ts) without one,
// for tests/tv_turns_test.py: each one of [what comes every time that it asks for more, which of
// them are for sale, which of them the shows have already, how many breaks take one, which of them
// begin at an hour, after how many breaks that has come]. It says which of them were on, how long the
// queue got and how many of them weren't the newest of their kind.
import {fileURLToPath} from 'node:url';
import {runnerImport} from 'vite';

const root = fileURLToPath(new URL('..', import.meta.url));
const {module} = await runnerImport(
  `${root}main/static/src/script/site/tv-turns.ts`,
  {root, configFile: false, logLevel: 'error'},
);
const FEW = 12; // left, and more of them come (tv.ts)

const play = ([batches, sale, told, times, soon = [], hour = 0]) => {
  let breaks = 0;
  const turns = new module.Turns(({kind}) => ({
    kind,
    isSale: sale.includes(kind),
    isSoon: soon.includes(kind),
    isOver: soon.includes(kind) && breaks > hour,
  }));
  const queue = [];
  const newest = {};
  let asked = 0;
  let longest = 0;
  let old = 0;
  const seen = Array.from({length: times}, () => {
    breaks++;
    if (queue.length < FEW) {
      const more = batches[asked++ % batches.length].map((kind) => ({kind}));
      for (const one of more) newest[one.kind] = one;
      turns.add(queue, more);
    }
    longest = Math.max(longest, queue.length);
    const one = turns.next(queue, (kind) => told.includes(kind));
    if (one && one !== newest[one.kind]) old++;
    return one?.kind ?? null;
  });
  return {seen, longest, old};
};

console.log(JSON.stringify(JSON.parse(process.argv[2]).map(play)));
