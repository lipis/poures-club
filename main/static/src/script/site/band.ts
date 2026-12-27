// The hidden page of band.py: the music, the bus that never takes whoever waits for it,
// the doors, the songs, and the old photos inside the bus.
//
// The game nobody tells you about: while the bus stands there with its door open, a tap
// on whoever waits helps them on, and the page inside the bus opens.
import {all} from '../common/dom';
import {visit} from '../common/nav';
import {later, pageSignal} from '../common/page';
import {calm} from './my-runs';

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

const playerOf = (
  video: string,
  title: string,
  more: string,
): HTMLIFrameElement => {
  const player = document.createElement('iframe');
  player.src = `https://www.youtube-nocookie.com/embed/${video}?playsinline=1&rel=0&${more}`;
  player.title = title;
  player.allow = 'autoplay; encrypted-media; picture-in-picture';
  player.allowFullscreen = true;
  // It doesn't play for a page that won't say where it is.
  player.referrerPolicy = 'strict-origin-when-cross-origin';
  return player;
};

// There is one sound at a time: whatever starts stops the one before.
type Sound = {stop: () => void};

// The switch at the top: one song, over and over until it is off. While it plays the
// switch stays in sight, wherever on the page they are.
const initMusic = (hero: HTMLElement, sound: Sound): void => {
  const button = hero.querySelector<HTMLElement>('[data-band-music]');
  const corner = hero.querySelector<HTMLElement>('[data-band-corner]');
  const screen = hero.querySelector<HTMLElement>('[data-band-screen]');
  if (!button || !corner || !screen) return;
  const {bandMusic: video = ''} = button.dataset;
  const title = button.querySelector('b')?.textContent || '';
  // In Safari a tap starts only a player that is there already, so there it waits
  // behind the photo. Everywhere else nothing of it comes before the tap.
  const early = navigator.vendor.startsWith('Apple');
  let on = false;

  const play = (): void => {
    const player = screen.querySelector('iframe');
    const order = {event: 'command', func: 'playVideo', args: []};
    player?.contentWindow?.postMessage(JSON.stringify(order), '*');
  };
  const load = (): void => {
    const player = playerOf(
      video,
      title,
      `enablejsapi=1&loop=1&playlist=${video}&autoplay=${Number(on)}`,
    );
    player.addEventListener('load', () => {
      if (on) play();
    });
    screen.replaceChildren(player);
  };
  const turn = (to: boolean): void => {
    on = to;
    button.setAttribute('aria-checked', String(on));
    hero.classList.toggle('is-loud', on);
    if (!on) {
      sound.stop = () => {};
      screen.replaceChildren();
      if (early) load();
      return;
    }
    sound.stop();
    sound.stop = () => turn(false);
    if (screen.firstChild) play();
    else load();
    screen.scrollIntoView({
      behavior: calm() ? 'instant' : 'smooth',
      block: 'nearest',
    });
  };

  button.addEventListener('click', () => turn(!on));
  if (early) load();
  const seen = new IntersectionObserver((entries) => {
    // After a quick scroll there are more than one, and the last is how it is now.
    corner.classList.toggle('is-away', !entries.at(-1)?.isIntersecting);
  });
  seen.observe(corner);
  pageSignal().addEventListener('abort', () => seen.disconnect());
};

// A song plays in the place of its record's cover.
const initRecords = (records: HTMLElement[], sound: Sound): void => {
  for (const record of records) {
    const screen = record.querySelector<HTMLElement>('[data-band-screen]');
    if (!screen) continue;
    for (const link of all<HTMLAnchorElement>('[data-band-video]', record)) {
      link.addEventListener('click', (event) => {
        if (event.metaKey || event.ctrlKey || event.shiftKey) return;
        event.preventDefault();
        sound.stop();
        const player = playerOf(
          link.dataset.bandVideo || '',
          link.querySelector('b')?.textContent || '',
          'autoplay=1',
        );
        screen.append(player);
        link.classList.add('is-on');
        sound.stop = () => {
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
  const sound: Sound = {stop: () => {}};
  for (const hero of all('[data-band-hero]')) initMusic(hero, sound);
  initRecords(all('[data-band-record]'), sound);
  initPrints(all('[data-band-print]'));
};
