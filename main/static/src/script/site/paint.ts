// What the drawings on a canvas share (nandi.ts, tree.ts, runner.ts, hundred.ts): the
// colours of open-color.css, mixed with each other, and a few numbers.

export type Rgb = [number, number, number];
export type Colors = (name: string) => Rgb;

/** 'teal-7' as numbers. */
export const ocColors = (): Colors => {
  const style = getComputedStyle(document.documentElement);
  const known = new Map<string, Rgb>();
  return (name) => {
    let color = known.get(name);
    if (!color) {
      const hex = style.getPropertyValue(`--oc-${name}`).trim().slice(1);
      // The build may have made #ffffff shorter.
      const full = hex.length === 3 ? hex.replace(/./g, '$&$&') : hex;
      const part = (at: number): number =>
        Number.parseInt(full.slice(at, at + 2), 16) || 0;
      color = [part(0), part(2), part(4)];
      known.set(name, color);
    }
    return color;
  };
};

export const mixed = (one: Rgb, other: Rgb, part: number): Rgb => [
  one[0] + (other[0] - one[0]) * part,
  one[1] + (other[1] - one[1]) * part,
  one[2] + (other[2] - one[2]) * part,
];

export const css = ([r, g, b]: Rgb, alpha = 1): string =>
  `rgb(${Math.round(r)} ${Math.round(g)} ${Math.round(b)} / ${alpha})`;

export const clamp = (value: number, low = 0, high = 1): number =>
  Math.min(Math.max(value, low), high);

/** From 0 to 1, slowly at both ends. */
export const smooth = (value: number): number => {
  const t = clamp(value);
  return t * t * (3 - 2 * t);
};

/** Numbers that look random and are the same every time. */
export const seeded = (seed: number): (() => number) => {
  let state = seed;
  return () => {
    state = (state + 0x6d2b79f5) | 0;
    let mix = Math.imul(state ^ (state >>> 15), 1 | state);
    mix = (mix + Math.imul(mix ^ (mix >>> 7), 61 | mix)) ^ mix;
    return ((mix ^ (mix >>> 14)) >>> 0) / 4294967296;
  };
};

/** Makes a canvas as sharp as the screen, but never of more pixels than a phone or a big
 * monitor can fill in time. Its size on the page is in CSS; the drawing is in pixels of
 * the page. */
export const sharpen = (
  canvas: HTMLCanvasElement,
  most = 5e6,
): [CanvasRenderingContext2D | null, number, number] => {
  const {clientWidth: width, clientHeight: height} = canvas;
  const ratio = Math.min(
    window.devicePixelRatio || 1,
    2,
    Math.sqrt(most / Math.max(width * height, 1)),
  );
  const [wide, tall] = [Math.round(width * ratio), Math.round(height * ratio)];
  if (canvas.width !== wide || canvas.height !== tall) {
    canvas.width = wide;
    canvas.height = tall;
  }
  const paint = canvas.getContext('2d');
  paint?.setTransform(ratio, 0, 0, ratio, 0, 0);
  return [paint, width, height];
};
