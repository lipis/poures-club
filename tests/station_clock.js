// Leaves Poures Radio on (main/static/src/script/site/station-clock.ts) without a sound, for
// tests/station_test.py: for each one of {station: {songs, news, rests}, at: when it goes on in ms,
// turns: how many of them} it says what was on, one after the other. Before those, the names of
// everything that bin/radio_songs.mjs plays.
import {fileURLToPath} from 'node:url';
import {runnerImport} from 'vite';

const root = fileURLToPath(new URL('..', import.meta.url));
const script = `${root}main/static/src/script/site/`;
const read = async (name) =>
  (
    await runnerImport(`${script}${name}.ts`, {
      root,
      configFile: false,
      logLevel: 'error',
    })
  ).module;

const {turnAt, turnsFrom} = await read('station-clock');
const {TAKES, BEDS} = await read('station-songs');

const play = ({station, at, turns}) => {
  const on = [];
  for (let now = at; on.length < turns; now = on.at(-1).ends)
    on.push(turnAt(station, now));
  const ahead = turnsFrom(station, at, turns);
  return {on, isSame: JSON.stringify(on) === JSON.stringify(ahead)};
};

process.stdout.write(
  JSON.stringify({
    takes: Object.keys(TAKES),
    beds: Object.fromEntries(
      Object.entries(BEDS).map(([name, {seconds}]) => [name, seconds]),
    ),
    played: JSON.parse(process.argv[2]).map(play),
  }),
);
