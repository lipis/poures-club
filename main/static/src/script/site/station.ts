// Poures Radio (main/station.py): the page with the studio, and the radio itself, which goes on on
// every other page until somebody turns it off or puts on something else with music.
//
// What is on goes by the clock of the site (station-clock.ts, common/clock.ts), so a radio is never
// behind or ahead of another one, and whoever turns it off and on again is where everybody is. What
// plays is always a file, in one <audio> that isn't on any page: nav.ts swaps what is in the <body>,
// and a phone lets a file play on with its screen off, but not the music that a page makes itself.
// That is also why nothing here touches the sound on its way out.
//
// A browser lets it play only after a tap. So with the tap it finds static, as every radio does,
// and the station comes in when its file is there. All of it comes at once, and the next one before
// its time: then a bad signal is heard only when it is a long one.
//
// The bands of the Studio have a few whole songs in every hour. Which ones, the server says along with
// the news, because a band can take its music back at any moment.
//
// Between the songs somebody talks (station-voice.ts). What they say is the same for everybody too:
// whoever is on court now, or something new, or else something that they have made up.
import {hearTime, siteNow} from '../common/clock';
import {all} from '../common/dom';
import {musicStarts, onMusic} from '../common/music';
import {visit} from '../common/nav';
import {every} from '../common/page';
import {playing, SET} from './dj-player';
import {
  type Guest,
  type Long,
  type Station,
  type Turn,
  talksAfter,
  turnAt,
  turnsFrom,
} from './station-clock';
import {
  greet,
  isAloud,
  quiet,
  setAloud,
  tell,
  type Words,
} from './station-voice';

type File = Long & {url: string};
type Song = File & {
  title: string;
  by: string;
  now: string;
  pace: number;
  loud: string;
  says: Words;
};
/** What the page brings (control/station.programme()). guests: the songs of the bands, each in its
 * own hour. */
type Show = {
  songs: Song[];
  guests: (Song & Guest)[];
  news: File & {pips: number};
  rests: File[];
  hello: Words;
  quiet: Words;
  talk: Words[];
  told: string;
  words: Record<
    | 'song'
    | 'rest'
    | 'news'
    | 'next'
    | 'tuning'
    | 'lost'
    | 'play'
    | 'stop'
    | 'on',
    string
  >;
};
/** on: the match that is being played. */
type Told = {on: Words | null; news: Words[]; guests: Show['guests']};

const TICK = 250; // ms
const TOGETHER = 1.5; // seconds, and it isn't together with the others any more
const MISSED = 5; // seconds. Whoever turns it on later doesn't hear what was being said
const AGAIN = 5000; // ms, until it looks for the signal again
const AHEAD = 2; // files that are there before their time
const ITEMS = 3; // in the news
const LOW = 0.35; // of the music under a voice, where a page has a say in that
const PARTS = 96; // of the picture of a song
const NEXT = 4; // things in the list of what comes
const LATER = 80; // turns, and every song is among them
const CHANGED = 10 * 60 * 1000; // ms, until a radio that is off asks again what there is

let show: Show | null = null; // of the page that it was turned on from
let isOn = false;
let isTuning = false; // there is only static
let isLost = false; // there is no signal
let triesAt = 0;
let audio: HTMLAudioElement | null = null;
let bar: HTMLElement | null = null;
let timer = 0;
let turn: Turn | null = null; // the one that plays
let isTold = true; // somebody has talked already, in this one
let said = ''; // the sentence that is being said
let told: Omit<Told, 'guests'> = {on: null, news: []};

const {style} = document.documentElement;
const secondsInto = ({starts}: Turn): number => (siteNow() - starts) / 1000;

/** The same one every time: the clock knows its hours by it. */
const clocks = new WeakMap<Show, Station>();
const clockOf = (one: Show): Station => {
  const {songs, guests, news, rests} = one;
  const clock = clocks.get(one) ?? {songs, guests, news, rests};
  clocks.set(one, clock);
  return clock;
};

