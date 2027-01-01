// Plays the songs of Poures Radio (main/static/src/script/site/station-songs.ts) once, in a
// browser with no window, and keeps them as the files that the radio has:
//   npm i --prefix /tmp/play playwright && npx --prefix /tmp/play playwright install chromium
//   node bin/radio_songs.mjs /tmp/play/node_modules [satie news ...]
// It needs ffmpeg. Run it whenever one of them has changed: without names it plays all of them, and
// that takes a few minutes. They go in main/static/radio/, and what the site has to know of each in
// main/station_files.json: its seconds, its picture (so loud, from 0 to 9, in each of its parts),
// its beats a minute, and the mark that is another one when the file is.
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {
  mkdirSync,
  mkdtempSync,
  readFileSync,
  rmSync,
  writeFileSync,
} from 'node:fs';
import {createRequire} from 'node:module';
import {availableParallelism, tmpdir} from 'node:os';
import path from 'node:path';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {build} from 'vite';

const [modules, ...only] = process.argv.slice(2);
const HERE = fileURLToPath(new URL('..', import.meta.url));
const FILES = path.join(HERE, 'main/static/radio');
const TOLD = path.join(HERE, 'main/station_files.json');
const RATE = 44100;
const FADE = 9; // seconds at the end of a song: somebody is about to speak
const PARTS = 96; // of the picture of a song
// As loud as radios are, and the same for all of them. What is for the phone of whoever is at the
// court, on its own speaker: one channel, and no more than that plays.
const LOUD = 'loudnorm=I=-15:TP=-1.5:LRA=9';
const AS = ['-ac', '1', '-ar', '32000', '-c:a', 'libmp3lame', '-b:a', '64k'];

const need = createRequire(pathToFileURL(path.resolve(modules, '_.js')));
const {chromium} = need('playwright');

// What plays them, in the browser. A note is written only a little before it is heard, as on the
// site: thousands of them that wait for their turn would take all day.
const PLAYER = `
import {Band} from '${HERE}main/static/src/script/site/radio-band.ts';
import {BEDS, TAKES} from '${HERE}main/static/src/script/site/station-songs.ts';

const AHEAD = 2;
const limited = (context) => {
  const limit = context.createDynamicsCompressor();
  limit.threshold.value = -10;
  limit.knee.value = 8;
  limit.ratio.value = 10;
  limit.attack.value = 0.003;
  limit.release.value = 0.14;
  limit.connect(context.destination);
  return limit;
};
const lasts = ({song, steps}) => {
  let long = 0;
  for (let n = 0; n < steps; n += 1) long += song.step(n);
  return long;
};
window.names = [...Object.keys(TAKES), ...Object.keys(BEDS)];
window.play = async (name, rate) => {
  // The same luck every time, so that the same song is the same file.
  let luck = 1;
  Math.random = () => {
    luck = (luck * 48271) % 2147483647;
    return luck / 2147483647;
  };
  const take = TAKES[name];
  const seconds = take ? Math.floor(lasts(take)) : BEDS[name].seconds;
  const context = new OfflineAudioContext(1, seconds * rate, rate);
  const out = limited(context);
  if (take) {
    const {song} = take;
    const band = new Band(context, out, song.late);
    let [n, when] = [0, 0];
    const write = (until) => {
      for (; when < until && when < seconds; n += 1) {
        const long = song.step(n);
        song.play(band, n, when, long);
        when += long;
      }
    };
    write(AHEAD);
    for (let at = 1; at < seconds; at += 1) {
      void context.suspend(at).then(() => {
        write(at + AHEAD);
        void context.resume();
      });
    }
  } else {
    BEDS[name].play(context, out);
  }
  const samples = (await context.startRendering()).getChannelData(0);
  const url = URL.createObjectURL(new Blob([samples]));
  const link = document.createElement('a');
  link.download = name;
  link.href = url;
  link.click();
  return {seconds, pace: take?.pace};
};
`;

const scratch = mkdtempSync(path.join(tmpdir(), 'radio-'));
writeFileSync(path.join(scratch, 'player.js'), PLAYER);
const {output} = (
  await build({
    configFile: false,
    logLevel: 'error',
    root: scratch,
    build: {
      write: false,
      minify: false,
      lib: {
        entry: path.join(scratch, 'player.js'),
        formats: ['iife'],
        name: 'player',
      },
    },
  })
)[0];

const ffmpeg = (...args) =>
  execFileSync('ffmpeg', ['-v', 'error', '-y', ...args], {
    maxBuffer: 2 ** 30,
  });

/** How loud each part of it is, from its quietest one to its loudest. */
const picture = (raw) => {
  const samples = new Float32Array(
    raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.length),
  );
  const long = samples.length / PARTS;
  const loud = Array.from({length: PARTS}, (_, n) => {
    const part = samples.subarray(Math.floor(n * long), (n + 1) * long);
    return Math.sqrt(part.reduce((sum, one) => sum + one * one, 0) / part.length);
  });
  const [least, most] = [Math.min(...loud), Math.max(...loud)];
  return loud
    .map((one) => Math.round((9 * (one - least)) / (most - least)))
    .join('');
};

const browser = await chromium.launch();
const open = async () => {
  const page = await browser.newPage();
  await page.setContent('<body></body>');
  await page.addScriptTag({content: output[0].code});
  return page;
};
const first = await open();
const names = await first.evaluate(() => window.names);
let told = {};
try {
  told = JSON.parse(readFileSync(TOLD, 'utf8'));
} catch {
  // The first time there is none.
}
mkdirSync(FILES, {recursive: true});

const keep = async (page, name) => {
  const started = Date.now();
  const file = page.waitForEvent('download', {timeout: 0});
  const {seconds, pace} = await page.evaluate(
    ([name, rate]) => window.play(name, rate),
    [name, RATE],
  );
  const raw = path.join(scratch, `${name}.f32`);
  await (await file).saveAs(raw);
  const from = ['-f', 'f32le', '-ar', String(RATE), '-ac', '1', '-i', raw];
  const end = pace ? `,afade=out:st=${seconds - FADE}:d=${FADE}` : '';
  const mp3 = path.join(FILES, `${name}.mp3`);
  ffmpeg(...from, '-af', LOUD + end, ...AS, '-map_metadata', '-1', mp3);
  const loud = ffmpeg('-i', mp3, '-f', 'f32le', '-ac', '1', '-ar', '8000', '-');
  const mark = createHash('sha256').update(readFileSync(mp3)).digest('hex');
  told[name] = {
    s: seconds,
    mark: mark.slice(0, 8),
    ...(pace ? {pace, loud: picture(loud)} : {}),
  };
  const size = Math.round(readFileSync(mp3).length / 1024);
  const took = Math.round((Date.now() - started) / 1000);
  console.log(`${name}: ${seconds} seconds, ${size} KB, played in ${took}`);
};

// As many at once as there are hands.
const left = only.length ? [...only] : [...names];
const hands = async (page) => {
  for (let name = left.shift(); name; name = left.shift()) {
    await keep(page, name);
  }
};
const pages = [first];
while (pages.length < Math.min(availableParallelism(), left.length)) {
  pages.push(await open());
}
await Promise.all(pages.map(hands));
await browser.close();
rmSync(scratch, {recursive: true});
const pair = ([name, value]) => `${JSON.stringify(name)}: ${JSON.stringify(value)}`;
const rows = names
  .filter((name) => told[name])
  .map((name) => `  ${JSON.stringify(name)}: { ${Object.entries(told[name]).map(pair).join(', ')} }`);
writeFileSync(TOLD, `{\n${rows.join(',\n')}\n}\n`);
