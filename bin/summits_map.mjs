// Draws main/static/img/summits/europe.svg, the map behind the pins of
// /summits/. Only needed to change how the map looks or how far it reaches:
//   npm i --prefix /tmp/atlas world-atlas@2 topojson-client@3
//   node bin/summits_map.mjs /tmp/atlas/node_modules
// The shapes are Natural Earth's (public domain). The projection and the
// edges must match MAP in main/summits.py, which places the pins.
import {mkdirSync, readFileSync, writeFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';

const modules = process.argv[2];
const {feature, mesh} = await import(
  pathToFileURL(`${modules}/topojson-client/src/index.js`)
);
const world = JSON.parse(
  readFileSync(`${modules}/world-atlas/countries-50m.json`, 'utf8'),
);

const WEST = -25;
const EAST = 45;
const NORTH = 71;
const SOUTH = 33;
const SCALE = 30; // units per degree of longitude
const mercator = (lat) =>
  (Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360)) * 180) / Math.PI;
const project = ([lon, lat]) => [
  (lon - WEST) * SCALE,
  (mercator(NORTH) - mercator(Math.max(-80, Math.min(84, lat)))) * SCALE,
];
const width = (EAST - WEST) * SCALE;
const height = Math.round((mercator(NORTH) - mercator(SOUTH)) * SCALE);

// Russia crosses the 180th meridian: keep going east instead of jumping back.
const unwrap = (points) => {
  let turn = 0;
  return points.map(([lon, lat], i) => {
    const step = i ? lon - points[i - 1][0] : 0;
    if (Math.abs(step) > 180) turn -= Math.sign(step) * 360;
    return [lon + turn, lat];
  });
};

// A line as a path, without the points closer than MIN units to the last one.
const MIN = 2.2;
const line = (points, closed) => {
  const kept = [];
  for (const exact of unwrap(points).map(project)) {
    const point = exact.map(Math.round);
    const last = kept.at(-1);
    if (!last || Math.hypot(point[0] - last[0], point[1] - last[1]) >= MIN)
      kept.push(point);
  }
  if (kept.length < (closed ? 3 : 2)) return '';
  const seen = kept.some(
    ([x, y]) => x > -80 && x < width + 80 && y > -80 && y < height + 80,
  );
  if (!seen) return '';
  // Steps from point to point are shorter to write than the points.
  const steps = kept
    .slice(1)
    .map(([x, y], i) => `${x - kept[i][0]} ${y - kept[i][1]}`);
  return `M${kept[0].join(' ')}l${steps.join(' ')}${closed ? 'z' : ''}`;
};

const land = feature(world, world.objects.land)
  .features.flatMap((shape) => shape.geometry.coordinates)
  .map((polygon) => polygon.map((ring) => line(ring, true)).join(''))
  .join('');
const borders = mesh(world, world.objects.countries, (a, b) => a !== b)
  .coordinates.map((points) => line(points, false))
  .join('');

mkdirSync('main/static/img/summits', {recursive: true});
// Open Color: blue-1 sea, white land, gray-4 borders.
writeFileSync(
  'main/static/img/summits/europe.svg',
  `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${width} ${height}"><path fill="#d0ebff" d="M0 0h${width}v${height}H0z"/><path fill="#fff" stroke="#74c0fc" stroke-width="1.5" stroke-linejoin="round" d="${land}"/><path fill="none" stroke="#ced4da" stroke-width="1.5" d="${borders}"/></svg>\n`,
);
console.log(`europe.svg: ${width} x ${height}`);
