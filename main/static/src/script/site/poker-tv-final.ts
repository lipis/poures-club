// The presentation of a poker night on Poures TV (tv/night/final.html): the announcer in his
// own video (main/announcer.py), with our lights around him and whoever plays under him. Then
// the channel turns to the table. It says nothing out loud until somebody asks for the sound,
// and a video that won't play keeps nobody waiting.
import {all} from '../common/dom';
import {type Deal, guestAt, lastWords, Sign, saysAt} from './announcer';
import {Tape} from './tape';

const PATIENCE = 8; // seconds for the player to say something
const STUCK = 7; // that it doesn't play, once it has
const HUSH = 2; // that it doesn't play out loud, and then it is quiet

export class Final {
  readonly deal: Deal;
  hasPlayed = false; // to the end, or almost
  private readonly box: HTMLElement;
  private readonly sign: Sign;
  private tape: Tape | null = null;
  private isLoud = false;
  private startedAt = 0;
  private stillFrom = 0; // since when it could play and doesn't

  constructor(box: HTMLElement, deal: Deal) {
    this.box = box;
    this.deal = deal;
    this.sign = new Sign(
      box.querySelector('[data-nt-final-word]') as HTMLElement,
    );
  }

  /** gone: how many seconds of him they have missed already. */
  start(isLoud: boolean, gone = 0): void {
    this.stop();
    this.hasPlayed = false;
    this.isLoud = isLoud;
    this.startedAt = performance.now();
    this.stillFrom = this.startedAt;
    this.sign.write('');
    const {video, title, from} = this.deal;
    const second = from + Math.max(0, Math.floor(gone));
    this.tape = new Tape(video, title, second, isLoud);
    this.box
      .querySelector('[data-nt-final-screen]')
      ?.replaceChildren(this.tape.player);
  }

  loud(isLoud: boolean): void {
    this.isLoud = isLoud;
    this.tape?.loud(isLoud);
  }

  /** What there is at this moment. false: it is over, or it won't be. */
  play(stage: HTMLElement): boolean {
    const {tape, deal} = this;
    if (!tape || tape.isBroken) return false;
    const at = performance.now();
    const {second} = tape;
    if (second === null) {
      if (!tape.isReady) {
        this.stillFrom = at;
        return at - this.startedAt < PATIENCE * 1000;
      }
      const still = (at - this.stillFrom) / 1000;
      if (this.hasPlayed) return still < HUSH;
      // Out loud it may want a tap of their own on it. Quiet it wants nothing.
      if (this.isLoud && (tape.isStuck || still > HUSH)) {
        this.isLoud = false;
        tape.whisper();
      }
      return still < STUCK;
    }
    if (second < deal.from - 1) return true;
    this.stillFrom = at;
    this.hasPlayed = second >= deal.deal;
    this.box.classList.toggle('is-roar', second >= deal.roar);
    const guest = guestAt(deal, second, all('.nt-head', stage).length);
    this.box.classList.toggle('is-table', guest !== null);
    if (guest === null) {
      const says = saysAt(deal, second);
      this.sign.write(says, says);
    } else this.present(stage, guest);
    return second < deal.until;
  }

  /** The end, with the whole screen for it. */
  bow(): void {
    this.stop();
    this.sign.write('all of it', ...lastWords());
  }

  stop(): void {
    this.tape?.stop();
    this.tape = null;
    this.box.classList.remove('is-table', 'is-roar');
  }

  /** One of those at the table, as they sit there (tv/night/room.html). */
  private present(stage: HTMLElement, at: number): void {
    const face = all('.nt-head', stage)[at];
    const name = all('.nt-plate b', stage)[at];
    if (!face || !name) this.sign.write('');
    else
      this.sign.write(`one ${at}`, face.cloneNode(true), name.cloneNode(true));
  }
}