/** Somebody else comes, or takes their song back. */
const hasGuests = (one: Show, guests: Show['guests']): void => {
  if (JSON.stringify(one.guests) === JSON.stringify(guests)) return;
  one.guests = guests;
  clocks.delete(one);
};

/** The song that is on in a turn, or that comes after it. */
const songOf = ({songs, guests}: Show, {song}: Turn): Song =>
  [...songs, ...guests].find(({key}) => key === song) ?? songs[0];

// The files ---------------------------------------------------------------------------

const files = new Map<string, Promise<string>>();

/** An address in this browser for a file, once all of it is here. */
const fileOf = (url: string): Promise<string> => {
  const known = files.get(url);
  if (known) return known;
  const coming = (async () => {
    const response = await fetch(url);
    if (!response.ok) throw new Error(`${response.status} ${url}`);
    const data = await response.arrayBuffer();
    return URL.createObjectURL(new Blob([data], {type: 'audio/mpeg'}));
  })();
  coming.catch(() => files.delete(url));
  files.set(url, coming);
  return coming;
};

const urlOf = ({songs, guests, news, rests}: Show, {key}: Turn): string =>
  [news, ...rests, ...songs, ...guests].find((one) => one.key === key)?.url ??
  '';

/** The songs of the bands are big, and so are all of them together: only those stay here that are
 * on or about to be. */
const clear = async (one: Show, turns: Turn[]): Promise<void> => {
  const needed = turns.map((turn) => urlOf(one, turn));
  const ours = [one.news, ...one.rests, ...one.songs].map(({url}) => url);
  for (const [url, coming] of files) {
    if (needed.includes(url) || ours.includes(url)) continue;
    files.delete(url);
    await coming.then(URL.revokeObjectURL, () => {});
  }
};

/** What is between the stations: a second of a WAV with nothing but noise in it. */
const noise = (): string => {
  const rate = 8000;
  const wav = new DataView(new ArrayBuffer(44 + rate));
  const write = (at: number, text: string): void => {
    for (const [n, letter] of [...text].entries())
      wav.setUint8(at + n, letter.charCodeAt(0));
  };
  write(0, 'RIFF');
  wav.setUint32(4, 36 + rate, true);
  write(8, 'WAVEfmt ');
  wav.setUint32(16, 16, true);
  wav.setUint16(20, 1, true);
  wav.setUint16(22, 1, true);
  wav.setUint32(24, rate, true);
  wav.setUint32(28, rate, true);
  wav.setUint16(32, 1, true);
  wav.setUint16(34, 8, true);
  write(36, 'data');
  wav.setUint32(40, rate, true);
  for (let n = 0; n < rate; n += 1)
    wav.setUint8(44 + n, 128 + (Math.random() - 0.5) * 14);
  return URL.createObjectURL(new Blob([wav], {type: 'audio/wav'}));
};

// What they say --------------------------------------------------------------------------

const ask = async (one: Show): Promise<void> => {
  const asked = Date.now();
  try {
    const response = await fetch(one.told);
    hearTime(response, asked);
    if (!response.ok) return;
    const {guests, ...rest}: Told = await response.json();
    told = rest;
    hasGuests(one, guests);
  } catch {
    // Then it is what they knew before.
  }
};

/** What is said in a turn, and it ends with what comes after it. */
const linesOf = (one: Show, now: Turn): Words[] => {
  const {kind, count} = now;
  const {says} = songOf(one, now);
  const {on, news} = told;
  if (kind === 'news') {
    const first = on ? [on] : [];
    const some = [...first, ...news].slice(0, ITEMS);
    return [one.hello, ...(some.length ? some : [one.quiet]), says];
  }
  if (on) return [on, says];
  // By turns something that is true and something that isn't. Songs are between them, so they are
  // two apart.
  const nth = Math.floor(count / 2);
  const isTrue = nth % 2 && news.length;
  const all = isTrue ? news : one.talk;
  return [all[Math.floor(nth / (news.length ? 2 : 1)) % all.length], says];
};

