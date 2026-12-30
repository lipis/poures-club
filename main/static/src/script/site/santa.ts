// Santa on his way in a Starship, on top of the family page (family_space.py,
// macro/family_space.html): every time somebody opens it he is closer. He goes by the Moon
// half a day before the end, and when the year changes the tower next to our house catches
// him, live, for whoever is there.
//
// The clock over it is one of the family's (site/family.ts). Only the kilometres, and the
// picture behind all of it, are from here.
import {isCovered} from '../common/dom';
import {later, pageSignal} from '../common/page';
import type {Cue} from './film';
import {clank, JINGLE, roar, tune} from './film-sound';
import {
  burn,
  drawArm,
  drawGround,
  drawRocket,
  drawTower,
  HOLDS_SHIP,
  OPEN,
  placed,
  SHIP,
  type View,
} from './flight';
import {animate, calm, lang} from './my-runs';
import {
  type Colors,
  clamp,
  css,
  mixed,
  ocColors,
  seeded,
  sharpen,
  smooth,
} from './paint';
import {
  drawFireworks,
  drawGlow,
  drawMoon,
  drawPuff,
  drawSnow,
  drawStars,
  drawWord,
  fillSky,
} from './space-art';

const PACE = 27000 / 3600; // km a second, as in family_space.py
const MOON = 384_400; // km
const LANDS = 12; // seconds: the last ones
const HOVERS = 30; // metres higher than where they hold him, until then
const ARMS = 112; // metres up
const HANGS = ARMS - (SHIP - HOLDS_SHIP);
const PARTY = 60; // seconds of fireworks, and again with every tap

/** How much of the way is behind him. The last hours are a good part of it, or he would be
 * far away until the end. left: seconds. */
const wayAt = (left: number): number =>
  1 - Math.log1p(Math.max(left, 0) / 3600) / Math.log1p(241);
const AT_MOON = wayAt(MOON / PACE);
const AT_TOWER = 0.9;

const between = (from: number, to: number, share: number): number =>
  from + (to - from) * clamp(share);

interface Scene {
  paint: CanvasRenderingContext2D;
  colors: Colors;
  width: number;
  height: number;
  now: number;
  left: number; // seconds until he is here
  word: string;
  said: number; // seconds since the last tap on him
  stage: {x: number; y: number; width: number; height: number};
}

/** Whoever sits on it, while it lies: the back of it is up. */
const drawRiders = (scene: Scene, k: number, alpha: number): void => {
  if (alpha <= 0.01) return;
  const {paint, now} = scene;
  paint.globalAlpha = alpha;
  paint.fillStyle = css(scene.colors('white'));
  paint.textAlign = 'center';
  paint.textBaseline = 'alphabetic';
  const riders: [who: string, along: number, big: number][] = [
    ['🎅', 6.5, 15],
    ['🦌', -5, 12],
    ['🎁', -14.5, 9],
  ];
  for (const [n, [who, along, big]] of riders.entries()) {
    paint.save();
    paint.translate(
      along * k,
      -(3.4 + Math.abs(Math.sin(now * 2.6 + n)) * 0.9) * k,
    );
    // They look where they are going.
    paint.scale(-1, 1);
    paint.rotate(Math.sin(now * 2.6 + n * 1.3) * 0.07);
    paint.font = `${big * k}px sans-serif`;
    paint.fillText(who, 0, 0);
    paint.restore();
  }
  paint.globalAlpha = 1;
};

