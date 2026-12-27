// The digital rain of the Agents, on every canvas[data-rain]: behind the cover
// of their page and of their slide in the tour, and all over the window of their
// invitation. It falls only while it's on screen, and stands still for whoever
// asked for less motion.
import {all} from '../common/dom';
import {every} from '../common/page';

const GLYPHS = 'ΠΟΥΡΕΣアカサタナハマヤラワ0123456789';
const SIZE = 17;

const rainOn = (canvas: HTMLCanvasElement, still: boolean): void => {
  const pen = canvas.getContext('2d');
  if (!pen) return;
  let drops: number[] = [];
  const fall = () => {
    pen.fillStyle = 'rgba(33, 37, 41, 0.14)'; // oc-gray-9
    pen.fillRect(0, 0, canvas.width, canvas.height);
    pen.font = `${SIZE}px monospace`;
    drops.forEach((drop, i) => {
      pen.fillStyle = Math.random() < 0.06 ? '#d3f9d8' : '#40c057'; // oc-green-1, oc-green-6
      const glyph = GLYPHS[Math.floor(Math.random() * GLYPHS.length)];
      pen.fillText(glyph, i * SIZE, drop * SIZE);
      const out = drop * SIZE > canvas.height && Math.random() > 0.97;
      drops[i] = out ? 0 : drop + 1;
    });
  };
  const frame = () => {
    const {offsetWidth, offsetHeight} = canvas;
    if (!offsetWidth || document.hidden) return;
    if (canvas.width !== offsetWidth || canvas.height !== offsetHeight) {
      canvas.width = offsetWidth;
      canvas.height = offsetHeight;
      drops = Array.from(
        {length: Math.ceil(offsetWidth / SIZE)},
        () => (Math.random() * offsetHeight) / SIZE,
      );
      // It has been raining for a while.
      for (let i = 0; i < 40; i += 1) fall();
    }
    if (!still) fall();
  };
  frame();
  every(frame, 60);
};

export const initRain = (): void => {
  const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  for (const canvas of all<HTMLCanvasElement>('canvas[data-rain]')) {
    rainOn(canvas, still);
  }
};
