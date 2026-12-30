// The hidden /42195/: every run drawn on one map in the order they happened,
// the film of the photos, all the marathons racing each other, and what a day
// or a run in the charts was.
import {all} from '../common/dom';
import {musicStarts} from '../common/music';
import {later, pageSignal} from '../common/page';

type Run = {
  day: string;
  km: number;
  seconds: number;
  halves: number;
  marathons: number;
  ultra: boolean;
  special: boolean;
  ride?: boolean;
  name: string;
  path: string; // in pieces: the pen is lifted at every space
};
type Point = [number, number];
type Route = [...Point, first: boolean][]; // first: of a piece
type Box = [number, number, number, number]; // south, west, north, east
type Replay = {box: Box | null; runs: Run[]};
type Photo = [number, string, number]; // first frame, month, kilometres so far
type Stop = [number, number, number]; // first frame, frames, place on the shelf

// Each run's time on the map: a blur of them, and a good look at every marathon.
const RUN_MS = 22;
// And of all those together, where there are thousands.
const BLUR_MS = 24000;
const MARATHON_MS = 700;
const ULTRA_MS = 1500;
const SPECIAL_MS = 2800;
// The race: how long the slowest marathon takes.
const RACE_MS = 15000;
// The two runs with a stage of their own, from start to finish.
const STAGE_MS = 20000;
// If the finish was further than the watch: a moment to enjoy its time, and
// then the rest of the road.
const ENJOY_MS = 1400;
const MORE_MS = 3200;

export const calm = (): boolean =>
  window.matchMedia('(prefers-reduced-motion: reduce)').matches;
export const lang = (): string => document.documentElement.lang || 'el';

export const clockText = (seconds: number): string => {
  const two = (value: number): string =>
    String(Math.floor(value)).padStart(2, '0');
  return `${Math.floor(seconds / 3600)}:${two((seconds / 60) % 60)}:${two(
    seconds % 60,
  )}`;
};

/** Calls step with the milliseconds since the last frame until it says false
 * or the page is left. */
export const animate = (step: (ms: number) => boolean): void => {
  const signal = pageSignal();
  let last = performance.now();
  const frame = (now: number): void => {
    if (signal.aborted) return;
    // The first frame may have begun before last.
    const go = step(Math.min(Math.max(now - last, 0), 100));
    last = now;
    if (go) requestAnimationFrame(frame);
  };
  requestAnimationFrame(frame);
};

/** The points of a path that is written as an encoded polyline. */
export const decode = (path: string): Route => {
  const points: Route = [];
  for (const piece of path.split(' ')) {
    const spot: Point = [0, 0];
    let at = 0;
    while (at < piece.length) {
      const first = !at;
      for (const axis of [0, 1]) {
        let value = 0;
        let shift = 0;
        let bits: number;
        do {
          bits = piece.charCodeAt(at++) - 63;
          value |= (bits & 31) << shift;
          shift += 5;
        } while (bits >= 32);
        spot[axis] += value & 1 ? ~(value >> 1) : value >> 1;
      }
      points.push([spot[0] / 1e5, spot[1] / 1e5, first]);
    }
  }
  return points;
};

/** The button that starts and stops: its icon and its word. */
const setButton = (
  button: HTMLElement,
  on: boolean,
  icons: [string, string],
  words: [string, string],
): void => {
  const [icon, word] = all(':scope > span', button);
  icon.className = `bi bi-${icons[on ? 1 : 0]}`;
  word.textContent = words[on ? 1 : 0];
};

/** Puts the points of a box in the middle of a part of the screen, north up. */
const fitBox = (
  [south, west, north, east]: Box,
  spot: {left: number; top: number; width: number; height: number},
): ((lat: number, lon: number) => Point) => {
  const squeeze = Math.cos((((south + north) / 2) * Math.PI) / 180);
  const scale = Math.min(
    spot.width / ((east - west) * squeeze || 1),
    spot.height / (north - south || 1),
  );
  const [x, y] = [spot.left + spot.width / 2, spot.top + spot.height / 2];
  return (lat, lon) => [
    x + (lon - (east + west) / 2) * squeeze * scale,
    y - (lat - (north + south) / 2) * scale,
  ];
};

