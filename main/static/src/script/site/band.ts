// The hidden /4/ (band.py): a bus that never takes whoever waits for it, a door,
// six guitar strings and the songs.
import {all} from '../common/dom';
import {later, pageSignal} from '../common/page';
import {animate, calm} from './my-runs';

const DRIVE_MS = 1700; // from the edge of the road to the stop, and away again
const HALT_MS = 1500;

const initStop = (stop: HTMLElement): void => {
  const bus = stop.querySelector<HTMLElement>('[data-band-bus]');
  const said = stop.querySelector<HTMLElement>('[data-band-said]');
  const wave = stop.querySelector<HTMLButtonElement>('[data-band-wave]');
  if (!bus || !said || !wave) return;
  const buses = JSON.parse(stop.dataset.buses || '[]') as string[];
  let next = 0;
  const tell = (): void => {
    said.textContent = buses[next % buses.length];
    next += 1;
  };
  wave.addEventListener('click', () => {
    if (calm()) {
      tell();
      return;
    }
    wave.disabled = true;
    bus.className = 'band-bus is-coming';
    later(() => {
      bus.className = 'band-bus is-here';
      tell();
    }, DRIVE_MS);
    later(() => {
      bus.className = 'band-bus is-leaving';
    }, DRIVE_MS + HALT_MS);
    later(
      () => {
        bus.className = 'band-bus';
        wave.disabled = false;
      },
      2 * DRIVE_MS + HALT_MS,
    );
  });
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

export const initBand = (): void => {
  for (const stop of all('[data-band-stop]')) initStop(stop);
  for (const door of all('[data-band-door]')) initDoor(door);
  for (const box of all('[data-band-strings]')) initStrings(box);
  initRecords(all('[data-band-record]'));
};
