// The slow clap (Lipis, 2026-12-28). When whoever counts has gone quiet for too long
// (live_store.SILENT), the stand starts to clap, slowly and then faster, like a crowd that
// waits. Their own phone claps too, and shakes, until they are back; and everybody who
// watches can join in with a tap. The claps of all of them add up on the server, which says
// with every answer how many there have been (X-Claps).
import {later} from '../common/page';
import {ask} from './live-part';
import {clap} from './live-sound';

const SLOW = 1150; // from one clap to the next, at first
const FAST = 380;
const ROUND = 12; // claps, each a little sooner than the one before
const REST = 5000; // and then they wait for a moment
const LOUDEST = 14; // people, for the ear
const SEND = 1200; // the taps of one phone, together
const MOST = 20; // of them at once (live_store.MAX_CLAPS)

export class Claps {
  /** How many times everybody has clapped. */
  total = 0;
  private count = 0; // in this round
  private isOn = false;
  private beatId = 0;
  private mine = 0; // that the server hasn't heard yet
  private readonly beat: (people: number) => void;

  /** beat: what one clap of the crowd does on this page. */
  constructor(beat: (people: number) => void) {
    this.beat = beat;
  }

  /** They wait, or whoever counts is back. */
  set(isOn: boolean): void {
    if (isOn === this.isOn) return;
    this.isOn = isOn;
    window.clearTimeout(this.beatId);
    this.count = this.total = 0;
    if (isOn) this.next();
  }

  private next(): void {
    if (!this.isOn) return;
    if (this.count === ROUND) {
      this.count = 0;
      this.beatId = later(() => this.next(), REST);
      return;
    }
    // The potatoes are always there. Every few taps are one more pair of hands.
    this.beat(Math.min(LOUDEST, 3 + Math.floor(this.total / 4)));
    const part = this.count / ROUND;
    this.count += 1;
    this.beatId = later(() => this.next(), SLOW - (SLOW - FAST) * part);
  }

  /** Somebody in the stand joins in. */
  join(url: string, token: string): void {
    clap(2);
    this.total += 1;
    if (!this.mine) later(() => void this.send(url, token), SEND);
    this.mine = Math.min(MOST, this.mine + 1);
  }

  private async send(url: string, token: string): Promise<void> {
    const body = new FormData();
    body.set('csrf_token', token);
    body.set('times', String(this.mine));
    this.mine = 0;
    const answer = await ask(url, body);
    if (answer) this.hear(answer.claps);
  }

  /** What the server says, unless this phone is ahead of it. */
  hear(total: number): void {
    if (this.isOn && total > this.total) this.total = total;
  }
}