const volume = (to: number): void => {
  if (audio) audio.volume = to;
};

const talk = (one: Show, now: Turn): void => {
  isTold = true;
  if (secondsInto(now) > talksAfter(now.kind) + MISSED) return;
  void tell(
    linesOf(one, now),
    (text) => {
      said = text;
      if (!text) volume(1);
      draw();
    },
    () => volume(LOW),
  );
};

// The radio --------------------------------------------------------------------------------

const tellPhone = (one: Show, now: Turn): void => {
  if (!('mediaSession' in navigator)) return;
  const song = songOf(one, now);
  const isSong = now.kind === 'song';
  navigator.mediaSession.metadata = new MediaMetadata({
    title: isSong ? song.title : one.words[now.kind],
    artist: isSong ? song.by : 'Poures Radio',
    album: 'Poures Radio',
    artwork: [{src: '/p/img/poures-radio.png?1', sizes: '512x512'}],
  });
};

/** Static, until there is something better. */
const hiss = (): void => {
  if (!audio || isTuning) return;
  isTuning = true;
  audio.loop = true;
  audio.src = noise();
  audio.play().catch(() => {});
};

/** Puts on whatever is on now, where everybody is in it. */
const tune = async (one: Show, now: Turn): Promise<void> => {
  turn = now;
  isTold = now.kind === 'song';
  quiet();
  said = '';
  volume(1);
  if (!isTold) void ask(one);
  let file = '';
  try {
    file = await fileOf(urlOf(one, now));
  } catch {
    if (turn !== now) return;
    // It may be that a band has just taken this song back. Then there is something else on.
    if (one.guests.some(({key}) => key === now.key)) await ask(one);
    if (turn !== now) return;
    turn = null;
    isLost = true;
    triesAt = Date.now() + AGAIN;
    hiss();
    draw();
    return;
  }
  if (!isOn || !audio || turn !== now) return;
  isTuning = false;
  isLost = false;
  audio.loop = false;
  audio.src = file;
  together();
  audio.play().catch((error: Error) => {
    // Something else has come in between, or the browser wants another tap.
    if (error.name === 'NotAllowedError') stop();
  });
  tellPhone(one, now);
  draw();
  const next = turnsFrom(clockOf(one), now.ends, AHEAD);
  for (const ahead of next) fileOf(urlOf(one, ahead)).catch(() => {});
  void clear(one, [now, ...next]);
};

/** Where everybody is. */
const together = (): void => {
  if (!audio || !turn) return;
  const at = secondsInto(turn);
  if (Math.abs(audio.currentTime - at) > TOGETHER && at > 0)
    audio.currentTime = at;
};

const tick = (): void => {
  if (!isOn || !show || !audio) return;
  const now = turnAt(clockOf(show), siteNow());
  if (now.count !== turn?.count || now.key !== turn.key) {
    if (Date.now() >= triesAt) void tune(show, now);
    return;
  }
  if (isTuning) return;
  if (!isTold && secondsInto(now) >= talksAfter(now.kind)) talk(show, now);
  if (audio.readyState > 1 && !audio.seeking && !audio.ended) together();
  draw();
};

const makeBar = (): HTMLElement | null => {
  const bare =
    document.querySelector<HTMLTemplateElement>('[data-station-bar]');
  const built = bare?.content.firstElementChild;
  if (!built) return null;
  const made = document.importNode(built, true) as HTMLElement;
  made.querySelector('button')?.addEventListener('click', stop);
  const back = made.querySelector('a');
  back?.addEventListener('click', (event) => {
    if (event.metaKey || event.ctrlKey || event.shiftKey) return;
    event.preventDefault();
    void visit(back.href);
  });
  document.documentElement.append(made);
  return made;
};

