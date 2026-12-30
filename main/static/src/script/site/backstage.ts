// The room that a band runs its side of Poures TV from (backstage.html). The TV in it plays
// what the band has on the channel, one after the other and what has just changed first, and
// the clock on the wall says what time it is where the band comes from.
import {all} from '../common/dom';
import {every, pageSignal} from '../common/page';
import {initTracks} from './backstage-tracks';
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

/** Each stage has an example of a place, only a real concert has tickets, and one that is over
 * isn't going on the air any more. */
const helpGig = (form: HTMLFormElement): void => {
  const where = form.elements.namedItem('where') as HTMLInputElement;
  const day = form.elements.namedItem('day') as HTMLInputElement;
  const tickets = form.querySelector<HTMLElement>('[data-room-tickets]');
  const change = (): void => {
    const stage = form.querySelector<HTMLElement>('[name=stage]:checked');
    where.placeholder = stage?.dataset.example || '';
    const isOver = Boolean(day.value) && day.value < (form.dataset.today || '');
    form.classList.toggle('is-over', isOver);
    // The TV on top has nothing new then, but the list under the form has.
    if (isOver) form.setAttribute('hx-swap', 'innerHTML show:#past:top');
    else form.removeAttribute('hx-swap');
    if (tickets) tickets.hidden = !day.value || isOver;
  };
  form.addEventListener('change', change);
  change();
};

/** What they write is on the flyer next to it while they write it. */
const helpFlyer = (form: HTMLFormElement): void => {
  const look = form.querySelector<HTMLElement>('.tv-spot');
  const paper = look?.querySelector<HTMLElement>('[data-flyer]');
  const picture = look?.querySelector<HTMLImageElement>('[data-flyer-picture]');
  if (!look || !paper || !picture) return;
  const text = (name: string): HTMLInputElement =>
    form.elements.namedItem(name) as HTMLInputElement;
  const change = (): void => {
    const words = {head: text('head').value, line: text('line').value};
    for (const [name, value] of Object.entries(words)) {
      const place = look.querySelector(`[data-flyer-${name}]`);
      if (place) place.textContent = value;
    }
    const head = look.querySelector('[data-flyer-head]');
    if (head && !words.head) head.textContent = text('head').placeholder;
    const url =
      form.querySelector<HTMLElement>('[name=picture]:checked')?.dataset.url ||
      '';
    if (url && picture.getAttribute('src') !== url) picture.src = url;
    (picture.parentElement as HTMLElement).hidden = !url;
    paper.classList.toggle('is-bare', !url);
    fit(look);
  };
  picture.addEventListener('load', () => fit(look));
  form.addEventListener('input', change);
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
  const flyer = find<HTMLFormElement>('flyer');
  if (flyer) helpFlyer(flyer);
  const tracks = find<HTMLElement>('tracks');
  if (tracks) initTracks(tracks);
  const board = find<HTMLFormElement>('board');
  if (board) helpBoard(board);
  const song = find<HTMLFormElement>('song');
  song?.addEventListener('change', () => song.requestSubmit());
  const chess = find('chess');
  if (chess && root.dataset.chess) void askChess(root.dataset.chess, chess);

  root.querySelector('.bk-wrong')?.scrollIntoView({block: 'center'});

  root.addEventListener('click', (event) => {
    const play = (event.target as Element).closest<HTMLElement>(
      '.bk-desk:not(#tracks) [data-tv-song]',
    );
    if (play) sing(play);
  });
};
