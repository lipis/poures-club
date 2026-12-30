// The photos of a summit, large (templates/summit.html): one at a time, or all
// of them as a film that plays by itself. In the film each photo is slowly
// zoomed in, the Ken Burns effect, and they change over in a few ways. A new
// day, or a new year when they are years apart, first says its name on black.
// It ends with the faces of whoever was there, and starts over.
//
// The film of the family can go on all evening while a year ends: then the clock says how
// fast it goes, and what comes last (family-midnight.ts).
//
// The film goes from the first photo to the last, also on a page that has the
// latest first (data-latest-first). One at a time, they are in the order of the
// page.
//
// A part of the page can have a film of its own (data-album), such as the photo of everybody
// from each year. The same photo can be in the rest of the page too.
//
// One at a time, a photo can also be deleted, and an admin can make it the
// cover. The photos stay open; the page behind them catches up when they close.
// In the family the keeper goes from a photo to the big day that it is of.
//
// Everything that moves is an animation of the browser, and so is the clock
// that brings the next photo. That way pausing stops it all where it is, and
// the speed is changed in the middle of anything.
import {all} from '../common/dom';
import {refresh, visit} from '../common/nav';
import {every, pageSignal} from '../common/page';
import {askFirst} from '../common/util';
import {nightOf, TEN} from './family-midnight';

// From one photo to the next, and how long they take to change over.
const SHOT_MS = 5000;
const SWAP_MS = 1400;
// What each may be late by, where all of them have to be over in time.
const LATE_MS = 300;
const STILL_MS = 180;
// The name of a day comes in, stays, and leaves the photo that was behind it.
const CARD_IN_MS = 500;
const CARD_STAY_MS = 1300;
// One with more than so many letters stays until it is read.
const CARD_LETTERS = 24;
const LETTER_MS = 45;
const CARD_OUT_MS = 1100;
// The credits roll up the height of the screen in this, from this far down it.
const ROLL_MS = 8000;
const ROLL_FROM = 0.6;
// The wish after them stays for this, and its fireworks go off one by one.
const WISH_MS = 10000;
const BURST_MS = 2800;
const NEXT_BURST_MS = 460;
// When the year has just changed it stays longer: as long as its waltz.
const PARTY_MS = 24000;
// A card of the small ones, after it has drawn itself.
const CARD_SHOWN_MS = 4500;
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
// A firework: its rays go out from the middle, and each leaves a spark.
const BURST: Keyframe[] = [
  {strokeDasharray: '0 99', strokeDashoffset: '0', opacity: 0},
  {offset: 0.03, opacity: 1},
  {offset: 0.2, strokeDasharray: '46 99', strokeDashoffset: '-12'},
  {offset: 0.5, strokeDasharray: '0 99', strokeDashoffset: '-84', opacity: 1},
  {strokeDasharray: '0 99', strokeDashoffset: '-84', opacity: 0},
];

// Each of the last ten seconds comes down like the hammer of a clock.
const BEAT: Keyframe[] = [
  {transform: 'scale(1.7)', opacity: 0, easing: 'cubic-bezier(0.2, 0, 0, 1)'},
  {offset: 0.22, transform: 'none', opacity: 1},
  {offset: 0.8, transform: 'scale(0.97)', opacity: 1},
  {transform: 'scale(0.86)', opacity: 0},
];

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

const photos = (): HTMLAnchorElement[] =>
  all<HTMLAnchorElement>('[data-summit-photo]');

/** The part of the page with a film of its own that this is in, by its id, or ''. */
const albumOf = (element: Element): string =>
  element.closest('[data-album]')?.id ?? '';

const setIcon = (button: Element | null, name: string): void => {
  const icon = button?.querySelector('.bi');
  if (icon) icon.className = `bi bi-${name}`;
};

