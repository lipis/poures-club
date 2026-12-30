// What is being read next to a picture that stays on the screen, on the hidden /picasso/
// and /day-lewis/. The picture stays with CSS alone (.legend-walk in legends.css).
import {pageSignal} from '../common/page';

/** Calls turn with the step that is being read, the first one and then every other. */
export const readAlong = (
  picture: Element,
  steps: HTMLElement[],
  turn: (step: HTMLElement) => void,
): void => {
  let on = -1;
  let frame = 0;
  // The one whose top has passed the line where the eye is: over the middle of the
  // room there is for the text, which on a phone starts under the picture.
  const read = (): void => {
    frame = 0;
    const {right, bottom} = picture.getBoundingClientRect();
    const rects = steps.map((step) => step.getBoundingClientRect());
    const from = rects[0].left > right ? 0 : Math.min(bottom, innerHeight);
    const line = from + (innerHeight - from) * 0.62;
    const last = rects.filter(({top}) => top < line).length - 1;
    const next = Math.max(0, last);
    // Not before the picture itself is here.
    if (next === on || (on < 0 && last < 0)) return;
    on = next;
    steps.forEach((step, i) => step.classList.toggle('is-on', i === on));
    turn(steps[on]);
  };
  const soon = (): void => {
    if (!frame) frame = requestAnimationFrame(read);
  };
  const signal = pageSignal();
  window.addEventListener('scroll', soon, {passive: true, signal});
  window.addEventListener('resize', soon, {signal});
  soon();
};
