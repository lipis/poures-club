// The .fit file of a watch: only when, how far, which sport and what the clocks of
// the place said.
//
// It is a row of messages. Each kind says first what is in it (its definition),
// and then come as many of that kind as it likes.
import type {Bytes} from './zip';
import {add, between, type Named, newTrack, type Track} from './track';

type Field = {id: number; at: number; size: number};
type Kind = {message: number; little: boolean; size: number; fields: Field[]};

// Seconds from 1970 to the last day of 1989, where its time starts.
const EPOCH = 631065600;
const MOMENT = 253;
const HALF_TURN = 2 ** 31; // of the numbers of a position

// The messages, and their fields.
const SPORT = 12; // 0 sport, 1 what kind of it
const SESSION = 18; // 5 sport, 6 what kind of it
const RECORD = 20; // 0 latitude, 1 longitude, 5 metres * 100
const ACTIVITY = 34; // 5 the clock of the place
const SPORTS: Record<number, Named> = {
  1: 'run',
  2: 'ride',
  11: 'walk',
  16: 'hike', // mountaineering
  17: 'hike',
  21: 'ride',
};
const ELECTRIC = 21;
const TRAIL = 3; // what kind of a run
// Treadmill, spinning, home trainer, two with a motor, indoors, on a screen.
const OFF = [1, 5, 6, 28, 45, 47, 58];

export const readFit = (bytes: Bytes): Track | undefined => {
  if (bytes.length < 14) return undefined;
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.length);
  if (view.getUint32(8, false) !== 0x2e464954) return undefined; // .FIT
  const track = newTrack();
  const drawn = newTrack(true);
  const kinds = new Map<number, Kind>();
  let at = view.getUint8(0);
  const end = Math.min(at + view.getUint32(4, true), bytes.length);
  let last = 0;
  let spot: [number, number] | undefined;
  let far = 0;

  // What a field says, or nothing when it is empty.
  const value = (
    kind: Kind,
    id: number,
    signed = false,
  ): number | undefined => {
    const field = kind.fields.find((one) => one.id === id);
    if (!field) return undefined;
    const from = at + field.at;
    if (field.size === 1) {
      const found = view.getUint8(from);
      return found === 0xff ? undefined : found;
    }
    if (field.size !== 4) return undefined;
    const found = signed
      ? view.getInt32(from, kind.little)
      : view.getUint32(from, kind.little);
    return found === (signed ? 0x7fffffff : 0xffffffff) ? undefined : found;
  };

  while (at < end) {
    const head = view.getUint8(at++);
    if (!(head & 0x80) && head & 0x40) {
      if (at + 5 > end) break;
      const little = view.getUint8(at + 1) === 0;
      const message = view.getUint16(at + 2, little);
      const fields: Field[] = [];
      let size = 0;
      let count = view.getUint8(at + 4);
      at += 5;
      if (at + count * 3 > end) break;
      for (; count; count--, at += 3) {
        const field = {
          id: view.getUint8(at),
          at: size,
          size: view.getUint8(at + 1),
        };
        fields.push(field);
        size += field.size;
      }
      // Those of an app on the watch: how long they are is enough.
      if (head & 0x20 && at < end) {
        for (count = view.getUint8(at++); count && at + 3 <= end; count--) {
          size += view.getUint8(at + 1);
          at += 3;
        }
      }
      kinds.set(head & 0x0f, {message, little, size, fields});
      continue;
    }

    // A short one has the last bits of its time in its first byte.
    const short = Boolean(head & 0x80);
    const kind = kinds.get(short ? (head >> 5) & 0x03 : head & 0x0f);
    if (!kind || at + kind.size > end) break;
    if (short) last += ((head & 0x1f) - last) & 0x1f;
    else last = value(kind, MOMENT) ?? last;
    const {message} = kind;
    if (message === RECORD) {
      const metres = value(kind, 5);
      if (metres !== undefined) add(track, last + EPOCH, metres / 100);
      const [south, west] = [value(kind, 0, true), value(kind, 1, true)];
      if (south !== undefined && west !== undefined) {
        const here: [number, number] = [
          (south / HALF_TURN) * 180,
          (west / HALF_TURN) * 180,
        ];
        far += spot ? between(...spot, ...here) : 0;
        spot = here;
        add(drawn, last + EPOCH, far);
      }
    } else if (message === SPORT || message === SESSION) {
      const first = message === SPORT ? 0 : 5;
      const sport = value(kind, first);
      if (sport !== undefined) {
        const sub = value(kind, first + 1) ?? 0;
        track.sport ??= SPORTS[sport];
        track.trail ||= sub === TRAIL;
        track.off ||= sport === ELECTRIC || OFF.includes(sub);
      }
    } else if (message === ACTIVITY) {
      const local = value(kind, 5);
      // In whole quarters of an hour, whatever the two clocks say.
      if (local) track.ahead = Math.round((local - last) / 900) * 900;
    }
    at += kind.size;
  }
  // An old one has only the positions.
  return track.at.length > 1 ? track : {...track, ...drawn};
};