/** Where he is on the stage at that point of the way, and how he lies. */
const drawScene = (scene: Scene): [x: number, y: number, long: number] => {
  const {paint, colors, width, height, now, left, stage, word, said} = scene;
  const shot = {
    ...scene,
    festive: true,
    step: '',
    at: now,
    share: 0,
    lasts: 1,
    from: 0,
    to: 0,
    names: {},
  };
  const deep = mixed(colors('gray-9'), colors('indigo-9'), 0.2);
  fillSky(
    paint,
    width,
    height,
    deep,
    mixed(colors('gray-9'), colors('indigo-9'), 0.7),
    colors('indigo-8'),
  );
  drawStars(paint, colors, width, height, now);

  const k = stage.height / 172;
  const foot = stage.y + stage.height - 2 * k;
  // As far to the right as its tree still shows.
  const axis = stage.x + stage.width - Math.min(stage.width * 0.3, 88 * k);
  const view: View = {
    k,
    x: (across) => axis + across * k,
    y: (up) => foot - up * k,
  };
  const [moonX, moonY] = [
    stage.x + stage.width * 0.44,
    stage.y + stage.height * 0.27,
  ];
  const moon = Math.min(stage.height * 0.15, 58);
  drawGlow(paint, colors('yellow-1'), moonX, moonY, moon * 2.6, 0.35);
  drawMoon(paint, colors, moonX, moonY, moon);
  if (left <= 0) {
    // Over the stage: there are words next to it.
    paint.save();
    paint.translate(stage.x, stage.y);
    drawFireworks(
      paint,
      colors,
      stage.width,
      stage.height,
      Math.min(-left, said) < PARTY ? Math.min(-left, said) : 1e9,
    );
    paint.restore();
  }

  drawTower(shot, view);
  const closes = left > LANDS ? 0 : smooth((1.1 - left) / 1.1);
  drawArm(shot, view, ARMS, OPEN * (1 - closes), false);
  drawGround(shot, view, 0.8);

  // The way: past the Moon, and then over the tower.
  const way = wayAt(left);
  const [fromX, fromY] = [
    stage.x + stage.width * 0.02,
    stage.y + stage.height * 0.46,
  ];
  const over = view.y(HANGS + HOVERS + SHIP / 2);
  let [x, y] = [0, 0];
  if (way < AT_MOON) {
    const share = (way / AT_MOON) ** 1.5;
    x = between(fromX, moonX, share);
    y =
      between(fromY, moonY, share) -
      Math.sin(share * Math.PI) * stage.height * 0.05;
  } else {
    const share = smooth((way - AT_MOON) / (AT_TOWER - AT_MOON));
    x = between(moonX, axis, share);
    y = between(moonY, over, share);
  }
  const near = smooth((way - 0.6) / (AT_TOWER - 0.6));
  // Up there he is in front of everything, and the tower is far behind.
  const big = between(clamp(stage.height * 0.52, 130, 215) / SHIP, k, near);
  const turn =
    between(1.32, 0, near) + Math.sin(now * 0.9) * 0.03 * (1 - closes);
  const lands = left < LANDS ? 1 - clamp(left / LANDS) : 0;
  if (way > AT_TOWER)
    y = view.y(HANGS + HOVERS * (1 - lands) ** 1.8 + SHIP / 2);
  else y += Math.sin(now * 1.3) * 3;
  const lit = left > 0 ? 1 : clamp(1 + left * 3);
  const lying = 1 - smooth(near * 1.6);

  // Stardust, out of its fire.
  const random = seeded(9);
  const [backX, backY] = [-Math.sin(turn), Math.cos(turn)];
  for (let i = 0; i < 44 && lying > 0.02; i++) {
    const [phase, aside, size] = [random(), random() - 0.5, random()];
    const old = (now * (0.16 + size * 0.1) + phase) % 1;
    const far = (SHIP * 0.55 + old * SHIP * 1.9) * big;
    const spread = aside * (6 + old * 26) * big;
    const shine = (1 - old) * (0.6 + 0.4 * Math.sin(now * 9 + i * 2)) * lying;
    const dot = (1.6 + size * 3.4) * (1 - old * 0.5);
    paint.fillStyle = css(
      colors(['yellow-3', 'white', 'yellow-4', 'pink-3'][i % 4]),
      shine,
    );
    paint.save();
    paint.translate(
      x + backX * far - backY * spread,
      y + backY * far + backX * spread,
    );
    paint.rotate(0.785 + now);
    paint.fillRect(-dot / 2, -dot / 2, dot, dot);
    paint.restore();
  }
  // Smoke on the snow, when it is almost down.
  if (left < 5 && left > -3) {
    for (let i = 0; i < 26; i++) {
      const [born, side, rise] = [random() * 5, i % 2 ? 1 : -1, random()];
      const old = 5 - left - born;
      if (old < 0 || old > 4) continue;
      drawPuff(
        paint,
        colors,
        'white',
        view.x(side * (6 + old * 13)),
        view.y(6 + rise * 6 + old * 3),
        (8 + old * 6) * k,
        clamp(old * 4) * (1 - old / 4) * 0.7,
        i,
      );
    }
  }
  placed(paint, x, y, turn, (SHIP / 2) * big, () => {
    if (lit > 0) {
      drawGlow(paint, colors('orange-4'), 0, 6 * big, 26 * big * lit, 0.6);
      burn(shot, big, between(20, 34, near) * lit, 5, {opens: 1.1});
    }
    drawRocket(paint, big, {ship: true, side: near < 0.98, hat: true});
  });
  placed(paint, x, y, turn - Math.PI / 2, 0, () =>
    drawRiders(scene, big, lying),
  );
  drawArm(shot, view, ARMS, OPEN * (1 - closes), true);
  if (left <= 0) {
    // They have got off, and are at our door.
    paint.fillStyle = css(colors('white'));
    paint.textAlign = 'center';
    paint.textBaseline = 'alphabetic';
    const one = clamp(stage.height / 300, 1, 1.5);
    const door = stage.x + (stage.width > 480 ? 200 : 150);
    const guests: [who: string, along: number, size: number][] = [
      ['🎅', 0, 30],
      ['🎁', 25, 21],
      ['🦌', 50, 27],
    ];
    for (const [n, [who, along, size]] of guests.entries()) {
      const jumps =
        Math.abs(Math.sin(now * 3.4 + n)) *
        5 *
        clamp(1 - Math.min(-left, said) / PARTY);
      paint.font = `${size * one}px sans-serif`;
      paint.fillText(who, door + along * one, foot - k - jumps);
    }
  }
  // Fainter behind the words.
  drawSnow(paint, colors, width, height, now, 0.3);
  paint.save();
  paint.beginPath();
  paint.rect(stage.x, stage.y, stage.width, stage.height);
  paint.clip();
  drawSnow(paint, colors, width, height, now, 0.7);
  paint.restore();
  const long = SHIP * big;
  drawWord(
    paint,
    colors,
    word,
    clamp(x, stage.x + 90, stage.x + stage.width - 90),
    Math.max(y - long * 0.42, stage.y + 26),
    Math.min(stage.width * 0.6, 230),
    said,
  );
  return [x, y, long];
};

