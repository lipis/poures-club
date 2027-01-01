// The guide (templates/guide.html). A drawing draws itself the first time that
// somebody gets to it: the picture is a file of Excalidraw with an element to a
// child, in the order that they were drawn (bin/guide_drawings.mjs), so here they
// come again one by one, with the pointer of whoever draws on the line. Without
// this script, or for whoever wants no movement, the pictures are just there.
// And the list of what is in it says where somebody is.
import {all} from '../common/dom';
import {pageSignal, whenSeen} from '../common/page';

const SHORT_MS = 1300;
const LONG_MS = 3000;
const EACH_MS = 14; // for every element, between the two
const NEAR = 0.3; // how much of the way to the line the pointer goes in a frame
const SEEN = 0.35; // it begins when that much of it is on the screen,
const FULL = 0.45; // or when it has that much of the screen, for the long ones of a phone

const calm = (): boolean =>
  matchMedia('(prefers-reduced-motion: reduce)').matches;

const pointer = (name: string): HTMLElement => {
  const pen = document.createElement('div');
  pen.className = 'book-pen';
  pen.innerHTML =
    '<svg viewBox="0 0 20 20" aria-hidden="true"><path d="M2 2l5.5 15.5 3-6.5 6.5-3z" fill="currentColor" stroke="var(--oc-white)" stroke-width="1.5" stroke-linejoin="round"/></svg><b></b>';
  const label = pen.querySelector('b');
  if (label) label.textContent = name;
  return pen;
};

/** A shape of the picture: what it is filled with, and its lines. */
class Shape {
  private readonly lines: SVGPathElement[];
  private readonly fills: SVGPathElement[];

  constructor(readonly element: SVGElement) {
    const paths =
      element instanceof SVGPathElement
        ? [element]
        : all<SVGPathElement>('path', element);
    const hasLine = (path: SVGPathElement): boolean => {
      const stroke = path.closest('[stroke]')?.getAttribute('stroke');
      return !!stroke && stroke !== 'none';
    };
    this.lines = paths.filter(hasLine);
    this.fills = paths.filter((path) => !hasLine(path));
    element.style.visibility = 'hidden';
  }

  /** This much of it, from 0 to 1. Says where the pen is. */
  draw(share: number): DOMPoint | null {
    this.element.style.visibility = '';
    for (const fill of this.fills) fill.style.opacity = `${share * share}`;
    for (const line of this.lines) {
      line.setAttribute('pathLength', '1');
      line.style.strokeDasharray = '1';
      line.style.strokeDashoffset = `${1 - share}`;
    }
    const line = this.lines[0];
    return line ? line.getPointAtLength(line.getTotalLength() * share) : null;
  }

  done(): void {
    this.element.style.visibility = '';
    for (const path of [...this.fills, ...this.lines]) {
      path.style.removeProperty('opacity');
      path.style.removeProperty('stroke-dasharray');
      path.style.removeProperty('stroke-dashoffset');
      path.removeAttribute('pathLength');
    }
  }
}

const pictureOf = async (url: string): Promise<SVGSVGElement | null> => {
  const response = await fetch(url, {signal: pageSignal()});
  if (!response.ok) return null;
  const parsed = new DOMParser().parseFromString(
    await response.text(),
    'image/svg+xml',
  ).documentElement;
  return parsed instanceof SVGSVGElement
    ? document.importNode(parsed, true)
    : null;
};

const isOnScreen = (element: Element): boolean => {
  const {top, bottom} = element.getBoundingClientRect();
  return bottom > 0 && top < window.innerHeight;
};

const draw = async (art: HTMLElement): Promise<void> => {
  const image = art.querySelector('img');
  art.dataset.drawn = '';
  const svg = image
    ? await pictureOf(image.currentSrc || image.src).catch(() => null)
    : null;
  art.classList.remove('is-blank');
  // Whoever has gone past it already doesn't have to wait for it when they come back.
  if (!image || !svg || !isOnScreen(art)) return;

  const shapes = [...svg.children].map(
    (child) => new Shape(child as SVGElement),
  );
  const box = svg.viewBox.baseVal;
  const long = Math.min(LONG_MS, Math.max(SHORT_MS, shapes.length * EACH_MS));
  const pen = pointer(art.dataset.pen ?? '');
  art.style.setProperty('--long', `${long}ms`);
  art.classList.add('is-drawing');
  art.prepend(svg); // under the words
  art.append(pen);

  const signal = pageSignal();
  let from = 0;
  let begun = 0;
  let at: {x: number; y: number} | null = null;
  const step = (now: number): void => {
    if (signal.aborted) {
      finish();
      return;
    }
    begun ||= now;
    const share = Math.min(1, (now - begun) / long);
    const here = share * shapes.length;
    while (from < Math.floor(here)) shapes[from++].done();
    const point = shapes[from]?.draw(here - from);
    if (point) {
      const scale = art.clientWidth / box.width;
      const x = (point.x - box.x) * scale;
      const y = (point.y - box.y) * scale;
      at = at
        ? {x: at.x + (x - at.x) * NEAR, y: at.y + (y - at.y) * NEAR}
        : {x, y};
      pen.style.transform = `translate(${at.x}px, ${at.y}px)`;
    }
    if (share < 1) requestAnimationFrame(step);
    else finish();
  };
  // The picture itself takes its place again, which is lighter than all these lines.
  const finish = (): void => {
    pen.remove();
    const rest = (): void => {
      art.classList.remove('is-drawing');
      svg.remove();
    };
    image.decode().then(rest, rest);
  };
  requestAnimationFrame(step);
};

/** The chapter that they are in, in the list, and the strip of a phone goes along. */
const follow = (list: HTMLElement): void => {
  const links = all<HTMLAnchorElement>('a[href^="#"]', list);
  const chapters = links
    .map((link) => document.getElementById(link.hash.slice(1)))
    .filter((chapter) => chapter !== null);
  const strip = list.querySelector('ol');
  let last = '';
  const look = (): void => {
    const line = window.innerHeight * 0.4;
    const now =
      chapters.findLast(
        (chapter) => chapter.getBoundingClientRect().top < line,
      ) ?? null;
    if ((now?.id ?? '') === last) return;
    last = now?.id ?? '';
    for (const link of links) {
      if (link.hash !== `#${last}`) {
        link.removeAttribute('aria-current');
        continue;
      }
      link.setAttribute('aria-current', 'true');
      strip?.scrollTo({
        left: link.offsetLeft - (strip.clientWidth - link.offsetWidth) / 2,
        behavior: calm() ? 'auto' : 'smooth',
      });
    }
  };
  let isAsked = false;
  const later = (): void => {
    if (isAsked) return;
    isAsked = true;
    requestAnimationFrame(() => {
      isAsked = false;
      look();
    });
  };
  window.addEventListener('scroll', later, {
    passive: true,
    signal: pageSignal(),
  });
  look();
};

export const initGuide = (): void => {
  const list = document.querySelector<HTMLElement>('.book-list');
  if (!list) return;
  follow(list);
  if (calm()) return;
  for (const art of all('[data-book-art]:not([data-drawn])')) {
    art.classList.add('is-blank');
    const share = (FULL * window.innerHeight) / (art.offsetHeight || 1);
    whenSeen(art, Math.min(SEEN, share), () => void draw(art));
  }
};
