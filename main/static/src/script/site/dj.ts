// The page of dj.py. The crowd is in the hands of whoever is looking: as long as they keep the
// pad down everybody crouches and the lamps fill up with light, and when they let go, it drops.
// How it was comes out of how long they waited. The wall is in dj-wall.ts, the people in
// dj-floor.ts and the music in dj-sound.ts. Here is the clock that all of them go by.
//
// Then the turntable: a tap on a record brings the player of where the set is, and not before,
// so nobody is asked for anything there until somebody wants to listen. From then on it plays
// on every page (dj-player.ts). The box for requests is there for fun: the lamps answer, and
// what was asked for doesn't leave the browser.
import {all} from '../common/dom';
import {later, pageSignal} from '../common/page';
import {FLAG, Floor} from './dj-floor';
import {playing, playSet, SET, settle, stopSet} from './dj-player';
import {BEAT, Groove} from './dj-sound';
import {BUILD, type Mood, type Show, TIRED, Wall} from './dj-wall';
import {animate, calm} from './my-runs';
import {clamp, ocColors} from './paint';

type Word = 'click' | 'early' | 'good' | 'late' | 'bar';
type Data = Show & {answers: string[]; words: Record<Word | 'stuck', string>};

/** What they say about a drop and how good it was, by the beats that it was held back for:
 * less than so many. */
const VERDICTS: [beats: number, word: Word, power: number][] = [
  [1.6, 'click', 0],
  [BUILD - 1.6, 'early', 0.45],
  [BUILD + 3, 'good', 1],
  [TIRED, 'late', 0.8],
  [Number.POSITIVE_INFINITY, 'bar', 0.3],
];

/** The moments that whoever asks for less motion sees, as pictures. */
const STILL: Record<'free' | 'held' | 'go' | 'drop', Mood> = {
  free: {beat: 6, held: -1, since: 99, power: 0},
  held: {beat: 6, held: 9, since: 99, power: 0},
  go: {beat: 6, held: BUILD + 0.1, since: 99, power: 0},
  drop: {beat: 6, held: -1, since: 6.5, power: 1},
};

const ASKED = 14; // beats that a sign stays up
const SHAKEN = 4; // beats after a good drop, and a piece of tape comes off
const LEAVE_MS = 20000; // away from the floor, and the music stops
const LOOK_MS = 1500; // how often it looks whether the phone keeps up
const SLOW = 26; // frames a second. One that saves its battery has 30.

/** In another order. */
const shuffled = <T>(some: T[]): T[] =>
  some
    .map((one): [number, T] => [Math.random(), one])
    .sort(([one], [other]) => one - other)
    .map(([, one]) => one);

/** A flag of the page for a canvas. Its file only says how wide it is for how tall, and not
 * every browser draws one like that. */
const flagOf = async (flag: Element): Promise<HTMLCanvasElement | null> => {
  const {backgroundColor, backgroundImage} = getComputedStyle(flag);
  const [, url] = /^url\("(.*)"\)$/.exec(backgroundImage) ?? [];
  if (!url) return null;
  const file = await (await fetch(url.replaceAll('\\"', '"'))).text();
  const svg = new DOMParser().parseFromString(file, 'image/svg+xml');
  svg.documentElement.setAttribute('width', '640');
  svg.documentElement.setAttribute('height', '480');
  const image = new Image();
  image.src = `data:image/svg+xml,${encodeURIComponent(
    new XMLSerializer().serializeToString(svg),
  )}`;
  await image.decode();
  const canvas = document.createElement('canvas');
  canvas.width = FLAG.wide;
  canvas.height = FLAG.tall;
  const paint = canvas.getContext('2d');
  if (!paint) return null;
  paint.fillStyle = backgroundColor;
  paint.fillRect(0, 0, FLAG.wide, FLAG.tall);
  paint.drawImage(image, 0, 0, FLAG.wide, FLAG.tall);
  return canvas;
};

/** For as long as a finger, a mouse or a key keeps it down. A screen reader only taps: there
 * one tap holds it, and the next one lets go. */
