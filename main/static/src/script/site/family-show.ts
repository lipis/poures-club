// The show of the theatre (family_show.html): the acts of the play, one inside the other. A
// tap anywhere is the next line. After the last line of an act there is a key to find, and
// then it goes in through the door, all the way, until the next act is the whole screen. From
// the last one it goes out again through all of them.
//
// An act that waits is behind the one before it and as small as its door, and that one has a
// hole there. So there is nothing to change when the show goes in: the two of them grow
// together around one point, which is what a camera sees when it goes forward.
//
// Nothing here is kept: whoever opens it again starts from the curtain.
import {all} from '../common/dom';
import {later, pageSignal} from '../common/page';
import {fly, middle} from './family-toys';
import type {Heard} from './film';
import {speaker} from './film-sound';
import {calm} from './my-runs';
import {creak, howl, organ, TOCCATA, together} from './spooky-sound';
import {
  babble,
  bells,
  boing,
  claps,
  drumRoll,
  MUSIC,
  thunder,
  unlock,
  whoosh,
} from './stage-sound';

type Line = [who: string, what: string];
/** Something as big as the screen, moved and then made so many times its size. */
type Place = {x: number; y: number; times: number};

const GUEST = 'guest';
const DANCE = 'dance';

const IN_MS = 1900;
const OUT_MS = 1300;
const HOME_MS = 720; // each act, on the way home
const FRAMES = 26;
const BELLS_MS = 2300;
const CURTAIN_MS = 1700;
const STILL_MS = 3500; // nobody has touched anything
const DEEP = 3; // acts that can be seen at once
const WHOLE: Place = {x: 0, y: 0, times: 1};
const FLOWERS = ['🌹', '🌷', '💐', '🌸', '🌻'];

const PADS: Record<string, Heard> = {
  thunder,
  creak,
  drum: drumRoll,
  organ: organ(TOCCATA, 0.13),
  howl,
  claps,
};

/** What is in a place that is itself in a place. */
const inside = (outer: Place, inner: Place): Place => ({
  x: outer.x + outer.times * inner.x,
  y: outer.y + outer.times * inner.y,
  times: outer.times * inner.times,
});

const css = ({x, y, times}: Place): string =>
  `translate(${x.toFixed(2)}px, ${y.toFixed(2)}px) scale(${times.toFixed(5)})`;

const softly = (share: number): number =>
  share < 0.5 ? 4 * share ** 3 : 1 - (2 - 2 * share) ** 3 / 2;

