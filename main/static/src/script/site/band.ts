// The hidden page of band.py: the bus that never takes whoever waits for it, the doors,
// six guitar strings, the songs, and the old photos inside the bus.
//
// The game nobody tells you about: while the bus stands there with its door open, a tap
// on whoever waits helps them on, and the page inside the bus opens.
import {all} from '../common/dom';
import {visit} from '../common/nav';
import {later, pageSignal} from '../common/page';
import {animate, calm} from './my-runs';

const DRIVE_MS = 1900; // from the edge of the road to the stop, and away again
const HALT_MS = 3400; // with its door open
const HOPS = 4; // from where they stand to the door
const HOP_MS = 260;

const initStop = (stop: HTMLElement): void => {
  const find = <T extends Element = HTMLElement>(name: string): T | null =>
    stop.querySelector<T>(`[data-band-${name}]`);
  const said = find('said');
  const wave = find<HTMLButtonElement>('wave');
  const fan = find<HTMLButtonElement>('fan');
  const door = find<SVGElement>('way-in');
  if (!said || !wave || !fan || !door) return;
  const buses = JSON.parse(stop.dataset.buses || '[]') as string[];
  const states = ['is-coming', 'is-here', 'is-leaving'];
  let next = 0;
  let aboard = false;

  const be = (state = ''): void => {
    stop.classList.remove(...states);
    if (state) stop.classList.add(state);
  };
  const tell = (): void => {
    said.textContent = buses[next % buses.length];
    next += 1;
  };
  const enter = (): void => void visit(stop.dataset.bus || '');
  const come = (): void => {
    wave.disabled = true;
    be('is-coming');
    later(() => {
      be('is-here');
      tell();
    }, DRIVE_MS);
    later(() => {
      if (!aboard) be('is-leaving');
    }, DRIVE_MS + HALT_MS);
    later(
      () => {
        if (aboard) return;
        be();
        wave.disabled = false;
      },
      2 * DRIVE_MS + HALT_MS,
    );
  };

  /** One hop after the other up to the door, smaller and smaller. */
  const board = (): void => {
    aboard = true;
    const from = fan.getBoundingClientRect();
    const to = door.getBoundingClientRect();
    const x = to.left + to.width / 2 - from.left - from.width / 2;
    const y = to.bottom - from.bottom;
    const size = (0.86 * to.height) / from.height;
    fan.style.transformOrigin = '50% 100%';
    const steps = Array.from({length: 2 * HOPS + 1}, (_, n) => {
      const part = n / (2 * HOPS);
      const up = n % 2 ? 0.16 * from.height : 0;
      const lean = n % 2 ? (n % 4 === 1 ? -7 : 7) : 0;
      return {
        transform: `translate(${x * part}px, ${y * part - up}px) scale(${1 + (size - 1) * part}) rotate(${lean}deg)`,
      };
    });
    fan.animate(steps, {duration: HOPS * HOP_MS, fill: 'forwards'});
    later(() => {
      stop.classList.add('is-aboard');
      said.textContent = stop.dataset.aboard || '';
    }, HOPS * HOP_MS);
    later(() => be('is-leaving'), HOPS * HOP_MS + 700);
    later(enter, HOPS * HOP_MS + 700 + DRIVE_MS);
  };

  fan.addEventListener('click', () => {
    if (aboard) return;
    if (calm()) {
      enter();
    } else if (stop.classList.contains('is-here')) {
      board();
    } else {
      fan.animate([{}, {transform: 'translateY(-9%) rotate(-3deg)'}, {}], {
        duration: 320,
        easing: 'steps(6)',
      });
    }
  });
  wave.addEventListener('click', () => {
    if (calm()) tell();
    else come();
  });

  if (calm()) return;
  // The first one comes by itself, once the stop is in sight.
  const seen = new IntersectionObserver(
    ([entry]) => {
      if (!entry.isIntersecting) return;
      seen.disconnect();
      if (!wave.disabled) come();
    },
    {threshold: 0.6},
  );
  seen.observe(stop);
  pageSignal().addEventListener('abort', () => seen.disconnect());
};

