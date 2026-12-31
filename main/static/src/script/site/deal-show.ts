// The big start of a special night (poker/deal_show.html), on the screen of whoever pressed the
// button, ten minutes later (poker.ts). The announcer of the World Series of Poker is in the middle, in his own video, and
// everything around it is ours: the sign that writes what he says as he says it, whoever plays
// tonight, one by one, and the confetti. The night begins on his last words. It does without
// him too: with no video it counts down from ten. Whoever has the page of the night open gets
// the confetti as well.
import {all} from '../common/dom';
import {every, later, pageSignal} from '../common/page';
import {type Deal, guestAt, lastWords, Sign, saysAt} from './announcer';
import {Sparks} from './poker-tv-sparks';
import {Tape} from './tape';

const TICK = 50;
const PATIENCE = 8; // seconds for the player to say something, and then it goes on without it
const WAIT = 2.5; // that it doesn't play, and it may want a tap
const COUNT = 10;
const ALONE = 20; // that it waits for that tap, when nobody has just pressed anything
const BOW = 4.5; // seconds of the end, with the whole screen for it
const FRESH = 3 * 60_000; // the page of the night has only just begun
const PARTY = 6500;
const RHYTHM = [110, 60, 110, 60, 110, 60, 110, 60, 600]; // shuf-fle up and deal
const SEEN = 'deal-seen'; // sessionStorage: the start that they have had the confetti of

interface Night {
  /** He began so many seconds ago. null: he was stopped. */
  curtain: (gone: number | null) => void;
  /** And these are his last words. */
  begin: () => void;
  /** Somebody stopped all of it before them. */
  hold: () => void;
}

const remember = (what: string): void => {
  try {
    sessionStorage.setItem(SEEN, what);
  } catch {
    // Private mode: they may get the confetti twice.
  }
};

/** Until all of it is over. night: null to only see how it goes. late: how many seconds ago it
 * should have begun, everywhere else it did. */
