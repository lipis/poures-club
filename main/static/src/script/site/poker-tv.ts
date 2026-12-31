// A poker night on Poures TV (control/poker_tv.py), for whoever watches it from home. All
// of it goes by the clock of the server, so that everybody sees the same at the same
// moment, also whoever comes in the middle: the square and its countdown, the change of the
// year, the programme until its host presses the button, ten minutes that count down to the
// announcer (poker-tv-final.ts), the room and the end. Whoever comes in later has a way into
// the room of their own, with the announcer in it. In between it asks for what is new. There is
// nothing here that anybody at the table could notice.
import {all} from '../common/dom';
import {morph, parse} from '../common/morph';
import {musicStarts} from '../common/music';
import {refresh} from '../common/nav';
import {every, later, pageSignal} from '../common/page';
import type {Deal} from './announcer';
import {showClock} from './clock24';
import {BEFORE, ClubsMidnight, startOf} from './clubs-midnight';
import {Final} from './poker-tv-final';
import * as sound from './poker-tv-sound';
import {Sparks} from './poker-tv-sparks';
import {isStill, Tube} from './tv';

const TICK = 200;
const ASK = 3500; // for what is new, in the room
const ASK_SLOW = 9000; // and before it
const MORE = 70_000; // left of the programme, and it is time to ask for more
const WORD = 5200; // that something at the table stays big on the screen
const LOOK = 6500; // at the back door, when somebody whistles
const WHISTLE = 2500; // that they are seen to do it
const CRUMBS = 7000;
const COLD = 'nt-cold'; // sessionStorage: they have seen how it begins

type Shot = [name: string, seconds: number];

// The minute of the change, from midnight on.
const CHANGE: [from: number, shot: string][] = [
  [0, 'pole'],
  [2.4, 'dark'],
  [6.6, 'switch'],
  [10, 'neon'],
  [19, 'chorus'],
];
const LIT = 16.6;
const BOW = 66;
// The big fireworks go up at midnight, and the picture goes over to the place of the night, when it
// has one (macro/live_from.html). The lights go out after that, so many seconds later.
const HOME = 1.8;
const DARK = 2.4;
const FIREWORKS = 36;
// The way into the room, for whoever sees it for the first time.
const OPENING: Shot[] = [
  ['says', 5],
  ['street', 8],
  ['door', 7],
];
// And then the announcer, for whoever is there soon enough after the start.
const SOON = 15 * 60_000;
const SOON_DEMO = 15_000; // later than that and it is a page that was opened again
const LAST_WORDS = 4500; // that they have the whole screen
const FIRST_LOOK = 16_000; // at the table, right after all of it
// The room, again and again. The last of them only every third time: a word from those
// who pay for all of this.
const ROOM: Shot[] = [
  ['table', 20],
  ['table-file', 14],
  ['five', 16],
  ['table', 16],
  ['table-door', 15],
  ['file', 9],
  ['table-board', 15],
  ['table', 18],
  ['five', 15],
  ['door', 9],
  ['table-file', 14],
  ['street', 7],
];
const BREAK: Shot = ['spots', 30];
const GAME: Shot[] = [...ROOM, ...ROOM, ...ROOM, BREAK];
// The ten minutes before it: who is expected, one file after the other, and the clock.
const COUNTED: Shot[] = [
  ['soon', 14],
  ['table', 20],
  ['table-file', 14],
  ['five', 16],
  ['table-file', 14],
  ['spots', 40],
  ['soon', 10],
  ['table-board', 16],
  ['table-file', 14],
  ['door', 9],
  ['table-file', 14],
  ['street', 7],
];
// And the last minute of them: at zero he comes on.
const LAST: Shot[] = [...OPENING, ['soon', 40]];
const TOO_LATE = 10; // seconds left of him, and he doesn't come on any more
const FILES = ['table-file', 'five', 'file']; // the ones with somebody's file in them
const WITH_WORDS = ['spots', 'split', 'final', 'deal']; // that say what they are themselves

interface Settings {
  now: number;
  midnight: number;
  starts: number;
  close: number;
  minute: number;
  clock: [number, number][];
  demo: boolean;
  act: string;
  ref: string;
  whys: Record<string, string>; // the line under some of the pictures
  deal: Deal | null; // the announcer, for whoever isn't in the room
  opened: number | null; // when the game began
  zero: number | null; // the end of the countdown to it
  ten: number; // how many seconds that is, all of it
}