/** How long the name before a photo stays there. */
const stays = ({dataset}: HTMLElement): number => {
  const {card = '', cardSmall = ''} = dataset;
  const more = card.length + cardSmall.length - CARD_LETTERS;
  return CARD_STAY_MS + Math.max(0, more) * LETTER_MS;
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
  let album = '';
  const inAlbum = (link: Element): boolean => albumOf(link) === album;
  let links = photos().filter(inAlbum);
  // The one that shows, and the one that gets the next photo.
  const layers = all('.summit-shot', box);
  const caption = part('[data-viewer-when]');
  const card = part('.summit-title');
  const credits = box.querySelector<HTMLElement>('.summit-credits');
  const [name, day] = all('b, span', card);
  const play = part('[data-viewer="play"]');
  const pace = part('[data-viewer="speed"]');
  const tools = part<HTMLFormElement>('.summit-viewer-tools');
  const star = box.querySelector('[data-viewer="cover"]');
  const bin = box.querySelector<HTMLElement>('[data-viewer="delete"]');
  const flag = box.querySelector('[data-viewer="day"]');
  const signal = pageSignal();
  const quiet = box.animate(null, QUIET_MS);
  const latestFirst = box.hasAttribute('data-latest-first');
  const night = nightOf(box);
  let running: Animation[] = [];
  let clock: Animation | undefined;
  let swap: Animation | undefined;
  let at = 0;
  // The photo that shows, or the last that did: that of `at` may be on its way.
  let seen: HTMLAnchorElement | undefined;
  // Something the page behind doesn't know yet.
  let changed = false;
  let film = false;
  let paused = false;
  let speed = savedSpeed();
  // As fast as it really goes, and how many photos further the next one is: that is for the
  // clock to say on the last evening of a year.
  let tempo = speed;
  let stride = 1;
  // It is in the last ten seconds of it.
  let counting = false;
  let said = '';
  // Changes with every photo, so one that loads too late knows it.
  let turn = 0;
  let light: Promise<WakeLockSentinel | undefined> | undefined;

  /** It goes on, stops and hurries with the rest of the film. */
  const take = (animation: Animation): Animation => {
    if (film) animation.playbackRate = tempo;
    if (film && (paused || document.hidden)) animation.pause();
    running.push(animation);
    return animation;
  };

  const run = (
    element: Element,
    frames: Keyframe[] | null,
    timing: KeyframeAnimationOptions,
  ): Animation => {
    running = running.filter(({playState}) => /running|paused/.test(playState));
    return take(element.animate(frames, {fill: 'both', ...timing}));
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

  /** How long the faces of whoever was there take to roll up. */
  const rolls = (): number => {
    if (!credits || calm()) return ROLL_MS;
    const screen = box.clientHeight;
    const cast = credits.firstElementChild as HTMLElement;
    return (ROLL_MS * (screen * ROLL_FROM + cast.offsetHeight)) / screen;
  };

  /** And how long before their end what comes after them comes in, if there is anything. */
  const early = (): number =>
    night || (credits?.childElementCount ?? 0) > 1 ? CARD_IN_MS : 0;

  /** From a photo to the last of the faces, with only one in so many of the photos. */
  const takes = (from: number, by = 1): number => {
    const last = links.length - 1;
    let title = from ? said : '';
    let total = rolls() - early();
    for (
      let i = from;
      i <= last;
      i = i < last ? Math.min(i + by, last) : i + 1
    ) {
      const next = links[i].dataset.card || title;
      if (!i || next !== title) total += CARD_IN_MS + stays(links[i]);
      total += SHOT_MS + LATE_MS;
      title = next;
    }
    return total;
  };

  /** The clock has the last word on how fast it goes from here. */
  const keepTime = (): void => {
    const pace = film
      ? night?.pace((by) => takes(at, by), takes(0), links.length, speed)
      : undefined;
    tempo = pace?.rate ?? speed;
    stride = pace?.stride ?? 1;
    box.classList.toggle('is-last-round', pace?.more === 0);
  };

  /** Which one comes after the one of now. */
  const following = (): number => {
    const last = links.length - 1;
    return at < last ? Math.min(at + stride, last) : at + 1;
  };

  /** The faces roll up, or stand for less motion. */
  const roll = (faces: HTMLElement): Animation => {
    const cast = faces.firstElementChild as HTMLElement;
    const screen = box.clientHeight;
    const tall = cast.offsetHeight;
    const duration = rolls();
    clear(card);
    caption.textContent = '';
    run(faces, FADE, {duration: paused ? 0 : CARD_OUT_MS});
    if (calm()) {
      const size = Math.min(1, (screen * 0.9) / tall);
      const transform = `translateY(${(screen - tall) / 2}px) scale(${size})`;
      const stand = {transform, opacity: 1};
      const leave = {transform, opacity: 0};
      run(cast, [stand, {...stand, offset: 0.9}, leave], {duration});
    } else {
      const up = [
        {transform: `translateY(${screen * ROLL_FROM}px)`},
        {transform: 'translateY(-100%)'},
      ];
      run(cast, up, {duration});
    }
    return run(faces, null, {duration: duration - early()});
  };

  /** A wish, when there is one, among a few fireworks. */
  const wishFor = (faces: HTMLElement, duration: number): Animation => {
    const wish = faces.querySelector('.summit-wish');
    if (!wish) return run(faces, null, {duration: 0});
    run(wish, FADE, {duration: CARD_OUT_MS});
    for (const [index, firework] of all('svg', wish).entries()) {
      if (calm()) break;
      const delay = CARD_IN_MS + index * NEXT_BURST_MS;
      const timing = {delay, duration: BURST_MS, iterations: Infinity};
      for (const rays of all('path', firework)) run(rays, BURST, timing);
    }
    return run(faces, null, {duration});
  };

  /** A card of the small ones draws itself, line by line, as they drew it. */
  const deal = (one: HTMLElement): Animation => {
    const art = one.firstElementChild as HTMLElement;
    art.classList.remove('is-playing');
    // A very big one is there at once (control/family_room.py), and so are all of them for
    // less motion.
    if (!calm() && art.querySelector('g > [style]')) {
      void art.offsetWidth; // from the start
      art.classList.add('is-playing');
    }
    const lines = art.getAnimations({subtree: true}).map(take);
    const ends = lines.map(({effect}) => effect?.getComputedTiming().endTime);
    const drawn = ends.reduce<number>(
      (most, at) => Math.max(most, +(at ?? 0)),
      0,
    );
    const duration = drawn + CARD_SHOWN_MS;
    run(one, FADE, {duration: CARD_IN_MS});
    return run(one, null, {duration});
  };

  /** Whether the film is still where it was when that has ended. */
  const over = async (lasts: Animation): Promise<boolean> => {
    const mine = turn;
    clock = lasts;
    await lasts.finished.catch(() => {});
    return mine === turn;
  };

  /** Behind all that comes after the faces it is black, also when they haven't been there. */
  const skipFaces = (faces: HTMLElement, ms: number): void => {
    run(faces.firstElementChild as Element, FADE_OUT, {duration: 0});
    run(faces, FADE, {duration: ms});
  };

  /** After the faces: the wish of the holidays, and the cards of the small ones, or while a
  year is still ending how much of it is left. Then from the start. */
  const goOn = async (faces: HTMLElement, wished = WISH_MS): Promise<void> => {
    const waits = night?.waits() ?? 0;
    if (waits) {
      tempo = 1; // as the clock itself
      // For less it would only flash.
      for (const big of waits > CARD_STAY_MS * 3
        ? all('.eve-big', faces)
        : []) {
        run(big, FADE, {duration: CARD_OUT_MS});
      }
      box.classList.add('is-waiting');
      const goesOn = await over(run(faces, null, {duration: waits}));
      box.classList.remove('is-waiting');
      if (!goesOn) return;
    } else {
      if (!(await over(wishFor(faces, wished)))) return;
      const mine = turn;
      const cards = (await night?.cards()) ?? [];
      if (mine !== turn) return;
      for (const one of cards) if (!(await over(deal(one)))) return;
    }
    void show(0);
  };

  /** What comes after the last photo. */
  const end = async (faces: HTMLElement): Promise<void> => {
    if (await over(roll(faces))) await goOn(faces);
  };

  /** A photo all at once, if it is still wanted by the time that it is here. */
  const cut = async (
    link: HTMLAnchorElement | undefined,
    wanted: () => boolean,
  ): Promise<void> => {
    if (!link) return;
    const [before, layer] = layers;
    const [back, image] = all<HTMLImageElement>('img', layer);
    clear(layer);
    layer.hidden = true;
    image.src = link.href;
    back.src = link.href;
    await image.decode().catch(() => {});
    if (!image.naturalWidth || !wanted()) return;
    layer.classList.remove('is-wiped');
    fit(layer);
    layer.hidden = false;
    before.hidden = true;
    layers.reverse();
  };

  /** The year ends, whatever the film is at: ten to one by the clock, each with a photo from
  the first year to the last, and then the wish for longer. */
  const strike = async (faces: HTMLElement): Promise<void> => {
    if (!night) return;
    turn += 1;
    const mine = turn;
    clock?.cancel();
    counting = true;
    paused = false;
    tempo = 1;
    caption.textContent = '';
    clear(card);
    clear(faces);
    box.classList.remove('is-last-round');
    box.classList.add('is-counting');
    follow();
    night.sound();
    const number = part('.eve-count b');
    const last = links.length - 1;
    for (let n = night.count(); n > 0; n = night.count()) {
      number.textContent = String(n);
      run(number, BEAT, {duration: 1000});
      const link = links[Math.round(((TEN - n) * last) / (TEN - 1))];
      void cut(link, () => mine === turn && night.count() === n);
      await night.until(n - 1);
      if (mine !== turn) return;
    }
    counting = false;
    night.isOver();
    box.classList.remove('is-counting');
    skipFaces(faces, 0);
    await goOn(faces, PARTY_MS);
  };

  const count = (): void => {
    box.classList.toggle('is-single', links.length < 2);
  };

  /** What they can do with the photo that shows. It may not be theirs. */
  const showTools = (): void => {
    const full = Boolean(seen?.matches('.is-cover'));
    star?.setAttribute('aria-pressed', String(full));
    setIcon(star, full ? 'star-fill' : 'star');
    bin?.toggleAttribute('hidden', Boolean(seen?.matches('.is-others')));
    // Of an old print nobody knows the day.
    flag?.toggleAttribute('hidden', !seen?.dataset.bigDay);
    setIcon(flag, seen?.closest('.family-day') ? 'star-fill' : 'star');
  };

  /** By hand it goes straight to the photo, without the name of its day. */
  const show = async (index: number, byHand = false): Promise<void> => {
    turn += 1;
    const mine = turn;
    clock?.cancel();
    // Somebody is faster than the change to this one.
    if (/running|paused/.test(swap?.playState || '')) swap?.finish();
    const next = (): void => {
      if (mine === turn) void show(following());
    };
    // In the film the credits come after the last one.
    const places = links.length + (film && credits ? 1 : 0);
    at = (index + places) % places;
    keepTime();
    if (credits && at === links.length) {
      void end(credits);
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
    seen = link;
    showTools();
    // Closing it leaves them there, not where they started.
    if (!film) link.scrollIntoView({block: 'nearest'});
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

    const wait = named ? stays(link) : 0;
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
    new Image().src = links[following() % links.length].href;
  };

  const step = (by: number): void => {
    if (counting) return;
    // On the name of a day, what comes next is the photo behind it.
    const covered = Number(getComputedStyle(card).opacity) > 0.5;
    void show(covered && by > 0 ? at : at + by, true);
  };

  /** The page behind the photos shows what changed, once they are closed.
  Photos that are coming in do the same when they are done. */
  const catchUp = async (): Promise<void> => {
    const free = (): boolean =>
      !box.open && !document.querySelector('.google-photos.is-busy');
    if (!changed || signal.aborted || !free()) return;
    // The top of the page is taller with a cover: the photo they were at
    // doesn't move.
    const place = (): number | undefined =>
      photos()
        .find((link) => inAlbum(link) && link.href === seen?.href)
        ?.getBoundingClientRect().top;
    let before: number | undefined;
    await refresh(false, () => {
      before = place();
      return free();
    });
    const after = place();
    if (before !== undefined && after !== undefined) {
      window.scrollBy(0, after - before);
    }
  };

  /** Saves a change to a photo, at an address that starts like its own. */
  const save = async (
    link: HTMLAnchorElement,
    what: 'cover' | 'delete',
    value = '',
  ): Promise<boolean> => {
    const body = new FormData(tools);
    body.set(what, value);
    tools.classList.add('is-busy');
    let done = false;
    try {
      const url = new URL(`${what}/`, link.href);
      const {status} = await fetch(url, {body, method: 'POST'});
      // Not found: somebody else deleted it first.
      done = status === 204 || (what === 'delete' && status === 404);
    } catch {
      // No signal.
    }
    tools.classList.remove('is-busy');
    if (!film) {
      const text = done ? seen?.dataset.summitPhoto : tools.dataset.failed;
      caption.textContent = text || '';
    }
    changed ||= done;
    void catchUp();
    return done;
  };

  const setCover = async (link: HTMLAnchorElement): Promise<void> => {
    const on = !link.matches('.is-cover');
    if (!(await save(link, 'cover', on ? '1' : ''))) return;
    for (const one of photos()) {
      one.classList.toggle('is-cover', on && one.href === link.href);
    }
    showTools();
  };

  const drop = async (link: HTMLAnchorElement): Promise<void> => {
    // The next one may be on its way: it must not come while we ask.
    turn += 1;
    at = links.indexOf(link);
    const {message = '', yes} = bin?.dataset ?? {};
    if (!(await askFirst(message, yes, true))) return;
    if (!(await save(link, 'delete'))) return;
    const index = links.indexOf(link);
    links.splice(index, 1);
    for (const one of photos()) if (one.href === link.href) one.remove();
    count();
    // It is gone, although it shows until the next one is here.
    if (seen === link) seen = undefined;
    if (!links.length) box.close();
    else if (index < at) at -= 1;
    else if (index === at) void show(Math.min(at, links.length - 1));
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
    setIcon(play, plays ? 'pause-fill' : 'play-fill');
    play.setAttribute(
      'aria-label',
      (plays ? play.dataset.pause : play.dataset.play) || '',
    );
    wake();
    keepLight();
  };

  /** From the first photo of the page it is all of it, from any other what
  comes after that one. */
  const start = (index: number, isRehearsal = false): void => {
    night?.begin(isRehearsal);
    film = true;
    paused = false;
    if (latestFirst) links.reverse();
    const from = latestFirst && index ? links.length - 1 - index : index;
    said = links[from]?.dataset.card || '';
    follow();
    // With hardly anything left of the year there is only time for the clock.
    if (credits && night?.isClose()) {
      turn += 1;
      at = links.length;
      skipFaces(credits, CARD_OUT_MS);
      void goOn(credits);
    } else {
      void show(from);
    }
  };

  const toggle = (): void => {
    if (!film) {
      start(at);
      return;
    }
    if (counting) return;
    paused = !paused;
    follow();
  };

  const setSpeed = (value: number): void => {
    speed = value;
    pace.textContent = value === 0.5 ? '½×' : `${value}×`;
    pace.setAttribute('aria-label', `${pace.title} ${pace.textContent}`);
    tempo = value;
    if (film) for (const one of running) one.updatePlaybackRate(value);
  };

  const stop = (): void => {
    turn += 1;
    if (film && latestFirst) links.reverse();
    film = false;
    paused = false;
    counting = false;
    running = [];
    clear(box);
    for (const layer of layers) layer.hidden = true;
    box.classList.remove('is-counting', 'is-last-round');
    night?.stop();
    follow();
  };

  /** With the photos of the part of the page that this is in. */
  const open = (from: Element): void => {
    album = albumOf(from);
    links = photos().filter(inAlbum);
    count();
    seen = undefined;
    showTools();
    box.showModal();
  };

  for (const link of photos()) {
    link.addEventListener('click', (event) => {
      if (event.metaKey || event.ctrlKey || event.shiftKey) return;
      event.preventDefault();
      open(link);
      void show(links.indexOf(link));
    });
  }
  for (const button of all('[data-summit-play]')) {
    button.addEventListener('click', () => {
      open(button);
      start(0, button.dataset.summitPlay === 'rehearsal');
    });
  }
  if (night && credits) {
    every(() => {
      night.show(film && !counting);
      if (film && !counting && night.isDue()) void strike(credits);
    }, 100);
  }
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
    } else if (what === 'day') {
      box.close();
      void visit(seen?.dataset.bigDay ?? '');
    } else if (tools.contains(button)) {
      // Not before there is a photo, or while the last tap is being saved.
      if (seen && !tools.matches('.is-busy')) {
        void (what === 'cover' ? setCover(seen) : drop(seen));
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
  box.addEventListener('close', () => {
    stop();
    void catchUp();
  });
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
