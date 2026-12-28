// Grows the tree of a page (main/static/src/script/site/tree.ts) for tests/tree_test.py: the
// flowers that are open by each of the parts of the road it is given, and where they are.
import {fileURLToPath} from 'node:url';
import {runnerImport} from 'vite';

const root = fileURLToPath(new URL('..', import.meta.url));
const {module} = await runnerImport(
  `${root}main/static/src/script/site/tree.ts`,
  {root, configFile: false, logLevel: 'error'},
);

const opens = JSON.parse(process.argv[2]);
const tree = module.growTree(opens, () => [0, 0, 0]);
console.log(JSON.stringify(opens.map((part) => tree.blooms(1, part))));
