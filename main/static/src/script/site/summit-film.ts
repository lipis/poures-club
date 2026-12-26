// The photos of a summit, large (templates/summit.html): one at a time, or all
// of them as a film that plays by itself. In the film each photo is slowly
// zoomed in, the Ken Burns effect, and they change over in a few ways. A new
// day, or a new year when they are years apart, first says its name on black.
// It ends with the faces of whoever was there, and starts over.
//
// Everything that moves is an animation of the browser, and so is the clock
// that brings the next photo. That way pausing stops it all where it is, and
// the speed is changed in the middle of anything.
import {all} from '../common/dom';
import {pageSignal} from '../common/page';

// From one photo to the next, and how long they take to change over.
const SHOT_MS = 5000;
const SWAP_MS = 1400;
const STILL_MS = 180;
// The name of a day comes in, stays, and leaves the photo that was behind it.
const CARD_IN_MS = 500;
const CARD_STAY_MS = 1300;
const CARD_OUT_MS = 1100;
// The credits roll up the height of the screen in this, from this far down it.
const ROLL_MS = 8000;
const ROLL_FROM = 0.6;
// How far each is zoomed in, and to where, in turn: faces are rarely low.
const CLOSER = 1.18;
const TOWARDS = ['34% 36%', '66% 34%', '50% 30%', '38% 56%', '62% 54%'];
// It fills the screen while this much of it still shows.
const FILLS = 0.72;
const SPEEDS = [1, 2, 0.5];
const SPEED_KEY = 'summit-speed';
// The buttons leave the picture alone after this.
const QUIET_MS = 2600;

const SMOOTH = 'cubic-bezier(0.4, 0, 0.2, 1)';
const FADE: Keyframe[] = [{opacity: 0}, {opacity: 1}];
const FADE_OUT: Keyframe[] = [{opacity: 1}, {opacity: 0}];
// Wiped in from the side: .is-wiped has the soft edge that moves. The second
// name is for the phones that are a few years behind.
const WIPE: Keyframe[] = [
  {maskPosition: '100% 0', webkitMaskPosition: '100% 0'},
  {maskPosition: '0% 0', webkitMaskPosition: '0% 0'},
];
// Straight through the old one, the only time that it's the old one on top.
const THROUGH: Keyframe[] = [
  {transform: 'none', opacity: 1},
  {transform: 'scale(1.7)', opacity: 0},
];
// It opens like a window.
const WINDOW: Keyframe[] = [
  {clipPath: 'inset(16% 16% round 40px)', opacity: 0},
  {offset: 0.4, opacity: 1},
  {clipPath: 'inset(0% 0% round 0px)', opacity: 1},
];
const SWAPS = [FADE, WIPE, THROUGH, WINDOW];

const calm = (): boolean =>
  window.matchMedia('(prefers-reduced-motion: reduce)').matches;

const savedSpeed = (): number => {
  try {
    const speed = Number(localStorage.getItem(SPEED_KEY));
    return SPEEDS.includes(speed) ? speed : SPEEDS[0];
  } catch {
    return SPEEDS[0];
  }
};

/** Takes back every animation of a part of the film. */
const clear = (element: Element): void => {
  for (const animation of element.getAnimations({subtree: true})) {
    animation.cancel();
  }
};

