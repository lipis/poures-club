// Draws main/static/img/flow/world.svg, the world that we go around on /clubs/flow/. Only
// needed to change how the map looks or where it starts:
//   npm i --prefix /tmp/atlas world-atlas@2 topojson-client@3
//   node bin/world_map.mjs /tmp/atlas/node_modules
// The shapes are Natural Earth's (public domain). It is the world unrolled from Greece
// to the east and back to Greece, so that the way around it goes from the left to the right.
// The edges and STRETCH must match those of main/flow.py, which draws the way on it.
import {mkdirSync, readFileSync, writeFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';

const modules = process.argv[2];
const {feature} = await import(
  pathToFileURL(`${modules}/topojson-client/src/index.js`)
);
const world = JSON.parse(
  readFileSync(`${modules}/world-atlas/land-110m.json`, 'utf8'),
);

const WEST = 14;
const EAST = 392;
const NORTH = 74;
const SOUTH = -50;
const STRETCH = 1.2; // a degree to the north is so many of one to the east
const SCALE = 4; // units per degree
const width = (EAST - WEST) * SCALE;
const height = Math.round((NORTH - SOUTH) * STRETCH * SCALE);

// Some land goes past the 180th meridian: keep going instead of jumping back.
const unwrap = (points) => {
  let turn = 0;
  return points.map(([lon, lat], i) => {
    const step = i ? lon - points[i - 1][0] : 0;
    if (Math.abs(step) > 180) turn -= Math.sign(step) * 360;
    return [lon + turn, lat];
  });
};

// A shore as a path, without the points that are close to the last one, and without
// the islands that would only be a dot.
const NEAR = 3.4;
const shore = (points, turns) => {
  const kept = [];
  for (const [lon, lat] of unwrap(points)) {
    const spot = [
      (lon + 360 * turns - WEST) * SCALE,
      (NORTH - lat) * STRETCH * SCALE,
    ].map(Math.round);
    const last = kept.at(-1);
    if (!last || Math.hypot(spot[0] - last[0], spot[1] - last[1]) >= NEAR)
      kept.push(spot);
  }
  const size = (axis) => {
    const all = kept.map((spot) => spot[axis]);
    return Math.max(...all) - Math.min(...all);
  };
  if (kept.length < 4 || size(0) + size(1) < 12) return '';
  const seen = kept.some(
    ([x, y]) => x > 0 && x < width && y > 0 && y < height,
  );
  if (!seen) return '';
  const steps = kept
    .slice(1)
    .map(([x, y], i) => `${x - kept[i][0]} ${y - kept[i][1]}`);
  return `M${kept[0].join(' ')}l${steps.join(' ')}z`;
};

const land = feature(world, world.objects.land)
  .features.flatMap(({geometry: {type, coordinates}}) =>
    type === 'Polygon' ? [coordinates] : coordinates,
  )
  .flatMap(([ring]) => [-1, 0, 1, 2].map((turns) => shore(ring, turns)))
  .join('');

mkdirSync('main/static/img/flow', {recursive: true});
// Open Color: blue-0 sea, teal-2 land.
writeFileSync(
  'main/static/img/flow/world.svg',
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${width} ${height}"><path fill="#e7f5ff" d="M0 0h${width}v${height}H0z"/><path fill="#96f2d7" stroke="#96f2d7" stroke-width="2" stroke-linejoin="round" d="${land}"/></svg>\n`,
);
console.log(`world.svg: ${width} x ${height}`);
