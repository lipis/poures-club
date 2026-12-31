// Whose turn it is, of the ads that wait to go on the screen (tv.ts). control/tv_spots.py has
// them in the order that suits whoever is watching, a few at a time. It doesn't know which of
// them have been on: the shows have some of them already, and a TV that nobody touches goes
// through all of them many times in a night. So that is counted here. The kind that hasn't been
// on for longest is next, and what is for sale has some others in between: somebody that we have
// no news about would see little else. What begins at an hour comes again after a few others,
// until it has begun.
const APART = 3; // others between two of what is for sale
const OFTEN = 4; // others, and what everybody waits for comes again

export type Ad = {
  kind: string;
  isSale: boolean;
  isSoon?: boolean; // it begins at an hour,
  isOver?: boolean; // and that has come
};

export class Turns<One> {
  private readonly read: (one: One) => Ad;
  private readonly had: string[] = []; // the kinds that have been on, the last one at the end
  private others = APART; // that have been on since the last one for sale

  constructor(read: (one: One) => Ad) {
    this.read = read;
  }

  /** More of them. No kind waits twice: the new one has the news, and the turn of the old one. */
  add(queue: One[], more: One[]): void {
    for (const one of more) {
      const {kind} = this.read(one);
      const at = queue.findIndex((it) => this.read(it).kind === kind);
      if (at < 0) queue.push(one);
      else queue[at] = one;
    }
  }

  /** Whether it begins soon, and so many others have been on since they saw it last. */
  private isCalling(one: One): boolean {
    const {kind, isSoon} = this.read(one);
    const at = this.had.indexOf(kind);
    return Boolean(isSoon) && (at < 0 || this.had.length - 1 - at >= OFTEN);
  }

  /** Takes the next one out of the queue. What a show has told goes by, and what is for sale
   * waits, for as long as there is something else. */
  next(queue: One[], isTold: (kind: string) => boolean): One | null {
    const left = queue.filter((it) => {
      const {kind, isOver} = this.read(it);
      return !isOver && !isTold(kind);
    });
    const free = left.filter(
      (one) => this.others >= APART || !this.read(one).isSale,
    );
    // The ones that haven't been on at all are before the rest, in the order that they came.
    const turn = (one: One): number => this.had.indexOf(this.read(one).kind);
    const [first] = (free.length ? free : [...left]).sort(
      (a, b) => turn(a) - turn(b),
    );
    const one = left.find((it) => this.isCalling(it)) ?? first;
    queue.splice(0, queue.length, ...left.filter((it) => it !== one));
    if (!one) return null;
    const {kind, isSale} = this.read(one);
    if (this.had.includes(kind)) this.had.splice(this.had.indexOf(kind), 1);
    this.had.push(kind);
    this.others = isSale ? 0 : this.others + 1;
    return one;
  }
}
