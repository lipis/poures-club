// The toys of the small ones in the family (macro/family.html). Every tap plays the
// next note of a song and takes whoever is on the road a step closer to where they
// are going. With the last note they are there, and it starts again. In somebody's
// own room a tap anywhere does it, for the fingers that don't aim yet.
//
// The songs are old ones that belong to everybody. The sounds are made on the spot,
// with no file to download, and only ever from a tap.
import {all} from '../common/dom';
import {later, pageSignal} from '../common/page';
import {calm} from './my-runs';

interface Toy {
  song: string; // every note with its octave
  ends: string; // the note it is all built on
  wave: OscillatorType;
  over: [number, number][]; // what sounds with each note: times as high, how loud
  from: number; // it slides to the note from so many times as high
  cut: number; // hertz: what is above it is softer
  rings: number; // seconds
  flies: string; // out of every tap
  hop: Keyframe[];
  counts?: boolean; // down to the last note
}

const HOP: Keyframe[] = [{}, {translate: '0 -80%'}, {}];

// By look (family_clock.TOYS), and one for a birthday.
const TOYS: Record<string, Toy> = {
  // Twinkle, twinkle, little star, on a music box.
  moon: {
    song: 'C5 C5 G5 G5 A5 A5 G5 F5 F5 E5 E5 D5 D5 C5',
    ends: 'C5',
    wave: 'sine',
    over: [
      [4, 0.3],
      [8, 0.08],
    ],
    from: 1,
    cut: 12000,
    rings: 1.5,
    flies: '⭐ ✨ 🌟 💤',
    hop: HOP,
  },
  // All my ducklings swim on the lake, squeaked by a rubber one.
  duck: {
    song: 'C5 D5 E5 F5 G5 G5 A5 A5 A5 A5 G5 F5 F5 F5 F5 E5 E5 D5 D5 D5 D5 C5',
    ends: 'C5',
    wave: 'triangle',
    over: [[2, 0.5]],
    from: 0.8,
    cut: 5000,
    rings: 0.4,
    flies: '💧 💦 🐟 🐠',
    hop: [{}, {translate: '0 14%', rotate: '26deg'}, {}],
  },
  // In the hall of the mountain king, with heavy feet.
  dino: {
    song: 'A3 B3 C4 D4 E4 C4 E4 D#4 B3 D#4 D4 A#3 D4 A3 B3 C4 D4 E4 C4 E4 A4',
    ends: 'A3',
    wave: 'sawtooth',
    over: [[0.5, 0.8]],
    from: 1.3,
    cut: 1100,
    rings: 0.55,
    flies: '🌿 🍃 🥚 🦴',
    hop: [
      {},
      {translate: '0 -40%', offset: 0.45},
      {translate: '0 0', scale: '-1.25 0.7', offset: 0.75},
      {},
    ],
  },
  // The sunrise of Zarathustra: ten notes, so ten to go.
  rocket: {
    song: 'C4 G4 C5 E5 D#5 C4 G4 C5 D#5 E5',
    ends: 'C5',
    wave: 'sawtooth',
    over: [
      [0.5, 0.6],
      [2, 0.3],
    ],
    from: 1,
    cut: 1800,
    rings: 1.2,
    flies: '✨ ⭐ 🔥 💨',
    hop: [{}, {translate: '20% -60%'}, {}],
    counts: true,
  },
  // Korobeiniki, the pedlars every falling block knows.
  pixel: {
    song: 'E5 B4 C5 D5 C5 B4 A4 A4 C5 E5 D5 C5 B4 C5 D5 E5 C5 A4 A4',
    ends: 'A4',
    wave: 'square',
    over: [],
    from: 1,
    cut: 9000,
    rings: 0.24,
    flies: '🟩 🟨 🟥 🟦',
    hop: [{}, {translate: '0 -70%', easing: 'steps(3)'}, {}],
  },
  // The Fifth, plugged in.
  neon: {
    song: 'G4 G4 G4 D#4 F4 F4 F4 D4 G4 G4 G4 D#4 G#4 G#4 G#4 G4 D#5 D#5 D#5 C5',
    ends: 'C5',
    wave: 'sawtooth',
    over: [
      [0.5, 0.7],
      [1.5, 0.3],
      [2, 0.4],
    ],
    from: 1,
    cut: 3200,
    rings: 0.6,
    flies: '⚡ 🎵 🎶 💜',
    hop: [{}, {translate: '0 -90%', rotate: '-180deg'}, {rotate: '-360deg'}],
  },
  birthday: {
    song: 'G4 G4 A4 G4 C5 B4 G4 G4 A4 G4 D5 C5 G4 G4 G5 E5 C5 B4 A4 F5 F5 E5 C5 D5 C5',
    ends: 'C5',
    wave: 'triangle',
    over: [
      [2, 0.4],
      [3, 0.2],
    ],
    from: 1,
    cut: 8000,
    rings: 0.9,
    flies: '🎂 🎈 🎉 🎁',
    hop: HOP,
  },
};

