// Which of these the browser takes for the word of two members, for tests/pacts_test.py. What
// pacts.py keeps of a word and what main/static/src/script/site/pact-word.ts looks for have to be
// the same, or somebody says it and nothing happens.
// [[what the page has, [what somebody types, …]], …] -> [[whether it is the word, …], …]
import {fileURLToPath} from 'node:url';
import {runnerImport} from 'vite';

const root = fileURLToPath(new URL('..', import.meta.url));
const {
  module: {plain, wordIn},
} = await runnerImport(`${root}main/static/src/script/site/pact-word.ts`, {
  root,
  configFile: false,
  logLevel: 'error',
});
const hears = async (pact, text) =>
  (await wordIn(pact, [plain(text)])) !== undefined;
const heard = await Promise.all(
  JSON.parse(process.argv[2]).map(([pact, texts]) =>
    Promise.all(texts.map((text) => hears(pact, text))),
  ),
);
console.log(JSON.stringify(heard));
