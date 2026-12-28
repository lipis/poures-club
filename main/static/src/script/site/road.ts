// The hidden page of road.py. Its big map is that of my-runs.ts; here a trip of
// many days goes again, along the map and over the hills, day after day.
import {all} from '../common/dom';
import {pageSignal} from '../common/page';
import {animate, calm, lang} from './my-runs';

// A whole trip, however long it was.
const TRIP_MS = 16000;

const initTrip = (trip: HTMLElement): void => {
  const find = <T extends Element = HTMLElement>(name: string): T | null =>
    trip.querySelector<T>(`[data-trip-${name}]`);
  const play = find('play');
  const rider = find('rider');
  const me = find<SVGElement>('me');
  const now = find('now');
  const much = find('km');
  const lines = [...trip.querySelectorAll<SVGPathElement>('[data-trip-line]')];
  const days = all('[data-trip-day]', trip);
  if (!play || !rider || !me || !now || !much) return;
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
    rider.style.setProperty('--x', `${(100 * at) / length}%`);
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
  if (calm()) return;
  const seen = new IntersectionObserver(
    ([entry]) => {
      if (!entry.isIntersecting) return;
      seen.disconnect();
      start();
    },
    {threshold: 0.5},
  );
  const map = trip.querySelector('.road-map');
  if (map) seen.observe(map);
  pageSignal().addEventListener('abort', () => seen.disconnect());
};

export const initRoad = (): void => {
  for (const trip of all('[data-road-trip]')) initTrip(trip);
};