interface Slot {
  at: number;
  until: number;
  spot: HTMLElement;
}

const long = (shots: Shot[]): number =>
  shots.reduce((sum, [, seconds]) => sum + seconds, 0);

/** Which of these pictures is on after so many seconds, again and again, and how many files they
 * have shown by then. */
const shotAt = (shots: Shot[], gone: number): [name: string, files: number] => {
  const whole = long(shots);
  const files = shots.filter(([name]) => FILES.includes(name)).length;
  let shown = files * Math.floor(gone / whole);
  let left = gone % whole;
  for (const [name, seconds] of shots) {
    if (left < seconds) return [name, shown];
    left -= seconds;
    if (FILES.includes(name)) shown += 1;
  }
  return ['table', shown];
};

/** The countdown is in the room too: nothing on the stage changes when it is over. */
const isRoom = (act: string): boolean => act === 'count' || act === 'room';

/** The programme of these minutes, as a list that fills itself. */
class Programme {
  private slots: Slot[] = [];
  private readonly url: string;
  private isAsking = false;
  private askAt = 0;

  constructor(url: string) {
    this.url = url;
  }

  /** What was to come isn't any more: the room has other things on than the hours before it. */
  clear(): void {
    this.slots = [];
    this.askAt = 0;
  }

  at(now: number): Slot | null {
    this.slots = this.slots.filter((slot) => slot.until > now - 1000);
    return this.slots.find(({at, until}) => at <= now && now < until) ?? null;
  }

  async fill(now: number): Promise<void> {
    const end = this.slots.at(-1)?.until ?? 0;
    if (this.isAsking || end > now + MORE || Date.now() < this.askAt) return;
    this.isAsking = true;
    this.askAt = Date.now() + 8000;
    try {
      const response = await fetch(this.url, {
        credentials: 'same-origin',
        signal: pageSignal(),
      });
      if (!response.ok) return;
      const template = document.createElement('template');
      template.innerHTML = await response.text();
      for (const spot of all('.tv-spot', template.content)) {
        const at = Number(spot.dataset.at);
        const until = at + Number(spot.dataset.seconds) * 1000;
        if (at < end - 500) continue;
        // Out of the template, so that its pictures are here by the time that it goes on.
        this.slots.push({at, until, spot: document.adoptNode(spot)});
      }
    } catch {
      // No signal: what is on stays on.
    } finally {
      this.isAsking = false;
    }
  }
}

const wasHere = (ref: string): boolean => {
  try {
    if (sessionStorage.getItem(COLD) === ref) return true;
    sessionStorage.setItem(COLD, ref);
  } catch {
    return true; // private mode: it would begin again on every page
  }
  return false;
};