const boxOf = (route: Route): Box => {
  const lats = route.map(([lat]) => lat);
  const lons = route.map(([, lon]) => lon);
  return [
    Math.min(...lats),
    Math.min(...lons),
    Math.max(...lats),
    Math.max(...lons),
  ];
};

const initReplay = (root: HTMLElement): void => {
  const hero = root.querySelector<HTMLElement>('[data-run-replay]');
  const map = root.querySelector<HTMLElement>('[data-run-map]');
  const name = root.querySelector<HTMLElement>('[data-run-name]');
  const lines = root.querySelector<HTMLCanvasElement>('[data-run-lines]');
  const now = root.querySelector<HTMLCanvasElement>('[data-run-now]');
  const play = root.querySelector<HTMLButtonElement>('[data-run-play]');
  const seek = root.querySelector<HTMLInputElement>('[data-run-seek]');
  const under = lines?.getContext('2d');
  const over = now?.getContext('2d');
  if (!hero || !map || !name || !lines || !now) return;
  if (!play || !seek || !under || !over) return;
  const words: [string, string] = [
    play.textContent?.trim() || '',
    play.dataset.pause || '',
  ];
  const months: string[] = JSON.parse(hero.dataset.months || '[]');
  const ink = (key: string): string =>
    getComputedStyle(hero).getPropertyValue(key).trim();
  const live = new Map(
    all('[data-run-live]', root).map((element) => [
      element.dataset.runLive,
      element,
    ]),
  );
  let runs: Run[] = [];
  let routes: Route[] = [];
  let box: Box | null = null;
  let ends: number[] = []; // when each run is over
  let shown = 0; // runs on the map
  let time = 0;
  let playing = false;
  let place = (lat: number, lon: number): Point => [lat, lon];

  // Around the text and the buttons: the map is drawn under all of them.
  const spot = (edge: number) => ({
    left: map.offsetLeft + edge,
    top: map.offsetTop + edge,
    width: map.offsetWidth - 2 * edge,
    height: map.offsetHeight - 2 * edge,
  });

  const fit = (): void => {
    const sharp = Math.min(window.devicePixelRatio || 1, 2);
    for (const canvas of [lines, now]) {
      canvas.width = hero.clientWidth * sharp;
      canvas.height = hero.clientHeight * sharp;
    }
    for (const context of [under, over]) {
      context.setTransform(sharp, 0, 0, sharp, 0, 0);
      context.lineJoin = 'round';
      context.lineCap = 'round';
    }
    if (box) place = fitBox(box, spot(24));
  };

  const trace = (
    context: CanvasRenderingContext2D,
    route: Route,
    to: (lat: number, lon: number) => Point,
  ): void => {
    context.beginPath();
    for (const [lat, lon, first] of route) {
      if (first) context.moveTo(...to(lat, lon));
      else context.lineTo(...to(lat, lon));
    }
    context.stroke();
  };

  // Where the most of them went the lines pile up and burn brighter.
  const add = (index: number): void => {
    const long = runs[index].marathons > 0;
    under.globalCompositeOperation = 'lighter';
    under.strokeStyle = ink(
      runs[index].ride ? '--ride' : long ? '--long' : '--line',
    );
    under.globalAlpha = long ? 0.35 : 0.13;
    under.lineWidth = 1.3;
    trace(under, routes[index], place);
  };

  const tell = (): void => {
    const set = (key: string, text: string): void => {
      const element = live.get(key);
      if (element) element.textContent = text;
    };
    const done = runs.slice(0, shown);
    const sum = (value: (run: Run) => number): string =>
      Math.round(done.reduce((so, run) => so + value(run), 0)).toLocaleString(
        lang(),
      );
    const [year, month, day] = runs[Math.max(shown - 1, 0)].day.split('-');
    set('day', `${Number(day)} ${months[Number(month) - 1]} ${year.slice(2)}`);
    set(
      'km',
      sum((run) => run.km),
    );
    set(
      'run',
      sum((run) => (run.ride ? 0 : run.km)),
    );
    set(
      'ride',
      sum((run) => (run.ride ? run.km : 0)),
    );
    set(
      'halves',
      sum((run) => run.halves),
    );
    set(
      'marathons',
      sum((run) => run.marathons),
    );
    set(
      'ultras',
      sum((run) => Number(run.ultra)),
    );
    seek.value = String(shown);
  };

  const clear = (context: CanvasRenderingContext2D): void =>
    context.clearRect(0, 0, hero.clientWidth, hero.clientHeight);

  const showUpTo = (count: number): void => {
    if (count < shown) {
      clear(under);
      shown = 0;
    }
    while (shown < count) add(shown++);
    tell();
  };

  /** A marathon away from home has the map to itself. */
  const isAway = (route: Route): boolean => {
    if (!box) return false;
    const [south, west, north, east] = box;
    const [lat, lon] = route[0];
    const near = 0.5;
    return (
      lat < south - near ||
      lat > north + near ||
      lon < west - near ||
      lon > east + near
    );
  };

  /** The run that is on right now, on top of the rest. */
  const running = (index: number, part: number): void => {
    clear(over);
    const run = runs[index];
    const route = routes[index];
    const known = run.marathons > 0 || run.special;
    // A trip of many days is its kilometres, a marathon its time.
    const much = run.ride
      ? `${Math.round(run.km).toLocaleString(lang())} ${name.dataset.unit}`
      : clockText(run.seconds);
    name.textContent = known ? `${run.name}, ${much}` : '';
    if (!route.length) return;
    over.strokeStyle = ink(
      run.special ? '--best' : run.ride ? '--ride' : '--now',
    );
    over.lineWidth = run.special ? 4 : run.marathons ? 3 : 2;
    // So has the longest one, that goes off the map.
    const alone = known && (run.special || isAway(route));
    hero.classList.toggle('is-alone', alone);
    const to = alone ? fitBox(boxOf(route), spot(60)) : place;
    trace(over, route.slice(0, Math.max(2, route.length * part)), to);
  };

  const setPlaying = (value: boolean): void => {
    playing = value;
    hero.classList.toggle('is-playing', value); // for the fans of road.css
    setButton(play, value, ['play-fill', 'pause-fill'], words);
    if (value) return;
    clear(over);
    name.textContent = '';
    hero.classList.remove('is-alone');
  };

  const start = (): void => {
    if (shown >= runs.length) showUpTo(0);
    time = shown ? ends[shown - 1] : 0;
    setPlaying(true);
    animate((ms) => {
      if (!playing) return false;
      time += ms;
      let index = shown;
      while (index < runs.length && ends[index] <= time) index++;
      if (index !== shown) showUpTo(index);
      if (index >= runs.length) {
        setPlaying(false);
        return false;
      }
      const from = index ? ends[index - 1] : 0;
      // The line is done a little before its turn is, to be seen whole.
      running(index, Math.min((time - from) / (ends[index] - from) / 0.8, 1));
      return true;
    });
  };

  const signal = pageSignal();
  fetch(hero.dataset.runReplay || '', {signal})
    .then((response) => response.json())
    .then((replay: Replay) => {
      ({runs, box} = replay);
      routes = runs.map((run) => decode(run.path));
      let end = 0;
      const blur = Math.min(RUN_MS, BLUR_MS / runs.length);
      ends = runs.map(({marathons, ultra, special}) => {
        if (special) end += SPECIAL_MS;
        else if (ultra) end += ULTRA_MS;
        else end += marathons ? MARATHON_MS : blur;
        return end;
      });
      fit();
      showUpTo(runs.length);
      play.disabled = false;
      seek.disabled = false;
      play.addEventListener('click', () => {
        if (playing) setPlaying(false);
        else start();
      });
      seek.addEventListener('input', () => {
        setPlaying(false);
        showUpTo(Number(seek.value));
        if (shown) running(shown - 1, 1);
      });
      const sizes = new ResizeObserver(() => {
        const count = shown;
        fit();
        shown = 0;
        showUpTo(count);
      });
      sizes.observe(hero);
      signal.addEventListener('abort', () => sizes.disconnect());
    })
    .catch(() => {
      /* The numbers are on the page without it. */
    });
};

