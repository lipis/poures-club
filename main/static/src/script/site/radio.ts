// The page of radio.py: a radio that works. The glass is a strip with every station on it that
// goes by under the needle, with a finger, with the mouse, with the knob or from the list under
// it. The knob is also what switches it on: that is the tap that a browser wants before it lets
// a page make a sound.
//
// Between two stations there is what radio-air.ts makes, and snow in the speaker
// (radio-speaker.ts). At a station with a set its player comes over the speaker, and from then
// on it plays on every page (dj-player.ts). Whoever comes back finds the radio on, and the needle
// there. The other stations have the songs that the radio plays by itself (radio-songs.ts).
import {all} from '../common/dom';
import {ledDigit} from '../common/led';
import {later, pageSignal} from '../common/page';
import {initTitles} from './dj';
import {playing, playSet, SET, stopSet} from './dj-player';
import {animate, calm} from './my-runs';
import {Air, nearTo, type Spot} from './radio-air';
import {Speaker} from './radio-speaker';

const [LOW, HIGH] = [88, 108];
const REACH = 46; // pixels from a station, and there is only noise
const OTHERS: NonNullable<Spot['other']>[] = ['morse', 'rally', 'lyre'];
const REST_MS = 140; // without a move, for a browser that doesn't say when it has stopped
const WARM_MS = 620; // from the click to the station
const TURN = 2.4; // pixels of the strip for each degree of the knob
const STILL = 7; // degrees or pixels: less than so many are a tap

type Data = {
  speaker: string; // the picture that is in it, '' for none
  words: Record<'off' | 'tune' | 'lyre' | 'morse' | 'rally', string>;
};
type Stop = {
  at: number;
  x: number; // of the strip, when the needle is there
  title: string;
  row: HTMLElement; // of the list
  record: HTMLAnchorElement | null; // the row, when it has a set
  song: string; // or one of ours
};