const VOLUME = 0.22;
const SLIDES = 0.03; // seconds, on the way to a note
const AGAIN_MS = 2200; // at the end of the road, and then back
const LEFT_MS = 8000; // nobody plays any more

const KEYS: Record<string, number> = {
  C: -9,
  D: -7,
  E: -5,
  F: -4,
  G: -2,
  A: 0,
  B: 2,
};
/** 'D#5' in hertz. The A of the fourth octave has 440. */
export const hertz = (note: string): number => {
  const half = KEYS[note[0]] + (note.includes('#') ? 1 : 0);
  return 440 * 2 ** (half / 12 + Number(note.at(-1)) - 4);
};

/** One note of theirs on any audio context, starting at `at`. */
const noteOn = (
  context: BaseAudioContext,
  out: AudioNode,
  toy: Toy,
  pitch: number,
  at: number,
): void => {
  const gain = context.createGain();
  gain.gain.setValueAtTime(0.0001, at);
  gain.gain.exponentialRampToValueAtTime(VOLUME, at + 0.008);
  gain.gain.exponentialRampToValueAtTime(0.0001, at + toy.rings);
  const cut = context.createBiquadFilter();
  cut.frequency.value = toy.cut;
  cut.connect(gain).connect(out);
  for (const [times, loud] of [[1, 1], ...toy.over]) {
    const wave = context.createOscillator();
    const part = context.createGain();
    wave.type = toy.wave;
    wave.frequency.setValueAtTime(pitch * times * toy.from, at);
    wave.frequency.exponentialRampToValueAtTime(pitch * times, at + SLIDES);
    part.gain.value = loud;
    wave.connect(part).connect(cut);
    wave.start(at);
    wave.stop(at + toy.rings);
  }
};

let audio: AudioContext | null = null;
let speaker: AudioNode | null = null;

/** In a tap: browsers let a page make a sound only from one. */
const wake = async (): Promise<void> => {
  if (!audio) {
    const mine = new AudioContext();
    audio = mine;
    // Many at once don't get any louder.
    speaker = mine.createDynamicsCompressor();
    speaker.connect(mine.destination);
    pageSignal().addEventListener('abort', () => {
      void mine.close();
      audio = null;
    });
  }
  if (audio.state !== 'running') await audio.resume();
};

const sing = async (toy: Toy, pitch: number, last: boolean): Promise<void> => {
  try {
    await wake();
  } catch {
    return; // no sound here: the rest still plays
  }
  if (!audio || !speaker) return;
  const now = audio.currentTime;
  noteOn(audio, speaker, toy, pitch, now);
  if (!last) return;
  for (const [n, times] of [1, 5 / 4, 3 / 2, 2].entries()) {
    noteOn(audio, speaker, toy, hertz(toy.ends) * times, now + 0.3 + 0.11 * n);
  }
};

/** A bell, and not a toy: a few notes on the music box, so many seconds apart. */
export const chime = async (notes: string, apart: number): Promise<void> => {
  try {
    await wake();
  } catch {
    return;
  }
  if (!audio || !speaker) return;
  const now = audio.currentTime;
  for (const [n, note] of notes.split(' ').entries()) {
    noteOn(audio, speaker, TOYS.moon, hertz(note), now + apart * n);
  }
};

const some = (low: number, high: number): number =>
  low + Math.random() * (high - low);

/** They fly out of a point of the screen, and fall. into: an open dialog, which is over all
 *  the rest. */