export const initFamilyShow = (): void => {
  // By its class: at half-time the broadcast of a live match has a data-show too.
  const found = document.querySelector<HTMLElement>('.family-show');
  if (!found) return;
  const show = found;
  const signal = pageSignal(); // of this page, also after it has been left
  const pick = <T extends Element = HTMLElement>(selector: string): T =>
    show.querySelector<T>(selector) as T;
  const curtain = pick('.show-curtain');
  const said = pick('.show-said');
  const hint = pick('.show-hint');
  const key = pick<HTMLButtonElement>('.show-key');
  const tossed = pick('.show-tossed');
  const hear = speaker();
  const acts = all('.show-act', show).map((act) => ({
    act,
    set: act.querySelector<HTMLElement>('.act-set') as HTMLElement,
    lines: JSON.parse(act.dataset.lines || '[]') as Line[],
    door: (act.dataset.door || '').split(' ').filter(Boolean).map(Number),
    hides: (act.dataset.hides || '').split('|').map((one) => one.split(' ')),
    cast: new Map(
      all<HTMLButtonElement>('[data-who]', act).map((one) => [
        one.dataset.who || '',
        one,
      ]),
    ),
    next: WHOLE, // where the next one is in it
  }));
  const last = acts.length - 1;

  let isPeople = false; // they play it themselves, and this is only the scenery
  let on = 0; // the act
  let line = -1; // of it. The key is after the last one, and in the last act the bow
  let busy = true;
  let hush = (): void => {}; // what stops the music
  let danceId = 0;
  let stillId = 0;
  let light: Promise<WakeLockSentinel | null> | undefined;

  // How big everything is ------------------------------------------------------------------
  const measure = (): void => {
    const {clientWidth: wide, clientHeight: tall} = show;
    const isTall = wide / tall < 0.8;
    const u = isTall
      ? Math.min(wide / 600, tall / 1150)
      : // As big as it takes for the drawings to reach both ends of the screen.
        Math.max(Math.min(wide / 909, tall / 742), wide / 1490);
    const floor = tall * (isTall ? 0.58 : 0.62);
    const feet = tall * (isTall ? 0.83 : 0.9);
    const many = acts[0].cast.size;
    let doll = u * 220 * (isTall ? 0.85 : 0.9);
    let apart = u * 200;
    const room = wide - 20;
    // On a narrow screen they stand closer, and when that isn't enough they get smaller.
    if (apart * (many - 1) + doll > room) {
      doll = Math.min(doll, room / (0.74 * (many - 1) + 1));
      apart = (room - doll) / Math.max(many - 1, 1);
    }
    const sizes = {
      '--u': `${u}px`,
      '--floor': `${floor}px`,
      '--feet': `${feet}px`,
      '--doll': `${doll}px`,
      '--apart': `${apart}px`,
      '--middle': String((many - 1) / 2),
      '--said': `${isTall ? Math.min(Math.max(wide / 19, 18), 30) : Math.min(Math.max(wide / 48, 18), 42)}px`,
      '--over': `${tall - feet + doll * 1.5 + 8}px`,
    };
    for (const [name, value] of Object.entries(sizes)) {
      show.style.setProperty(name, value);
    }
    show.classList.toggle('is-tall', isTall);
    for (const one of acts) {
      if (!one.door.length) continue;
      const [x, y, w, h, r] = one.door;
      for (const [n, name] of ['--x', '--y', '--w', '--h', '--r'].entries()) {
        one.act.style.setProperty(name, String(one.door[n]));
      }
      const [left, top] = [wide / 2 + x * u, floor + y * u];
      const [doorWide, doorTall, round] = [w * u, h * u, r * u];
      const [right, bottom] = [left + doorWide, top + doorTall];
      const arc = `A${round} ${round} 0 0 1`;
      // All of the wall and of the floor, also what there is of them outside the screen.
      const [more, higher] = [wide * 0.3, tall * 0.3];
      one.set.style.setProperty(
        '--hole',
        `path(evenodd, "M${-more} ${-higher}H${wide + more}V${tall + higher}H${-more}ZM${left + round} ${top}H${right - round}${arc} ${right} ${top + round}V${bottom - round}${arc} ${right - round} ${bottom}H${left + round}${arc} ${left} ${bottom - round}V${top + round}${arc} ${left + round} ${top}Z")`,
      );
      // All of the door is covered, and what is too much is behind the wall. On a tall
      // screen that is a lot, and what has to be seen is whoever stands there.
      const times = Math.max(doorWide / wide, doorTall / tall);
      const lowest = bottom - times * tall;
      const seen = bottom - times * (isPeople ? floor : feet + tall * 0.05);
      one.next = {
        x: left + doorWide / 2 - (times * wide) / 2,
        y: Math.min(Math.max(seen, lowest), top),
        times,
      };
    }
  };

  /** Where each of the acts is seen from that one, the first of them all of the screen. */
  const placesFrom = (first: number): Map<number, Place> => {
    const places = new Map<number, Place>();
    let place = WHOLE;
    for (let n = first; n < Math.min(first + DEEP, acts.length); n++) {
      places.set(n, place);
      place = inside(place, acts[n].next);
    }
    return places;
  };

  const settle = (): void => {
    const places = placesFrom(on);
    for (const [n, {act}] of acts.entries()) {
      const place = places.get(n);
      act.classList.toggle('is-near', Boolean(place));
      act.classList.toggle('is-far', n > on + 1);
      act.inert = n !== on || !curtain.classList.contains('is-open');
      act.style.transform = place && n !== on ? css(place) : '';
    }
  };

  /** Through the door of an act, or back out of it. */
  const travel = async (into: number, ms: number): Promise<void> => {
    const isOut = into < on;
    const outer = Math.min(on, into);
    const {x, y, times} = acts[outer].next;
    // The one point that stays where it is.
    const fixed = [x / (1 - times), y / (1 - times)];
    const places = placesFrom(outer);
    if (places.size < DEEP && acts[outer + 2]) return;
    show.classList.add('is-going');
    busy = true;
    if (calm()) {
      on = into;
      settle();
      show.classList.remove('is-going');
      busy = false;
      return;
    }
    const goes: Promise<unknown>[] = [];
    for (const [n, place] of places) {
      const {act} = acts[n];
      act.classList.add('is-near');
      const frames = Array.from({length: FRAMES + 1}, (_, frame) => {
        const share = frame / FRAMES;
        const eased = softly(isOut ? 1 - share : share);
        const big = times ** -eased;
        return {
          transform: css({
            x: fixed[0] + big * (place.x - fixed[0]),
            y: fixed[1] + big * (place.y - fixed[1]),
            times: big * place.times,
          }),
          // The wall of the first has gone by when its door is as big as the screen.
          opacity: n === outer ? Math.min((1 - eased) * 7, 1) : 1,
        };
      });
      goes.push(
        act
          .animate(frames, {duration: ms, fill: 'both'})
          .finished.catch(() => {}),
      );
    }
    await Promise.all(goes);
    if (signal.aborted) return;
    on = into;
    settle();
    for (const {act} of acts) {
      for (const one of act.getAnimations()) {
        if (!(one instanceof CSSAnimation)) one.cancel();
      }
    }
    show.classList.remove('is-going');
    busy = false;
  };

  // What is said and danced ----------------------------------------------------------------
  const quiet = (): void => {
    hush();
    hush = () => {};
    window.clearTimeout(danceId);
    show.classList.remove('is-dancing', 'is-bow');
    tossed.replaceChildren();
    for (const dance of Object.keys(MUSIC)) {
      show.classList.remove(`is-${dance}`);
    }
    said.hidden = true;
    hint.hidden = true;
    key.hidden = true;
    for (const {act} of acts) act.classList.remove('is-open');
    for (const one of all('.is-saying', show))
      one.classList.remove('is-saying');
  };

  const restart = (element: HTMLElement, name: string, ms: number): void => {
    element.classList.remove(name);
    void element.offsetWidth; // so that it starts over
    element.classList.add(name);
    later(() => element.classList.remove(name), ms);
  };

  const dance = (which: string): void => {
    const [ms, heard] = MUSIC[which];
    hush = hear([0, heard]);
    show.classList.add('is-dancing', `is-${which}`);
    danceId = later(() => {
      show.classList.remove('is-dancing', `is-${which}`);
    }, ms);
  };

  /** Over the head of whoever says it. */
  const say = (who: string, what: string): void => {
    const {cast} = acts[on];
    const theirs = cast.get(who);
    const ids = [...cast.keys()];
    said.textContent = what;
    said.classList.toggle('is-all', !theirs);
    said.hidden = false;
    const screen = show.clientWidth;
    const big = Number.parseFloat(getComputedStyle(said).fontSize);
    const {paddingLeft, paddingRight} = getComputedStyle(said);
    // It isn't as big as it is while it pops up.
    said.classList.remove('is-new');
    said.style.setProperty('--left', '0px');
    said.style.setProperty('--wide', `${Math.min(screen - 24, big * 21)}px`);
    // A box of words with two lines is as wide as it can be: this is how wide they are.
    const words = document.createRange();
    words.selectNodeContents(said);
    const wide = Math.ceil(
      Math.max(...[...words.getClientRects()].map((one) => one.width)) +
        Number.parseFloat(paddingLeft) +
        Number.parseFloat(paddingRight) +
        1,
    );
    said.style.setProperty('--wide', `${wide}px`);
    const box = theirs?.getBoundingClientRect();
    const head = box ? box.left + box.width / 2 : screen / 2;
    const left = Math.min(Math.max(head - wide / 2, 12), screen - wide - 12);
    said.style.setProperty('--left', `${left}px`);
    said.style.setProperty(
      '--tail',
      `${Math.min(Math.max(head - left, 22), wide - 22)}px`,
    );
    restart(said, 'is-new', 400);
    for (const one of theirs ? [theirs] : cast.values()) {
      restart(one, 'is-saying', 1700);
    }
    const voiceOf = (id: string): Heard =>
      babble(
        what,
        id === GUEST ? 120 : 430 - 70 * ids.indexOf(id),
        id === GUEST,
      );
    hush = hear([
      60,
      theirs
        ? voiceOf(who)
        : together(...ids.map((id): [number, Heard] => [0, voiceOf(id)])),
    ]);
  };

  const hide = (): void => {
    const [x, y] =
      acts[on].hides[(on * 2 + Date.now()) % acts[on].hides.length];
    key.style.setProperty('--x', x);
    key.style.setProperty('--y', y);
    key.hidden = false;
    hint.textContent = hint.dataset.key || '';
    hint.hidden = false;
  };

  /** From the family, over the edge of the stage. It lands around their feet. */
  const toss = (n: number): void => {
    if (!show.classList.contains('is-bow')) return;
    const flower = document.createElement('i');
    flower.textContent = FLOWERS[n % FLOWERS.length];
    const at = 8 + ((n * 37) % 84) + Math.random() * 4;
    flower.style.setProperty('--at', at.toFixed(1));
    flower.style.setProperty('--down', (Math.random() * 46 - 14).toFixed(0));
    flower.style.setProperty('--turn', (Math.random() * 150 - 75).toFixed(0));
    tossed.append(flower);
    if (calm()) return;
    const from = (50 - at) * (0.4 + Math.random() * 0.8);
    flower.animate(
      [
        {transform: `translate(${from}vw, 45vh) rotate(-400deg)`},
        {
          transform: `translate(${from * 0.4}vw, -34vh) rotate(-150deg)`,
          easing: 'ease-in',
          offset: 0.55,
        },
        {transform: 'none'},
      ],
      {duration: 1100, easing: 'ease-out'},
    );
  };

  const bow = (): void => {
    hush = hear([0, drumRoll], [2000, claps], [5200, claps]);
    show.classList.add('is-bow');
    for (let n = 0; n < 22; n++) later(() => toss(n), 1900 + n * 190);
  };

  /** What there is after the line it is at, or before it. */
  const perform = (): void => {
    quiet();
    const {lines} = acts[on];
    if (line < 0) return;
    if (line >= lines.length) {
      if (on === last) bow();
      else if (!isPeople) hide();
      return;
    }
    const [who, what] = lines[line];
    if (who === DANCE) dance(what);
    else say(who, what);
  };

  const enter = async (): Promise<void> => {
    const {act} = acts[on];
    quiet();
    act.classList.add('is-open');
    const stop = hear([0, whoosh(false)]);
    await travel(on + 1, IN_MS);
    if (signal.aborted) return;
    stop();
    quiet();
    line = isPeople ? -1 : 0;
    tunes = 0;
    later(perform, 260);
  };

  const home = async (): Promise<void> => {
    quiet();
    hear([0, claps], [0, whoosh(true)]);
    while (on > 0 && !signal.aborted) await travel(on - 1, HOME_MS);
    if (signal.aborted) return;
    busy = true;
    show.classList.add('is-ended');
    curtain.classList.remove('is-open');
    settle();
    hear([500, organ(TOCCATA, 0.13)]);
  };

  // What they press ------------------------------------------------------------------------
  const next = (): void => {
    if (busy) return;
    const {lines} = acts[on];
    if (isPeople) {
      if (on < last) void enter();
      else if (line < lines.length) {
        line = lines.length;
        perform();
      } else void home();
      return;
    }
    if (line < lines.length) {
      line += 1;
      perform();
    } else if (on < last) {
      // They have looked for long enough.
      if (key.hidden || key.classList.contains('is-shown')) key.click();
      else restart(key, 'is-shown', 60_000);
    } else void home();
  };

  const back = async (): Promise<void> => {
    if (busy) return;
    if (!isPeople && line > 0) {
      line -= 1;
      perform();
      return;
    }
    if (!on) return;
    quiet();
    const stop = hear([0, whoosh(true)]);
    await travel(on - 1, OUT_MS);
    if (signal.aborted) return;
    stop();
    line = isPeople ? -1 : acts[on].lines.length - 1;
    perform();
  };

  const stay = (): void => {
    light ??= navigator.wakeLock?.request('screen').catch(() => null);
  };

  const open = async (mode: string): Promise<void> => {
    isPeople = mode === 'people';
    show.classList.toggle('is-people', isPeople);
    measure();
    show.classList.remove('is-ended');
    on = 0;
    line = isPeople ? -1 : 0;
    quiet();
    settle();
    hear([0, bells]);
    stay();
    if (window.matchMedia('(min-width: 768px)').matches) {
      await document.documentElement.requestFullscreen?.().catch(() => {});
      if (signal.aborted) return;
      measure();
    }
    later(() => {
      curtain.classList.add('is-open');
      settle();
      hear([0, together([0, creak], [0.2, claps])]);
      later(() => {
        busy = false;
        perform();
      }, CURTAIN_MS);
    }, BELLS_MS);
  };

  measure();
  settle();
  let settleId = 0;
  window.addEventListener(
    'resize',
    () => {
      measure();
      window.clearTimeout(settleId);
      settleId = later(() => {
        settle();
        if (!busy && line >= 0 && !said.hidden) perform();
      }, 120);
    },
    {signal},
  );

  for (const button of all('[data-opens]', show)) {
    button.addEventListener('click', () => {
      for (const one of all<HTMLButtonElement>('[data-opens]', show)) {
        one.disabled = true;
      }
      void open(button.dataset.opens || '');
    });
  }
  pick('.show-again').addEventListener('click', () => {
    for (const one of all<HTMLButtonElement>('[data-opens]', show)) {
      one.disabled = false;
    }
    show.classList.remove('is-ended');
  });
  pick('.is-next').addEventListener('click', next);
  pick('.is-back').addEventListener('click', () => void back());
  key.addEventListener('click', () => {
    if (busy) return;
    busy = true;
    if (!calm()) fly(['✨', '🗝️', '⭐', '✨'], ...middle(key), 90);
    key.hidden = true;
    key.classList.remove('is-shown');
    hint.hidden = true;
    acts[on].act.classList.add('is-open');
    hear([0, unlock]);
    later(() => void enter(), 750);
  });
  let tunes = 0;
  for (const pad of all('[data-pad]', show)) {
    const which = pad.dataset.pad || '';
    pad.addEventListener('click', () => {
      if (which !== 'music') {
        hear([0, PADS[which]]);
        if (which === 'thunder') restart(show, 'is-lit', 700);
        return;
      }
      // The dance of this scene, and after that any other. A second tap stops it.
      const isOn = show.classList.contains('is-dancing');
      const mine = acts[on].lines.find(([who]) => who === DANCE)?.[1];
      const dances = Object.keys(MUSIC);
      const played = tunes;
      quiet();
      if (isOn) return;
      tunes += 1;
      dance(!played && mine ? mine : dances[played % dances.length]);
    });
  }
  pick('.show-acts').addEventListener('click', (event) => {
    // Their hands are full, and they may touch it anywhere.
    if (isPeople) return;
    const doll = (event.target as Element).closest<HTMLElement>('[data-who]');
    if (!doll || busy) {
      next();
      return;
    }
    hear([0, boing]);
    navigator.vibrate?.(12);
    restart(doll, 'is-tapped', 640);
  });
  document.addEventListener(
    'keydown',
    (event) => {
      if (!curtain.classList.contains('is-open')) return;
      const isKey = (event.target as Element).closest?.('button, a');
      if (event.key === 'ArrowRight' || (event.key === ' ' && !isKey)) {
        event.preventDefault();
        next();
      } else if (event.key === 'ArrowLeft') void back();
    },
    {signal},
  );

  const stir = (): void => {
    show.classList.remove('is-still');
    window.clearTimeout(stillId);
    stillId = later(() => show.classList.add('is-still'), STILL_MS);
  };
  for (const event of ['pointerdown', 'pointermove', 'keydown'] as const) {
    document.addEventListener(event, stir, {signal});
  }
  document.addEventListener(
    'visibilitychange',
    () => {
      // The browser takes it back whenever the page is hidden.
      if (document.visibilityState !== 'visible' || !light) return;
      light = undefined;
      stay();
    },
    {signal},
  );
  signal.addEventListener('abort', () => {
    void light?.then((one) => one?.release());
    if (document.fullscreenElement) void document.exitFullscreen();
  });
};
