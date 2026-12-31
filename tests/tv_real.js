// Leaves Poures TV on for two hours and a half and asks for an ad of one kind every minute
// (main/static/src/script/site/tv-real.ts), for tests/real_life_test.py. It says in which minutes
// one was on: of the real news, of our own, and of the real ones where the browser can't remember
// anything.
import {fileURLToPath} from 'node:url';
import {runnerImport} from 'vite';

const root = fileURLToPath(new URL('..', import.meta.url));
const {module} = await runnerImport(
  `${root}main/static/src/script/site/tv-real.ts`,
  {root, configFile: false, logLevel: 'error'},
);
const START = Date.UTC(2026, 11, 31, 18);

const evening = (kind, value) => {
  Object.defineProperty(globalThis, 'localStorage', {
    value,
    configurable: true,
  });
  return Array.from({length: 150}, (_, minute) => minute).filter((minute) => {
    Date.now = () => START + minute * 60_000;
    if (module.isTooSoon(kind)) return false;
    module.wasOn(kind);
    return true;
  });
};

const memory = () => {
  const kept = new Map();
  return {
    getItem: (key) => kept.get(key) ?? null,
    setItem: (key, value) => kept.set(key, value),
  };
};

console.log(
  JSON.stringify({
    real: evening('real', memory()),
    news: evening('news', memory()),
    forgetful: evening('real', undefined),
  }),
);
