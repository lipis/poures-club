// A mountain of Snow in 3D (templates/mountain.html): the real ground, with its runs and its lifts
// on it. And its weather, which the page asks for when what it has is old.
//
// Everything is in metres: x to the east, z to the south and y up. The ground is a net of heights
// that bin/mountain.py has made, and a run is a ribbon on it as wide as a real one. We look from
// over the bottom of the lifts, as somebody does who has just parked. It draws only when something
// has changed, with nothing but WebGL: a library for it weighs more than the whole site.
import {morph, parse} from '../common/morph';
import {pageSignal} from '../common/page';
import {clamp} from './paint';

type File = {
  wide: number;
  high: number;
  columns: number;
  rows: number;
  ground: string;
  lines: Record<string, number[]>;
};
type Vec = [number, number, number];
/** The place of a name in the picture, in pixels. */
type Box = {left: number; top: number; long: number};
/** One button of the legend: its triangles, its lines spot by spot, and where its name goes. */
type Ribbon = {
  leg: HTMLButtonElement;
  from: number;
  count: number;
  color: Vec;
  spots: Vec[];
  name: HTMLElement;
  /** How long its name is, in pixels. */
  long: number;
  at: Vec;
  /** Where its name is now, null when it doesn't show. */
  box: Box | null;
};

const TALLER = 1.35; // times: in a picture mountains are always lower than we remember them
const STEP = 12; // metres from one piece of a ribbon to the next
const RUN = {wide: 34, over: 4};
const LIFT = {wide: 11, over: 14};
const WALL = 60; // metres that the block goes on under its lowest point
const VIEW = 0.62; // radians from the bottom of the picture to its top
const START = {turn: 0.32, tilt: 0.56};
const TILTS = [0.2, 1.45] as const;
const TALL = 22; // pixels of a name, with some air
const NEAR = 20; // pixels from a run that still count as a tap on it

const calm = (): boolean =>
  window.matchMedia('(prefers-reduced-motion: reduce)').matches;

const sub = (a: Vec, b: Vec): Vec => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const dot = (a: Vec, b: Vec): number => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const cross = (a: Vec, b: Vec): Vec => [
  a[1] * b[2] - a[2] * b[1],
  a[2] * b[0] - a[0] * b[2],
  a[0] * b[1] - a[1] * b[0],
];
const unit = (a: Vec): Vec => {
  const long = Math.hypot(...a) || 1;
  return [a[0] / long, a[1] / long, a[2] / long];
};

/** How high the ground is, anywhere on it. */
const groundOf = (file: File) => {
  const bytes = Uint8Array.from(atob(file.ground), (one) => one.charCodeAt(0));
  const view = new DataView(bytes.buffer);
  const {columns, rows} = file;
  const at = (column: number, row: number): number =>
    (view.getInt16(
      2 * (clamp(row, 0, rows - 1) * columns + clamp(column, 0, columns - 1)),
      true,
    ) /
      10) *
    TALLER;
  const over = (x: number, z: number): number => {
    const column = (x / file.wide) * (columns - 1);
    const row = (z / file.high) * (rows - 1);
    const [left, top] = [Math.floor(column), Math.floor(row)];
    const [right, down] = [column - left, row - top];
    return (
      (at(left, top) * (1 - right) + at(left + 1, top) * right) * (1 - down) +
      (at(left, top + 1) * (1 - right) + at(left + 1, top + 1) * right) * down
    );
  };
  return {at, over};
};
type Ground = ReturnType<typeof groundOf>;
type Block = ReturnType<typeof blockOf>;

/** The block: its top, and the four walls that it is cut with. Six numbers to a corner, where it
 * is and which way it looks. A wall looks nowhere. */
