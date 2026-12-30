// The World Championship of chess (control/chess_tour.py) and the room of its arbiter
// (control/chess_arbiter.py). The page asks for its live part again and again, and the answer
// says when to ask next: during the draw that is when the next name comes out, so everybody
// sees it at the same moment. 204 means nothing has changed, anything else is the live part
// again, and morph() makes the page look like it.
//
// The rest of the room isn't live, because it is full of buttons. It has a mark of what it
// shows, and when the live part comes with another one the whole page loads again.
import {all} from '../common/dom';
import {ledCountdown} from '../common/led';
import {morph, parse} from '../common/morph';
import {refresh} from '../common/nav';
import {later, pageSignal} from '../common/page';
import {showChessClocks} from './chess-clock';

const EVERY = 15_000; // when an answer doesn't say
const FIRST = 2500; // somebody who only passes by isn't watching
const PATIENCE = 10_000; // for one answer

export const initChessTitle = (): void => {
  const root = document.querySelector<HTMLElement>('#chess-title');
  if (!root) return;
  const left = pageSignal();
  // How the page tells somebody without an account from the others who watch.
  const visitor = Math.random().toString(36).slice(2, 12);
  let tag = '';
  let timer = 0;
  let isAsking = false;

  const wait = (ms: number): void => {
    window.clearTimeout(timer);
    timer = later(() => void ask(), ms);
  };

  const countDown = (): void => {
    for (const clock of all('[data-countdown]:empty', root)) {
      ledCountdown(clock, () => wait(300));
    }
  };

  /** Whether they are in the middle of writing something, which a new page would lose. */
  const isWriting = (): boolean =>
    all('textarea', root).some(
      (box) => box instanceof HTMLTextAreaElement && box.value !== '',
    );

  const show = (html: string): void => {
    const fresh = parse(html);
    const part = root.querySelector('.gm-live');
    if (!fresh || !part) return;
    const {phase, mark} = fresh.dataset;
    if (mark !== root.dataset.mark && !isWriting()) void refresh();
    morph(part, fresh);
    if (phase) root.dataset.phase = phase;
    showChessClocks();
    countDown();
  };

  const ask = async (): Promise<void> => {
    // With nobody looking it stops, and goes on as soon as somebody does.
    if (isAsking || document.hidden) return;
    isAsking = true;
    let next = EVERY;
    try {
      const url = new URL(root.dataset.part ?? '', window.location.href);
      url.searchParams.set('tag', tag);
      url.searchParams.set('v', visitor);
      const patience = AbortSignal.timeout(PATIENCE);
      const answer = await fetch(url, {
        credentials: 'same-origin',
        signal: AbortSignal.any?.([patience, left]) ?? patience,
      });
      if (answer.ok) {
        next = Number(answer.headers.get('X-Wait')) || EVERY;
        tag = answer.headers.get('X-Tag') ?? '';
      }
      if (answer.status === 200) show(await answer.text());
    } catch {
      // No signal, or a page that they have left.
    }
    isAsking = false;
    if (!left.aborted) wait(next);
  };

  document.addEventListener('visibilitychange', () => void ask(), {
    signal: left,
  });
  countDown();
  wait(Math.min(FIRST, Number(root.dataset.wait) || EVERY));
};
