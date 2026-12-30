// The other two kinds of file a run or a ride comes in: .gpx, a row of positions
// and moments, and .tcx, which can also say the metres.
import {add, between, type Named, newTrack, type Track} from './track';

const inside = (text: string, tag: string): string => {
  const from = text.indexOf(`<${tag}>`);
  if (from < 0) return '';
  const to = text.indexOf('<', from + 1);
  return to < 0 ? '' : text.slice(from + tag.length + 2, to).trim();
};

const numberOf = (text: string): number => (text ? Number(text) : Number.NaN);

const named = (text: string, name: string): number => {
  const found = new RegExp(`\\s${name}="([^"]*)"`).exec(text);
  return numberOf(found?.[1] ?? '');
};

// Every point of it: from the start of one to the start of the next.
function* points(text: string, tag: string): Generator<string> {
  let from = text.indexOf(tag);
  while (from >= 0) {
    const next = text.indexOf(tag, from + tag.length);
    yield text.slice(from, next < 0 ? text.length : next);
    from = next;
  }
}

const sportOf = (word: string): Named | undefined => {
  if (/run|^9$/i.test(word)) return 'run';
  if (/cycl|bik|ride|^1$/i.test(word)) return 'ride';
  if (/hik|mountaineer|^4$/i.test(word)) return 'hike';
  if (/walk|^10$/i.test(word)) return 'walk';
  return undefined;
};

export const readText = (text: string): Track => {
  const isGpx = text.includes('<trkpt');
  const track = newTrack();
  const drawn = newTrack(true);
  let spot: [number, number] | undefined;
  let far = 0;
  let top = 0;
  let before = 0;
  for (const point of points(text, isGpx ? '<trkpt' : '<Trackpoint')) {
    const moment = Date.parse(inside(point, isGpx ? 'time' : 'Time')) / 1000;
    if (!moment) continue;
    // As high as two points in a row: one alone is the satellites losing them.
    const high = Number(inside(point, isGpx ? 'ele' : 'AltitudeMeters')) || 0;
    top = Math.max(top, Math.min(high, before));
    before = high;
    const metres = numberOf(inside(point, 'DistanceMeters'));
    if (!Number.isNaN(metres)) add(track, moment, metres);
    const here: [number, number] = isGpx
      ? [named(point, 'lat'), named(point, 'lon')]
      : [
          numberOf(inside(point, 'LatitudeDegrees')),
          numberOf(inside(point, 'LongitudeDegrees')),
        ];
    if (here.some(Number.isNaN)) continue;
    far += spot ? between(...spot, ...here) : 0;
    spot = here;
    add(drawn, moment, far);
  }
  const found = track.at.length > 1 ? track : drawn;
  const word = isGpx
    ? inside(text, 'type')
    : (/<Activity\s[^>]*Sport="([^"]*)"/.exec(text)?.[1] ?? '');
  found.sport = sportOf(word);
  found.trail = /trail/i.test(word);
  found.top = top;
  found.off = /virtual|indoor|treadmill|e-?bik/i.test(word);
  return found;
};