const blockOf = (file: File, ground: Ground) => {
  const {columns, rows} = file;
  const [dx, dz] = [file.wide / (columns - 1), file.high / (rows - 1)];
  const corners: number[] = [];
  const sides: number[] = [];
  let low = Number.POSITIVE_INFINITY;
  let high = 0;
  for (let row = 0; row < rows; row++)
    for (let column = 0; column < columns; column++) {
      const y = ground.at(column, row);
      low = Math.min(low, y);
      high = Math.max(high, y);
      const up = unit([
        (ground.at(column - 1, row) - ground.at(column + 1, row)) / (2 * dx),
        1,
        (ground.at(column, row - 1) - ground.at(column, row + 1)) / (2 * dz),
      ]);
      corners.push(column * dx, y, row * dz, ...up);
      if (row && column) {
        const here = row * columns + column;
        const [left, above] = [here - 1, here - columns];
        sides.push(above - 1, left, above, above, left, here);
      }
    }
  const wall = (spots: [number, number][]): void => {
    spots.forEach(([column, row], i) => {
      const first = corners.length / 6;
      const [x, z] = [column * dx, row * dz];
      corners.push(x, ground.at(column, row), z, 0, 0, 0);
      corners.push(x, low - WALL, z, 0, 0, 0);
      if (i)
        sides.push(first - 2, first - 1, first, first, first - 1, first + 1);
    });
  };
  const across = Array.from({length: columns}, (_, i) => i);
  const along = Array.from({length: rows}, (_, i) => i);
  wall(across.map((i) => [i, 0]));
  wall(across.map((i) => [i, rows - 1]));
  wall(along.map((i) => [0, i]));
  wall(along.map((i) => [columns - 1, i]));
  return {
    corners: new Float32Array(corners),
    sides: new Uint16Array(sides),
    low,
    high,
  };
};

/** The spots of a line, one every STEP metres. */
const walked = (line: number[]): [number, number][] => {
  const spots: [number, number][] = [[line[0], line[1]]];
  for (let i = 2; i < line.length; i += 2) {
    const [x, z] = spots[spots.length - 1];
    const [dx, dz] = [line[i] - x, line[i + 1] - z];
    const steps = Math.max(1, Math.round(Math.hypot(dx, dz) / STEP));
    for (let n = 1; n <= steps; n++)
      spots.push([x + (dx * n) / steps, z + (dz * n) / steps]);
  }
  return spots;
};

/** A ribbon on the ground, as triangles of three numbers to a corner. */
const ribbonOf = (
  line: number[],
  ground: Ground,
  {wide, over}: {wide: number; over: number},
): number[] => {
  const spots = walked(line);
  const edges = spots.map(([x, z], i) => {
    const [ax, az] = spots[Math.max(0, i - 1)];
    const [bx, bz] = spots[Math.min(spots.length - 1, i + 1)];
    const long = Math.hypot(bx - ax, bz - az) || 1;
    const [sx, sz] = [
      ((az - bz) / long) * (wide / 2),
      ((bx - ax) / long) * (wide / 2),
    ];
    return [1, -1].flatMap((side) => {
      const [ex, ez] = [x + sx * side, z + sz * side];
      return [ex, ground.over(ex, ez) + over, ez];
    });
  });
  return edges.slice(1).flatMap((edge, i) => {
    const last = edges[i];
    const [a, b] = [last.slice(0, 3), last.slice(3)];
    const [c, d] = [edge.slice(0, 3), edge.slice(3)];
    return [...a, ...b, ...c, ...c, ...b, ...d];
  });
};

/** Where a name goes so that it is over no other one: over its spot, or else a little further up
 * or down. Null where there is no room. */
const placed = (
  x: number,
  y: number,
  long: number,
  taken: Box[],
): Box | null => {
  const left = x - long / 2;
  for (const lines of [-1, 0, -2, 1, -3, 2]) {
    const top = y + lines * TALL;
    const isFree = taken.every(
      (one) =>
        Math.abs(one.top - top) >= TALL ||
        left > one.left + one.long + 3 ||
        one.left > left + long + 3,
    );
    if (isFree) return {left, top, long};
  }
  return null;
};

