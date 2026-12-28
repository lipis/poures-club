// Turns a few made-up drawings his way (main/static/src/script/site/cubist.ts), for
// tests/picasso_test.py: how many faces it finds, and what became of the strokes.
import {fileURLToPath} from 'node:url';
import {runnerImport} from 'vite';

const root = fileURLToPath(new URL('..', import.meta.url));
const {module} = await runnerImport(
  `${root}main/static/src/script/site/cubist.ts`,
  {root, configFile: false, logLevel: 'error'},
);

const INK = [33, 37, 41];
const RED = [224, 49, 49];
const TURN = Math.PI * 2;
const round = (x, y, wide, tall, from = 0, to = TURN) =>
  Array.from({length: 40}, (_, i) => {
    const angle = from + ((to - from) * i) / 39;
    return [x + Math.cos(angle) * wide, y + Math.sin(angle) * tall];
  });
const line = (...corners) =>
  corners.slice(1).flatMap(([x, y], n) => {
    const [a, b] = corners[n];
    return Array.from({length: 12}, (_, i) => [
      a + ((x - a) * i) / 11,
      b + ((y - b) * i) / 11,
    ]);
  });
const ink = (points) => ({paint: INK, points});
const red = (points) => ({paint: RED, points});

const head = (x, wide) => [
  ink(round(x, 300, wide, wide * 1.1, -1.6, TURN - 1.5)),
  ink(round(x - wide * 0.36, 260, 9, 9)),
  ink(round(x + wide * 0.36, 260, 9, 9)),
  red(round(x, 300 + wide * 0.2, wide * 0.4, wide * 0.3, 0.3, 2.8)),
];
const drawings = {
  smiley: head(300, 180),
  couple: [...head(165, 110), ...head(435, 110)],
  bare: head(300, 180).slice(1),
  house: [
    ink(line([170, 520], [170, 300], [430, 300], [430, 520], [168, 522])),
    red(line([140, 306], [300, 160], [460, 306], [138, 304])),
  ],
  ball: [ink(round(300, 300, 180, 180)), red(line([130, 260], [470, 250]))],
  one: [red(line([140, 200], [460, 380]))],
  dot: [ink([[300, 300]])],
};

const ends = ({l, r}) => [...l, ...r];
const answers = {};
for (const [name, drawing] of Object.entries(drawings)) {
  const {yours, his, faces} = module.cubist(drawing);
  const again = module.cubist(drawing).his;
  const spots = his.flatMap(({ribbon}) => ends(ribbon));
  answers[name] = {
    faces,
    drawn: drawing.length,
    // Each one of theirs that is still there, by its paint and its place.
    kept: new Set(yours.map(({ribbon}) => ribbon)).size,
    paints: [...new Set(yours.map(({paint}) => paint.join()))].sort(),
    same: yours.every(
      ({id, ribbon}, i) =>
        id === his[i].id && ribbon.l.length === his[i].ribbon.l.length,
    ),
    again: JSON.stringify(his) === JSON.stringify(again),
    least: Math.min(...spots),
    most: Math.max(...spots),
  };
}
console.log(JSON.stringify(answers));