// Every marathon from the same start, each at its own pace. The place shows
// once its 42.195 is done; the double one has as much again to go.
const initRace = (root: HTMLElement): void => {
  const race = root.querySelector<HTMLElement>('[data-run-race]');
  const button = race?.querySelector<HTMLButtonElement>('[data-run-start]');
  const clock = race?.querySelector<HTMLElement>('[data-run-clock]');
  if (!race || !button || !clock) return;
  const words: [string, string] = [
    button.textContent?.trim() || '',
    button.dataset.stop || '',
  ];
  const medals = all('.run-medal', race).map((element) => ({
    element,
    line: element.querySelector<SVGElement>('.run-line'),
    seconds: Number(element.dataset.seconds),
    marathon: Number(element.dataset.marathon),
  }));
  const last = Math.max(...medals.map((medal) => medal.seconds));
  const slowest = Math.max(...medals.map((medal) => medal.marathon));
  let time = 0;
  let racing = false;

  const show = (): void => {
    clock.textContent = clockText(time);
    for (const {element, line, seconds, marathon} of medals) {
      if (line) {
        line.style.strokeDashoffset = String(1 - Math.min(time / seconds, 1));
      }
      element.classList.toggle('is-running', time < marathon);
    }
  };

  const stop = (): void => {
    racing = false;
    time = last;
    show();
    clock.hidden = true;
    setButton(button, false, ['flag-fill', 'stop-fill'], words);
  };

  button.addEventListener('click', () => {
    if (racing || calm()) {
      stop();
      return;
    }
    racing = true;
    time = 0;
    clock.hidden = false;
    setButton(button, true, ['flag-fill', 'stop-fill'], words);
    show();
    animate((ms) => {
      if (!racing) return false;
      time = Math.min(time + (ms / RACE_MS) * slowest, last);
      show();
      if (time < last) return true;
      later(() => racing && stop(), 1500);
      return false;
    });
  });
};