/** What takes a spot of the mountain to the picture, column by column. */
const cameraOf = (
  eye: Vec,
  target: Vec,
  aspect: number,
  reach: number,
): Float32Array => {
  const back = unit(sub(eye, target));
  const right = unit(cross([0, 1, 0], back));
  const up = cross(back, right);
  const f = 1 / Math.tan(VIEW / 2);
  const [near, far] = [reach / 50, reach * 4];
  const [a, b] = [(far + near) / (near - far), (2 * far * near) / (near - far)];
  const rows: [Vec, number][] = [
    [right, f / aspect],
    [up, f],
    [back, a],
    [back, -1],
  ];
  const out = new Float32Array(16);
  rows.forEach(([way, times], row) => {
    for (const column of [0, 1, 2]) out[column * 4 + row] = way[column] * times;
    out[12 + row] = -dot(way, eye) * times + (row === 2 ? b : 0);
  });
  return out;
};

const GROUND = [
  `#version 300 es
in vec3 spot; in vec3 look; uniform mat4 camera; out vec3 way; out float tall;
void main() { way = look; tall = spot.y; gl_Position = camera * vec4(spot, 1.); }`,
  // A thin line every 50 metres, and the light of a morning from the left.
  `#version 300 es
precision highp float;
in vec3 way; in float tall; uniform vec3 light, shade, rock; uniform float metre; out vec4 color;
void main() {
  if (dot(way, way) < .5) { color = vec4(rock, 1.); return; }
  float lit = smoothstep(.25, .95, dot(normalize(way), normalize(vec3(-.62, .7, -.35))));
  float lines = tall / (50. * metre);
  float near = abs(fract(lines - .5) - .5) / max(fwidth(lines), .0001);
  color = vec4(mix(shade, light, lit) * mix(.88, 1., smoothstep(.4, 1.3, near)), 1.);
}`,
];
const RIBBON = [
  // A little nearer than it is, so that the ground never comes through it.
  `#version 300 es
in vec3 spot; uniform mat4 camera;
void main() { gl_Position = camera * vec4(spot, 1.); gl_Position.z -= .004 * gl_Position.w; }`,
  `#version 300 es
precision highp float; uniform vec4 paint; out vec4 color;
void main() { color = vec4(paint.rgb * paint.a, paint.a); }`,
];

type Uniforms = Record<string, WebGLUniformLocation | null>;
type Scene = {
  land: WebGLProgram;
  paint: WebGLProgram;
  on: {land: Uniforms; paint: Uniforms};
  top: WebGLVertexArrayObject;
  strips: WebGLVertexArrayObject;
};

const programOf = (
  gl: WebGL2RenderingContext,
  sources: string[],
): WebGLProgram | null => {
  const program = gl.createProgram();
  [gl.VERTEX_SHADER, gl.FRAGMENT_SHADER].forEach((kind, i) => {
    const shader = gl.createShader(kind);
    if (!shader) return;
    gl.shaderSource(shader, sources[i]);
    gl.compileShader(shader);
    gl.attachShader(program, shader);
  });
  gl.bindAttribLocation(program, 0, 'spot');
  gl.bindAttribLocation(program, 1, 'look');
  gl.linkProgram(program);
  return gl.getProgramParameter(program, gl.LINK_STATUS) ? program : null;
};

/** What the graphics card has to have before it draws anything, null when it can't. */
const sceneOf = (
  gl: WebGL2RenderingContext,
  block: Block,
  spots: Float32Array,
): Scene | null => {
  const [land, paint] = [programOf(gl, GROUND), programOf(gl, RIBBON)];
  if (!land || !paint) return null;
  const uniforms = (program: WebGLProgram, names: string[]): Uniforms =>
    Object.fromEntries(
      names.map((name) => [name, gl.getUniformLocation(program, name)]),
    );
  const filled = (data: Float32Array): void => {
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
  };
  const top = gl.createVertexArray();
  gl.bindVertexArray(top);
  filled(block.corners);
  for (const at of [0, 1]) {
    gl.enableVertexAttribArray(at);
    gl.vertexAttribPointer(at, 3, gl.FLOAT, false, 24, at * 12);
  }
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, block.sides, gl.STATIC_DRAW);
  const strips = gl.createVertexArray();
  gl.bindVertexArray(strips);
  filled(spots);
  gl.enableVertexAttribArray(0);
  gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
  const on = {
    land: uniforms(land, ['camera', 'metre', 'light', 'shade', 'rock']),
    paint: uniforms(paint, ['camera', 'paint']),
  };
  return {land, paint, on, top, strips};
};

