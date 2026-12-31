// Says when the giant potato of Poures MTV comes down (main/static/src/script/site/mtv-drop.ts), for
// tests/mtv_drop_test.py: for each of these moments, in ms, the one that is on or comes next.
import {fileURLToPath} from 'node:url';
import {runnerImport} from 'vite';

const root = fileURLToPath(new URL('..', import.meta.url));
const {module} = await runnerImport(
  `${root}main/static/src/script/site/mtv-drop.ts`,
  {root, configFile: false, logLevel: 'error'},
);

process.stdout.write(
  JSON.stringify(JSON.parse(process.argv[2]).map(module.dropAt)),
);
