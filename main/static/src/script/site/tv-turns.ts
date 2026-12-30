// Whose turn it is, of the ads that wait to go on the screen (tv.ts). control/tv_spots.py has
// them in the order that suits whoever is watching, but not all of them get there: the shows
// have some of them already. So how far apart two ads for what is for sale are is counted here,
// by what has really been on. Somebody that we have no news about would see little else.
const APART = 3; // others between two of them

export type Ad = {kind: string; isSale: boolean};

export class Turns<One> {
  private readonly read: (one: One) => Ad;
  private others = APART; // that have been on since the last one for sale

  constructor(read: (one: One) => Ad) {
    this.read = read;
  }

  /** More of them. What is for sale and still waits for its turn doesn't come in again. */
  add(queue: One[], more: One[]): void {
    const ads = queue.map(this.read);
    const waits = new Set(
      ads.filter(({isSale}) => isSale).map(({kind}) => kind),
    );
    queue.push(...more.filter((one) => !waits.has(this.read(one).kind)));
  }

  /** Takes the next one out of the queue. What a show has told goes by, and what is for sale
   * waits, for as long as there is something else. */
  next(queue: One[], isTold: (kind: string) => boolean): One | null {
    const left = queue.filter((one) => !isTold(this.read(one).kind));
    const isSale = (one: One): boolean => this.read(one).isSale;
    const one =
      left.find((it) => this.others >= APART || !isSale(it)) ?? left[0];
    const gone = queue.splice(0, one ? queue.indexOf(one) : queue.length);
    if (!one) return null;
    queue.shift();
    queue.unshift(...gone.filter((it) => left.includes(it)));
    this.others = isSale(one) ? 0 : this.others + 1;
    return one;
  }
}