/** A colour of the styles, from 0 to 1. */
const colorOf = (element: Element, name = 'color'): Vec => {
  const text = getComputedStyle(element).getPropertyValue(name);
  const [r, g, b] = (text.match(/[\d.]+/g) || []).map(Number);
  return [r / 255, g / 255, b / 255];
};

const show = (host: HTMLElement, file: File): boolean => {
  const canvas = host.querySelector('canvas');
  const names = host.querySelector<HTMLElement>('.mt-names');
  const about = host.querySelector<HTMLElement>('.mt-about');
  const gl = canvas?.getContext('webgl2', {antialias: true});
  if (!canvas || !names || !about || !gl) return false;
  const signal = pageSignal();
  const ground = groundOf(file);
  const block = blockOf(file, ground);

  // The ribbons of every button, one after the other.
  const corners: number[] = [];
  const legs = [
    ...document.querySelectorAll<HTMLButtonElement>('.mt-leg[data-lines]'),
  ];
  const ribbons = legs.flatMap((leg): Ribbon[] => {
    const lines = (leg.dataset.lines || '')
      .split(' ')
      .map((id) => file.lines[id])
      .filter(Boolean);
    if (!lines.length) return [];
    const isLift = leg.classList.contains('is-lift');
    const from = corners.length / 3;
    for (const line of lines)
      corners.push(...ribbonOf(line, ground, isLift ? LIFT : RUN));
    const walks = lines.map(walked).sort((a, b) => b.length - a.length);
    // In the middle of the longest of them.
    const [x, z] =
      walks[0][Math.floor(walks[0].length * (isLift ? 0.3 : 0.42))];
    const name = document.createElement('span');
    name.textContent = leg.dataset.name || '';
    name.className = leg.className.replace('mt-leg', '');
    names.append(name);
    return [
      {
        leg,
        from,
        count: corners.length / 3 - from,
        color: colorOf(leg.querySelector('i') || leg, 'background-color'),
        spots: walks.flat().map(([x, z]): Vec => [x, ground.over(x, z), z]),
        name,
        long: name.offsetWidth,
        at: [x, ground.over(x, z) + 30, z],
        box: null,
      },
    ];
  });

  const strip = new Float32Array(corners);
  let scene = sceneOf(gl, block, strip);
  if (!scene) return false;
  const tones = (['--mt-light', '--mt-shade', '--mt-rock'] as const).map(
    (name) => {
      const sample = document.createElement('i');
      sample.style.color = `var(${name})`;
      host.append(sample);
      const tone = colorOf(sample);
      sample.remove();
      return tone;
    },
  );

  const size = Math.hypot(file.wide, file.high);
  const target: Vec = [
    file.wide * 0.5,
    block.low + (block.high - block.low) * 0.36,
    file.high * 0.5,
  ];
  let {turn, tilt} = START;
  let zoom = 1;
  let only: Ribbon | null = null;
  let asked = 0;
  let camera: Float32Array = new Float32Array(16);

  /** Where a spot of the mountain is in the picture, in pixels. Null for what is behind us. */
  const seen = ([x, y, z]: Vec): [number, number] | null => {
    const [right, up, , far] = [0, 1, 2, 3].map(
      (row) =>
        camera[row] * x +
        camera[4 + row] * y +
        camera[8 + row] * z +
        camera[12 + row],
    );
    if (far <= 0) return null;
    return [
      ((right / far + 1) / 2) * canvas.clientWidth,
      ((1 - up / far) / 2) * canvas.clientHeight,
    ];
  };

  const draw = (): void => {
    asked = 0;
    const {clientWidth: wide, clientHeight: high} = canvas;
    if (!scene || !wide || !high) return;
    const {land, paint, on, top, strips} = scene;
    const sharp = Math.min(window.devicePixelRatio || 1, 2);
    const [w, h] = [Math.round(wide * sharp), Math.round(high * sharp)];
    if (canvas.width !== w || canvas.height !== h)
      Object.assign(canvas, {width: w, height: h});
    // On a phone it is taller than wide, and then the width says how far away we stand.
    const reach = (size * Math.max(1.45, 1.5 / (wide / high))) / zoom;
    const eye: Vec = [
      target[0] + reach * Math.sin(turn) * Math.cos(tilt),
      target[1] + reach * Math.sin(tilt),
      target[2] - reach * Math.cos(turn) * Math.cos(tilt),
    ];
    camera = cameraOf(eye, target, wide / high, reach);
    gl.viewport(0, 0, w, h);
    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.DEPTH_TEST);
    gl.disable(gl.BLEND);
    gl.useProgram(land);
    gl.uniformMatrix4fv(on.land.camera, false, camera);
    gl.uniform1f(on.land.metre, TALLER);
    ['light', 'shade', 'rock'].forEach((name, i) =>
      gl.uniform3fv(on.land[name], tones[i]),
    );
    gl.bindVertexArray(top);
    gl.drawElements(gl.TRIANGLES, block.sides.length, gl.UNSIGNED_SHORT, 0);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA);
    gl.useProgram(paint);
    gl.uniformMatrix4fv(on.paint.camera, false, camera);
    gl.bindVertexArray(strips);
    const taken: Box[] = [];
    for (const one of ribbons) {
      const isOut = only !== null && only !== one;
      gl.uniform4f(on.paint.paint, ...one.color, isOut ? 0.16 : 1);
      gl.drawArrays(gl.TRIANGLES, one.from, one.count);
      // All the names at once would hide the mountain.
      const isQuiet = !only && one.leg.hasAttribute('data-quiet');
      const at = isOut || isQuiet ? null : seen(one.at);
      one.box = at && placed(...at, one.long, taken);
      one.name.hidden = !one.box;
      if (!one.box) continue;
      taken.push(one.box);
      const {left, top} = one.box;
      one.name.style.transform = `translate(${left.toFixed(1)}px, ${top.toFixed(1)}px)`;
    }
  };
  const again = (): void => {
    asked ||= requestAnimationFrame(draw);
  };
  const look = (right: number, up: number): void => {
    turn += right;
    tilt = clamp(tilt + up, ...TILTS);
    again();
  };

  /** Only this one, with what there is to know of it. All of them when it was this one already. */
  const choose = (one: Ribbon | null): void => {
    only = only === one ? null : one;
    for (const other of ribbons)
      other.leg.setAttribute('aria-pressed', String(other === only));
    about.hidden = !only;
    about.replaceChildren(
      ...Array.from(only?.leg.children || [], (part) => part.cloneNode(true)),
    );
    about.className = `mt-about ${only?.name.className || ''}`;
    again();
  };
  /** What is under a finger: a name, or else the nearest run or lift. */
  const under = (x: number, y: number): Ribbon | null => {
    const named = ribbons.find(
      ({box}) =>
        box &&
        x >= box.left &&
        x <= box.left + box.long &&
        y >= box.top &&
        y <= box.top + TALL,
    );
    if (named) return named;
    const far = ribbons.map((one) =>
      Math.min(
        ...one.spots.map((spot) => {
          const at = seen(spot);
          return at ? Math.hypot(at[0] - x, at[1] - y) : Infinity;
        }),
      ),
    );
    const least = Math.min(...far);
    return least <= NEAR ? ribbons[far.indexOf(least)] : null;
  };

  for (const one of ribbons)
    one.leg.addEventListener(
      'click',
      () => {
        choose(one);
        // On a phone the legend is longer than the screen.
        host.scrollIntoView({
          block: 'nearest',
          behavior: calm() ? 'instant' : 'smooth',
        });
      },
      {signal},
    );
  // A finger that goes up or down scrolls the page (touch-action), and the browser takes it back.
  let last: [number, number] | null = null;
  let gone = 0; // pixels since it came down: with only a few of them it was a tap
  canvas.addEventListener(
    'pointerdown',
    (event) => {
      last = [event.clientX, event.clientY];
      gone = 0;
      canvas.setPointerCapture(event.pointerId);
    },
    {signal},
  );
  canvas.addEventListener(
    'click',
    (event) => {
      if (gone < 8) choose(under(event.offsetX, event.offsetY));
    },
    {signal},
  );
  canvas.addEventListener(
    'pointermove',
    (event) => {
      if (!last) return;
      const [x, y] = [event.clientX - last[0], event.clientY - last[1]];
      last = [event.clientX, event.clientY];
      gone += Math.hypot(x, y);
      look(x * 0.007, y * 0.005);
    },
    {signal},
  );
  for (const name of ['pointerup', 'pointercancel'] as const)
    canvas.addEventListener(
      name,
      () => {
        last = null;
      },
      {signal},
    );
  canvas.addEventListener(
    'keydown',
    (event) => {
      const way = {
        ArrowLeft: [-0.12, 0],
        ArrowRight: [0.12, 0],
        ArrowUp: [0, 0.08],
        ArrowDown: [0, -0.08],
      }[event.key];
      if (!way) return;
      event.preventDefault();
      look(way[0], way[1]);
    },
    {signal},
  );
  for (const button of host.querySelectorAll<HTMLElement>('[data-closer]'))
    button.addEventListener(
      'click',
      () => {
        zoom = clamp(zoom * 1.25 ** Number(button.dataset.closer), 0.8, 3);
        again();
      },
      {signal},
    );
  host.querySelector('[data-again]')?.addEventListener(
    'click',
    () => {
      ({turn, tilt} = START);
      zoom = 1;
      again();
    },
    {signal},
  );
  // A phone that was put away may come back with nothing of it.
  canvas.addEventListener(
    'webglcontextlost',
    (event) => {
      event.preventDefault();
      scene = null;
    },
    {signal},
  );
  canvas.addEventListener(
    'webglcontextrestored',
    () => {
      scene = sceneOf(gl, block, strip);
      again();
    },
    {signal},
  );
  const resized = new ResizeObserver(again);
  resized.observe(canvas);
  signal.addEventListener('abort', () => {
    resized.disconnect();
    cancelAnimationFrame(asked);
    // A browser keeps only a few of these, and throws away the oldest.
    gl.getExtension('WEBGL_lose_context')?.loseContext();
  });
  draw();
  return true;
};

const initMap = async (host: HTMLElement): Promise<void> => {
  const signal = pageSignal();
  try {
    const answer = await fetch(host.dataset.mountain || '', {signal});
    if (!answer.ok) throw new Error(String(answer.status));
    const file = (await answer.json()) as File;
    if (signal.aborted || show(host, file)) return;
  } catch {
    if (signal.aborted) return;
  }
  host.classList.add('is-flat');
  host.querySelector('.mt-flat')?.removeAttribute('hidden');
};

const initWeather = async (card: HTMLElement): Promise<void> => {
  const old = card.querySelector<HTMLElement>('[data-mountain-sky]');
  try {
    const answer = await fetch(card.dataset.mountainWeather || '', {
      credentials: 'same-origin',
      signal: pageSignal(),
    });
    const fresh = answer.ok ? parse(await answer.text()) : null;
    if (old && fresh) morph(old, fresh);
  } catch {
    // No signal, or a page that they have left: the weather stays as it was.
  }
};

export const initMountain = (): void => {
  const host = document.querySelector<HTMLElement>('[data-mountain]');
  if (host) void initMap(host);
  const card = document.querySelector<HTMLElement>('[data-mountain-weather]');
  if (card) void initWeather(card);
};