const whileDown = (
  pad: HTMLElement,
  hold: () => void,
  letGo: () => void,
): void => {
  let down = false;
  const set = (is: boolean): void => {
    if (is === down) return;
    down = is;
    if (is) hold();
    else letGo();
  };
  pad.addEventListener('pointerdown', (event) => {
    if (event.button) return;
    // The finger may slip off it.
    pad.setPointerCapture(event.pointerId);
    set(true);
  });
  for (const over of [
    'pointerup',
    'pointercancel',
    'lostpointercapture',
    'blur',
  ]) {
    pad.addEventListener(over, () => set(false));
  }
  for (const type of ['keydown', 'keyup'] as const) {
    pad.addEventListener(type, (event) => {
      if (event.key !== ' ' && event.key !== 'Enter') return;
      event.preventDefault();
      if (!event.repeat) set(type === 'keydown');
    });
  }
  pad.addEventListener('click', (event) => {
    if (!event.detail) set(!down);
  });
  pad.addEventListener('contextmenu', (event) => event.preventDefault());
  document.addEventListener(
    'visibilitychange',
    () => document.hidden && set(false),
    {signal: pageSignal()},
  );
};

/** The paper with what they say about themselves. Gives what a good drop does to it: a piece of
 * tape comes off, and only then does the site say what was under it. Once only those are left
 * that have nothing under them, they hold, and stuck() says so. */
const initBio = (root: HTMLElement, stuck: () => void): (() => void) => {
  const pieces = all('[data-dj-tape]', root);
  const others = all('.dj-tape:not([data-dj-tape])', root);
  return async () => {
    const dropped = performance.now();
    const [piece] = pieces;
    if (!piece) {
      if (others.length) stuck();
      for (const other of others) {
        other.classList.remove('is-stuck');
        void other.offsetWidth; // once more from the start
        other.classList.add('is-stuck');
      }
      return;
    }
    const words = await fetch(piece.dataset.djTape || '').then(
      (answer) => (answer.ok ? answer.text() : ''),
      () => '',
    );
    // Without a signal it is there for the next drop.
    if (!words || pieces[0] !== piece) return;
    pieces.shift();
    const wait = dropped + SHAKEN * BEAT * 1000 - performance.now();
    later(
      () => {
        const under = document.createElement('span');
        under.textContent = words;
        piece.append(under);
        piece.classList.add('is-off');
        piece.parentElement?.scrollIntoView({
          block: 'nearest',
          behavior: calm() ? 'auto' : 'smooth',
        });
      },
      calm() ? 0 : wait,
    );
  };
};

