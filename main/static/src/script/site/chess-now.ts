// The games that are being played, on the chess pages (templates/bit/chess_now.html). chess.com
// takes a second or two to say how they stand, so the page has them as they were the last time
// that somebody looked, and when that is long ago it asks here, once it is there.
import {morph, parse} from '../common/morph';
import {pageSignal} from '../common/page';
import {showChessClocks} from './chess-clock';

export const initChessNow = async (): Promise<void> => {
  const host = document.querySelector<HTMLElement>('[data-chess-now]');
  const url = host?.dataset.chessNow;
  if (!host || !url) return;
  try {
    const answer = await fetch(url, {
      credentials: 'same-origin',
      signal: pageSignal(),
    });
    const fresh = answer.ok ? parse(await answer.text()) : null;
    if (!fresh) return;
    morph(host, fresh);
    showChessClocks();
  } catch {
    // No signal, or a page that they have left: the games stay as they were.
  }
};
