// The hidden page of road.py. Its big map is that of my-runs.ts; here a trip of
// many days goes again, along the map and over the hills, day after day, the
// mountains of the days in a row get their flags, one after the other, and whoever is
// on the road from the first run to the last comes up when it gets there. The two big
// days of duo.py are played by the same.
import {all} from '../common/dom';
import {every, whenSeen} from '../common/page';
import {animate, calm, lang} from './my-runs';

// A whole trip, however long it was.
const TRIP_MS = 16000;
// How long somebody may look at the page before it tells them to go for a run.
const LONG_MS = 180000;
// From one side of a mountain to the other, and how long the top is worth.
const MOUNTAIN_MS = 2400;
const TOP_MS = 500;

// How far down the box of a road from the side its line is, both in %. It gets
// around the small bumps: each spot is the mean of what is so near on both sides.
const roadOf = (
  path: SVGPathElement | null | undefined,
  near: number,
): ((x: number) => number) => {
  const spots = [
    ...(path?.getAttribute('d') || '').matchAll(/(-?[\d.]+),(-?[\d.]+)/g),
  ]
    .map((spot) => [Number(spot[1]), Number(spot[2])])
    .slice(1, -1); // without the two corners under it
  const down = (x: number): number => {
    const next = spots.findIndex(([right]) => right >= x);
    if (next < 1) return spots[0]?.[1] ?? 100;
    const [[left, one], [right, two]] = [spots[next - 1], spots[next]];
    return one + ((two - one) * (x - left)) / (right - left || 1);
  };
  const steps = [-1, -0.5, 0, 0.5, 1];
  return (x) =>
    steps.reduce(
      (sum, step) => sum + down(Math.min(Math.max(x + step * near, 0), 100)),
      0,
    ) / steps.length;
};

const initTrip = (trip: HTMLElement): void => {
  const find = <T extends Element = HTMLElement>(name: string): T | null =>
    trip.querySelector<T>(`[data-trip-${name}]`);
  const play = find('play');
  const rider = find('rider');
  const hills = rider?.parentElement;
  const me = find<SVGElement>('me');
  const now = find('now');
  const much = find('km');
  const lines = [...trip.querySelectorAll<SVGPathElement>('[data-trip-line]')];
  const days = all('[data-trip-day]', trip);
  if (!play || !rider || !hills || !me || !now || !much) return;
  // As wide as the bicycle is.
  const road = roadOf(hills.querySelector('path'), 2.5);
  const meters: number[] = JSON.parse(trip.dataset.days || '[]');
  const length = meters.reduce((sum, day) => sum + day, 0);
  const done = [now.textContent, much.textContent];
  let turn = 0; // changes with every start, so the one before stops

  const show = (at: number): void => {
    let before = 0;
    for (const [index, line] of lines.entries()) {
      const part = Math.min(Math.max((at - before) / meters[index], 0), 1);
      const on = at >= before && at < before + meters[index];
      line.style.strokeDashoffset = String(1 - part);
      // A round end shows even where there is no line yet.
      line.style.visibility = part ? 'visible' : 'hidden';
      days[index].classList.toggle('is-on', on);
      days[index].classList.toggle('is-ahead', !part);
      if (on || (index === lines.length - 1 && at >= length)) {
        now.textContent = days[index].dataset.tripDay || '';
        const whole = line.getTotalLength();
        if (whole) {
          const {x, y} = line.getPointAtLength(whole * part);
          me.setAttribute('transform', `translate(${x} ${y})`);
        }
      }
      before += meters[index];
    }
    // It never leaves the box, not even with a wheel.
    const wide = hills.clientWidth || 1;
    const edge = (50 * rider.clientWidth) / wide;
    const x = Math.min(Math.max((100 * at) / length, edge), 100 - edge);
    const slope =
      ((road(x + 1) - road(x - 1)) * hills.clientHeight) / (2 * wide);
    rider.style.setProperty('--x', `${x}%`);
    rider.style.setProperty('--y', `${road(x)}%`);
    // Half of it is enough: that high they are only on the drawing.
    rider.style.setProperty('--turn', `${Math.atan(slope / 2)}rad`);
    much.textContent = `${Math.round(at / 1000).toLocaleString(lang())} ${trip.dataset.unit}`;
  };
  const stop = (): void => {
    show(length);
    [now.textContent, much.textContent] = done;
  };
  const start = (): void => {
    const mine = ++turn;
    let time = 0;
    rider.hidden = false;
    animate((ms) => {
      if (mine !== turn) return false;
      time += ms;
      if (time >= TRIP_MS) {
        stop();
        return false;
      }
      show((time / TRIP_MS) * length);
      return true;
    });
  };

  stop();
  play.addEventListener('click', start);
  const map = trip.querySelector('.road-map');
  if (map && !calm()) whenSeen(map, 0.5, start);
};

const initDays = (days: HTMLElement): void => {
  const climber = days.querySelector<HTMLElement>('[data-day-climber]');
  const peaks = all('[data-day-peak]', days);
  if (!climber || calm()) return;
  const roads = peaks.map((peak) => roadOf(peak.querySelector('path'), 1));
  const tops = peaks.map((peak) =>
    Number.parseFloat(peak.style.getPropertyValue('--x')),
  );
  // It is in the box of the last one, and all of them are as wide.
  const last = peaks.length - 1;
  const gap = peaks[1].offsetLeft - peaks[0].offsetLeft - peaks[0].offsetWidth;

  const show = (index: number, x: number, hop: number): void => {
    const back = index - last;
    climber.style.left = `calc(${back * 100 + x}% + ${back * gap}px)`;
    climber.style.top = `calc(${roads[index](x)}% - ${hop}px)`;
    for (const [n, peak] of peaks.entries()) {
      const ahead = n > index || (n === index && x < tops[n]);
      peak.classList.toggle('is-ahead', ahead);
    }
  };
  show(0, 0, 0);
  let [index, x, rest, time] = [0, 0, 0, 0];
  whenSeen(days, 0.5, () =>
    animate((ms) => {
      time += ms;
      if (rest > 0) {
        rest -= ms;
        // Jumps for joy.
        show(index, x, Math.sin((Math.PI * Math.max(rest, 0)) / TOP_MS) * 16);
        return rest > 0 || index < last;
      }
      const next = x + (100 * ms) / MOUNTAIN_MS;
      if (x < tops[index] && next >= tops[index]) {
        x = tops[index];
        rest = TOP_MS;
      } else if (next >= 100) {
        index += 1;
        x = 0;
      } else {
        x = next;
      }
      show(index, x, Math.abs(Math.sin(time / 90)) * 5);
      return true;
    }),
  );
};

const initSteps = (steps: HTMLElement): void => {
  if (calm()) return;
  for (const step of [...steps.children]) {
    step.classList.add('is-ahead');
    whenSeen(step, 0.35, () => step.classList.remove('is-ahead'));
  }
};

// Once, and it's gone with a tap. Only the time that the page is in front of them counts.
const initNudge = (nudge: HTMLElement): void => {
  let seconds = 0;
  const id = every(() => {
    if (document.hidden) return;
    seconds += 1;
    if (seconds * 1000 < LONG_MS) return;
    window.clearInterval(id);
    nudge.hidden = false;
  }, 1000);
  nudge.addEventListener('click', () => nudge.remove());
};

export const initRoad = (): void => {
  for (const trip of all('[data-road-trip]')) initTrip(trip);
  for (const days of all('[data-road-days]')) initDays(days);
  for (const steps of all('[data-road-steps]')) initSteps(steps);
  for (const nudge of all('[data-road-nudge]')) initNudge(nudge);
};