const initDoor = (door: HTMLElement): void => {
  door.addEventListener('click', () => {
    const open = door.getAttribute('aria-expanded') !== 'true';
    door.setAttribute('aria-expanded', String(open));
  });
};

// The strings from the thickest, and the fret of each in a few chords (-1: not
// played), one for every strum.
const OPEN = [82.41, 110, 146.83, 196, 246.94, 329.63];
const CHORDS = [
  [0, 2, 2, 0, 0, 0], // Em
  [-1, 3, 2, 0, 1, 0], // C
  [3, 2, 0, 0, 0, 3], // G
  [-1, -1, 0, 2, 3, 2], // D
];
const RING_S = 2.2;

/** A plucked string (Karplus-Strong): noise that goes round and round, a little
 * softer each time. */
const pluckSound = (audio: AudioContext, hertz: number): AudioBuffer => {
  const {sampleRate} = audio;
  const buffer = audio.createBuffer(1, RING_S * sampleRate, sampleRate);
  const data = buffer.getChannelData(0);
  const period = Math.round(sampleRate / hertz);
  for (let i = 0; i < data.length; i++) {
    data[i] =
      i <= period
        ? Math.random() * 2 - 1
        : 0.498 * (data[i - period] + data[i - period - 1]);
  }
  // It ends in silence, not with a click.
  const fade = 0.2 * sampleRate;
  for (let i = 0; i < fade; i++) data[data.length - 1 - i] *= i / fade;
  return buffer;
};

const initStrings = (box: HTMLElement): void => {
  const lines = all<SVGPathElement>('[data-band-string]', box);
  const strum = document.querySelector('[data-band-strum]');
  const swing = lines.map(() => 0);
  let audio: AudioContext | null = null;
  let moving = false;
  let chord = 0;
  let last: number | null = null; // where the finger was, in the height of the box

  const draw = (): void => {
    moving = true;
    let time = 0;
    animate((ms) => {
      time += ms;
      for (const [n, line] of lines.entries()) {
        swing[n] = swing[n] < 0.3 ? 0 : swing[n] * 0.997 ** ms;
        const y = Number(line.dataset.bandString);
        const bend = swing[n] * Math.sin(time / (9 - n));
        line.setAttribute('d', `M0 ${y}Q300 ${y + 2 * bend} 600 ${y}`);
      }
      moving = swing.some((one) => one > 0);
      return moving;
    });
  };
  const pluck = (n: number, fret = 0): void => {
    // Browsers let a page make a sound only after a click or a tap.
    if (audio?.state === 'running') {
      const source = audio.createBufferSource();
      const gain = audio.createGain();
      gain.gain.value = 0.22;
      source.buffer = pluckSound(audio, OPEN[n] * 2 ** (fret / 12));
      source.connect(gain).connect(audio.destination);
      source.start();
    }
    if (calm()) return;
    swing[n] = 14;
    if (!moving) draw();
  };
  const wake = async (): Promise<void> => {
    if (!audio) {
      const mine = new AudioContext();
      audio = mine;
      pageSignal().addEventListener('abort', () => void mine.close());
    }
    if (audio.state !== 'running') await audio.resume();
  };
  const at = (event: PointerEvent): number => {
    const {top, height} = box.getBoundingClientRect();
    return ((event.clientY - top) / height) * 240;
  };

  box.addEventListener('pointerdown', async (event) => {
    const y = at(event);
    last = y;
    await wake();
    const near = lines.map((line) =>
      Math.abs(Number(line.dataset.bandString) - y),
    );
    pluck(near.indexOf(Math.min(...near)));
  });
  box.addEventListener('pointermove', (event) => {
    const y = at(event);
    if (last !== null) {
      for (const [n, line] of lines.entries()) {
        const string = Number(line.dataset.bandString);
        if (string > Math.min(last, y) && string <= Math.max(last, y)) pluck(n);
      }
    }
    last = y;
  });
  for (const type of ['pointerleave', 'pointercancel'] as const) {
    box.addEventListener(type, () => {
      last = null;
    });
  }
  strum?.addEventListener('click', async () => {
    await wake();
    const frets = CHORDS[chord % CHORDS.length];
    chord += 1;
    for (const [n, fret] of frets.entries()) {
      if (fret >= 0) later(() => pluck(n, fret), n * 38);
    }
  });
};

