// The works of art on Poures TV (templates/tv/spot/painting.html, control/tv_gallery.py). A
// painting is on from so close that nobody knows what it is, and whoever sits at the table has a
// few seconds to guess. Then the camera goes back until all of it is on the wall, and only then
// comes its label. The canvas that is ours paints itself in the meantime, from one picture to the
// next, and the label says which one it is.
import {all} from '../common/dom';
import {later} from '../common/page';
import {type Spec, strokesOf} from './brush';
import {Easel} from './easel';
import {still} from './eggs';

const CLOSE = 2.1; // times closer than where it would just fill the screen
const CREEP = 0.88; // of that is left when the camera begins to go back
const LOOK = 7000; // ms from so close
const BACK = 3400; // and on the way back
const NEAR = 'is-near';

/** The place of a painting when the camera is that close to the point where it begins. Its edges
 * stay out of the screen: there is no wall in sight. */
const placed = (frame: HTMLElement, close: number): string => {
  const wall = frame.offsetParent ?? frame;
  const [x, y] = (frame.dataset.gaAt || '50 50').split(' ').map(Number);
  const scale =
    close *
    Math.max(
      wall.clientWidth / frame.offsetWidth,
      wall.clientHeight / frame.offsetHeight,
    );
  const shift = (at: number, start: number, size: number, room: number) =>
    Math.min(
      -start,
      Math.max(
        room - start - size * scale,
        room / 2 - start - (at / 100) * size * scale,
      ),
    );
  const right = shift(x, frame.offsetLeft, frame.offsetWidth, wall.clientWidth);
  const down = shift(y, frame.offsetTop, frame.offsetHeight, wall.clientHeight);
  return `translate(${right}px, ${down}px) scale(${scale})`;
};

const stepBack = (frame: HTMLElement, spot: HTMLElement): void => {
  if (still() || !frame.offsetWidth) return;
  const image = frame.querySelector('img');
  const frames = (): Keyframe[] => [
    {transform: placed(frame, CLOSE), easing: 'linear'},
    {
      transform: placed(frame, CLOSE * CREEP),
      offset: LOOK / (LOOK + BACK),
      easing: 'cubic-bezier(0.65, 0, 0.3, 1)',
    },
    {transform: 'none'},
  ];
  spot.classList.add(NEAR);
  const camera = frame.animate(frames(), {
    duration: LOOK + BACK,
    fill: 'backwards',
  });
  camera.addEventListener('finish', () => spot.classList.remove(NEAR));
  // Nobody guesses anything before it is here.
  if (image && !image.complete) {
    camera.pause();
    image.addEventListener('load', () => camera.play(), {once: true});
  }
  // The screen may get another size in the middle of it.
  const watch = new ResizeObserver(() => {
    if (!frame.isConnected || camera.playState === 'finished')
      watch.disconnect();
    else (camera.effect as KeyframeEffect).setKeyframes(frames());
  });
  watch.observe(spot);
};

const paintOurs = (canvas: HTMLCanvasElement, spot: HTMLElement): void => {
  const {
    paints,
    pictures,
    seconds,
  }: {
    paints: Record<string, string>;
    pictures: Spec[][];
    seconds: number[];
  } = JSON.parse(canvas.dataset.gaCanvas || '{}');
  const easel = new Easel(canvas);
  const lines = all('.ga-lines span', spot);
  const show = (index: number): void => {
    if (!canvas.isConnected) return; // they have skipped it
    easel.show(strokesOf(pictures[index], paints));
    lines.forEach((line, at) => {
      line.classList.toggle('is-on', at === index);
    });
  };
  show(0);
  let at = seconds[0];
  for (let index = 1; index < pictures.length; index += 1) {
    later(() => show(index), at * 1000);
    at += seconds[index];
  }
};

/** It is on. */
export const openGallery = (spot: HTMLElement): void => {
  for (const frame of all('[data-ga-at]', spot)) stepBack(frame, spot);
  for (const canvas of all<HTMLCanvasElement>('[data-ga-canvas]', spot))
    paintOurs(canvas, spot);
};