const make = (): HTMLAudioElement => {
  const made = document.createElement('audio');
  made.hidden = true;
  made.addEventListener('timeupdate', tick);
  made.addEventListener('ended', tick);
  // The phone has stopped it: somebody is calling, or the headphones are out.
  made.addEventListener('pause', () => {
    if (isOn && !isTuning && !made.ended && made.src) window.setTimeout(held);
  });
  document.documentElement.append(made);
  if ('mediaSession' in navigator) {
    navigator.mediaSession.setActionHandler('play', start);
    navigator.mediaSession.setActionHandler('pause', stop);
    navigator.mediaSession.setActionHandler('stop', stop);
  }
  return made;
};

/** Another file on its way isn't a pause. */
const held = (): void => {
  if (audio?.paused && !audio.ended && audio.readyState > 1) stop();
};

const start = (): void => {
  if (!show || isOn) return;
  musicStarts();
  audio ??= make();
  bar ??= makeBar();
  isOn = true;
  isLost = false;
  turn = null;
  triesAt = 0;
  volume(1);
  hiss();
  greet();
  void ask(show);
  timer = window.setInterval(tick, TICK);
  tick();
  settle();
  draw();
};

const stop = (): void => {
  if (!isOn) return;
  isOn = false;
  isTuning = false;
  window.clearInterval(timer);
  quiet();
  said = '';
  turn = null;
  audio?.pause();
  if (bar) {
    bar.remove();
    bar = null;
    style.removeProperty('--set-height');
  }
  draw();
};
onMusic(stop);
document.addEventListener(SET, () => {
  if (playing()) stop();
});

// What there is to see ------------------------------------------------------------------------

const pick = (name: string): HTMLElement | null =>
  document.querySelector(`[data-st-${name}]`);
const write = (place: Element | null, text: string): void => {
  if (place && place.textContent !== text) place.textContent = text;
};

const clock = (at: number): string =>
  new Date(at).toLocaleTimeString('en-GB', {
    hour: '2-digit',
    minute: '2-digit',
  });
const length = (seconds: number): string => {
  const whole = Math.max(0, Math.floor(seconds));
  return `${Math.floor(whole / 60)}:${String(whole % 60).padStart(2, '0')}`;
};

/** How loud each part of a turn is, from 0 to 9. Whoever talks is louder in the middle of a word. */
const pictureOf = (one: Show, now: Turn): string =>
  now.kind === 'song'
    ? songOf(one, now).loud
    : Array.from({length: PARTS}, (_, n) =>
        Math.round(2 + 2 * Math.sin(n * 1.9) * Math.sin(n * 0.37)),
      ).join('');

const drawLists = (one: Show, now: Turn): void => {
  const ahead = turnsFrom(clockOf(one), now.ends, LATER);
  const list = pick('next');
  const rows = ahead.filter(({kind}) => kind !== 'rest').slice(0, NEXT);
  list?.replaceChildren(
    ...rows.map((turn) => {
      const {kind, starts} = turn;
      const song = songOf(one, turn);
      const row = document.createElement('li');
      row.classList.toggle('is-news', kind === 'news');
      // The news begins with its pips, and they end on the hour.
      const at = kind === 'news' ? starts + one.news.pips * 1000 : starts;
      const parts: [tag: string, text: string][] = [
        ['time', clock(at)],
        ['b', kind === 'news' ? one.words.news : song.title],
        ['span', kind === 'news' ? '' : song.now],
      ];
      for (const [tag, text] of parts) {
        if (!text) continue;
        const part = document.createElement(tag);
        part.textContent = text;
        row.append(part);
      }
      return row;
    }),
  );
  for (const row of all('[data-st-song]')) {
    const key = row.dataset.stSong;
    const isNow = now.kind === 'song' && now.key === key;
    const next = ahead.find((turn) => turn.kind === 'song' && turn.key === key);
    row.classList.toggle('is-now', isNow);
    write(
      row.querySelector('[data-st-at]'),
      isNow ? one.words.on : next ? clock(next.starts) : '',
    );
  }
};

const drawBar = (one: Show, now: Turn): void => {
  if (!bar) return;
  const isSong = now.kind === 'song';
  write(
    bar.querySelector('[data-st-title]'),
    isLost
      ? one.words.lost
      : isSong
        ? songOf(one, now).title
        : one.words[now.kind],
  );
  bar.classList.toggle('is-still', isTuning || isLost);
};