export const showDeal = (
  box: HTMLDialogElement,
  night: Night | null,
  late = 0,
): Promise<void> => {
  const find = <T extends HTMLElement>(name: string): T =>
    box.querySelector(`[data-deal-${name}]`) as T;
  const deal: Deal = JSON.parse(box.dataset.deal || '{}');
  const sign = new Sign(find('word'));
  const hint = find('hint');
  const card = find('card');
  const table = find('table');
  const sparks = new Sparks(find<HTMLCanvasElement>('sky'));
  const over = new AbortController();
  const {signal} = over;
  let tape: Tape | null = null;
  let scene = '';
  let sceneAt = 0;
  let playedAt = 0; // when it was last seen to play
  let hasCurtain = false;
  let hasBegun = false;

  const go = (name: string): void => {
    scene = name;
    sceneAt = performance.now();
    box.dataset.scene = name;
  };

  const begin = (): void => {
    if (hasBegun) return;
    hasBegun = true;
    box.classList.add('has-begun');
    if (!night) return;
    remember('next');
    night.begin();
  };

  const hush = (): void => {
    tape?.stop();
    tape = null;
    hint.hidden = true;
  };

  const stopHim = (): void => {
    if (hasCurtain && !hasBegun) night?.curtain(null);
    hasCurtain = false;
  };

  const count = (): void => {
    hush();
    stopHim();
    go('count');
  };

  const bow = (): void => {
    hush();
    sign.write('all of it', ...lastWords());
    sparks.play('party');
    go('bow');
  };

  /** Whoever plays tonight, while he presents a table of his own. */
  const present = (at: number): void => {
    const people = all('li', table);
    people.forEach((one, n) => {
      one.classList.toggle('is-on', n <= at);
    });
    const parts = [...(people[at]?.children ?? [])];
    sign.write(
      parts.length ? `one ${at}` : '',
      ...parts.map((part) => part.cloneNode(true)),
    );
  };

  const follow = (second: number): void => {
    playedAt = performance.now();
    hint.hidden = true;
    if (scene === 'lights') {
      go('voice');
      hasCurtain = true;
      night?.curtain(Math.max(0, second - deal.from));
    }
    const guest = guestAt(deal, second, table.childElementCount);
    box.classList.toggle('is-table', guest !== null);
    if (guest !== null) present(guest);
    else {
      const says = saysAt(deal, second);
      sign.write(says, says);
    }
    if (second >= deal.deal) begin();
    if (second >= deal.roar && !box.classList.contains('is-roar')) {
      box.classList.add('is-roar');
      sparks.play('party'); // it falls behind the player
    }
    if (second >= deal.until) bow();
  };

  const tick = (): void => {
    const at = performance.now();
    const gone = (at - sceneAt) / 1000;
    if (scene === 'lights' || scene === 'voice') {
      const second = tape?.second ?? null;
      if (second !== null) {
        if (second >= deal.from - 1) follow(second);
        return;
      }
      const still = (at - Math.max(playedAt, sceneAt)) / 1000;
      if (hasBegun) {
        if (still > WAIT) bow();
      } else if (tape?.isBroken || (!tape?.isReady && gone > PATIENCE)) count();
      else if (night && still > ALONE) count();
      else hint.hidden = !tape?.isStuck && still < WAIT;
    } else if (scene === 'count') {
      const left = COUNT - Math.floor(gone);
      if (left > 0) sign.write(String(left), String(left));
      else {
        begin();
        bow();
      }
    } else if (scene === 'bow' && gone > BOW) {
      sparks.play('');
      if (night) box.close();
      else {
        go('card');
        card.hidden = false;
        const close = card.querySelector<HTMLElement>('.btn-primary');
        close?.focus({preventScroll: true});
      }
    }
  };

  const start = (): void => {
    hush();
    card.hidden = true;
    hasBegun = false;
    hasCurtain = false;
    playedAt = 0;
    sign.write('');
    box.classList.remove('is-table', 'is-roar', 'has-begun');
    for (const one of all('li', table)) one.classList.remove('is-on');
    go('lights');
    const from = deal.from + Math.floor(late);
    tape = new Tape(deal.video, deal.title, from, true);
    find('screen').replaceChildren(tape.player);
  };

  box.classList.toggle('is-try', !night);
  box.showModal();
  // The browser lets him be heard because of a tap on this page, whenever that was.
  start();
  const timer = every(tick, TICK);
  return new Promise((resolve) => {
    const end = (): void => {
      if (signal.aborted) return;
      over.abort();
      window.clearInterval(timer);
      stopHim();
      hush();
      sparks.stop();
      delete box.dataset.scene;
      resolve();
    };
    box.addEventListener(
      'close',
      () => {
        if (!hasBegun) night?.hold();
        hasCurtain = false; // that is all they have to hear
        end();
      },
      {signal},
    );
    pageSignal().addEventListener('abort', end, {signal});
    // Once it has begun there is nothing to stop any more.
    box.addEventListener(
      'cancel',
      (event) => {
        if (night && hasBegun) event.preventDefault();
      },
      {signal},
    );
    find('plain').addEventListener('click', count, {signal});
    find('again').addEventListener('click', start, {signal});
  });
};

/** For whoever has the page of the night open when it begins, or opens it right after. */
export const celebrate = (root: HTMLElement): void => {
  const {began = '', now = '', luck = ''} = root.dataset;
  if (!began || Number(now) - Number(began) > FRESH) return;
  let seen: string | null = null;
  try {
    seen = sessionStorage.getItem(SEEN);
  } catch {
    // Private mode.
  }
  if (seen === began) return;
  remember(began);
  if (seen === 'next') return; // it was them, and they have just had all of it
  const party = document.createElement('div');
  party.className = 'deal-party';
  party.setAttribute('role', 'status');
  const sky = document.createElement('canvas');
  const word = document.createElement('p');
  word.append(...lastWords());
  const wish = document.createElement('p');
  wish.append(luck);
  party.append(sky, word, wish);
  document.body.append(party);
  const sparks = new Sparks(sky);
  sparks.play('party');
  navigator.vibrate?.(RHYTHM);
  later(() => sparks.play(''), PARTY - 2500);
  later(() => party.classList.add('is-over'), PARTY - 600);
  later(() => {
    sparks.stop();
    party.remove();
  }, PARTY);
  pageSignal().addEventListener('abort', () => sparks.stop());
};
