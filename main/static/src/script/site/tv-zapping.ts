// Zapping: the TV changes channel by itself (Lipis, 2026-12-31: "change the channel after a few
// minutes just for fun", "just as background noise on the big TV", "to just not showing the same
// things").
//
// It is on whenever the TV is turned on. A show always gets to its end, with its ads. Then, once
// the set has been on the same channel for a few minutes, or has had all that there is on it now,
// it goes to the one with the show that this screen hasn't had for longest, and begins with it. So
// a channel with three shows doesn't come round as often as one with ten. Whoever touches
// anything is in front of it, and has a few minutes more.
//
// Whoever picks a channel stays on it. An hour later, without a touch, they have only left it on.
//
// What it never leaves is a match that somebody plays: the set of the first channel waits for its
// end, and one that is on any other channel goes there (tv-programme.ts).
const STAY = 4 * 60_000; // on a channel, and since somebody touched something
const LEFT_ON = 60 * 60_000; // a channel that they have picked

export class Zapping {
  isOn = true;
  private since = 0; // on this channel
  private touched = 0;
  private readonly had = new Map<string, number>(); // the shows, and when each was on last

  /** Another channel, or the first one. */
  arrive(at = Date.now()): void {
    this.since = at;
  }

  /** Somebody is in front of it. */
  touch(at = Date.now()): void {
    this.touched = at;
  }

  /** This show is on now. */
  see(show: string, at = Date.now()): void {
    this.had.set(show, at);
  }

  /** Nobody has touched anything on the channel that they picked. */
  isLeft(at = Date.now()): boolean {
    return at - this.touched >= LEFT_ON;
  }

  /** Then it turns by itself again. */
  wake(at = Date.now()): void {
    if (this.isLeft(at)) this.isOn = true;
  }

  /** When a show was on last. The ones that they haven't had are the oldest. */
  private when(show: string): number {
    return this.had.get(show) ?? 0;
  }

  /** Which of these shows comes next: one that they haven't had, or the one from longest ago.
   * from: the one that comes first when there are more like it. */
  pick(shows: string[], from: number): number {
    const when = (index: number): number => this.when(shows[index]);
    return shows
      .map((_, step) => (from + step) % shows.length)
      .reduce((best, one) => (when(one) < when(best) ? one : best));
  }

  /** Which channel comes after this one: the one that has that show, and the next in turn when
   * there are more like it. on: the shows of a channel, none for one that it doesn't go to. */
  next<One extends {key: string}>(
    channels: One[],
    key: string,
    on: (one: One) => string[],
  ): One | undefined {
    const at = channels.findIndex((one) => one.key === key);
    const oldest = (one: One): number =>
      Math.min(...on(one).map((show) => this.when(show)));
    return [...channels.slice(at + 1), ...channels.slice(0, Math.max(0, at))]
      .filter((one) => on(one).length > 0)
      .sort((one, other) => oldest(one) - oldest(other))[0];
  }

  /** Whether the set goes to another channel, when a show is over. next: the one that comes on
   * this channel otherwise. */
  isTime(at: number, next = ''): boolean {
    if (!this.isOn || at - this.touched < STAY) return false;
    const isOld = (this.had.get(next) ?? -1) >= this.since;
    return isOld || at - this.since >= STAY;
  }
}