export const fly = (
  bits: string[],
  x: number,
  y: number,
  far: number,
  into: HTMLElement = document.body,
): void => {
  for (const [n, text] of bits.entries()) {
    const bit = document.createElement('span');
    bit.className = 'toy-bit';
    bit.textContent = text;
    bit.style.left = `${x}px`;
    bit.style.top = `${y}px`;
    into.append(bit);
    const way = (2 * Math.PI * (n + some(-0.3, 0.3))) / bits.length;
    const dx = Math.cos(way) * some(0.5, 1) * far;
    const dy = Math.sin(way) * some(0.5, 1) * far;
    const turn = some(-60, 60);
    const to = (part: number, down: number, size: number): string =>
      `translate(-50%, -50%) translate(${dx * part}px, ${dy * part + down}px) rotate(${turn * part}deg) scale(${size})`;
    bit.animate(
      [
        {transform: to(0, 0, 0.2)},
        {transform: to(1, 0, 1), offset: 0.4, easing: 'ease-in'},
        {transform: to(1.4, far, 0.7), opacity: 0},
      ],
      {duration: some(700, 1200), easing: 'ease-out'},
    ).onfinish = () => bit.remove();
  }
};

/** What is left, right over the finger, in the place of the one before. */
const count = (left: number, x: number, y: number): void => {
  for (const before of all('.toy-bit.is-count')) before.remove();
  const bit = document.createElement('b');
  bit.className = 'toy-bit is-count';
  bit.textContent = String(left);
  bit.style.left = `${x}px`;
  bit.style.top = `${y}px`;
  document.body.append(bit);
  bit.animate(
    [
      {transform: 'translate(-50%, -80%) scale(0.4)'},
      {transform: 'translate(-50%, -130%) scale(1)', offset: 0.3},
      {transform: 'translate(-50%, -170%) scale(1)', opacity: 0},
    ],
    {duration: 900, easing: 'ease-out'},
  ).onfinish = () => bit.remove();
};

/** The point in the middle of something on the screen. */
export const middle = (element: Element): [number, number] => {
  const {left, top, width, height} = element.getBoundingClientRect();
  return [left + width / 2, top + height / 2];
};

/** For what else they tap in their room: a note of the song of that look, by how
 *  far in it they are, and what flies out of what they tapped. */
export const cheer = (
  look: string,
  note: number,
  from: Element,
  flies: string[],
): void => {
  const toy = TOYS[look];
  if (!toy) return;
  const song = toy.song.split(' ');
  void sing(toy, hertz(song[note % song.length]), false);
  navigator.vibrate?.(12);
  if (!calm()) fly(flies, ...middle(from), 90);
};

export const initFamilyToys = (): void => {
  for (const road of all('.family-road')) {
    const button = road.querySelector<HTMLElement>('.road-toy');
    const figure = button?.firstElementChild;
    const goal = road.querySelector('.road-goal');
    const toy = TOYS[road.dataset.song || ''];
    if (!button || !figure || !goal || !toy) continue;
    const song = toy.song.split(' ').map(hertz);
    // Out of an animal of theirs flies what it goes for, unless it is a birthday.
    const flown = (): string[] =>
      road.classList.contains('has-animal') && road.dataset.song !== 'birthday'
        ? [goal.textContent || '', '✨', goal.textContent || '', '💛']
        : toy.flies.split(' ');
    let next = 0;
    let back = 0;

    const tap = (x: number, y: number): void => {
      const note = next;
      const left = song.length - note;
      const last = left === 1;
      next = last ? 0 : note + 1;
      void sing(toy, song[note], last);
      navigator.vibrate?.(last ? [60, 40, 60, 40, 160] : 12);
      road.classList.add('is-played');
      road.style.setProperty('--play', String((note + 1) / song.length));
      window.clearTimeout(back);
      back = later(
        () => {
          next = 0;
          road.style.removeProperty('--play');
        },
        last ? AGAIN_MS : LEFT_MS,
      );
      if (calm()) return;
      const flies = flown();
      const hop = road.classList.contains('has-animal') ? HOP : toy.hop;
      figure.animate(hop, {duration: 340, easing: 'ease-out'});
      fly([...flies, ...flies], x, y, 80);
      if (toy.counts) count(left, x, y);
      if (!last) return;
      goal.animate([{}, {scale: '1.8', rotate: '14deg'}, {}], {
        duration: 700,
        easing: 'ease-in-out',
      });
      const [goalX, goalY] = middle(goal);
      for (const far of [110, 190, 280]) {
        fly([...flies, ...flies, ...flies], goalX, goalY, far);
      }
    };

    const room = road.closest<HTMLElement>('.family-room');
    (room || button).addEventListener('click', (event) => {
      // What is there to do up the room isn't a part of the toy.
      if ((event.target as Element).closest('a, [data-theirs]')) return;
      // A keyboard doesn't point at anything.
      const [x, y] = event.detail
        ? [event.clientX, event.clientY]
        : middle(figure);
      tap(x, y);
    });
  }
};
