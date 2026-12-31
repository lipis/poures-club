// What each thing of a poker place sounds like (house.ts): for the tap that moves it in, and
// for a tap on it around the table. Short and quiet, and made on the spot like the rest
// (film-sound.ts), with no file to download. An iPhone that is on silent stays silent.
import type {Heard} from './film';
import {ring, roar} from './film-sound';
import {play} from './pock';
import {air, snap, together, voice} from './spooky-sound';

const VOLUME = 0.17;
const LASTS = 1600; // ms, longer than any of them

/** The same, so many seconds after the first each time. */
const again = (heard: Heard, ...late: number[]): Heard =>
  together(...[0, ...late].map((one): [number, Heard] => [one, heard]));

/** Many of them in so many seconds, one after the other: evenly, or anyhow. */
const flurry =
  (
    many: number,
    seconds: number,
    each: (n: number) => Heard,
    anyhow = false,
  ): Heard =>
  (context, out, at) => {
    for (let n = 0; n < many; n++) {
      const late = anyhow ? n + Math.random() : n;
      each(n)(context, out, at + (late / many) * seconds);
    }
  };

/** Something dry that is struck, and how high it is by the end. */
const hit =
  (from: number, seconds: number, loud: number, to = from): Heard =>
  (context, out, at) =>
    ring(context, out, at, {from, to, seconds, loud, wave: 'triangle'});

/** What rings with the note, by how many times as high it is, and how loud. */
const rings =
  (...over: [times: number, part: number][]) =>
  (from: number, seconds: number, loud: number): Heard =>
  (context, out, at) => {
    for (const [times, part] of over) {
      ring(context, out, at, {
        from: from * times,
        seconds: seconds / Math.sqrt(times),
        loud: loud * part,
      });
    }
  };
const glass = rings([1, 1], [2.32, 0.6], [4.25, 0.35]);
const bell = rings([1, 1], [2.83, 0.15], [5.66, 0.7]);
const chime = rings([1, 1], [2.67, 1]);
const till = rings([1, 1], [2.83, 0.8]);
const tone = rings([1, 1]);

const strike = together(
  [0, rings([1, 1], [1.3, 0.85])(3000, 0.6, 0.25)],
  [0, snap(7200, 0.02, 0.9, 1)],
);

/** Something heavy on the floor. */
const thud = (low: number, loud: number): Heard =>
  together(
    [0, hit(low * 2.4, 0.13, loud, low)],
    [0, snap(low * 7, 0.09, loud * 5, 0.8)],
  );

const riffle = (band: number, many: number, loud: number): Heard =>
  flurry(
    many,
    0.42,
    (n) => snap(band, 0.009, loud * (1 + n / many), 0.4),
    true,
  );

/** A few chips on top of each other. */
const stack = (high: number, loud: number): Heard =>
  together(
    ...[0, 0.09, 0.16, 0.21].map((late, n): [number, Heard] => [
      late,
      together(
        [0, hit(high * (1 + n * 0.05), 0.06, loud, high)],
        [0, hit(high * 1.62, 0.04, loud * 0.7)],
        [0, snap(high * 1.4, 0.02, loud * 3)],
      ),
    ]),
  );

/** A throat: a rough voice (spooky-sound.ts), and the mouth that it goes through. */
const cry = (
  seconds: number,
  pitch: number[],
  loud: number[],
  mouth: number | number[],
  sharp: number,
): Heard => voice(seconds, pitch, loud, 'sawtooth', mouth, sharp);

/** A question. */
const hm = cry(
  0.28,
  [257, 234, 257, 321],
  [0, 1.6, 2, 1.8, 0],
  [653, 653, 1110],
  8,
);
const shh = air(0.6, [2600, 3300, 3000], [0, 0.4, 0.5, 0.25, 0], 0.9);
/** The flint of a lighter, and a card that leaves the deck. */
const flick = (loud: number): Heard =>
  flurry(8, 0.12, () => snap(7000, 0.008, loud, 0.5), true);
