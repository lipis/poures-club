// Reads files as a member's own device would (main/static/src/script/watch), for
// tests/watch_reader_test.py: what each of them says, or why nothing comes out.
import {openAsBlob} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {runnerImport} from 'vite';

const root = fileURLToPath(new URL('..', import.meta.url));
const {module} = await runnerImport(
  `${root}main/static/src/script/watch/read.ts`,
  {root, configFile: false, logLevel: 'error'},
);

const answers = {};
for (const path of process.argv.slice(2)) {
  const shares = [];
  try {
    const file = await openAsBlob(path);
    answers[path] = await module.read(file, (share) => shares.push(share));
    answers[path].shares = shares;
  } catch (error) {
    answers[path] = {trouble: error.trouble ?? String(error.stack)};
  }
}
console.log(JSON.stringify(answers));
