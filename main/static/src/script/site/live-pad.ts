// The buttons that keep the score of a live match: on the page of its chair (live/pad.html)
// and right under the broadcast (live/strip.html).
//
// A tap posts its button with fetch and gets the live part of its page back. Taps go one
// after the other, each saying which score it saw, so that two phones never count the same
// point; with no signal the page says so and sends the tap again by itself, with the same
// mark, so it counts once.
import {all} from '../common/dom';
import {later, pageSignal} from '../common/page';
import {send} from '../common/send';
import {ask} from './live-part';

const AGAIN = 2000; // before a lost tap is sent again
// Points can come as fast as somebody taps them, to catch up with the match. For the
// rest, the same button again within this is a slip of the finger.
const COUNTS = /^(point|game|undo|redo)/;
const TWICE = 700;

interface Page {
  root: HTMLElement;
  /** The page as it is after a tap. */
  show: (html: string) => void;
  /** Something else came back: it isn't theirs any more (403), or the page is too old. */
  leave: (status: number) => void;
  /** Asks for the page again, whatever it has now. */
  again: () => void;
  tapped?: () => void;
}

/** The score by hand: whoever types the games finds who serves after them, at 0–0. */
const fixServer = (event: Event): void => {
  const target = event.target as HTMLElement;
  const box = target.closest<HTMLElement>('.pad-fix');
  if (!target.matches('[data-games]') || !box) return;
  const typed = all<HTMLSelectElement>('select[data-games]', box);
  const was = typed.flatMap((select) =>
    [...select.options].filter((option) => option.defaultSelected),
  );
  const count = (values: {value: string}[]): number =>
    values.reduce((sum, one) => sum + Number(one.value), 0);
  const servers = all<HTMLInputElement>('[name=server]', box);
  const first = servers.findIndex((server) => server.defaultChecked);
  if (first >= 0) {
    const next = (first + count(typed) - count(was)) % 2;
    servers[Math.abs(next)].checked = true;
  }
  for (const points of all<HTMLSelectElement>('[data-points]', box))
    points.value = '0';
};

export class Pad {
  readonly waiting: string[] = []; // the taps that haven't been answered yet
  countedAt = 0; // when a point or a game was last tapped
  private readonly page: Page;
  private queue = Promise.resolve();
  private last = {value: '', at: 0};

  constructor(page: Page) {
    this.page = page;
    page.root.addEventListener('submit', (event) => this.submit(event));
    page.root.addEventListener('change', fixServer);
    page.root.addEventListener('click', (event) => this.click(event));
  }

  /** Nobody else changes the page now: taps are on their way, or a box is open. */
  get isBusy(): boolean {
    const {root} = this.page;
    return Boolean(this.waiting.length || root.querySelector('dialog[open]'));
  }

  open(id: string): void {
    const box = this.page.root.querySelector<HTMLDialogElement>(`#${id}`);
    if (!box || box.open) return;
    // The score by hand starts from the one there is now, not from what was typed before.
    for (const form of all<HTMLFormElement>('form', box)) form.reset();
    // The code of the chair changes whenever somebody stands up.
    const code = box.querySelector<HTMLImageElement>('[data-fresh]');
    if (code) code.src = `${code.dataset.fresh}?at=${Date.now()}`;
    box.showModal();
  }

  /** How many taps of a button are still on their way: '+2' on the button itself. */
  private showWaiting(): void {
    for (const button of all('.pad-side', this.page.root)) {
      const value = button.getAttribute('value');
      const count = this.waiting.filter((one) => one === value).length;
      if (count > 1) button.dataset.more = `+${count}`;
      else delete button.dataset.more;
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
    button.classList.add('is-tapped');
    later(() => button.classList.remove('is-tapped'), 250);
    button.closest('dialog')?.close();
    this.waiting.push(value);
    this.showWaiting();
    this.queue = this.queue
      .then(() => this.tap(form, value))
      .finally(() => {
        this.waiting.shift();
        this.showWaiting();
      });
  }

  private async tap(form: HTMLFormElement, value: string): Promise<void> {
    const {root, show, leave} = this.page;
    const mark = Math.random().toString(36).slice(2, 14);
    while (!pageSignal().aborted) {
      // `seen` is in the form: the step of the score that is on the page by now.
      const body = new FormData(form);
      body.set('do', value);
      body.set('mark', mark);
      const answer = await ask(form.action, body);
      if (answer && answer.status < 500) {
        root.classList.remove('is-lost');
        if (answer.status === 200) show(answer.html);
        else leave(answer.status);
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
    } else if (button?.matches('[data-live-close]')) {
      button.closest('dialog')?.close();
    } else if (button?.matches('[data-live-send]')) {
      void send(button, button.dataset.liveSend || '', button.dataset.text);
    } else if (button?.dataset.liveBy) this.countBy(button);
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
