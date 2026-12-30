// The buttons that keep the score of a live match: on the page of its chair (live/pad.html)
// and right under the broadcast (live/strip.html).
//
// A tap posts its button with fetch and gets the live part of its page back. Taps go one
// after the other, each saying which score it saw, so that two phones never count the same
// point; with no signal the page says so and sends the tap again by itself, with the same
// mark, so it counts once. When somebody else has just said the same, the page says who
// (live_score.already()), and one more tap counts.
import {all} from '../common/dom';
import {morph, parse} from '../common/morph';
import {later, pageSignal} from '../common/page';
import {send} from '../common/send';
import {carryOn, isFormMissing} from './contact-pick';
import {changeFix, openFix} from './live-fix';
import {ask} from './live-part';

const AGAIN = 2000; // before a lost tap is sent again
// Points can come as fast as somebody taps them, to catch up with the match. For the
// rest, the same button again within this is a slip of the finger.
const COUNTS = /^(point|game|undo|redo)/;
const TWICE = 700;
const NO = [50, 70, 50]; // how a tap that doesn't count feels
const UMPIRE = 'pad-umpire'; // the box that says who the umpire is
const AHEAD = 1200; // and when it is fetched, so that it opens full

interface Page {
  root: HTMLElement;
  /** The page as it is after a tap. */
  show: (html: string) => void;
  /** Something else came back: it isn't theirs any more (403), the match is gone (404), or
   * the page is too old. */
  leave: (status: number) => void;
  /** Asks for the page again, whatever it has now. */
  again: () => void;
  tapped?: () => void;
}

export class Pad {
  readonly waiting: string[] = []; // the taps that haven't been answered yet
  countedAt = 0; // when a point or a game was last tapped
  private readonly page: Page;
  private queue = Promise.resolve();
  private last = {value: '', at: 0};
  private told = ''; // the step on which they read that somebody else said the same
  private role = '';

  constructor(page: Page) {
    this.page = page;
    const {root} = page;
    root.addEventListener('submit', (event) => this.submit(event));
    root.addEventListener('change', ({target}) => changeFix(target as Element));
    root.addEventListener('click', (event) => this.click(event));
    this.changed();
    // Back from Google, where their contacts are: this is the only form here for one.
    if (isFormMissing()) void this.backToUmpire();
  }

  /** Nobody else changes the page now: taps are on their way, or one of the boxes that
   * change with it is open. */
  get isBusy(): boolean {
    const {root} = this.page;
    return Boolean(
      this.waiting.length || root.querySelector('.pad dialog[open]'),
    );
  }

  open(id: string): void {
    const box = this.page.root.querySelector<HTMLDialogElement>(`#${id}`);
    if (!box || box.open) return;
    if (id === 'pad-fix') openFix(box);
    box.showModal();
    box.scrollTop = 0; // not where it was left
  }

  /** After the page has changed: somebody else may keep the score now, and then the box
   * that says who has other things in it. Open, it closes: they are in the chair. */
  changed(): void {
    const button =
      this.page.root.querySelector<HTMLElement>('[data-live-umpire]');
    const role = button?.closest('.pad-role')?.textContent ?? '';
    if (role === this.role) return;
    if (this.role) this.umpireBox().close();
    this.role = role;
    const url = button?.dataset.liveUmpire;
    if (url) later(() => void this.fillUmpire(url), AHEAD);
  }

  /** Who the umpire is from now on (control/live.live_umpire_box()). */
  private openUmpire(): void {
    const button =
      this.page.root.querySelector<HTMLElement>('[data-live-umpire]');
    if (!button) return;
    if (!this.umpireBox().open) this.open(UMPIRE);
    void this.fillUmpire(button.dataset.liveUmpire || '');
  }

  /** The box as they left it, and it opens with everything in it. */
  private async backToUmpire(): Promise<void> {
    const button =
      this.page.root.querySelector<HTMLElement>('[data-live-umpire]');
    if (!button) return;
    await this.fillUmpire(button.dataset.liveUmpire || '');
    if (!this.umpireBox().firstElementChild) return;
    this.open(UMPIRE);
    carryOn();
  }

  private umpireBox(): HTMLDialogElement {
    const {root} = this.page;
    const old = root.querySelector<HTMLDialogElement>(`#${UMPIRE}`);
    if (old) return old;
    const box = document.createElement('dialog');
    box.id = UMPIRE;
    box.className = 'ask pad-box pad-umpire';
    root.append(box);
    return box;
  }

