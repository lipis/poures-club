// Draws from the hat of Poures TV (main/static/src/script/site/tv-hat.ts) without a screen, for
// tests/tv_hat_test.py: each evening is [what there is to draw from every time, how many times, what
// has been on already]. It says the name of each one that came out, or null.
import {fileURLToPath} from 'node:url';
import {runnerImport} from 'vite';

const root = fileURLToPath(new URL('..', import.meta.url));
const {module} = await runnerImport(
  `${root}main/static/src/script/site/tv-hat.ts`,
  {root, configFile: false, logLevel: 'error'},
);

const play = ([batches, times, had]) => {
  // A name begins with its kind, as in data-draw: «quiz 7».
  const hat = new module.Hat((name) => ({name, kind: name.split(' ')[0]}));
  for (const name of had) hat.see(name);
  return Array.from({length: times}, (_, n) => {
    const one = hat.draw(batches[n % batches.length]);
    if (one !== null) hat.see(one);
    return one;
  });
};

console.log(JSON.stringify(JSON.parse(process.argv[2]).map(play)));