/** While one of their sets is on, that is what is heard, and not the groove. */
const initFloor = (root: HTMLElement, data: Data, groove: Groove): void => {
  const part = <T extends HTMLElement>(name: string): T =>
    root.querySelector(`[data-dj-${name}]`) as T;
  const [stage, pad, word] = [part('stage'), part('pad'), part('word')];
  const [sound, said] = [part('sound'), part('said')];
  const color = ocColors();
  const wall = new Wall(data, color);
  const floor = new Floor(
    part<HTMLCanvasElement>('back'),
    part<HTMLCanvasElement>('front'),
    part('booth'),
    pad,
    wall,
    color,
  );
  const isCalm = calm();
  const holdWord = word.textContent || '';
  const shake = initBio(root, () => {
    said.textContent = data.words.stuck;
  });

  // The clock, in beats. It starts again with every part of the music, on a whole one, and
  // waits for whoever hears it later than it is played.
  let base = 0;
  let from = performance.now();
  const now = (): number =>
    base + Math.max((performance.now() - from) / 1000 - groove.late, 0) / BEAT;
  const start = (): number => {
    base = Math.ceil(now());
    from = performance.now() + 20;
    return base;
  };

  let since = -99; // the last drop
  let power = 0;
  let down = -1; // the beat when they held them back
  let isSeen = false;
  let isMoving = false;
  let isMuted = false;
  let still = STILL.free;

  const mood = (): Mood => {
    const beat = now();
    const held = down < 0 ? -1 : beat - down;
    return {beat, held, since: down < 0 ? beat - since : 99, power};
  };
  const showPad = (held: number): void => {
    const isGo = held >= BUILD - 0.5;
    pad.style.setProperty('--held', clamp(held / BUILD).toFixed(3));
    pad.classList.toggle('is-held', held >= 0);
    pad.classList.toggle('is-go', isGo);
    const text = (isGo && word.dataset.go) || holdWord;
    if (word.textContent !== text) word.textContent = text;
  };
  /** One picture, for whoever has asked for no more than that. */
  const show = (picture: Mood): void => {
    still = picture;
    // Everybody is where they were going at once.
    if (isCalm) floor.draw(picture, 1e4);
  };
  const move = (): void => {
    if (isMoving || !isSeen) return;
    isMoving = true;
    let [spent, frames, isNew] = [0, 0, true];
    animate((ms) => {
      spent += ms;
      frames += 1;
      if (spent > LOOK_MS) {
        // Not in the first moments, when the page is still coming.
        if (!isNew && frames < (spent / 1000) * SLOW) floor.lighten();
        [spent, frames, isNew] = [0, 0, false];
      }
      const at = mood();
      if (down >= 0) showPad(at.held);
      if (!isCalm) floor.draw(at, ms);
      else if (at.held >= BUILD && still === STILL.held) show(STILL.go);
      isMoving = isSeen && (!isCalm || down >= 0);
      return isMoving;
    });
  };

  const showSound = (): void => {
    const isOn = groove.isHeard;
    sound.setAttribute('aria-pressed', String(isOn));
    const icon = sound.querySelector('.bi');
    if (icon) icon.className = `bi bi-volume-${isOn ? 'up' : 'mute'}-fill`;
  };
  groove.onChange = showSound;

  whileDown(
    pad,
    () => {
      down = start();
      if (!isMuted && !playing()) groove.build();
      sound.hidden = Boolean(playing());
      show(STILL.held);
      showPad(0);
      move();
    },
    () => {
      const held = now() - down;
      const verdict = VERDICTS.find(([beats]) => held < beats) ?? VERDICTS[0];
      const [, says] = verdict;
      power = verdict[2];
      down = -1;
      since = start();
      if (!isMuted && !playing()) groove.drop(power);
      if (power === 1) {
        if (!isCalm) floor.celebrate();
        navigator.vibrate?.(90);
      }
      said.textContent = data.words[says];
      if (says === 'good') shake();
      showPad(-1);
      show(power ? STILL.drop : STILL.free);
    },
  );

  sound.addEventListener('click', () => {
    isMuted = groove.isHeard;
    if (isMuted) {
      groove.stop();
    } else {
      since = start() - 99;
      groove.play();
    }
  });

  // Requests. The answers come in their order once, and then they are dealt like cards.
  let answers = [...data.answers];
  const ask = part<HTMLFormElement>('ask');
  ask.addEventListener('submit', (event) => {
    event.preventDefault();
    const input = ask.querySelector('input');
    const song = input?.value.trim();
    if (!input || !song) return;
    if (!answers.length) answers = shuffled(data.answers);
    const answer = answers.shift() || '';
    input.value = '';
    // The keyboard of a phone is over the floor.
    input.blur();
    stage.scrollIntoView({
      block: 'nearest',
      behavior: isCalm ? 'auto' : 'smooth',
    });
    const beat = isCalm ? STILL.free.beat - 4 : now();
    floor.holdUp(song, beat, ASKED);
    wall.say(answer, beat + 1.5, ASKED - 4);
    said.textContent = `${song}: ${answer}`;
    show(STILL.free);
  });

  for (const flag of all('[data-dj-flag]', root)) {
    flagOf(flag)
      .then((image) => {
        if (!image) return;
        const isTheirs = flag.dataset.djFlag === 'flag';
        if (isTheirs) wall.fly(image);
        floor.bring(isTheirs ? 'flag' : 'ours', image);
        show(still);
      })
      .catch(() => {}); // the party goes on without it
  }
  const fonts = ["800 20px 'Manrope Variable'", '20px Mansalva'];
  const letters = document.documentElement.lang === 'ru' ? 'Яa' : 'Αa';
  void Promise.all(
    fonts.map((font) => document.fonts.load(font, letters)),
  ).then(
    () => {
      wall.forget();
      show(still);
    },
    () => {},
  );

  const grew = new ResizeObserver(() => {
    floor.size();
    show(still);
  });
  grew.observe(stage);
  let left = 0;
  const seen = new IntersectionObserver(
    ([entry]) => {
      isSeen = entry.isIntersecting;
      // From the street, and then from nowhere.
      groove.outside(!isSeen);
      window.clearTimeout(left);
      if (isSeen) move();
      else left = later(() => groove.stop(4), LEAVE_MS);
    },
    {threshold: 0.15},
  );
  seen.observe(stage);
  const signal = pageSignal();
  document.addEventListener(
    'visibilitychange',
    () => document.hidden && groove.stop(),
    {signal},
  );
  signal.addEventListener('abort', () => {
    grew.disconnect();
    seen.disconnect();
    groove.leave();
  });
};

