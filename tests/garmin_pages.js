// Runs bin/garmin_pages.js in a made-up Garmin Connect, for tests/garmin_pages_test.py. In:
// {job, answers: {address: what Garmin says}, down: [the addresses that fail at first],
// closed: {address: the status it always says no with}}. Out: what the script told, or the
// error that stopped it, and what it brought to the site.
import {readFileSync} from 'node:fs';
import {runInThisContext} from 'node:vm';

const {job, answers, down, closed} = JSON.parse(readFileSync(0, 'utf8'));
const brought = [];
const strangers = [];

globalThis.document = {
  querySelector: (what) =>
    what === 'meta[name=csrf-token]' ? {content: 'a token'} : null,
};
globalThis.fetch = async (address, {headers, method, body} = {}) => {
  if (method === 'POST') {
    const {file, ...form} = Object.fromEntries(body);
    brought.push({address, ...form, file: JSON.parse(await file.text())});
    return {json: async () => ({new: brought.length})};
  }
  if (address in closed) return {ok: false, status: closed[address]};
  if (headers['connect-csrf-token'] !== 'a token' || !(address in answers))
    strangers.push(address);
  const again = down.indexOf(address);
  if (again >= 0) down.splice(again, 1);
  return {ok: again < 0, status: 503, json: async () => answers[address]};
};
// It waits for a while before it asks again.
globalThis.setTimeout = (next) => queueMicrotask(next);
const {log} = console;
console.log = () => {};

const script = readFileSync(
  new URL('../bin/garmin_pages.js', import.meta.url),
  'utf8',
);
const mine = script.replace(/const JOB = .*;/, () => {
  return `const JOB = ${JSON.stringify(job)};`;
});
let [told, stopped] = [{}, ''];
try {
  told = await runInThisContext(mine);
} catch (error) {
  stopped = error.message;
}
log(JSON.stringify({told, stopped, brought, strangers}));