export const initViewer = (box: HTMLDialogElement): void => {
  const part = <T extends HTMLElement>(selector: string): T =>
    box.querySelector<T>(selector) as T;
  const links = all<HTMLAnchorElement>('[data-summit-photo]');
  // The one that shows, and the one that gets the next photo.
  const layers = all('.summit-shot', box);
  const caption = part('[data-viewer-when]');
  const card = part('.summit-title');
  const credits = box.querySelector<HTMLElement>('.summit-credits');
  const [name, day] = all('b, span', card);
  const play = part('[data-viewer="play"]');
  const pace = part('[data-viewer="speed"]');
  const quiet = box.animate(null, QUIET_MS);
  let running: Animation[] = [];
  let clock: Animation | undefined;
  let swap: Animation | undefined;
  let at = 0;
  let film = false;
  let paused = false;
  let speed = savedSpeed();
  let said = '';
  // Changes with every photo, so one that loads too late knows it.
  let turn = 0;
  let light: Promise<WakeLockSentinel | undefined> | undefined;

  const run = (
    element: Element,
    frames: Keyframe[] | null,
    timing: KeyframeAnimationOptions,
  ): Animation => {
    const animation = element.animate(frames, {fill: 'both', ...timing});
    if (film) animation.playbackRate = speed;
    if (film && (paused || document.hidden)) animation.pause();
    running = running.filter(({playState}) => /running|paused/.test(playState));
    running.push(animation);
    return animation;
  };

  const fit = (layer: HTMLElement): void => {
    const image = layer.querySelector<HTMLImageElement>('img:last-child');
    if (!image?.naturalWidth || !box.clientHeight) return;
    const shape =
      image.naturalWidth /
      image.naturalHeight /
      (box.clientWidth / box.clientHeight);
    const fills = Math.min(shape, 1 / shape) >= FILLS;
    layer.classList.toggle('is-filled', film && fills);
    layer.classList.toggle('is-whole', film && !fills);
  };

  /** The faces of whoever was there roll up, or stand for less motion. Gives
  back a clock of its own: the roll stays where it ended. */
  const roll = (faces: HTMLElement): Animation => {
    const cast = faces.firstElementChild as HTMLElement;
    const screen = box.clientHeight;
    const tall = cast.offsetHeight;
    clear(card);
    caption.textContent = '';
    run(faces, FADE, {duration: paused ? 0 : CARD_OUT_MS});
    let duration = ROLL_MS;
    if (calm()) {
      const size = Math.min(1, (screen * 0.9) / tall);
      const transform = `translateY(${(screen - tall) / 2}px) scale(${size})`;
      const stand = {transform, opacity: 1};
      const leave = {transform, opacity: 0};
      run(cast, [stand, {...stand, offset: 0.9}, leave], {duration});
    } else {
      const from = screen * ROLL_FROM;
      duration *= (from + tall) / screen;
      const up = [
        {transform: `translateY(${from}px)`},
        {transform: 'translateY(-100%)'},
      ];
      run(cast, up, {duration});
    }
    return run(faces, null, {duration});
  };

  /** By hand it goes straight to the photo, without the name of its day. */
  const show = async (index: number, byHand = false): Promise<void> => {
    turn += 1;
    const mine = turn;
    clock?.cancel();
    // Somebody is faster than the change to this one.
    if (/running|paused/.test(swap?.playState || '')) swap?.finish();
    const next = (): void => {
      if (mine === turn) void show(at + 1);
    };
    // In the film the credits come after the last one.
    const places = links.length + (film && credits ? 1 : 0);
    at = (index + places) % places;
    if (credits && at === links.length) {
      clock = roll(credits);
      clock.onfinish = next;
      return;
    }
    const link = links[at];
    const [before, layer] = layers;
    const [back, image] = all<HTMLImageElement>('img', layer);
    clear(layer);
    layer.hidden = true;
    image.src = link.href;
    image.alt = link.querySelector('img')?.alt || '';
    back.src = link.href;

    const title = link.dataset.card || '';
    const small = link.dataset.cardSmall || '';
    const opening = at === 0;
    const named = film && !byHand && (opening || (!!title && title !== said));
    said = title || said;
    let ready: Promise<unknown> = image.decode();
    if (named) {
      clear(card);
      caption.textContent = '';
      name.textContent = (opening && card.dataset.name) || title;
      day.textContent = opening
        ? [title, small].filter(Boolean).join(' · ')
        : small;
      const comes = run(card, FADE, {duration: CARD_IN_MS});
      if (!calm()) {
        const up = [{transform: 'translateY(16px)'}, {transform: 'none'}];
        run(name, up, {duration: CARD_IN_MS * 2, easing: SMOOTH});
      }
      ready = Promise.allSettled([ready, comes.finished]);
    }
    await ready.catch(() => {});
    if (mine !== turn || !box.open) return;

    const tell = (): void => {
      caption.textContent = link.dataset.summitPhoto || '';
    };
    // It didn't come, or somebody just deleted it: on to the one after.
    if (film && !image.naturalWidth) {
      if (named) run(card, FADE_OUT, {duration: CARD_OUT_MS});
      clock = run(box, null, {duration: SHOT_MS});
      clock.onfinish = next;
      return;
    }

    fit(layer);
    layer.hidden = false;
    layers.reverse();
    const swapped = (): void => {
      layer.classList.remove('is-wiped');
      // Unless it is already on its way back with another photo.
      if (layers[1] === before) before.hidden = true;
    };
    const covers = [card, credits].filter((one) => one?.getAnimations().length);
    if (named || paused || covers.length) {
      // Behind the name of a day, or the credits, nobody sees them change.
      if (!named) clear(card);
      if (credits) clear(credits);
      swapped();
    } else {
      const frames = film && !calm() ? SWAPS[at % SWAPS.length] : FADE;
      const through = frames === THROUGH;
      layer.classList.toggle('is-wiped', frames === WIPE);
      layer.style.zIndex = through ? '0' : '1';
      before.style.zIndex = through ? '1' : '0';
      if (!film) run(before, FADE_OUT, {duration: STILL_MS});
      swap = run(through ? before : layer, frames, {
        duration: film ? SWAP_MS : STILL_MS,
        easing: SMOOTH,
      });
      swap.onfinish = swapped;
    }

    const wait = named ? CARD_STAY_MS : 0;
    if (named) {
      const leaves = run(card, FADE_OUT, {delay: wait, duration: CARD_OUT_MS});
      leaves.onfinish = () => {
        clear(card);
        tell();
      };
    } else {
      tell();
    }
    if (film) {
      image.style.transformOrigin = TOWARDS[at % TOWARDS.length];
      if (!calm()) {
        run(image, [{transform: 'none'}, {transform: `scale(${CLOSER})`}], {
          delay: wait,
          duration: SHOT_MS + SWAP_MS,
        });
      }
      clock = run(layer, null, {duration: wait + SHOT_MS});
      clock.onfinish = next;
    }
    // The one after is here by the time it is needed.
    new Image().src = links[(at + 1) % links.length].href;
  };

  const step = (by: number): void => {
    // On the name of a day, what comes next is the photo behind it.
    const covered = Number(getComputedStyle(card).opacity) > 0.5;
    void show(covered && by > 0 ? at : at + by, true);
  };

  /** The screen of a phone stays on while the film plays. */
  const keepLight = (): void => {
    if (film && !paused && !document.hidden) {
      // Not every browser has it, and a low battery says no.
      light ??= navigator.wakeLock?.request('screen').catch(() => undefined);
      return;
    }
    void light?.then((lock) => lock?.release());
    light = undefined;
  };

  const wake = (): void => {
    box.classList.remove('is-quiet');
    quiet.cancel();
    if (film && !paused) quiet.play();
  };

  /** Everything goes on or stops, by what the film is doing now. */
  const follow = (): void => {
    const stop = paused || document.hidden;
    for (const animation of running) {
      if (stop && animation.playState === 'running') animation.pause();
      if (!stop && animation.playState === 'paused') animation.play();
    }
    const plays = film && !paused;
    box.classList.toggle('is-film', film);
    play.querySelector('.bi')?.classList.toggle('bi-pause-fill', plays);
    play.querySelector('.bi')?.classList.toggle('bi-play-fill', !plays);
    play.setAttribute(
      'aria-label',
      (plays ? play.dataset.pause : play.dataset.play) || '',
    );
    wake();
    keepLight();
  };

  const start = (index: number): void => {
    film = true;
    paused = false;
    said = links[index].dataset.card || '';
    follow();
    void show(index);
  };

  const toggle = (): void => {
    if (!film) {
      start(at);
      return;
    }
    paused = !paused;
    follow();
  };

  const setSpeed = (value: number): void => {
    speed = value;
    pace.textContent = value === 0.5 ? '½×' : `${value}×`;
    pace.setAttribute('aria-label', `${pace.title} ${pace.textContent}`);
    if (film) for (const one of running) one.updatePlaybackRate(value);
  };

  const stop = (): void => {
    turn += 1;
    film = false;
    paused = false;
    running = [];
    clear(box);
    for (const layer of layers) layer.hidden = true;
    follow();
  };

  links.forEach((link, index) => {
    link.addEventListener('click', (event) => {
      if (event.metaKey || event.ctrlKey || event.shiftKey) return;
      event.preventDefault();
      box.showModal();
      void show(index);
    });
  });
  for (const button of all('[data-summit-play]')) {
    button.addEventListener('click', () => {
      box.showModal();
      start(0);
    });
  }
  box.classList.toggle('is-single', links.length < 2);
  box.addEventListener('click', (event) => {
    const button = (event.target as Element).closest<HTMLElement>(
      '[data-viewer]',
    );
    const what = button?.dataset.viewer || '';
    if (Number(what)) step(Number(what));
    else if (what === 'play') toggle();
    else if (what === 'speed') {
      setSpeed(SPEEDS[(SPEEDS.indexOf(speed) + 1) % SPEEDS.length]);
      try {
        localStorage.setItem(SPEED_KEY, String(speed));
      } catch {
        // Private browsing: it is only for now.
      }
    } else if (button) box.close();
    // On the picture: the film stops and goes on, once its buttons are there.
    else if (film && !box.classList.contains('is-quiet')) toggle();
    else if (!film && event.target === box) box.close();
    wake();
  });
  box.addEventListener('pointermove', (event) => {
    // Browsers also say so when only what is under the mouse changed.
    if (event.pointerType === 'mouse' && (event.movementX || event.movementY)) {
      wake();
    }
  });
  box.addEventListener('keydown', (event) => {
    wake();
    if (event.key === 'ArrowLeft') step(-1);
    if (event.key === 'ArrowRight') step(1);
  });
  box.addEventListener('close', stop);
  const signal = pageSignal();
  signal.addEventListener('abort', stop);
  document.addEventListener(
    'visibilitychange',
    () => {
      if (film) follow();
    },
    {signal},
  );
  window.addEventListener('resize', () => layers.forEach(fit), {signal});
  quiet.cancel();
  quiet.onfinish = () => box.classList.add('is-quiet');
  setSpeed(speed);
};
