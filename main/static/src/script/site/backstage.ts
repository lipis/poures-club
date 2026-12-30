// The room that a band runs its side of Poures TV from (backstage.html). The TV in it plays
// what the band has on the channel, one after the other and what has just changed first, and
// the clock on the wall says what time it is where the band comes from.
import {all} from '../common/dom';
import {every, pageSignal} from '../common/page';
import {fit, sing, Tube} from './tv';

const SECONDS = 9; // for each
const CITY = 'America/New_York';

const playRoom = (host: HTMLElement, spots: HTMLElement[]): void => {
  const tube = new Tube(host);
  let at = 0;
  let turn = 0;
  const next = (): void => {
    turn = 0;
    // The only one stays on.
    if (spots.length > 1 || !tube.spot) tube.play(spots[at++ % spots.length]);
  };
  if (!spots.length) return;
  next();
  every(() => {
    turn += 1;
    if (turn >= SECONDS && !document.hidden) next();
  }, 1000);
  host.addEventListener('click', (event) => {
    event.preventDefault();
    next();
  });
};

const setClock = (clock: Element): void => {
  const time = new Intl.DateTimeFormat('en-GB', {
    hour: '2-digit',
    minute: '2-digit',
    timeZone: CITY,
  });
  const tick = (): void => {
    clock.textContent = time.format(new Date());
  };
  tick();
  every(tick, 1000);
};

/** Each stage has an example of a place, and only a real concert has tickets. */
const helpGig = (form: HTMLFormElement): void => {
  const where = form.elements.namedItem('where') as HTMLInputElement;
  const day = form.elements.namedItem('day') as HTMLInputElement;
  const tickets = form.querySelector<HTMLElement>('[data-room-tickets]');
  const change = (): void => {
    const stage = form.querySelector<HTMLElement>('[name=stage]:checked');
    where.placeholder = stage?.dataset.example || '';
    if (tickets) tickets.hidden = !day.value;
  };
  form.addEventListener('change', change);
  change();
};

const helpBoard = (form: HTMLFormElement): void => {
  const text = form.elements.namedItem('text') as HTMLTextAreaElement;
  const ideas: string[] = JSON.parse(form.dataset.ideas || '[]');
  let at = 0;
  form.querySelector('[data-room-idea]')?.addEventListener('click', () => {
    // What they had written themselves comes round again.
    const theirs = text.value.trim();
    if (theirs && !ideas.includes(theirs)) ideas.push(theirs);
    text.value = ideas[at++ % ideas.length];
    text.focus();
  });
};

/** The games that they are playing now, once chess.com has said which. */
const askChess = async (url: string, host: Element): Promise<void> => {
  try {
    const response = await fetch(url, {
      credentials: 'same-origin',
      signal: pageSignal(),
    });
    if (response.ok) host.innerHTML = await response.text();
  } catch {
    // No signal: the rest of the corner is there.
  }
};

export const initBackstage = (): void => {
  const root = document.querySelector<HTMLElement>('[data-backstage]');
  if (!root) return;
  const find = <T extends Element>(name: string): T | null =>
    root.querySelector<T>(`[data-room-${name}]`);

  const tv = find<HTMLElement>('tv');
  const spots = find<HTMLTemplateElement>('spots');
  if (tv && spots) playRoom(tv, all('.tv-spot', spots.content));
  const clock = find('clock');
  if (clock) setClock(clock);
  const gig = find<HTMLFormElement>('gig');
  if (gig) helpGig(gig);
  const board = find<HTMLFormElement>('board');
  if (board) helpBoard(board);
  const song = find<HTMLFormElement>('song');
  song?.addEventListener('change', () => song.requestSubmit());
  const chess = find('chess');
  if (chess && root.dataset.chess) void askChess(root.dataset.chess, chess);

  root.querySelector('.bk-wrong')?.scrollIntoView({block: 'center'});

  const watch = new ResizeObserver((entries) => {
    for (const {target} of entries) fit(target as HTMLElement);
  });
  for (const still of all('.bk-desk .tv-spot', root)) watch.observe(still);
  pageSignal().addEventListener('abort', () => watch.disconnect());
  root.addEventListener('click', (event) => {
    const play = (event.target as Element).closest<HTMLElement>(
      '.bk-desk [data-tv-song]',
    );
    if (play) sing(play);
  });
};