export const initRadio = (): void => {
  const root = document.querySelector<HTMLElement>('[data-fm]');
  if (!root) return;
  const part = <T extends HTMLElement>(name: string): T =>
    root.querySelector(`[data-fm-${name}]`) as T;
  const data = JSON.parse(root.dataset.fm || '{}') as Data;
  const [radio, glass, dial] = [part('radio'), part('glass'), part('dial')];
  const [knob, digits, says] = [part('knob'), part('at'), part('says')];
  const mhz = Number(dial.dataset.fmDial);
  const stops: Stop[] = all('[data-number]', root)
    .map((row) => {
      const at = Number(row.dataset.number);
      return {
        at,
        x: (at - LOW) * mhz,
        title: row.dataset.fmLine || row.getAttribute('aria-label') || '',
        row,
        record: row instanceof HTMLAnchorElement ? row : null,
        song: row.dataset.fmSong ?? '',
      };
    })
    .sort((one, other) => one.at - other.at);
  // Somebody who isn't on the dial is halfway between two that are.
  const edges = [0, ...stops.map((stop) => stop.x), (HIGH - LOW) * mhz];
  const others = edges.slice(1).map((edge, n) => ({
    x: (edge + edges[n]) / 2,
    who: OTHERS[n % OTHERS.length],
  }));

  const air = new Air();
  const color = getComputedStyle(radio).getPropertyValue('--hole').trim();
  const speaker = new Speaker(part<HTMLCanvasElement>('speaker'), color);
  const signal = pageSignal();
  let isOn = false;
  let isHeld = false; // by a mouse or by the knob
  let isMoving = false;
  let target: Stop | null = null; // where the strip is going by itself
  let warm = 0; // the timer until the first station comes in
  let resting = 0;
  let here: Stop | null = null; // the station that is on

  const nearest = (x: number): Stop =>
    stops.reduce((best, stop) =>
      Math.abs(stop.x - x) < Math.abs(best.x - x) ? stop : best,
    );
  const isRunning = (): boolean => Boolean(here?.record) && Boolean(playing());

  const paint = (): void => {
    if (isMoving) return;
    isMoving = true;
    animate((ms) => {
      speaker.beat = !isOn || calm() ? -1 : isRunning() ? pulse() : air.beat;
      speaker.draw(ms);
      isMoving = isOn && !calm();
      return isMoving;
    });
  };
  // A set is in the player of another site, which doesn't say where its beat is.
  const pulse = (): number =>
    0.8 * Math.exp(-3 * ((performance.now() / 484) % 1));

  const say = (words: string, isStation = false): void => {
    if (says.textContent !== words) says.textContent = words;
    glass.classList.toggle('is-station', isStation);
  };

  /** None of the list is on. */
  const unlist = (): void => {
    for (const {row} of stops) row.removeAttribute('aria-current');
  };

  let lit = '';
  const light = (at: number): void => {
    const number = at.toFixed(1).padStart(5);
    if (number === lit) return;
    lit = number;
    digits.innerHTML = [...number]
      .map((one) =>
        one === '.'
          ? '<i></i>'
          : one === ' '
            ? ledDigit(8).replaceAll('led-on', '')
            : ledDigit(Number(one)),
      )
      .join('');
  };

  /** Everything that goes by where the needle is. */
  const look = (): void => {
    const x = dial.scrollLeft;
    light(LOW + x / mhz);
    knob.style.setProperty('--turn', `${(x / TURN).toFixed(1)}deg`);
    if (!isOn) return;
    const stop = nearest(x);
    const near = nearTo(stop.x - x, REACH);
    const other = near
      ? null
      : (others.find((one) => Math.abs(one.x - x) < REACH) ?? null);
    if (here && near < 0.7) {
      here = null;
      unlist();
      stopSet();
    }
    if (here) return;
    speaker.clear = near ** 2;
    air.tune({near, far: stop.x - x, song: stop.song, other: other?.who});
    if (near > 0.5) say(stop.title, true);
    else say(other ? data.words[other.who] : data.words.tune);
    paint();
  };

  /** The needle is at a station, and nobody holds it. */
  const arrive = (stop: Stop): void => {
    if (!isOn || here === stop) return;
    speaker.clear = 1;
    say(stop.title, true);
    unlist();
    stop.row.setAttribute('aria-current', 'true');
    if (!stop.record) {
      air.tune({near: 1, far: 0, song: stop.song});
    } else {
      air.hush();
      if (playing() !== stop.record.href) playSet(stop.record);
    }
    here = stop;
    paint();
  };

  const settle = (): void => {
    window.clearTimeout(resting);
    if (isHeld || warm) return;
    const stop = nearest(dial.scrollLeft);
    if (Math.abs(stop.x - dial.scrollLeft) > 3) return;
    target = null;
    dial.classList.remove('is-free');
    arrive(stop);
  };
  const goTo = (stop: Stop): void => {
    target = stop;
    if (Math.abs(stop.x - dial.scrollLeft) < 1) settle();
    else dial.scrollTo({left: stop.x, behavior: calm() ? 'instant' : 'smooth'});
  };

  const show = (): void => {
    radio.classList.toggle('is-on', isOn);
    knob.setAttribute('aria-pressed', String(isOn));
    if (!isOn) say(data.words.off);
    paint();
  };
  const switchOn = (): void => {
    if (isOn) return;
    isOn = true;
    here = null;
    air.switchOn();
    speaker.clear = 0;
    // It takes a moment to get warm.
    warm = later(() => {
      warm = 0;
      goTo(target ?? nearest(dial.scrollLeft));
      look();
    }, WARM_MS);
    show();
    air.tune({near: 0, far: REACH});
    say(data.words.tune);
  };
  const switchOff = (): void => {
    if (!isOn) return;
    isOn = false;
    window.clearTimeout(warm);
    warm = 0;
    here = null;
    unlist();
    air.switchOff();
    stopSet();
    speaker.clear = 1;
    show();
  };

  dial.addEventListener('scroll', () => {
    look();
    window.clearTimeout(resting);
    resting = later(settle, REST_MS);
  });
  dial.addEventListener('scrollend', settle);

  /** While somebody holds it nothing pulls it to a station, and then the nearest one does. */
  const hold = (is: boolean): void => {
    isHeld = is;
    if (is) dial.classList.add('is-free');
    else goTo(nearest(dial.scrollLeft));
  };

  // A finger moves the strip by itself. A mouse needs some help, and a tap goes there.
  let isDragged = false;
  dial.addEventListener('pointerdown', (event) => {
    target = null;
    isDragged = false;
    // Whoever comes back to a set that plays has only heard that.
    if (isOn) air.wake();
    if (event.pointerType !== 'mouse') dial.classList.remove('is-free');
    if (event.pointerType !== 'mouse' || event.button) return;
    event.preventDefault();
    dial.setPointerCapture(event.pointerId);
    let [last, moved] = [event.clientX, 0];
    const move = (now: PointerEvent): void => {
      moved += Math.abs(now.clientX - last);
      if (!isDragged && moved > STILL) {
        isDragged = true;
        hold(true);
      }
      if (isDragged) dial.scrollLeft -= now.clientX - last;
      last = now.clientX;
    };
    const drop = (): void => {
      dial.removeEventListener('pointermove', move);
      dial.removeEventListener('pointerup', drop);
      dial.removeEventListener('pointercancel', drop);
      if (isDragged) hold(false);
    };
    dial.addEventListener('pointermove', move);
    dial.addEventListener('pointerup', drop);
    dial.addEventListener('pointercancel', drop);
  });
  dial.addEventListener('click', (event) => {
    const box = dial.getBoundingClientRect();
    const away = event.clientX - box.left - box.width / 2;
    if (isDragged || Math.abs(away) < STILL) return;
    goTo(nearest(dial.scrollLeft + away));
    switchOn();
  });

  // The knob: a tap is the switch, and whoever turns it looks for a station.
  let isTurned = false;
  knob.addEventListener('pointerdown', (event) => {
    if (event.button) return;
    if (isOn) air.wake();
    isTurned = false;
    knob.setPointerCapture(event.pointerId);
    const box = knob.getBoundingClientRect();
    const angle = (at: PointerEvent): number =>
      (Math.atan2(
        at.clientY - box.top - box.height / 2,
        at.clientX - box.left - box.width / 2,
      ) *
        180) /
      Math.PI;
    let [last, moved] = [angle(event), 0];
    const move = (now: PointerEvent): void => {
      const to = angle(now);
      const by = ((to - last + 540) % 360) - 180;
      last = to;
      moved += by;
      if (!isTurned && Math.abs(moved) > STILL) {
        isTurned = true;
        switchOn();
        hold(true);
      }
      if (isTurned) dial.scrollLeft += by * TURN;
    };
    const drop = (): void => {
      knob.removeEventListener('pointermove', move);
      knob.removeEventListener('pointerup', drop);
      knob.removeEventListener('pointercancel', drop);
      if (isTurned) hold(false);
    };
    knob.addEventListener('pointermove', move);
    knob.addEventListener('pointerup', drop);
    knob.addEventListener('pointercancel', drop);
  });
  knob.addEventListener('click', (event) => {
    if (isTurned && event.detail) return;
    if (isOn) switchOff();
    else switchOn();
  });
  // With the keyboard, one station after the other.
  knob.addEventListener('keydown', (event) => {
    const by = {ArrowLeft: -1, ArrowRight: 1}[event.key];
    const next = by && stops[stops.indexOf(nearest(dial.scrollLeft)) + by];
    if (!next) return;
    event.preventDefault();
    goTo(next);
  });

  // The list, for whoever goes by the names. The one that is on stops with a second tap.
  for (const stop of stops) {
    stop.row.addEventListener('click', (event) => {
      if (event.metaKey || event.ctrlKey || event.shiftKey) return;
      event.preventDefault();
      if (here === stop) {
        switchOff();
        return;
      }
      radio.scrollIntoView({
        block: 'nearest',
        behavior: calm() ? 'auto' : 'smooth',
      });
      goTo(stop);
      switchOn();
    });
  }

  // Something else with music has started, or somebody has closed the player.
  document.addEventListener(
    SET,
    () => {
      if (here?.record && !playing()) switchOff();
    },
    {signal},
  );
  // In another tab of a computer it plays on. Whoever has put their phone away can't stop it.
  const phone = window.matchMedia('(pointer: coarse)');
  document.addEventListener(
    'visibilitychange',
    () => document.hidden && phone.matches && !isRunning() && switchOff(),
    {signal},
  );
  const grew = new ResizeObserver(() => {
    speaker.size();
    paint();
  });
  grew.observe(part('speaker'));
  signal.addEventListener('abort', () => {
    grew.disconnect();
    air.leave();
  });
  if (data.speaker) speaker.see(data.speaker).then(paint, () => {});

  // Whoever comes back finds on it what they are listening to.
  const before = stops.find((stop) => stop.record?.href === playing());
  const first = nearest((Number(dial.dataset.fmFirst) - LOW) * mhz);
  dial.scrollTo({left: (before ?? first).x, behavior: 'instant'});
  if (before) {
    isOn = true;
    here = before;
    before.row.setAttribute('aria-current', 'true');
    say(before.title, true);
  }
  look();
  show();
  initTitles(root);
};
