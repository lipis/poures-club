// The bells of Poures TV (control/tv_bells.py): one next to the name of a channel, one on every
// show with an hour of its own, one under a live match, and one for whoever is a fan
// (macro/fans.html). One tap and this phone or computer rings for it, with an account or without
// one. One more and it doesn't. The first time the browser asks.
//
// What a bell turns on is in data-tv-bell, and what it puts out in data-tv-off, when that is more:
// the one of a channel is lit for as long as anything on it rings. What they say is on the page
// once (tv/bell.html), and the guide knows when each show is on (tv-programme.ts). What this
// device follows is asked once a visit, and only when it rings for something at all.
import {all, on} from '../common/dom';
import {visit} from '../common/nav';
import {savedNote} from '../common/saved';
import {inTheWay, letGo, subscribe, subscription, tell} from './push';
import {seatOf} from './tv-watching';

const LIVE = 'live'; // every match that is played, as in tv_guide.py
const MATCH = 'match:'; // and one of them
const FAN = 'fan:'; // what a section of the fan club has, as in tv_follows.py
// The club tells its own people all of these already.
const OF_CLUB = [LIVE, 'fan:tennis'];
const SWING = 1200; // ms, as long as push-bell-swing in header.css

// These stay from one page to the next.
let follows: string[] = [];
let isOfClub = false; // the club tells this device already that a match is on
let asked = ''; // the language of the page that has asked
let isBusy = false;
const hours = new Map<string, string>(); // when each show rings, in words

let say: ReturnType<typeof savedNote> = () => {};

const words = (): DOMStringMap =>
  document.querySelector<HTMLElement>('[data-tv-words]')?.dataset ?? {};

const namesIn = (text = ''): string[] => text.split(' ').filter(Boolean);

/** What a tap turns on. */
const wanted = ({dataset}: HTMLElement): string[] =>
  namesIn(dataset.tvBell).filter(
    (name) => !(isOfClub && OF_CLUB.includes(name)),
  );

/** What it is lit for, and a tap puts out. */
const held = ({dataset}: HTMLElement): string[] =>
  namesIn(dataset.tvOff ?? dataset.tvBell).filter((name) =>
    follows.includes(name),
  );

const isLit = (bell: Element): boolean =>
  bell.getAttribute('aria-pressed') === 'true';

/** "It rings every day at 20:00, if there is anything new." */
const sentence = (bell: HTMLElement): string => {
  const {rings = '', live = '', match = '', ...rest} = words();
  const whens = wanted(bell).map((name) => {
    if (name === LIVE) return live;
    if (name.startsWith(FAN)) {
      const [first = '', ...letters] = name.slice(FAN.length);
      return rest[`fan${first.toUpperCase()}${letters.join('')}`] || '';
    }
    return name.startsWith(MATCH) ? match : hours.get(name) || '';
  });
  const list = new Intl.ListFormat(document.documentElement.lang);
  return rings.replace('{when}', list.format(whens.filter(Boolean)));
};

/** All the bells of the page, as they are now. */
export const paintBells = (): void => {
  const canRing = inTheWay() !== null && Boolean(words().key);
  for (const bell of all('[data-tv-bell]')) {
    const isOn = held(bell).length > 0;
    const text = sentence(bell);
    bell.hidden = !canRing || !(isOn || wanted(bell).length);
    bell.setAttribute('aria-pressed', String(isOn));
    bell.title = text;
    const {label} = bell.dataset;
    if (!bell.textContent?.trim())
      bell.setAttribute('aria-label', label ? `${label}: ${text}` : text);
    const icon = bell.querySelector('.bi');
    icon?.classList.toggle('bi-bell', !isOn);
    icon?.classList.toggle('bi-bell-fill', isOn);
  }
};

/** A bell for a show, or none when it has no hour of its own. */
export const bellFor = (name: string | null, label: string): HTMLElement[] => {
  if (!name) return [];
  const [bell, icon] = ['button', 'span'].map((tag) =>
    document.createElement(tag),
  );
  bell.setAttribute('type', 'button');
  bell.className = 'tv-bell';
  bell.hidden = true; // until paintBells()
  bell.dataset.tvBell = name;
  bell.dataset.label = label;
  icon.className = 'bi bi-bell';
  icon.setAttribute('aria-hidden', 'true');
  bell.append(icon);
  return [bell];
};

/** When a show is on. days: '' when it is every day. */
export const setHour = (name: string, time: string, days: string): void => {
  const {day = '', week = ''} = words();
  const text = days ? week.replace('{day}', days) : day;
  hours.set(name, text.replace('{time}', time));
};

/** The bell next to the name of the channel. best: what it turns on. bells: all that can ring on
 * this channel. */
export const setChannel = (
  name: string,
  best: string[],
  bells: string[],
): void => {
  const bell = document.getElementById('tv-bell');
  if (!bell) return;
  bell.dataset.tvBell = best.join(' ');
  bell.dataset.tvOff = bells.join(' ');
  bell.dataset.label = name;
};

/** Tells the server what has changed, if anything, and hears all that this device follows. */
const save = async (
  sub: PushSubscription,
  change: {on?: string[]; off?: string[]} = {},
): Promise<void> => {
  const {timeZone} = Intl.DateTimeFormat().resolvedOptions();
  const answer = await tell(`${words().url}?v=${seatOf()}`, {
    subscription: sub.toJSON(),
    zone: timeZone,
    ...change,
  });
  follows = answer.follows ?? [];
  isOfClub = Boolean(answer.club);
  if (!answer.keeps) await letGo(sub);
};

/** Paints them again, and the ones that have just been lit swing. */
const light = (): void => {
  const before = new Set(all('[data-tv-bell]').filter(isLit));
  paintBells();
  for (const bell of all('[data-tv-bell]')) {
    if (!isLit(bell) || before.has(bell)) continue;
    bell.classList.add('is-ringing');
    window.setTimeout(() => bell.classList.remove('is-ringing'), SWING);
  }
};

const tap = async (bell: HTMLElement): Promise<void> => {
  const {app = '', denied = '', failed = '', key = '', off = ''} = words();
  const way = inTheWay();
  if (way === 'ios') void visit(app);
  else if (way) say(denied, true);
  if (way !== '') return;
  const out = held(bell);
  isBusy = true;
  bell.classList.add('is-busy');
  try {
    // They have allowed it in this browser, or it asks them now.
    const sub = await (out.length ? subscription() : subscribe(key));
    if (sub) await save(sub, out.length ? {off: out} : {on: wanted(bell)});
    else follows = [];
    light();
    say(out.length ? off : sentence(bell));
  } catch (error) {
    // Their answer, when it isn't a yes (subscribe()). Whoever has only closed the question knows.
    const {message} = error as Error;
    if (message === 'denied') say(denied, true);
    else if (message !== 'default') say(failed, true);
  } finally {
    isBusy = false;
    bell.classList.remove('is-busy');
  }
};

const ask = async (): Promise<void> => {
  const {lang} = document.documentElement;
  // Another language: it rings in that one from now on.
  if (asked === lang || inTheWay() !== '') return;
  asked = lang;
  try {
    const sub = await subscription();
    if (sub) await save(sub);
  } catch {
    asked = ''; // no signal
  }
  paintBells();
};

/** Once per visit. */
export const initTvBellsOnce = (): void => {
  on('click', '[data-tv-bell]', (_event, bell) => {
    if (!isBusy) void tap(bell);
  });
};

export const initTvBells = (): void => {
  const box = document.querySelector('[data-tv-words]')?.parentElement;
  if (!box) return;
  say = savedNote(box);
  paintBells();
  void ask();
};
