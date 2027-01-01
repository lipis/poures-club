// The treadmill on the page of Metrisis (academy/metrisis.html): a time in a race moves it, and
// says about how much air there is behind that. What they have really measured of somebody is
// kept on this device and goes nowhere.
import {all} from '../common/dom';
import {clock, secondsFor, topSpeed, vo2Of} from './vo2';

const KEY = 'metrisis';
const SAME = 1; // as close as that, the two agree

const stored = (key: string): number => {
  try {
    return Number(localStorage.getItem(key)) || 0;
  } catch {
    return 0;
  }
};

export const initMetrisis = (): void => {
  const box = document.querySelector<HTMLElement>('[data-metrisis]');
  const slider = box?.querySelector<HTMLInputElement>('[data-air]');
  const form = box?.querySelector<HTMLFormElement>('[data-mask]');
  if (!box || !slider || !form) return;
  const input = form.elements.namedItem('mask') as HTMLInputElement;
  const races = all<HTMLInputElement>('[name="race"]', box);
  const key = `${KEY}-${box.dataset.who || 'guest'}`;
  const put = (name: string, text: string): void => {
    for (const one of all(`[data-says="${name}"]`, box)) one.textContent = text;
  };
  const number = (value: number, digits = 0): string =>
    value.toLocaleString(document.documentElement.lang || 'el', {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    });

  const draw = (): void => {
    const air = Number(slider.value);
    const meters = Number(races.find((race) => race.checked)?.value);
    const time = clock(secondsFor(air, meters));
    const speed = topSpeed(air);
    put('time', time);
    put('air', number(air));
    put('speed', number(speed, 1));
    slider.setAttribute('aria-valuetext', time);
    box.style.setProperty('--step', `${(5.5 / speed).toFixed(3)}s`);
    for (const row of all('[data-race]', box)) {
      const cell = row.querySelector('dd');
      if (cell)
        cell.textContent = clock(secondsFor(air, Number(row.dataset.race)));
      row.classList.toggle('is-on', Number(row.dataset.race) === meters);
    }
    const feels = all('[data-from]', box);
    const last = feels.filter((one) => Number(one.dataset.from) <= air).length;
    feels.forEach((one, i) => {
      one.hidden = i !== last - 1;
    });
    const mask = stored(key);
    const more = Math.round(mask) - Math.round(air);
    const says = Math.abs(more) <= SAME ? 'same' : more > 0 ? 'more' : 'less';
    for (const one of all('[data-mask-says]', box)) {
      one.hidden = !mask || one.dataset.maskSays !== says;
    }
    for (const one of all('[data-masked]', box)) one.hidden = !mask;
    form.hidden = Boolean(mask);
    put('mask', number(mask));
  };

  // Their best one, out of their own records.
  const times: [number, number][] = JSON.parse(box.dataset.times || '[]');
  const best = times
    .map(([meters, seconds]) => ({meters, air: vo2Of(meters, seconds)}))
    .sort((one, other) => other.air - one.air)[0];
  if (best) {
    slider.value = String(best.air);
    for (const race of races) race.checked = Number(race.value) === best.meters;
  }

  slider.addEventListener('input', draw);
  for (const race of races) race.addEventListener('change', draw);
  form.addEventListener('submit', (event) => {
    event.preventDefault();
    try {
      localStorage.setItem(key, String(input.valueAsNumber));
    } catch {
      // A private window keeps nothing.
    }
    draw();
  });
  box.querySelector('[data-mask-off]')?.addEventListener('click', () => {
    try {
      localStorage.removeItem(key);
    } catch {
      // It was never there.
    }
    draw();
    input.focus();
  });
  draw();
};