/** The turntable. Whoever comes back to it finds on it what they are listening to. */
const initSets = (root: HTMLElement, groove: Groove): void => {
  const part = <T extends HTMLElement>(name: string): T =>
    root.querySelector(`[data-dj-${name}]`) as T;
  const records = all<HTMLAnchorElement>('[data-dj-set]', root);
  if (!records.length) return;
  const [deck, play] = [part('deck'), part('play')];
  const there = part<HTMLAnchorElement>('there');
  const [icon, word] = all(':scope > span', play);
  const playWord = word.textContent || '';
  let on = records[0];

  const isOn = (): boolean => playing() === on.href;
  const show = (): void => {
    deck.classList.toggle('is-on', isOn());
    icon.className = `bi bi-${isOn() ? 'pause' : 'play'}-fill`;
    word.textContent = (isOn() && play.dataset.stop) || playWord;
  };
  const put = (record: HTMLAnchorElement): void => {
    on.removeAttribute('aria-current');
    record.setAttribute('aria-current', 'true');
    on = record;
    part('title').textContent = record.getAttribute('aria-label');
    const number = deck.querySelector('[data-dj-number]');
    if (number) number.textContent = record.dataset.number || '';
    there.href = record.href;
    const site = record.querySelector('.dj-sticker');
    const name = there.querySelector('span');
    if (name && site) name.textContent = site.textContent;
  };
  const start = (): void => {
    groove.stop(1);
    playSet(on);
  };
  const turn = (): void => (isOn() ? stopSet() : start());

  const tapped = (element: HTMLElement, fn: () => void): void =>
    element.addEventListener('click', (event) => {
      // In a tab of its own, for whoever asks for one.
      if (event.metaKey || event.ctrlKey || event.shiftKey) return;
      event.preventDefault();
      fn();
    });
  for (const record of records) {
    tapped(record, () => {
      put(record);
      start();
      deck.scrollIntoView({
        block: 'nearest',
        behavior: calm() ? 'auto' : 'smooth',
      });
    });
  }
  tapped(play, turn);
  tapped(part('plate'), turn);
  document.addEventListener(SET, show, {signal: pageSignal()});
  const before = records.find((record) => record.href === playing());
  if (before) put(before);
  show();
};

/** The desk of a page with sets: a better title is saved as soon as it is written. */
export const initTitles = (root: HTMLElement): void => {
  const token = root.querySelector<HTMLInputElement>('[name=csrf_token]');
  const records = all('[data-dj-set]', root);
  for (const [n, input] of all<HTMLTextAreaElement>(
    '[data-dj-rename]',
    root,
  ).entries()) {
    let was = input.value;
    input.addEventListener('keydown', (event) => {
      if (event.key !== 'Enter') return;
      event.preventDefault();
      input.blur();
    });
    input.addEventListener('change', async () => {
      const title = input.value.trim();
      const body = new URLSearchParams({
        csrf_token: token?.value || '',
        title,
      });
      const isSaved =
        title &&
        (await fetch(input.dataset.djRename || '', {method: 'POST', body}).then(
          (answer) => answer.ok,
          () => false,
        ));
      if (isSaved) was = title;
      input.value = was;
      // And wherever else the page has it.
      const record = records[n];
      const number = record?.dataset.number;
      for (const written of all(`[data-dj-written="${number}"]`, root)) {
        written.textContent = was;
      }
      record?.setAttribute('aria-label', was);
      const playing = root.querySelector('[data-dj-title]');
      if (playing && record?.hasAttribute('aria-current')) {
        playing.textContent = was;
      }
    });
  }
};

export const initDj = (): void => {
  const root = document.querySelector<HTMLElement>('[data-dj]');
  if (root) {
    const groove = new Groove();
    initSets(root, groove);
    initFloor(root, JSON.parse(root.dataset.dj || '{}'), groove);
    initTitles(root);
  }
  // What plays goes along to every page.
  settle();
};
