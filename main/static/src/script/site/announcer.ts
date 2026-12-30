// What he says in the video that a special poker night begins with (main/announcer.py), and
// what we write next to him: the same on the screen of the host (deal-show.ts) and on Poures
// TV (poker-tv-final.ts).
import {isStill} from './tv';

const EACH = 3; // seconds, at most, for one of those who play

export interface Deal {
  video: string;
  title: string;
  from: number;
  table: [from: number, until: number];
  deal: number;
  roar: number;
  until: number;
  says: [from: number, text: string][];
}

/** His words at a second of the video. */
export const saysAt = ({says}: Deal, second: number): string =>
  says.filter(([from]) => from <= second).at(-1)?.[1] ?? '';

/** While he presents a table of his own we present ours, one by one: which of so many it is.
 * null while he doesn't. */
export const guestAt = (
  {table: [from, until]}: Deal,
  second: number,
  many: number,
): number | null => {
  if (second < from || second >= until) return null;
  const each = Math.min(EACH, (until - from) / (many || 1));
  return Math.floor((second - from) / each);
};

/** The last words, in two lines wherever they don't fit in one. */
export const lastWords = (): (Node | string)[] =>
  ['SHUFFLE UP', 'AND DEAL!'].flatMap((line, n) => {
    const half = document.createElement('span');
    half.append(line);
    return n ? [' ', half] : [half];
  });

/** The sign next to him: a word of his, or somebody who plays. */
export class Sign {
  private readonly el: HTMLElement;
  private shows: string | null = null;

  constructor(el: HTMLElement) {
    this.el = el;
  }

  /** key: the same one again changes nothing. */
  write(key: string, ...what: (Node | string)[]): void {
    if (key === this.shows) return;
    this.shows = key;
    this.el.replaceChildren(...what);
    if (!key || isStill()) return;
    this.el.animate(
      [
        {transform: 'scale(1.7)', opacity: 0},
        {transform: 'scale(0.96)', opacity: 1, offset: 0.7},
        {transform: 'none'},
      ],
      {duration: 340, easing: 'cubic-bezier(0.2, 0.8, 0.2, 1)'},
    );
  }
}
