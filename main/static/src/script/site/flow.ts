// The river of everybody's last twelve months (flow.html). Point at a stream or at somebody's
// name, or touch one, and the rest of the water goes pale. Where the river is, it also says
// about how many hours they did in that month. The words come from the server, already rounded.
import {all} from '../common/dom';
import {pageSignal} from '../common/page';

const NOW = 0.86; // how far along today is, as in main/flow.py
const EDGE = 8;

export const initFlow = (): void => {
  const flow = document.querySelector<HTMLElement>('[data-flow]');
  const land = flow?.querySelector<HTMLElement>('.flow-land');
  const tip = flow?.querySelector<HTMLElement>('[data-flow-tip]');
  if (!flow || !land || !tip) return;
  const spans: string[] = JSON.parse(flow.dataset.spans || '[]');
  const streams = all<SVGGElement>('[data-flow-stream]', flow);
  const people = all('.flow-people li', flow);
  const faces = all('.flow-faces span', flow);
  const signal = pageSignal();

  const pick = (n: number): void => {
    flow.classList.toggle('is-asked', n >= 0);
    for (const some of [streams, people, faces])
      some.forEach((item, i) => item.classList.toggle('is-on', i === n));
    if (n < 0) tip.hidden = true;
  };

  // On a phone the river runs down.
  const say = (n: number, {clientX, clientY}: MouseEvent): void => {
    const {left, top, width, height} = land.getBoundingClientRect();
    const [x, y] = [clientX - left, clientY - top];
    const down =
      getComputedStyle(faces[0]).display !== 'none' && height > width;
    const along = (down ? y / height : x / width) / NOW;
    const month = Math.floor(along * spans.length);
    const {name = '', says = '', months = '[]'} = streams[n].dataset;
    const [who, what] = tip.children;
    who.textContent = name;
    what.textContent =
      month < spans.length
        ? `${spans[month]}: ${JSON.parse(months)[month]}`
        : says;
    tip.hidden = false;
    const across = Math.min(
      Math.max(x - tip.offsetWidth / 2, EDGE),
      width - tip.offsetWidth - EDGE,
    );
    const over = y - tip.offsetHeight - 14;
    tip.style.translate = `${across}px ${over < 0 ? y + 22 : over}px`;
  };

  const which = ({target}: Event): number =>
    streams.findIndex((stream) => stream.contains(target as Node));

  land.addEventListener(
    'pointermove',
    (event) => {
      if (event.pointerType !== 'mouse') return;
      const n = which(event);
      pick(n);
      if (n >= 0) say(n, event);
    },
    {signal},
  );
  land.addEventListener('pointerleave', () => pick(-1), {signal});
  land.addEventListener(
    'click',
    (event) => {
      const n = which(event);
      pick(n);
      if (n >= 0) say(n, event);
    },
    {signal},
  );
  people.forEach((person, n) => {
    for (const [type, now] of [
      ['pointerenter', n],
      ['pointerleave', -1],
      ['focusin', n],
      ['focusout', -1],
    ] as const)
      person.addEventListener(type, () => pick(now), {signal});
  });
};