const drawPage = (page: HTMLElement, one: Show, now: Turn): void => {
  const song = songOf(one, now);
  const isSong = now.kind === 'song';
  const isHeard = isOn && !isTuning && !isLost;
  page.classList.toggle('st-on', isOn);
  page.classList.toggle('st-heard', isHeard);
  page.classList.toggle('st-song', isSong);
  page.classList.toggle('st-talking', isHeard && Boolean(said));
  page.style.setProperty('--beat', `${60 / song.pace}s`);
  write(
    page.querySelector('[data-st-kind]'),
    isLost
      ? one.words.lost
      : isOn && isTuning
        ? one.words.tuning
        : one.words[now.kind],
  );
  const title = one.words.next.replace('{title}', song.title);
  write(page.querySelector('[data-st-title]'), isSong ? song.title : title);
  write(page.querySelector('[data-st-by]'), song.by);
  write(page.querySelector('[data-st-now]'), song.now);
  write(page.querySelector('[data-st-said]'), said || song.says[0][1]);
  const button = page.querySelector<HTMLElement>('[data-st-play]');
  write(
    button?.querySelector('span:last-child') ?? null,
    isOn ? one.words.stop : one.words.play,
  );
  const at = secondsInto(now);
  const long = (now.ends - now.starts) / 1000;
  write(page.querySelector('[data-st-from]'), length(at));
  write(page.querySelector('[data-st-to]'), length(long));
  const wave = page.querySelector<HTMLElement>('[data-st-wave]');
  if (!wave) return;
  const which = `${now.count} ${now.key}`;
  if (wave.dataset.stWave !== which) {
    wave.dataset.stWave = which;
    wave.replaceChildren(
      ...[...pictureOf(one, now)].map((loud) => {
        const part = document.createElement('i');
        part.style.setProperty('--loud', loud);
        return part;
      }),
    );
    drawLists(one, now);
  }
  const past = Math.floor((at / long) * PARTS);
  for (const [n, part] of [...wave.children].entries()) {
    part.classList.toggle('is-past', n < past);
    part.classList.toggle('is-here', n === past);
  }
};

/** A page that is left on goes on with what is on, also when nobody listens to it. */
const draw = (): void => {
  const page = document.querySelector<HTMLElement>('[data-station]');
  const one = (page && pages.get(page)) || show;
  if (!one) return;
  const now = turnAt(clockOf(one), siteNow());
  if (page) drawPage(page, one, now);
  drawBar(one, now);
};
const pages = new WeakMap<HTMLElement, Show>();

/** Where the bar goes: on the page of the radio there is none. */
const settle = (): void => {
  if (!bar) return;
  style.removeProperty('--set-height');
  bar.hidden = Boolean(document.querySelector('[data-station]'));
  if (bar.hidden) return;
  const under = Number.parseFloat(getComputedStyle(bar).marginBottom);
  style.setProperty('--set-height', `${bar.offsetHeight + under}px`);
};

export const initStation = (): void => {
  const page = document.querySelector<HTMLElement>('[data-station]');
  settle();
  if (!page) return;
  const own: Show = JSON.parse(page.dataset.station ?? '{}');
  pages.set(page, own);
  // A radio that is on keeps the words that it was turned on with.
  if (!isOn) show = own;
  pick('play')?.addEventListener('click', () => (isOn ? stop() : start()));
  const voice = pick('voice');
  const look = (): void =>
    voice?.setAttribute('aria-pressed', String(isAloud()));
  voice?.addEventListener('click', () => {
    setAloud(!isAloud());
    if (!isAloud()) {
      quiet();
      said = '';
      volume(1);
    }
    look();
  });
  look();
  draw();
  every(draw, TICK);
  // One that is on asks between the songs.
  every(() => {
    if (!isOn) void ask(own);
  }, CHANGED);
};