const crow = (seconds: number, pitch: number[], loud: number[]): Heard => {
  const mouth = pitch.map((hertz) => hertz * 2.1);
  return together(
    [0, cry(seconds, pitch, loud, mouth, 4)],
    [
      0,
      air(
        seconds,
        mouth,
        loud.map((one) => one * 0.4),
      ),
    ],
  );
};
const WHEEK = [630, 880, 1500, 1600, 2400, 3130, 3300, 3200];
const WINGS = Array.from({length: 24}, (_, n) => 220 + 8 * Math.sin(n * 2.4));

/** By what each is on the form: a rule (house_rules.py), a part of the city (poker_turf.py),
 * and which kind the deck, the chips and the mat are. */
const THINGS: Record<string, Heard> = {
  'deck-kem': riffle(6500, 38, 1),
  'deck-other': riffle(4200, 24, 1.3),
  'chips-new': stack(2700, 0.6),
  'chips-old': stack(1450, 0.7),
  // It rolls out, and an old one doesn't want to.
  'mat-new': together(
    [0, air(0.42, [900, 3000], [0, 0.2, 0.4, 0.6, 0.2, 0], 0.5)],
    [0.4, hit(170, 0.1, 0.5, 90)],
  ),
  'mat-old': together(
    [0, air(0.46, [500, 1500], [0, 0.6, 0.1, 1, 0.2, 0.9, 0], 0.5)],
    [0.44, hit(170, 0.1, 0.5, 90)],
  ),
  fire: together(
    [0, roar(0.9, [0, 0.5, 0.3, 0.5, 0.3, 0], 150)],
    [
      0,
      flurry(
        40,
        0.9,
        () =>
          snap(
            1800 + Math.random() * 3000,
            0.005,
            0.3 + 5 * Math.random() ** 2,
            0.4,
          ),
        true,
      ),
    ],
  ),
  // A sparrow on the rail.
  balcony: together(
    [0, voice(0.08, [3500, 4700, 3900], [0, 0.28, 0])],
    [0.13, voice(0.08, [3700, 4900, 4000], [0, 0.28, 0])],
    [0.34, voice(0.12, [4200, 5000, 3600, 4400], [0, 0.28, 0.2, 0])],
  ),
  // They giggle.
  kids: flurry(5, 0.98, (n) => {
    const high = 452 * 0.825 ** n;
    return together(
      [
        0,
        cry(
          0.067,
          [high, high * 1.3, high * 1.3, high],
          [0, 2.5, 2, 0],
          [1850, 1400, 1850],
          6.5,
        ),
      ],
      [0, air(0.067, [2900, 2900], [0, 0.25, 0.12, 0])],
    );
  }),
  // The sprinkler on the lawn, a police car, and a ship under the bridge.
  jersey: together(
    [0, air(0.95, [7000, 7000], [0, 0.4, 0.4, 0.4, 0], 1.4)],
    [0, flurry(6, 0.9, () => snap(6600, 0.03, 0.5))],
  ),
  manhattan: again(
    cry(
      0.48,
      [410, 800, 1240, 1500, 1500, 1240, 800, 410],
      [0, 0.45, 0.6, 0.6, 0.6, 0.45, 0],
      1130,
      3.2,
    ),
    0.48,
  ),
  brooklyn: together(
    ...[235, 251].map((high): [number, Heard] => [
      0,
      cry(
        0.78,
        [high * 0.95, high, high, high * 0.95],
        [0, 0.6, 0.75, 0.75, 0.75, 0.75, 0.6, 0],
        660,
        1.6,
      ),
    ]),
    [0, air(0.78, [660, 660], [0, 0.4, 0.4, 0])],
  ),

  // A lighter that takes on the second try.
  'smoke-in': together(
    [0, again(flick(1.2), 0.22)],
    [0.35, air(0.5, [2000, 1400], [0, 0.6, 0.36, 0.18, 0], 0.6)],
  ),
  // The night out there.
  'smoke-out': again(
    flurry(4, 0.144, () => hit(4300, 0.03, 0.9)),
    0.27,
    0.54,
  ),
  'smoke-ask': hm,
  'smoke-no': air(0.6, [4200, 5400], [0.3, 0.6, 0.3, 0.1, 0], 1.2),
  'shoes-off': together([0, thud(110, 1.3)], [0.3, thud(95, 1.2)]),
  'shoes-on': flurry(3, 0.93, () =>
    together(
      [0, hit(300, 0.06, 1.3, 150)],
      [0, snap(600, 0.05, 6, 0.6)],
      [0.06, snap(1600, 0.03, 2.5, 0.6)],
    ),
  ),
  // Cheers.
  'drinks-house': together(
    [0, snap(5100, 0.02, 2, 0.7)],
    [0, glass(3280, 0.17, 0.4)],
    [0.045, glass(4200, 0.17, 0.4)],
  ),
  // A bottle opens.
  'drinks-bring': together(
    [0, snap(4900, 0.03, 1.6, 1)],
    [0.05, voice(0.06, [280, 480], [0, 0.3, 0])],
    [0.08, air(0.62, [5700, 6800], [0.6, 0.4, 0.24, 0.12, 0], 1.4)],
  ),
  // The ice in the glass, and then down with it.
  'drinks-coaster': together(
    [0, glass(3330, 0.12, 0.45)],
    [0.1, glass(3930, 0.12, 0.4)],
    [0.2, glass(3100, 0.12, 0.36)],
    [0.43, hit(240, 0.09, 0.7, 150)],
    [0.43, snap(630, 0.066, 4, 0.8)],
    [0.43, glass(2660, 0.12, 0.25)],
  ),
  'noise-ten': shh,
  'noise-eleven': shh,
  'noise-quiet': shh,
  'noise-one': shh,
  // Drums, then.
  'noise-loud': together(
    [0, hit(330, 0.2, 1, 295)],
    [0, snap(1800, 0.09, 1.6, 0.5)],
    [0.12, hit(115, 0.2, 1, 103)],
    [0.12, snap(1800, 0.09, 1.6, 0.5)],
    [0.3, hit(90, 0.15, 1, 45)],
    [0.3, snap(9000, 0.7, 0.5, 0.3)],
  ),
  // The clock, as many times as the hour, and the rooster.
  'until-one': strike,
  'until-three': again(strike, 0.24, 0.48),
  'until-dawn': together(
    [0, again(crow(0.1, [890, 1024, 890], [0, 0.5, 0]), 0.13)],
    [0.26, crow(0.13, [890, 1060, 1060], [0, 0.5, 0])],
    [0.4, crow(0.61, [890, 1060, 1060, 890, 750], [0, 0.56, 0.56, 0.38, 0])],
  ),
  'guests-yes': together([0, bell(776, 1, 0.3)], [0.23, bell(574, 1, 0.3)]),
  'guests-ask': hm,
  // The door, and its lock.
  'guests-no': together(
    [0, hit(200, 0.2, 1.8, 80)],
    [0, snap(300, 0.12, 8, 0.6)],
    [0.12, snap(2600, 0.02, 2.2)],
    [0.18, snap(1900, 0.03, 2.4)],
  ),
  'pets-dog': again(
    cry(
      0.16,
      [390, 620, 620, 460, 410],
      [0, 1.2, 1.1, 0.35, 0],
      [1100, 1650, 1650, 1100, 900],
      2.4,
    ),
    0.35,
  ),
  'pets-cat': cry(
    0.75,
    [310, 460, 500, 500, 490, 480, 475, 460, 435],
    [0, 0.5, 0.5, 0.5, 1.3, 1.5, 1.5, 0.7, 0],
    [1050, 2200, 2600, 2600, 2340, 1590, 1450, 920, 840],
    9,
  ),
  'pets-guinea': again(
    cry(0.2, WHEEK, [0, 0.03, 0.06, 0.1, 0.2, 0.4, 0.5, 0], WHEEK, 4.5),
    0.28,
    0.56,
  ),
  // The dog has heard that.
  'pets-feed': again(
    cry(
      0.44,
      [750, 750, 725, 775, 725, 750, 480],
      [0, 0.7, 1.2, 1.1, 1, 0.5, 0],
      [1780, 1780, 1720, 1840, 1720, 1780, 1140],
      4.5,
    ),
    0.5,
  ),
  // Tick, tock.
  'late-wait': flurry(4, 0.9, (n) =>
    together(
      [0, tone(n % 2 ? 3840 : 3410, 0.016, 2)],
      [0, snap(n % 2 ? 4250 : 5310, 0.028, 1.35, 1)],
    ),
  ),
  // They are dealing.
  'late-start': again(flick(2.2), 0.2, 0.4),
  // Three shots on a tray.
  'late-round': flurry(3, 0.63, (n) =>
    together(
      [0, glass(3430 * 1.1 ** n, 0.29, 0.36)],
      [0, snap(4400, 0.025, 1.2, 0.7)],
      [0, hit(260, 0.07, 0.14, 180)],
    ),
  ),
  // It breaks, and then the till.
  'broke-pay': together(
    [0, snap(2670, 0.37, 0.8, 0.5)],
    [
      0,
      flurry(
        13,
        0.25,
        (n) => tone(3300 + 5700 * ((n * 0.618) % 1), 0.145, 0.2 * (1 - n / 19)),
        true,
      ),
    ],
    [0.4, snap(1300, 0.04, 1, 0.7)],
    [0.49, snap(1700, 0.03, 0.8, 0.7)],
    [0.53, again(till(2690, 0.12, 0.4), 0.2)],
  ),
  // For luck.
  'broke-luck': flurry(5, 0.65, (n) =>
    together(
      [0, chime(2300 * [1, 1.26, 1.5, 2, 2.52][n], 0.54, 0.2)],
      [0, snap(8900, 0.02, 0.5, 1)],
    ),
  ),
  // Whoever is asleep there.
  'drunk-sofa': together(
    [0, cry(0.5, [33, 29, 33], [0, 1.7, 4, 3, 0], [790, 600, 790], 4.4)],
    [0, air(0.5, [4500, 4500], [0, 0.1, 0.24, 0.24, 0], 2.4)],
  ),
  'drunk-taxi': again(
    together(
      ...[370, 440].map((high): [number, Heard] => [
        0,
        cry(0.2, [high, high], [0, 0.7, 0.7, 0.7, 0.7, 0.7, 0.7, 0], 1700, 2.6),
      ]),
    ),
    0.29,
  ),
  // The broom.
  'tidy-all': again(air(0.38, [2600, 1300], [0, 0.5, 0.85, 0.5, 0], 1.3), 0.46),
  // A rubber glove and its bubbles.
  'tidy-out': together(
    [
      0,
      again(
        cry(
          0.15,
          [930, 1376, 922],
          [0, 0.7, 0.17, 0.7, 0.17, 0.7, 0],
          [2880, 4260, 2860],
          1.1,
        ),
        0.21,
      ),
    ],
    [0.48, voice(0.06, [410, 860], [0, 0.2, 0])],
    [0.58, voice(0.06, [490, 1025], [0, 0.2, 0])],
  ),
  // The first fly is here already.
  'tidy-leave': cry(
    0.93,
    WINGS,
    [0, 0.8, 2, 1.6, 2, 1, 0],
    [1930, 3090, 1930],
    3.4,
  ),
};

/** Says hello, if it has something to say. Only in a tap. */
export const hello = (thing: string): void => {
  const heard = THINGS[thing];
  if (!heard) return;
  void play((context, at) => {
    const out = context.createGain();
    out.gain.value = VOLUME;
    out.connect(context.destination);
    heard(context, out, at);
  }, LASTS);
};