export const initSanta = (): void => {
  const hero = document.querySelector<HTMLElement>('[data-santa]');
  const canvas = hero?.querySelector('canvas');
  const stage = hero?.querySelector<HTMLElement>('.santa-stage');
  const ship = hero?.querySelector<HTMLElement>('.santa-ship');
  if (!hero || !canvas || !stage || !ship) return;
  const signal = pageSignal();
  const colors = ocColors();
  const at = Number(hero.dataset.santa);
  const km = hero.querySelector('[data-santa-km]')?.firstChild;
  const still = calm();
  // By the time of the day: the page is drawn again as he lands, and all goes on.
  let now = still ? 0 : (Date.now() / 1000) % 3600;
  let said = Number.POSITIVE_INFINITY;

  let context: AudioContext | null = null;
  const hear = (...cues: [late: number, heard: Cue[2]][]): void => {
    if (!context) return;
    for (const [late, heard] of cues)
      heard(context, context.destination, context.currentTime + 0.02 + late);
  };
  ship.addEventListener('click', () => {
    said = 0;
    try {
      context ||= new AudioContext();
      void context.resume().catch(() => {});
      hear([0, tune(JINGLE, 0.2, 0.16)]);
    } catch {
      // Then he only says it.
    }
  });
  // That new page doesn't cut the tune short.
  signal.addEventListener('abort', () => {
    const landed = Math.abs(at - Date.now()) < 5000;
    window.setTimeout(() => void context?.close(), landed ? 9000 : 0);
  });

  let landing = false;
  let counted = 0; // when the numbers were written last
  const show = (): void => {
    const left = (at - Date.now()) / 1000;
    hero.classList.toggle('is-here', left <= 0);
    hero.classList.toggle('is-past-moon', left * PACE < MOON);
    // Not in every frame: they push the words after them around.
    if (km && Math.abs(Date.now() - counted) > 200) {
      counted = Date.now();
      km.nodeValue = Math.max(Math.round(left * PACE), 0).toLocaleString(
        lang(),
      );
    }
    // Whoever has tapped him hears it too.
    if (!landing && left < LANDS && left > 1) {
      landing = true;
      hear(
        [0, roar(left, [0.4, 0.8, 1.4, 1.9, 2.1, 0], 300)],
        [left, clank],
        [left + 1, tune(JINGLE, 0.23, 0.2)],
      );
    }
    const [paint, width, height] = sharpen(canvas, 1.8e6);
    if (!paint || !width) return;
    const [x, y, long] = drawScene({
      paint,
      colors,
      width,
      height,
      now,
      left,
      word: stage.dataset.word || '',
      said,
      stage: {
        x: stage.offsetLeft,
        y: stage.offsetTop,
        width: stage.offsetWidth,
        height: stage.offsetHeight,
      },
    });
    ship.style.translate = `${x - stage.offsetLeft}px ${y - stage.offsetTop}px`;
    ship.style.setProperty('--long', `${Math.round(long)}px`);
  };

  let seen = false;
  let running = false;
  let since = 0;
  const frame = (ms: number): boolean => {
    since += ms;
    // Half of the frames are enough for snow, and a lot less for whoever wants it calm.
    if (since > (still ? 900 : 30)) {
      if (!still) now += since / 1000;
      said += since / 1000;
      since = 0;
      // A film can play over him for hours.
      if (!isCovered()) show();
    }
    running = seen;
    return seen;
  };
  const watch = new IntersectionObserver((entries) => {
    seen = entries[entries.length - 1].isIntersecting;
    if (!seen || running) return;
    running = true;
    animate(frame);
  });
  watch.observe(canvas);
  signal.addEventListener('abort', () => watch.disconnect());
  // The first one at once, and one more when its pictures are here.
  show();
  later(show, 300);
};
