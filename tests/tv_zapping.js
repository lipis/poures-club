// Leaves the TV on for an evening (main/static/src/script/site/tv-zapping.ts) without one, for
// tests/tv_zapping_test.py: each one of {channels: [[its key, its shows]], seconds: how long a
// show is with its ads, minutes: of the evening, touches: the minutes that somebody touches
// something, isPicked: they have picked the first channel}. It says what was on: [the minute, the
// channel, the show].
import {fileURLToPath} from 'node:url';
import {runnerImport} from 'vite';

const root = fileURLToPath(new URL('..', import.meta.url));
const {module} = await runnerImport(
  `${root}main/static/src/script/site/tv-zapping.ts`,
  {root, configFile: false, logLevel: 'error'},
);
const START = Date.UTC(2026, 11, 31, 21);

const play = ({channels, seconds, minutes, touches = [], isPicked = false}) => {
  const all = channels.map(([key, shows]) => ({key, shows}));
  const hands = touches.map((minute) => START + minute * 60_000);
  const zapping = new module.Zapping();
  const on = [];
  let [here] = all;
  let at = START;
  let show = 0;
  zapping.isOn = !isPicked;
  zapping.arrive(at);
  zapping.touch(at);
  while (at < START + minutes * 60_000) {
    zapping.see(here.shows[show], at);
    on.push([(at - START) / 60_000, here.key, here.shows[show]]);
    at += seconds * 1000;
    while (hands[0] <= at) zapping.touch(hands.shift());
    zapping.wake(at);
    show = zapping.pick(here.shows, (show + 1) % here.shows.length);
    if (!zapping.isTime(at, here.shows[show])) continue;
    const next = module.nextOf(all, here.key, ({shows}) => shows.length > 0);
    if (!next) continue;
    here = next;
    zapping.arrive(at);
    show = zapping.pick(here.shows, 0);
  }
  return on;
};

console.log(JSON.stringify(JSON.parse(process.argv[2]).map(play)));