// A song plays in the place of its record's cover, one at a time.
const initRecords = (records: HTMLElement[]): void => {
  let stop = (): void => {};
  for (const record of records) {
    const screen = record.querySelector<HTMLElement>('[data-band-screen]');
    if (!screen) continue;
    for (const link of all<HTMLAnchorElement>('[data-band-video]', record)) {
      link.addEventListener('click', (event) => {
        if (event.metaKey || event.ctrlKey || event.shiftKey) return;
        event.preventDefault();
        stop();
        const player = document.createElement('iframe');
        player.src = `https://www.youtube-nocookie.com/embed/${link.dataset.bandVideo}?autoplay=1&rel=0`;
        player.title = link.querySelector('b')?.textContent || '';
        player.allow = 'autoplay; encrypted-media; picture-in-picture';
        player.allowFullscreen = true;
        // It doesn't play for a page that won't say where it is.
        player.referrerPolicy = 'strict-origin-when-cross-origin';
        screen.append(player);
        link.classList.add('is-on');
        stop = () => {
          player.remove();
          link.classList.remove('is-on');
        };
        screen.scrollIntoView({
          behavior: calm() ? 'instant' : 'smooth',
          block: 'nearest',
        });
      });
    }
  }
};

// The old photos develop as they come in sight. A tap holds one closer, the next tap
// takes the next, and after the last one they are back on the wall.
const initPrints = (prints: HTMLElement[]): void => {
  const box = document.querySelector<HTMLDialogElement>('[data-band-close]');
  const near = box?.querySelector('button');
  if (!box || !near) return;
  let at = 0;
  const hold = (n: number): void => {
    const print = prints[n];
    if (!print) {
      box.close();
      return;
    }
    at = n;
    // A new one each time, so that it comes closer again.
    near.replaceWith(near);
    near.className = print.className;
    near.classList.remove('is-new');
    near.setAttribute('aria-label', print.getAttribute('aria-label') || '');
    near.replaceChildren(...all('img', print).map((img) => img.cloneNode()));
    if (!box.open) box.showModal();
    near.focus();
  };
  for (const [n, print] of prints.entries()) {
    print.addEventListener('click', () => hold(n));
  }
  near.addEventListener('click', () => hold(at + 1));
  box.addEventListener('click', (event) => {
    if (event.target === box) box.close();
  });
  box.addEventListener('keydown', ({key}) => {
    if (key === 'ArrowRight') hold(at + 1);
    if (key === 'ArrowLeft' && at) hold(at - 1);
  });
  box.addEventListener('close', () => prints[at].focus());

  if (calm()) return;
  const seen = new IntersectionObserver(
    (entries) => {
      for (const [n, {isIntersecting, target}] of entries.entries()) {
        if (!isIntersecting) continue;
        seen.unobserve(target);
        later(() => target.classList.remove('is-new'), 350 + 450 * n);
      }
    },
    {threshold: 0.35},
  );
  for (const print of prints) {
    print.classList.add('is-new');
    seen.observe(print);
  }
  pageSignal().addEventListener('abort', () => seen.disconnect());
};

export const initBand = (): void => {
  for (const stop of all('[data-band-stop]')) initStop(stop);
  for (const door of all('[data-band-door]')) initDoor(door);
  for (const box of all('[data-band-strings]')) initStrings(box);
  initRecords(all('[data-band-record]'));
  initPrints(all('[data-band-print]'));
};
