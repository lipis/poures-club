// What the search of the lists finds (main/static/src/script/site/greeklish.ts), for
// tests/greeklish_test.py: for each [text, typed] whether it is in there.
import {fileURLToPath} from 'node:url';
import {runnerImport} from 'vite';

const root = fileURLToPath(new URL('..', import.meta.url));
const {module} = await runnerImport(
  `${root}main/static/src/script/site/greeklish.ts`,
  {root, configFile: false, logLevel: 'error'},
);

process.stdout.write(
  JSON.stringify(
    JSON.parse(process.argv[2]).map(([text, typed]) =>
      module.finds(text)(typed),
    ),
  ),
);