// The fastest marathon against somebody who runs exactly three hours, or the
// longest run through its morning: it goes along the route and the chart, once
// by itself when it comes into view.
const initStage = (stage: HTMLElement): void => {
  const find = <T extends Element = HTMLElement>(name: string): T | null =>
    stage.querySelector<T>(`[data-stage-${name}]`);
  const chart = find('chart');
  const play = find('play');
  const runner = find('runner');
  const clock = find('clock');
  const side = find('side');
  const route = find<SVGPathElement>('route');
  const me = find<SVGElement>('me');
  const line = find<SVGElement>('line');
  const pieces = all('[data-stage-piece]', stage); // of the route, one per lap
  if (!chart || !play || !runner || !clock || !side) return;
  // Metres, seconds, seconds with the stops of each lap.
  const laps: [number, number, number][] = JSON.parse(
    stage.dataset.laps || '[]',
  );
  // How low the chart is before the first lap and after each, in %.
  const ys: number[] = JSON.parse(stage.dataset.ys || '[]');
  const limit = Number(stage.dataset.limit) || 0; // of the one to beat
  const [hours = 0, minutes = 0] = (stage.dataset.start || '')
    .split(':')
    .map(Number);
  const length = laps.reduce((sum, [meters]) => sum + meters, 0);
  const finish = laps.reduce((sum, lap) => sum + lap[2], 0);
  // Where the watch stopped. The rest of the road, if any, is one more lap.
  const own = Number(stage.dataset.own) || length;
  const watch = own < length - 1 ? finish - laps[laps.length - 1][2] : finish;
  const done = [clock.textContent, side.textContent];
  let time = 0;
  let turn = 0; // changes with every start, so the one before stops

  /** How far they are by then, how low the chart is there and in which lap. */
  const at = (seconds: number): [number, number, number] => {
    let meters = 0;
    let before = 0;
    for (const [index, [lap, moving, whole]] of laps.entries()) {
      if (seconds < before + whole) {
        // They run first and rest at the end of it.
        const part = Math.min((seconds - before) / moving, 1);
        return [
          meters + lap * part,
          ys[index] + (ys[index + 1] - ys[index]) * part,
          index,
        ];
      }
      meters += lap;
      before += whole;
    }
    return [length, ys[ys.length - 1], laps.length];
  };

  const show = (): void => {
    const [meters, low, lap] = at(time);
    const part = Math.min(meters / own, 1);
    runner.style.setProperty('--x', `${(100 * meters) / length}%`);
    runner.style.top = `${low}%`;
    if (route && me) {
      const {x, y} = route.getPointAtLength(route.getTotalLength() * part);
      me.setAttribute('transform', `translate(${x} ${y})`);
    }
    if (line) line.style.strokeDashoffset = String(1 - part);
    for (const [index, piece] of pieces.entries()) {
      piece.classList.toggle('is-ahead', index > lap);
    }
    if (limit) {
      const gap = Math.round(limit * part - time);
      clock.textContent = clockText(Math.round(time));
      side.textContent = `${gap < 0 ? '−' : '+'}${Math.abs(gap)}″`;
      side.classList.toggle('is-behind', gap < 0);
    } else {
      const minute = Math.floor(hours * 60 + minutes + time / 60);
      const two = (value: number): string => String(value).padStart(2, '0');
      clock.textContent = `${two(Math.floor(minute / 60) % 24)}:${two(minute % 60)}`;
      side.textContent = `${Math.floor(meters / 1000)} ${side.dataset.unit}`;
    }
  };

  const stop = (): void => {
    time = finish;
    show();
    [clock.textContent, side.textContent] = done;
  };

  const start = (): void => {
    const mine = ++turn;
    let enjoy = ENJOY_MS;
    time = 0;
    runner.hidden = false;
    animate((ms) => {
      if (mine !== turn) return false;
      if (time < watch) time = Math.min(time + (ms / STAGE_MS) * watch, watch);
      else if (enjoy > 0) enjoy -= ms;
      else time = Math.min(time + (ms / MORE_MS) * (finish - watch), finish);
      show();
      if (time < finish) return true;
      stop();
      return false;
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
    {threshold: 0.6},
  );
  seen.observe(chart);
  pageSignal().addEventListener('abort', () => seen.disconnect());
};

// The photos of all the runs, one on top of the other. The film stands still on
// the medals; a tap on one goes there and stays.
const initFilm = (root: HTMLElement): void => {
  const film = root.querySelector<HTMLElement>('[data-run-film]');
  const find = <T extends HTMLElement>(what: string): T | null =>
    film?.querySelector<T>(what) || null;
  const video = find<HTMLVideoElement>('video');
  const play = find<HTMLButtonElement>('[data-film-play]');
  const seek = find<HTMLInputElement>('[data-film-seek]');
  const when = find('[data-film-when]');
  const much = find('[data-film-much]');
  const clock = find('[data-film-clock]');
  const shelf = find('.run-shelf');
  const icon = play?.querySelector('span');
  if (!film || !video || !play || !seek || !when || !much) return;
  if (!clock || !shelf || !icon) return;
  const months: string[] = JSON.parse(
    root.querySelector<HTMLElement>('[data-months]')?.dataset.months || '[]',
  );
  const rate = Number(film.dataset.rate); // frames a second
  const photos: Photo[] = JSON.parse(film.dataset.photos || '[]');
  const stops: Stop[] = JSON.parse(film.dataset.stops || '[]');
  const medals = all('[data-film-stop]', shelf);
  let wanted = 0; // where to go once the film is here, in seconds
  let until = 0; // where to stay for the medal they tapped
  let last: HTMLElement | undefined;

  const show = (): void => {
    const time = video.currentTime;
    const frame = Math.floor(time * rate + 0.01);
    const stop = stops.find(
      ([from, frames]) => frame >= from && frame < from + frames,
    );
    const medal = stop && medals[stop[2]];
    if (medal) {
      when.textContent = medal.querySelector('span')?.textContent || '';
      much.textContent = medal.querySelector('b')?.textContent || '';
    } else {
      const [, month, km] =
        photos.findLast(([from]) => from <= frame) || photos[0];
      const [year, name] = month.split('-');
      when.textContent = `${months[Number(name) - 1]} ${year}`;
      // The first photos are older than the runs.
      much.textContent = km
        ? `${km.toLocaleString(lang())} ${much.dataset.unit}`
        : '';
    }
    seek.value = String(frame);
    const digits = video.ended ? 3 : 1;
    clock.textContent = `${time.toLocaleString(lang(), {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits,
    })}″`;
    if (medal === last) return;
    film.classList.toggle('is-medal', Boolean(medal));
    last?.classList.remove('is-on');
    medal?.classList.add('is-on');
    last = medal;
    // On a phone the shelf is one long row.
    if (medal) {
      const left = medal.offsetLeft + medal.offsetWidth / 2;
      shelf.scrollTo({
        behavior: calm() ? 'instant' : 'smooth',
        left: left - shelf.clientWidth / 2,
      });
    }
  };

  /** Goes to a moment of the film. The first time it has to come first. */
  const go = (time: number): void => {
    film.classList.add('is-started');
    if (video.readyState) {
      video.currentTime = time;
      return;
    }
    wanted = time;
    if (video.preload !== 'auto') {
      video.preload = 'auto';
      video.load();
    }
  };
  const start = (): void => {
    film.classList.add('is-started');
    film.classList.toggle('is-waiting', video.readyState < 3);
    video.play().catch(() => film.classList.remove('is-waiting'));
  };

  video.addEventListener('loadedmetadata', () => {
    if (wanted) video.currentTime = wanted;
    wanted = 0;
  });
  video.addEventListener('play', () => {
    film.classList.add('is-playing');
    icon.className = 'bi bi-pause-fill';
    animate(() => {
      if (until && video.currentTime >= until) video.pause();
      show();
      return !video.paused;
    });
  });
  video.addEventListener('pause', () => {
    film.classList.remove('is-playing');
    icon.className = `bi bi-${video.ended ? 'arrow-counterclockwise' : 'play-fill'}`;
    show();
  });
  video.addEventListener('waiting', () => film.classList.add('is-waiting'));
  for (const event of ['playing', 'seeked', 'error']) {
    video.addEventListener(event, () => {
      film.classList.remove('is-waiting');
      show();
    });
  }
  play.addEventListener('click', () => {
    until = 0;
    if (video.paused) start();
    else video.pause();
  });
  seek.addEventListener('input', () => {
    until = 0;
    video.pause();
    go(Math.min((Number(seek.value) + 0.5) / rate, video.duration || Infinity));
  });
  for (const [place, medal] of medals.entries()) {
    medal.addEventListener('click', () => {
      const [from, frames] = stops.find((stop) => stop[2] === place) || [0, 1];
      // Closest to it a little before the end.
      until = (from + frames * 0.8) / rate;
      go((from + 0.5) / rate);
      start();
      play.scrollIntoView({
        behavior: calm() ? 'instant' : 'smooth',
        block: 'nearest',
      });
    });
  }
};

// YouTube's player comes in the place of the picture once they tap it.
const initVideo = (root: HTMLElement): void => {
  const link = root.querySelector<HTMLAnchorElement>('[data-run-video]');
  link?.addEventListener('click', (event) => {
    if (event.metaKey || event.ctrlKey || event.shiftKey) return;
    event.preventDefault();
    musicStarts();
    const player = document.createElement('iframe');
    player.src = `https://www.youtube-nocookie.com/embed/${link.dataset.runVideo}?autoplay=1&rel=0`;
    player.title = link.getAttribute('aria-label') || '';
    player.allow = 'autoplay; encrypted-media; picture-in-picture';
    player.allowFullscreen = true;
    // It doesn't play for a page that won't say where it is.
    player.referrerPolicy = 'strict-origin-when-cross-origin';
    player.className = link.className;
    link.replaceWith(player);
  });
};

// A film takes its time to go up.
const initSend = (root: HTMLElement): void => {
  const button = root.querySelector<HTMLButtonElement>('[data-run-send]');
  const word = button?.querySelector('span:last-child');
  if (!button || !word) return;
  const before = word.textContent;
  button.form?.addEventListener('htmx:xhr:progress', (event) => {
    const {loaded, total} = (event as CustomEvent).detail;
    button.disabled = true;
    if (total) word.textContent = `${Math.floor((100 * loaded) / total)}%`;
  });
  button.form?.addEventListener('htmx:afterRequest', () => {
    button.disabled = false;
    word.textContent = before;
  });
};

// What a mark is, next to it: the first line of data-tip strong.
const initTips = (root: HTMLElement): void => {
  const tip = root.querySelector<HTMLElement>('[data-run-tip]');
  if (!tip) return;

  const fill = (rows: string[]): void => {
    tip.replaceChildren(
      ...rows.filter(Boolean).map((row, index) => {
        const line = document.createElement(index ? 'span' : 'b');
        line.textContent = row;
        return line;
      }),
    );
  };
  // Fixed, so it is measured against the window and never hangs off it.
  const put = (x: number, y: number): void => {
    tip.hidden = false;
    const {width, height} = tip.getBoundingClientRect();
    const left = Math.min(Math.max(x - width / 2, 8), innerWidth - width - 8);
    const top = y - height - 12 < 8 ? y + 20 : y - height - 12;
    tip.style.transform = `translate(${left}px, ${top}px)`;
  };
  const hide = (): void => {
    tip.hidden = true;
  };

  for (const area of all('.run-calendars, .run-paces', root)) {
    const point = (event: Event): void => {
      const mark = (event.target as Element).closest<HTMLElement>('[data-tip]');
      if (!mark) {
        hide();
        return;
      }
      fill((mark.dataset.tip || '').split('|'));
      const {left, top, width} = mark.getBoundingClientRect();
      put(left + width / 2, top);
    };
    area.addEventListener('pointerover', point);
    area.addEventListener('click', point);
    area.addEventListener('pointerleave', hide);
  }

  // The laps of a stage: the one under the pointer.
  for (const chart of all('[data-stage-chart]', root)) {
    const tips: string[] = JSON.parse(chart.dataset.tips || '[]');
    const laps: number[][] = JSON.parse(
      chart.closest<HTMLElement>('[data-run-stage]')?.dataset.laps || '[]',
    );
    const length = laps.reduce((sum, [meters]) => sum + meters, 0);
    const move = (event: PointerEvent): void => {
      const {left, width} = chart.getBoundingClientRect();
      const meters = ((event.clientX - left) / width) * length;
      let end = 0;
      const index = laps.findIndex(([lap]) => {
        end += lap;
        return meters <= end;
      });
      if (index < 0) return;
      fill(tips[index].split('|'));
      put(event.clientX, event.clientY);
    };
    chart.addEventListener('pointermove', move);
    chart.addEventListener('pointerdown', move);
    chart.addEventListener('pointerleave', hide);
  }

  const years = root.querySelector<HTMLElement>('[data-run-years]');
  const plot = years?.querySelector<HTMLElement>('.run-plot');
  const cross = years?.querySelector<HTMLElement>('.run-cross');
  if (years && plot && cross) {
    const lines: {year: number; km: number[]}[] = JSON.parse(
      years.dataset.runYears || '[]',
    );
    const move = (event: PointerEvent): void => {
      const {left, width} = plot.getBoundingClientRect();
      const across = Math.min(Math.max((event.clientX - left) / width, 0), 1);
      const day = Math.min(Math.round(across * 366), 365);
      cross.hidden = false;
      cross.style.left = `${(100 * day) / 366}%`;
      const date = new Date(2024, 0, 1 + day, 12);
      fill([
        date.toLocaleDateString(lang(), {day: 'numeric', month: 'long'}),
        ...lines
          .filter((line) => day < line.km.length)
          .sort((a, b) => b.km[day] - a.km[day])
          .map(
            (line) => `${line.year}: ${line.km[day].toLocaleString(lang())}`,
          ),
      ]);
      put(event.clientX, event.clientY);
    };
    plot.addEventListener('pointermove', move);
    plot.addEventListener('pointerdown', move);
    plot.addEventListener('pointerleave', () => {
      hide();
      cross.hidden = true;
    });
  }
  window.addEventListener('scroll', hide, {
    passive: true,
    signal: pageSignal(),
  });
};

export const initMyRuns = (): void => {
  const root = document.querySelector<HTMLElement>('[data-my-runs]');
  if (!root) return;
  initReplay(root);
  initFilm(root);
  for (const stage of all('[data-run-stage]', root)) initStage(stage);
  initVideo(root);
  initRace(root);
  initTips(root);
  initSend(root);
};