  private async fillUmpire(url: string): Promise<void> {
    const answer = await ask(url);
    const box = this.umpireBox();
    const fresh = answer?.status === 200 ? parse(answer.html.trim()) : null;
    const old = box.firstElementChild;
    if (fresh && old) morph(old, fresh);
    else if (fresh) box.append(document.importNode(fresh, true));
    // No signal and nothing to show, or it isn't theirs to say any more.
    else if (answer || !old) box.close();
  }

  /** How many taps of a button are still on their way: '+2' on the half itself. */
  private showWaiting(): void {
    for (const button of all<HTMLButtonElement>('.pad-tap', this.page.root)) {
      const half = button.closest<HTMLElement>('.pad-side');
      if (!half) continue;
      const count = this.waiting.filter((one) => one === button.value).length;
      if (count > 1) half.dataset.more = `+${count}`;
      else delete half.dataset.more;
    }
  }

  private submit(event: SubmitEvent): void {
    const form = event.target as HTMLFormElement;
    const button = event.submitter as HTMLButtonElement | null;
    if (!button || form.dataset.liveForm === undefined) return;
    event.preventDefault();
    const now = Date.now();
    const {value} = button;
    const isAgain = value === this.last.value && now - this.last.at < TWICE;
    if (isAgain && !COUNTS.test(value)) return;
    this.last = {value, at: now};
    if (COUNTS.test(value)) this.countedAt = now;
    navigator.vibrate?.(12);
    this.page.tapped?.();
    const seen = button.matches('.pad-tap')
      ? (button.parentElement ?? button)
      : button;
    seen.classList.add('is-tapped');
    later(() => seen.classList.remove('is-tapped'), 250);
    button.closest('dialog')?.close();
    this.press(value, form);
  }

  /** One tap, after those before it. */
  press(value: string, form = this.form): void {
    this.waiting.push(value);
    this.showWaiting();
    this.queue = this.queue
      .then(() => this.tap(form, value))
      .finally(() => {
        this.waiting.shift();
        this.showWaiting();
      });
  }

  private get form(): HTMLFormElement {
    return this.page.root.querySelector('.pad-form') as HTMLFormElement;
  }

  /** What one of its hidden fields says by now. */
  private field(name: string): string {
    const input = this.form?.querySelector<HTMLInputElement>(`[name=${name}]`);
    return input?.value ?? '';
  }

  private async tap(form: HTMLFormElement, value: string): Promise<void> {
    const {root, show, leave} = this.page;
    const mark = Math.random().toString(36).slice(2, 14);
    while (!pageSignal().aborted) {
      const body = new FormData(form);
      body.set('do', value);
      body.set('mark', mark);
      // The step of the score that is on the page by now. The box of the umpire has none.
      body.set('seen', this.field('seen'));
      body.set('sure', this.told);
      const answer = await ask(form.action, body);
      if (answer && answer.status < 500) {
        root.classList.remove('is-lost');
        if (answer.status !== 200) {
          leave(answer.status);
          return;
        }
        root.querySelector('.pad-error')?.remove(); // of the tap before this one
        show(answer.html);
        this.told = this.field('sure') || this.told;
        if (root.querySelector('.pad-error')) navigator.vibrate?.(NO);
        return;
      }
      root.classList.add('is-lost');
      await new Promise((resolve) => window.setTimeout(resolve, AGAIN));
    }
  }

  private click(event: Event): void {
    const target = event.target as Element;
    const button = target.closest<HTMLElement>('button');
    if (target instanceof HTMLDialogElement) target.close();
    else if (target.closest('.pad .lb')) this.open('pad-fix');
    else if (button?.dataset.liveOpen) {
      button.closest('dialog')?.close();
      this.open(button.dataset.liveOpen);
    } else if (button?.dataset.liveUmpire) this.openUmpire();
    else if (button?.matches('[data-live-close]')) {
      button.closest('dialog')?.close();
    } else if (button?.matches('[data-live-send]')) {
      void send(button, button.dataset.liveSend || '', button.dataset.text);
    } else if (button?.dataset.fixBy) {
      navigator.vibrate?.(8);
      changeFix(button);
    } else if (button?.dataset.liveBy) this.countBy(button);
    else if (target.closest('.pad-box summary')) {
      // What opens would be under the edge of the box.
      const opened = target.closest('details');
      later(
        () => opened?.scrollIntoView({block: 'nearest', behavior: 'smooth'}),
        50,
      );
    }
  }

  /** Points, games or sets: for this match only, and control/live.py reads it. */
  private countBy(button: HTMLElement): void {
    // biome-ignore lint/suspicious/noDocumentCookie: the server reads it
    document.cookie = `live-by=${button.dataset.liveBy}; path=/; max-age=86400; samesite=lax`;
    for (const other of all('[data-live-by]', button.parentElement ?? button))
      other.setAttribute('aria-pressed', String(other === button));
    this.page.again();
  }
}