const initNight = (root: HTMLElement): void => {
  const settings: Settings = JSON.parse(root.dataset.tvNight || '{}');
  const stage = root.querySelector('[data-nt-stage]') as HTMLElement;
  const screen = root.querySelector('.tv-screen') as HTMLElement;
  const count = root.querySelector('[data-nt-count]') as HTMLElement;
  const says = root.querySelector('[data-nt-says]') as HTMLElement;
  const zap = root.querySelector('[data-nt-zap]') as HTMLElement;
  const why = root.querySelector('[data-tv-why]') as HTMLElement;
  const programme = new Programme(root.dataset.spots || '');
  const tube = new Tube(screen);
  const sparks = new Sparks(
    root.querySelector('[data-nt-sparks]') as HTMLCanvasElement,
  );
  const finalBox = root.querySelector<HTMLElement>('[data-nt-final]');
  const final =
    settings.deal && finalBox ? new Final(finalBox, settings.deal) : null;
  const credit = root.querySelector<HTMLTemplateElement>('[data-nt-credit]');
  const token =
    root.querySelector<HTMLInputElement>('[name=csrf_token]')?.value || '';
  let {act, clock, opened} = settings;
  let zero = settings.zero ?? 0;
  let counted = 0; // the zero that they have had the last minute of
  let way = OPENING; // into the room
  let ahead = settings.now - Date.now(); // of the clock of this device
  let tag = root.dataset.tag || '';
  let shot = '';
  let second = -1;
  let word = 0; // the last thing at the table that they have seen
  let wordUntil = 0;
  let doorUntil = 0;
  let openedAt = 0; // when the way into the room began, 0 for never
  let hasFinal = false; // the announcer is on it
  let lastWordsUntil = 0;
  let tableUntil = 0;
  let fileAt = 0;
  let isAsking = false;
  let askedAt = Date.now();
  let clubs: ClubsMidnight | null = null;
  let crumbs = '';
  let crumbsUntil = 0;
  let asking = ''; // which question is open
  const heard = new Map<string, number>();

  const now = (): number => Date.now() + ahead;

  /** Seconds of the day in the room, whatever day and whatever speed it has. */
  const roomClock = (at: number): number => {
    const from = clock.filter(([start]) => start <= at).at(-1) ?? clock[0];
    return (from[1] + Math.max(0, at - from[0]) / 1000) % 86_400;
  };

  /** What the big clock says, and what it is about. */
  const mainClock = (at: number): [number, string] => {
    if (act === 'square' || act === 'change')
      return [Math.ceil((settings.midnight - at) / 1000), ''];
    if (act === 'count' && at < zero)
      return [
        Math.ceil((zero - at) / 1000),
        shot === 'soon' ? 'SHUFFLE UP AND DEAL IN' : 'CARDS IN',
      ];
    if (act !== 'spots') return [roomClock(at), ''];
    const left = (settings.starts - at) / 1000;
    return left > 0 ? [Math.ceil(left), 'CARDS IN'] : [-left, 'LATE BY'];
  };

  const show = (name: string): void => {
    if (name === shot) return;
    const old = shot;
    shot = name;
    if (old === 'final') final?.stop();
    if (
      old &&
      !isStill() &&
      ([name, old].includes('spots') || old === 'deal')
    ) {
      zap.classList.remove('is-on');
      void zap.offsetWidth;
      zap.classList.add('is-on');
    }
    says.classList.toggle('is-on', name === 'says');
    stage.dataset.shot = name;
    if (name !== 'spots') tube.play(null);
    sparks.play(
      name === 'chorus' || name === 'deal'
        ? 'party'
        : name === 'square' && act === 'spots'
          ? 'fireworks'
          : '',
    );
    sound.scene(name, act);
  };

  let isPopped = false;
  /** What of a picture depends on this page alone. Whatever comes from the server knows
   * nothing of it, so it is put back every time. */
  const dress = (): void => {
    const files = all('[data-nt-file]', stage);
    files.forEach((file, at) => {
      file.classList.toggle('is-on', at === fileAt % files.length);
    });
    stage.classList.toggle('is-new', act !== 'square' && act !== 'change');
    // The champagne on the table pops once: at the change of the year, or as soon as the table
    // is on the screen after it.
    if (
      !isPopped &&
      now() >= settings.midnight &&
      panel('table')?.querySelector<HTMLElement>('.nt-bar')?.offsetWidth
    ) {
      isPopped = true;
      stage.classList.add('is-open', 'is-popping');
      sound.play('pop');
      later(() => stage.classList.remove('is-popping'), 4000);
    }
    for (const one of all('[data-whistle]', stage)) {
      const at = heard.get(`${one.id}.${one.dataset.whistle}`) ?? 0;
      one.classList.toggle('is-whistling', now() - at < WHISTLE);
    }
    const form = stage.querySelector<HTMLElement>('[data-nt-asks]');
    if (form) form.hidden = !asking || asking !== form.parentElement?.dataset.n;
    const crumb = stage.querySelector<HTMLElement>('[data-nt-crumbs]');
    if (crumb) crumb.hidden = now() >= crumbsUntil;
  };

  const line = (text: string): void => {
    if (why.textContent !== text) why.textContent = text;
  };

  /** More than one at the same time. The square is gone once everybody is in the room. */
  const split = (): string => (panel('square') ? 'split' : 'five');

  /** The programme, or the picture that it asks for. */
  const playProgramme = (at: number): void => {
    void programme.fill(at);
    const slot = programme.at(at);
    if (!slot) {
      if (!shot || shot === 'spots')
        show(act === 'square' ? 'square' : split());
      return;
    }
    const {kind = ''} = slot.spot.dataset;
    if (kind === 'square') show(kind);
    else if (kind === 'split') show(split());
    else {
      show('spots');
      if (tube.spot !== slot.spot) tube.play(slot.spot);
    }
    line(slot.spot.dataset.why || '');
  };

  const panel = (name: string): HTMLElement | null =>
    stage.querySelector(`.nt-panel.is-${name}`);

  /** Before the last seconds, which are for the square, every club has some. In the demo there
   * is no time for that. */
  const playClubs = (left: number): boolean => {
    const root = panel('clubs')?.querySelector<HTMLElement>('.cm');
    const last = root?.querySelector<HTMLElement>('.cm-finale');
    if (!root || !last || left > BEFORE || left <= startOf(last)) return false;
    show('clubs');
    line('');
    if (clubs?.root !== root) clubs = new ClubsMidnight(root);
    clubs.show(left);
    return true;
  };

  /** Ten, nine, eight, as big as the screen. */
  const playDigits = (left: number): void => {
    const digit = Math.ceil(left);
    const isOn = digit <= 10 && digit > 0;
    count.classList.toggle('is-on', isOn);
    count.classList.toggle('is-ten', digit === 10);
    if (count.textContent === String(digit)) return;
    count.textContent = String(digit);
    if (isOn && !isStill())
      count.animate(
        [
          {transform: 'translate(-50%, -50%) scale(1.5)', opacity: 0.2},
          {transform: 'translate(-50%, -50%)', opacity: 1},
        ],
        {duration: 320, easing: 'cubic-bezier(0.2, 0.9, 0.3, 1)'},
      );
  };

  const playSquare = (at: number): void => {
    const left = (settings.midnight - at) / 1000;
    if (playClubs(left)) return;
    if (left > settings.close) {
      playProgramme(at);
      return;
    }
    show('pole');
    line('');
    const fall = panel('pole')?.querySelector<HTMLElement>('.nt-fall');
    fall?.style.setProperty(
      '--fallen',
      String(1 - Math.max(0, left - 1) / settings.close),
    );
    playDigits(left);
  };

  const playChange = (at: number): void => {
    const since = (at - settings.midnight) / 1000;
    const until = panel('home') ? FIREWORKS : 0;
    const gone = since < until ? 0 : since - Math.max(0, until - DARK);
    count.classList.remove('is-on');
    const beat = CHANGE.filter(([from]) => from <= gone).at(-1)?.[1] ?? 'pole';
    const name = since >= HOME && since < until ? 'home' : beat;
    show(name);
    if (since < until) sparks.play('big');
    line('');
    // What is left of the potato stays where it fell, under the house too.
    const isDown = name === 'pole' || name === 'home';
    panel('pole')?.classList.toggle('is-splat', isDown);
    panel('switch')?.classList.toggle('is-in', gone > 7.3);
    const pulled = panel('switch');
    if (pulled && gone > 8.6 && !pulled.classList.contains('is-on')) {
      pulled.classList.add('is-on');
      if (name === 'switch') sound.play('switch');
    }
    // The whole sign is lit, and only then they let the rest go.
    if (name === 'neon' && gone > LIT) sparks.play('party');
    panel('chorus')?.classList.toggle('is-bow', since > BOW);
  };

  /** The announcer in his video, and then his last words on the whole screen. false: on to
   * the table. */
  const playFinal = (at: number): boolean => {
    if (!final || !hasFinal) return false;
    if (!lastWordsUntil) {
      if (shot !== 'final') {
        show('final');
        final.start(sound.isLoud(), (at - openedAt) / 1000 - long(way));
        if (credit) why.replaceChildren(credit.content.cloneNode(true));
      }
      if (final.play(stage)) return true;
      // One that didn't play has no last words either.
      hasFinal = final.hasPlayed;
      if (!hasFinal) return false;
      lastWordsUntil = at + LAST_WORDS;
      show('deal');
      final.bow();
    }
    hasFinal = at < lastWordsUntil;
    return hasFinal;
  };

  const playRoom = (at: number): void => {
    if (openedAt) {
      let gone = (at - openedAt) / 1000;
      for (const [name, seconds] of way) {
        if (gone < seconds) {
          show(name);
          return;
        }
        gone -= seconds;
      }
      if (playFinal(at)) return;
      openedAt = 0;
      tableUntil = at + FIRST_LOOK;
    }
    stage.classList.toggle('has-word', at < wordUntil);
    const start = opened ?? settings.starts;
    const [name, files] = shotAt(GAME, Math.max(0, at - start) / 1000);
    fileAt = files;
    if (at < Math.max(wordUntil, tableUntil)) show('table');
    else if (at < doorUntil) show('door');
    else if (name === 'spots') {
      playProgramme(at);
      return;
    } else show(name);
  };

  /** From the button of the host on, whenever that was. */
  const playCount = (at: number): void => {
    const left = (zero - at) / 1000;
    if (left <= long(LAST) && counted !== zero) {
      counted = zero;
      way = LAST;
      openedAt = zero - long(LAST) * 1000;
      const {from = 0, until = 0} = settings.deal ?? {};
      hasFinal = until - from + left > TOO_LATE;
      lastWordsUntil = 0;
    }
    playDigits(left);
    if (openedAt || left <= 0) {
      playRoom(at);
      return;
    }
    const [name, files] = shotAt(COUNTED, Math.max(0, settings.ten - left));
    fileAt = files;
    if (name === 'spots') playProgramme(at);
    else show(name);
  };

  /** Everything of this moment. */
  const play = (): void => {
    const at = now();
    // Midnight doesn't wait for the answer of a server.
    if (act === 'square' && at >= settings.midnight) act = 'change';
    if (act === 'change' && at >= settings.midnight + settings.minute * 1000)
      void ask();
    if (act === 'square') playSquare(at);
    else if (act === 'change') playChange(at);
    else if (act === 'spots') playProgramme(at);
    else if (act === 'count') playCount(at);
    else if (act === 'room') playRoom(at);
    else show('credits');
    // A screen in the room has no words of its own, and those of the last break are over.
    const {[shot]: words = ''} = settings.whys;
    if (words || (isRoom(act) && !WITH_WORDS.includes(shot))) line(words);
    dress();

    const [left, about] = mainClock(at);
    for (const face of all('[data-nt-clock]', stage)) {
      const {ntClock} = face.dataset;
      if (ntClock === 'text') {
        const text = new Date(roomClock(at) * 1000).toISOString().slice(11, 19);
        if (face.textContent !== text) face.textContent = text;
      } else
        showClock(
          face,
          ntClock === 'midnight'
            ? Math.ceil((settings.midnight - at) / 1000)
            : left,
        );
    }
    for (const about_ of all('[data-nt-clock-says]', stage))
      if (about_.textContent !== about) about_.textContent = about;
    if (Math.floor(left) !== second) {
      second = Math.floor(left);
      sound.tick(shot, left);
    }
  };

  /** Puts what the server says in its place. */
  const take = (html: string): void => {
    const fresh = parse(html.trim());
    if (!fresh?.dataset.tag) {
      void refresh(true); // there is nothing of it any more
      return;
    }
    tag = fresh.dataset.tag;
    ahead = Number(fresh.dataset.now) - Date.now();
    clock = JSON.parse(fresh.dataset.clock || '[]');
    opened = Number(fresh.dataset.opened) || opened;
    const until = Number(fresh.dataset.zero) || zero;
    if (until !== zero) {
      // Another countdown than the one that they had: from its beginning.
      zero = until;
      if (act === 'count') {
        final?.stop();
        shot = '';
        openedAt = 0;
        hasFinal = false;
      }
    }
    const was = act;
    act = fresh.dataset.act || act;
    stage.dataset.act = act;
    const isNew = was !== act && !(isRoom(was) && isRoom(act));
    for (const id of ['nt-panels', 'nt-ask', 'nt-ticker', 'nt-side']) {
      const part = fresh.querySelector(`#${id}`);
      const old = document.getElementById(id);
      if (!part || !old) continue;
      if (id === 'nt-panels' && isNew) old.replaceWith(part);
      else morph(old, part);
    }
    if (isNew) {
      final?.stop();
      shot = '';
      wordUntil = 0;
      openedAt = 0;
      hasFinal = false;
      counted = 0;
      programme.clear();
      stage.classList.remove('has-word');
      count.classList.remove('is-on');
      if (isRoom(act)) open();
    }
    notice();
    play();
  };

  /** What of it is news: something at the table, somebody who whistles, an answer. */
  const notice = (isFirst = false): void => {
    const last = Number(
      stage.querySelector<HTMLElement>('#nt-word')?.dataset.n || 0,
    );
    if (last > word && !isFirst && !openedAt) {
      wordUntil = now() + WORD;
      sound.play('word');
    }
    word = Math.max(word, last);
    for (const one of all('[data-whistle]', stage)) {
      const mark = `${one.id}.${one.dataset.whistle}`;
      if (heard.has(mark)) continue;
      heard.set(mark, isFirst ? 0 : now());
      if (isFirst) continue;
      sound.play('whistle');
      doorUntil = now() + LOOK;
    }
    const crumb = stage.querySelector<HTMLElement>('[data-nt-crumbs]');
    const mark = crumb?.dataset.ntCrumbs || '';
    if (mark && mark !== crumbs && !isFirst) crumbsUntil = now() + CRUMBS;
    crumbs = mark;
  };

  /** The way into the room, once for everybody. In the demo it is a part of its own time.
   * Whoever is there for the countdown has it in there. */
  const open = (): void => {
    const gone = now() - (opened ?? 0);
    if (settings.demo ? gone > SOON_DEMO : wasHere(settings.ref)) return;
    if (act === 'count') return;
    way = OPENING;
    openedAt = (settings.demo && opened) || now();
    hasFinal = gone < SOON;
    lastWordsUntil = 0;
  };

  const ask = async (post?: string, body?: Record<string, string>) => {
    if (isAsking && !post) return;
    isAsking = true;
    askedAt = Date.now();
    try {
      const url = new URL(post || root.dataset.url || '', location.href);
      url.searchParams.set('tag', tag);
      url.searchParams.set('ten', '1'); // it knows what to do with a countdown
      // The change of the year is on the same stage as the square.
      url.searchParams.set(
        'act',
        act === 'change' && now() < settings.midnight + settings.minute * 1000
          ? 'change'
          : stage.dataset.act || '',
      );
      const response = await fetch(url, {
        credentials: 'same-origin',
        signal: pageSignal(),
        ...(post && {
          method: 'POST',
          body: new URLSearchParams({...body, csrf_token: token}),
        }),
      });
      if (response.status === 200) take(await response.text());
    } catch {
      // No signal: the clock goes on by itself.
    } finally {
      isAsking = false;
    }
  };

  root.addEventListener('click', (event) => {
    const target = event.target as Element;
    const button = target.closest<HTMLElement>('[data-nt-post]');
    if (button) {
      const {ntSounds, ntPost} = button.dataset;
      if (ntSounds) sound.wake();
      void ask(ntPost);
    }
    if (target.closest('[data-nt-owner]')) {
      const {n = ''} = document.getElementById('nt-ask')?.dataset ?? {};
      asking = asking === n ? '' : n;
      dress();
    }
    const speaker = target.closest<HTMLElement>('[data-nt-sound]');
    if (speaker) {
      const isOn = sound.toggle(shot, act);
      if (isOn) musicStarts();
      final?.loud(isOn);
      speaker.setAttribute('aria-pressed', String(isOn));
      const icon = speaker.querySelector('.bi');
      icon?.classList.toggle('bi-volume-up-fill', isOn);
      icon?.classList.toggle('bi-volume-mute-fill', !isOn);
    }
  });
  root.addEventListener('submit', (event) => {
    const form = event.target as HTMLFormElement;
    if (!form.matches('[data-nt-asks], [data-nt-jump]')) return;
    event.preventDefault();
    const {name = '', value = ''} = (event as SubmitEvent)
      .submitter as HTMLButtonElement;
    if (form.matches('[data-nt-asks]')) {
      asking = '';
      dress();
      void ask(form.action, {[name]: value});
      return;
    }
    // The demo starts again at another act: a new page, with a clock of its own.
    const hidden = document.createElement('input');
    hidden.type = 'hidden';
    hidden.name = name;
    hidden.value = value;
    const csrf = document.createElement('input');
    csrf.type = 'hidden';
    csrf.name = 'csrf_token';
    csrf.value = token;
    form.append(hidden, csrf);
    form.submit();
  });
  document.addEventListener(
    'visibilitychange',
    () => {
      if (document.hidden) {
        sound.quiet();
        return;
      }
      sound.back();
      void ask();
    },
    {signal: pageSignal()},
  );
  pageSignal().addEventListener('abort', () => {
    sound.stop();
    sparks.stop();
    final?.stop();
  });

  if (isRoom(act)) open();
  notice(true);
  play();
  every(play, TICK);
  every(() => {
    if (document.hidden) return;
    const wait = isRoom(act) ? ASK : ASK_SLOW;
    if (Date.now() - askedAt >= wait) void ask();
  }, 500);
};

export const initPokerTv = (): void => {
  const root = document.querySelector<HTMLElement>('[data-tv-night]');
  if (root) initNight(root);
};
