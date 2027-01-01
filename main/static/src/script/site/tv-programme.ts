// Poures TV from the sofa (templates/tv/set.html). The server says once what is in every
// show and what each channel has at every hour (/tv/programme/, tv_guide.py), and from there
// on the set plays it by itself, by the clock of whoever watches: a show, its ads (tv.ts),
// the name of the channel and the next show, round and round, until the hour brings something
// else. So whoever turns it on at the same time sees the same thing, as on every TV. Every second
// break ends with a work of art (tv-gallery.ts) and the others with something else that comes by
// chance (tv-segments.ts), and none of that is on anybody's programme.
//
// One can skip the ads, ask for more of them or turn to another channel. The channel that they
// were on is kept in their own browser, and their TV opens there the next time. When nobody
// touches anything it turns by itself (tv-zapping.ts). Every few seconds the set asks who else is
// watching, whether a match has begun and whether the site has new styles (/tv/room/).
//
// One channel has no programme, only music (mtv.ts). There one show is on for ever, no ad comes
// and the set stays, whatever is played on the first channel. Only a set that has been left on for
// long goes there, and only for the one night at the end of the year. Another one has nothing but
// trailers and ads, for the screen next to that: a set that is on it never goes there by itself.
import {keepAwake} from '../common/awake';
import {hearTime} from '../common/clock';
import {all} from '../common/dom';
import {becomePage, refresh, visit} from '../common/nav';
import {every, later, pageSignal} from '../common/page';
import {isCinema} from './cinema';
import {AFTER as ROUND_AFTER, BEFORE as ROUND_BEFORE} from './clubs-midnight';
import {runKidsCountdown} from './kids-countdown';
import {lineOf, Mtv, want} from './mtv';
import {clockText, isStill, learn, Spots, sing, Tube} from './tv';
import {bellFor, paintBells, setChannel, setHour} from './tv-bells';
import {wear} from './tv-dress';
import {type Hours, zoneAt, zonesOn} from './tv-guide';
import {Hat} from './tv-hat';
import {MARK, REAL} from './tv-real';
import {type Played, prepare, Replay} from './tv-replay';
import {hush, playIn} from './tv-sound';
import {see} from './tv-tally';
import {seatOf, showWatching} from './tv-watching';
import {connect, isOut, isWindow, ZAPPING} from './tv-window';
import {Zapping} from './tv-zapping';
import {VirtualMatch} from './virtual-match';

const TENNIS = 'tennis';
const KIDS = 'kids';
const MTV = 'mtv';
const TRAILERS = 'trailers';
const NIGHT = 'night'; // on the first channel, instead of a match (control/poker_tv.py)
const NOW = 'night now'; // and this set is in the room where it begins
const MIDNIGHT = 'midnight'; // the show that waits for one
const CHANGE = 'change'; // and the one of all the other channels, when it is midnight here
const LAST = 'tv-channel'; // in localStorage
const AD = 10; // seconds, as the guide counts one
const IDENT = 2.2; // the name of the channel, before every show
const BREAK = 4; // ads in a row, where there is nothing but ads
const MORE = 3; // ads for whoever asks for more
const HELLO = 900; // ms. What the set says before anything is on.
const FRESH = 15 * 60_000; // older than that, it asks for the programme again
const AGAIN = 60_000; // without a signal, it tries again after so long
const ROOM_EVERY = 15_000;
const ROLL_EVERY = 60;
const LIGHT = 8000; // the red light is on for each of what the next match can end
const AWAY = 20_000; // nobody was looking for so long: it goes by the clock again
const FADE = 500;
// Seconds around a midnight that the kids' channel shows nothing else.
const BEFORE = 200;
const AFTER = 85;

type Zone = Hours & {
  shows: string[];
  ads: number;
  bell: string | null;
};
type Channel = {
  key: string;
  number: number;
  name: string;
  href: string;
  zones: Zone[];
  // What its own bell turns on (tv-bells.ts), and all that can ring on it.
  best: string[];
  bells: string[];
};
type Show = {
  name: string;
  title: string;
  html: string;
  scenes: HTMLElement[];
  seconds: number;
};
/** A show with the break after it, and how long all of it takes. lots: what the last thing of the
 * break is one of. */
type Slot = {show: Show; seconds: number; lots?: HTMLElement[]};
/** What is on: which of the shows of the zone, and how far into its slot. */
type Now = {
  zone: Zone;
  slots: Slot[];
  index: number;
  into: number;
  isSpecial?: boolean; // somebody has put it on by hand, once
};
type Midnight = {at: number; flag: string};
/** A show that somebody has put on by hand, and when it begins (tv_desk.py). */
type Special = {show: string; channel: string; at: number};
/** A line of the guide: what is on, how much of it is over, and what comes next, when. */
type Line = {title: string; done: number; next?: string; at: number};

const secondsOf = (spot: HTMLElement): number =>
  Number(spot.dataset.seconds) || AD;

const sum = (numbers: number[]): number =>
  numbers.reduce((total, one) => total + one, 0);

const after = (slots: Slot[], index: number): Show =>
  slots[(index + 1) % slots.length].show;

const isArt = (spot: HTMLElement): boolean => spot.matches('.tv-painting');

/** Whether it is one of many, and comes by chance: a work of art, or a random segment. */
const isLot = (spot: HTMLElement): boolean =>
  isArt(spot) || 'draw' in spot.dataset;

/** Which one of them it is: a work of art by its picture, and ours has none. */
const nameOf = (spot: HTMLElement): string =>
  spot.dataset.draw ?? spot.querySelector('img')?.getAttribute('src') ?? '';

const kindOf = (spot: HTMLElement): string =>
  [...spot.classList].find((one) => /^tv-(?!spot$)/.test(one)) ?? '';

/** Which of its scenes is a match that is played again. */
const filmOf = ({scenes}: Show): number =>
  scenes.findIndex((one) => one.querySelector('[data-replay]'));

/** One of ours, or the one on the court of triangles. */
const played = (host: HTMLElement, at = 0): Played =>
  'virtual' in host.dataset ? new VirtualMatch(host, at) : new Replay(host, at);

/** There is not one ad on two of the channels. */
const isBare = ({key}: Channel): boolean => key === KIDS || key === MTV;

/** Those two and the one with nothing but ads are for whoever has asked for them: no set goes
 * there by itself. */
const isApart = (channel: Channel): boolean =>
  isBare(channel) || channel.key === TRAILERS;

/** A show as the page has it (templates/tv/ready.html). */
const readShow = (found: HTMLTemplateElement): Show => {
  const {dataset, content, innerHTML} = found;
  const scenes = all('.tv-spot', content);
  return {
    name: dataset.tvShow || '',
    title: dataset.title || '',
    html: innerHTML,
    scenes,
    seconds: sum(scenes.map(secondsOf)),
  };
};

///////////////////////////////////////////////////////////////////////////////
// The programme, as the server gave it
///////////////////////////////////////////////////////////////////////////////
class Programme {
  readonly tag: string; // another one when it is out of date
  readonly channels: Channel[];
  readonly tickers: Record<string, [string, string][]>;
  readonly repeats: string[]; // ads that are scenes of a show as well
  // For the end of a break: works of art, and random segments.
  readonly art: HTMLElement[];
  readonly segments: HTMLElement[];
  readonly since = Date.now();
  private readonly shows = new Map<string, Show>();
  private readonly midnights: Midnight[];
  private readonly special: Special | null;

  /** Without a word from the server the channels are the ones on the page, and there is
   * nothing but ads on them. */
  constructor(html: string, onPage: Channel[]) {
    const page = document.createElement('template');
    page.innerHTML = html;
    const found = all<HTMLTemplateElement>('[data-tv-show]', page.content);
    for (const show of found.map(readShow)) this.shows.set(show.name, show);
    const data = page.content.querySelector('[data-tv-channels]');
    const {tag, channels, tickers, midnights, repeats, special} = JSON.parse(
      data?.textContent || '{}',
    );
    this.tag = tag || '';
    // In the small window they have other addresses (tv-window.ts).
    const hrefOf = (key: string): string | undefined =>
      onPage.find((one) => one.key === key)?.href;
    this.channels =
      channels?.map((one: Channel) => ({
        ...one,
        href: hrefOf(one.key) ?? one.href,
      })) || onPage;
    this.tickers = tickers || {};
    this.repeats = repeats || [];
    const lotsOf = (name: string): HTMLElement[] => {
      const found = page.content.querySelector<HTMLTemplateElement>(name);
      return found ? all('.tv-spot', found.content) : [];
    };
    this.art = lotsOf('[data-tv-art]');
    this.segments = lotsOf('[data-tv-segments]');
    this.midnights = this.withOurs(midnights || []);
    this.special = special && {...special, at: Date.parse(`${special.start}Z`)};
  }

  /** The one that whoever watches has at home as well, and that one has no flag. */
  private withOurs(found: [string, string][]): Midnight[] {
    if (!found.length) return [];
    const today = new Date();
    const year = today.getFullYear() + (today.getMonth() === 11 ? 1 : 0);
    const ours = new Date(year, 0, 1).getTime();
    return [
      ...found.map(([at, flag]) => ({at: Date.parse(at), flag})),
      {at: ours, flag: ''},
    ]
      .filter(({at, flag}) => at !== ours || !flag)
      .sort((one, other) => one.at - other.at);
  }

  get hasShows(): boolean {
    return this.shows.size > 0;
  }

  channel(key: string | null | undefined): Channel | undefined {
    return this.channels.find((one) => one.key === key);
  }

  show(name: string): Show | undefined {
    return this.shows.get(name);
  }

  /** The first midnight that isn't over yet, somewhere in the world. */
  midnight(now: number): Midnight | undefined {
    return this.midnights.find(({at}) => now < at + AFTER * 1000);
  }

  /** What is only for some days, or for one of them, and comes in the next six. */
  soon({zones}: Channel): Zone[] {
    const today = new Date();
    const found: Zone[] = [];
    const seen = zonesOn(zones, today).map(({title}) => title);
    for (let n = 1; n < 7; n += 1) {
      const day = new Date(
        today.getFullYear(),
        today.getMonth(),
        today.getDate() + n,
      );
      for (const zone of zonesOn(zones, day)) {
        if (!(zone.days || zone.date) || seen.includes(zone.title)) continue;
        seen.push(zone.title);
        found.push(zone);
      }
    }
    return found;
  }

  /** The change of the year, while it is on: on every channel at the same time, by the clock of
   * whoever watches. Only the kids and the music have one of their own (mtv-drop.ts), and the
   * music only while there is any. */
  private change(channel: Channel, at: number): (Slot & {into: number}) | null {
    const show = this.show(CHANGE);
    const ours = this.midnights.find(({flag}) => !flag);
    const {key} = channel;
    const hasOwn = key === KIDS || (key === MTV && this.show(MTV));
    if (!show || !ours || hasOwn) return null;
    const into = (at - ours.at) / 1000 + ROUND_BEFORE;
    const seconds = ROUND_BEFORE + ROUND_AFTER;
    return into >= 0 && into < seconds ? {show, seconds, into} : null;
  }

  isChange(channel: Channel, at: number): boolean {
    return this.change(channel, at) !== null;
  }

  /** What somebody has put on this channel by hand, while it is on. */
  private byHand(channel: Channel, at: number): (Slot & {into: number}) | null {
    const {special} = this;
    const show = special && this.show(special.show);
    if (!show || special.channel !== channel.key) return null;
    const into = (at - special.at) / 1000;
    return into >= 0 && into < show.seconds
      ? {show, seconds: show.seconds, into}
      : null;
  }

  /** When that begins, for whoever is on this channel already. */
  begins(channel: Channel): number {
    const {special} = this;
    return special?.channel === channel.key ? special.at : 0;
  }

  now(channel: Channel, at = new Date()): Now {
    const zone = zoneAt(channel.zones, at);
    if (!zone) throw new Error(`Nothing is on: ${channel.key}`);
    const time = at.getTime();
    const special = this.change(channel, time) ?? this.byHand(channel, time);
    if (special) {
      const {into, ...slot} = special;
      const once = {...zone, title: slot.show.title, ads: 0};
      return {zone: once, slots: [slot], index: 0, into, isSpecial: true};
    }
    const shows = zone.shows.flatMap((name) => this.show(name) ?? []);
    const slots = shows.map((show, index) => {
      const lots = this.lotsAfter(show, index, zone);
      const seconds = show.seconds + this.breakAfter({lots}, zone) + IDENT;
      return {show, seconds, lots};
    });
    const began = new Date(at).setHours(zone.start, 0, 0, 0);
    const round = sum(slots.map(({seconds}) => seconds));
    let into = round ? ((at.getTime() - began) / 1000) % round : 0;
    let index = 0;
    while (slots.length && into >= slots[index].seconds) {
      into -= slots[index].seconds;
      index += 1;
    }
    return {zone, slots, index, into};
  }

  /** The channel after this one, for a set that turns by itself: any with something on, but the
   * ones that somebody has to ask for. */
  next({key}: Channel, at: Date): Channel | undefined {
    return zapping.next(this.channels, key, (one) =>
      isApart(one) ? [] : this.now(one, at).slots.map(({show}) => show.name),
    );
  }

  /** What there is at the end of a break, in turns. After a show full of the same there is
   * nothing. */
  private lotsAfter(
    {scenes}: Show,
    index: number,
    {ads}: Zone,
  ): HTMLElement[] | undefined {
    const isArtsTurn = index % 2 === 0;
    const lots = isArtsTurn ? this.art : this.segments;
    const hasThem = scenes.some(
      (one) => isLot(one) && isArt(one) === isArtsTurn,
    );
    return ads && lots.length && !hasThem ? lots : undefined;
  }

  /** How many seconds the ads take, with what comes after them. All the works of art take as
   * long as each other, and so do all the segments. */
  breakAfter({lots}: Pick<Slot, 'lots'>, {ads}: Zone): number {
    return ads * AD + (lots ? secondsOf(lots[0]) : 0);
  }

  /** What the guide says of a channel that nobody is watching here. */
  line(channel: Channel): Line {
    const {zone, slots, index, into} = this.now(channel);
    if (!slots.length) return {title: zone.title, done: 0, at: 0};
    const {show, seconds} = slots[index];
    const music = show.scenes[0].querySelector<HTMLElement>('[data-mtv]');
    if (music) return lineOf(music);
    return {
      title: show.title,
      done: into / seconds,
      next: slots.length > 1 ? after(slots, index).title : undefined,
      at: Date.now() + (seconds - into) * 1000,
    };
  }
}

///////////////////////////////////////////////////////////////////////////////
// What is on this screen
///////////////////////////////////////////////////////////////////////////////
/** show: its scenes. ads: the break after it, or one that somebody asked for. ident: the
 * name of the channel. midnight: somewhere it strikes, and nothing else is on. match: the
 * score of the match that is played now. */
type Mode = 'show' | 'ads' | 'ident' | 'midnight' | 'match';

let sofa = 0; // since when they are sitting there, from one page to the next
// Which works of art and which segments they have had.
const hat = new Hat<HTMLElement>((one) => ({
  name: nameOf(one),
  kind: kindOf(one),
}));
let turned = 0; // when the page came again by itself, because somebody plays
const zapping = new Zapping(); // it knows what they have had, from one page to the next

class Player {
  mode: Mode = 'ident';
  channel: Channel;
  programme: Programme;
  private readonly root: HTMLElement;
  private readonly tube: Tube;
  private readonly spots: Spots;
  private readonly ident: HTMLElement | null;
  private now: Now;
  private scene = 0; // of the show, the next one
  private next: HTMLElement | null = null; // it. Its pictures come while the one before is on.
  // The scene to go back to after the ads they asked for, and how much of it they had seen.
  private back: {scene: number; late: number} | null = null;
  private ads = 0; // still to come in this break
  private last: HTMLElement | null = null; // and then this
  private began = 0; // the show, or the break
  private ends = 0;
  private until = 0; // this picture
  private stop: (() => void) | null = null;
  private struck = 0; // the last midnight that was on
  private called = 0; // and the last show that somebody put on by hand
  private replay: Played | null = null; // the match that is played again in this scene
  private late = 0; // seconds that this scene has been on already
  private music: Mtv | null = null; // on its own channel
  isAsked = false; // they came for this show alone, and not for the channel
  // The channel that the set goes to by itself, when a show is over at that time. show: the one
  // that comes on this channel otherwise.
  leaves: (at: number, show?: string) => Channel | undefined = () => undefined;
  go: (to: Channel) => boolean = () => false; // whether it has

  constructor(root: HTMLElement, programme: Programme, channel: Channel) {
    this.root = root;
    this.tube = new Tube(root.querySelector('.tv-screen') as HTMLElement);
    this.programme = programme;
    this.channel = channel;
    this.now = programme.now(channel);
    this.ident = root.querySelector('.tv-ident');
    this.spots = new Spots(
      root.dataset.spots || '',
      root.querySelector<HTMLTemplateElement>('[data-tv-first]')?.content,
    );
  }

  /** isAlone: nobody has pressed anything, and so it starts with a show that they haven't had. */
  turnTo(channel: Channel, isAlone = false): void {
    this.channel = channel;
    this.tune(isAlone);
  }

  /** This one, whatever the clock says, and then the channel. at: how many seconds of an old
   * match they have seen already. */
  open(show: Show, at = 0): void {
    const {zone} = this.now;
    this.now = {
      zone: {...zone, title: show.title, ads: 0},
      slots: [{show, seconds: show.seconds}],
      index: 0,
      into: 0,
      isSpecial: true,
    };
    this.isAsked = true;
    this.startShow(at ? filmOf(show) : 0, at);
  }

  /** How many seconds of it they have seen, until it is over. */
  get seen(): number | undefined {
    if (!this.isAsked || this.scene > filmOf(this.show) + 1) return undefined;
    return this.replay?.at ?? this.back?.late ?? 0;
  }

  /** Another programme, because something new has happened, or somebody took something off the
   * air. What is on goes on, unless it isn't the same any more. */
  take(programme: Programme, channel: Channel): void {
    const {zone, slots, index} = this.now;
    const old = slots[index]?.show;
    this.programme = programme;
    this.channel = channel;
    this.next = null;
    if (isBare(channel)) this.spots.queue.length = 0;
    else void this.spots.fill(true);
    if (this.isAsked) return;
    const now = programme.now(channel);
    const at = now.slots.findIndex(({show}) => show.name === old?.name);
    const isHere = at >= 0 && now.zone.title === zone.title;
    if (isHere) this.now = {...now, index: at};
    const music =
      now.slots[at]?.show.scenes[0].querySelector<HTMLElement>('[data-mtv]');
    if (this.music && isHere && music) {
      this.music.take(music);
      return;
    }
    // Whoever is in the middle of a match sees how it ends, with one more view or without it.
    const isSame = isHere && (this.replay || this.show.html === old.html);
    if (!isSame && ['show', 'ident'].includes(this.mode)) this.tune();
  }

  /** By the clock: what everybody else sees on it now. isNew: something else, from its start. */
  tune(isNew = false): void {
    this.back = null;
    this.isAsked = false;
    this.now = this.programme.now(this.channel);
    const {slots, index, into, isSpecial} = this.now;
    const isMatch = this.root.querySelector('.tv-match');
    if (isMatch && this.channel.key === TENNIS) {
      this.setMode('match');
      this.until = Number.POSITIVE_INFINITY;
      this.put(null);
      return;
    }
    if (!slots.length) {
      this.startAds(BREAK);
      return;
    }
    if (isNew && !isSpecial) {
      this.now = {...this.now, index: this.pick(slots, index)};
      this.start();
      return;
    }
    const {show} = slots[index];
    if (isSpecial && show.name === CHANGE) {
      this.startChange();
      return;
    }
    if (into >= show.seconds) {
      // It is in a break, and nobody turns a TV on for the ads: what comes after them.
      this.now = this.following();
      this.start();
      return;
    }
    let scene = 0;
    let late = into;
    while (scene < show.scenes.length - 1) {
      const length = secondsOf(show.scenes[scene]);
      if (late < length) break;
      late -= length;
      scene += 1;
    }
    this.startShow(scene, late);
  }

  /** Many times a second, for what moves by itself (tv-replay.ts). */
  roll(): void {
    this.replay?.tick();
    this.music?.roll();
  }

  /** A match that is played again waits for whoever left for a while, and they may have left
   * only to hear the song. */
  get isPatient(): boolean {
    return (
      this.isAsked ||
      this.replay !== null ||
      this.music !== null ||
      this.isSinging
    );
  }

  /** Whether somebody hears the music. Then they don't have to look at it as well. */
  get isLoud(): boolean {
    return this.music?.isLoud ?? false;
  }

  /** The music, with its sound or without it. */
  press(): void {
    this.music?.press();
  }

  /** Nobody is there, and the music waits for them. */
  rest(): void {
    this.music?.rest();
  }

  private get isSinging(): boolean {
    return this.root.querySelector('.is-singing') !== null;
  }

  tick(): void {
    const now = Date.now();
    if (this.replay) this.follow(this.replay);
    this.music?.wake();
    this.music?.tick();
    if (this.channel.key === KIDS) {
      const next = this.programme.midnight(now);
      if (next && next.at !== this.struck && now > next.at - BEFORE * 1000)
        this.strike(next);
    } else if (!isBare(this.channel)) void this.spots.fill();
    const isFree = !this.isAsked && !['match', 'midnight'].includes(this.mode);
    if (isFree && this.programme.isChange(this.channel, now)) this.tune();
    const begins = this.programme.begins(this.channel);
    if (begins > this.called && now >= begins) {
      this.called = begins;
      if (!['match', 'midnight'].includes(this.mode)) this.tune();
    }
    if (now >= this.until) this.step();
  }

  /** Nobody was looking for a moment, and it waited for them. A song didn't. */
  wait(ms: number): void {
    if (this.mode === 'midnight' || this.isSinging) return;
    this.shift(ms);
  }

  /** Its song plays: this picture stays for so many seconds from now. */
  stay(seconds: number): void {
    this.shift(Date.now() + seconds * 1000 - this.until);
  }

  private shift(ms: number): void {
    this.until += ms;
    this.began += ms;
    this.ends += ms;
  }

  /** The seconds that are left change with every tap on fast forward. */
  private follow(replay: Played): void {
    const now = Date.now();
    const {scenes, seconds} = this.show;
    this.until = replay.isOver ? now : now + replay.left * 1000;
    this.ends =
      this.until + sum(scenes.slice(this.scene).map(secondsOf)) * 1000;
    this.began = this.ends - seconds * 1000;
    replay.show();
  }

  /** Fast forward, and as it was with one more tap. */
  hurry(): void {
    this.replay?.hurry();
    this.say();
  }

  /** A few points back or ahead. Whether there is anything to go back in. */
  leap(by: 1 | -1): boolean {
    this.replay?.leap(by);
    return this.replay !== null;
  }

  /** All the ads of this break, and not only the one that is on. */
  skip(): void {
    if (this.music) this.music.skip();
    else if (this.mode === 'show') this.step();
    if (this.mode !== 'ads') return;
    learn(this.tube.spot, -1);
    if (this.now.slots.length) {
      this.ads = 0;
      this.last = null;
    }
    this.step();
  }

  more(): void {
    if (this.mode === 'show') {
      this.back = {scene: this.scene - 1, late: this.replay?.at ?? 0};
      this.startAds(MORE);
    } else if (this.mode === 'ads') {
      this.ads += MORE;
      this.ends += MORE * AD * 1000;
    }
  }

  /** What is on, for the numbers of the channel (tv-tally.ts). */
  get names(): string[] {
    const {mode, channel} = this;
    const {kind} = this.tube.spot?.dataset ?? {};
    const names = [`channel:${channel.key}`];
    if (mode === 'match') names.push('show:live');
    else if (mode === 'ads') names.push(...(kind ? [`spot:${kind}`] : []));
    else if (mode !== 'ident') names.push(`show:${this.show.name}`);
    return names;
  }

  /** What the guide says of the channel that is on. */
  line(): Line {
    if (this.music) return this.music.line;
    const {zone, slots, index} = this.now;
    if (!slots.length) return {title: zone.title, done: 0, at: 0};
    const isAds = this.mode === 'ads';
    const done = (Date.now() - this.began) / (this.ends - this.began);
    const at =
      this.ends +
      (isAds ? 0 : this.programme.breakAfter(slots[index], zone) * 1000);
    return {
      title: isAds ? this.words : slots[index].show.title,
      done: Math.max(0, Math.min(1, done || 0)),
      next: this.nextTitle(at),
      at,
    };
  }

  /** What comes at that time: another show, or another channel. Nothing, when it is the same. */
  private nextTitle(at: number): string | undefined {
    const {slots, index, isSpecial} = this.now;
    const {show} = slots[index];
    if (this.back) return show.title;
    if (isSpecial || this.mode === 'match') return undefined;
    const {slots: later, index: next} = this.following(new Date(at));
    const to = this.leaves(at, later[next]?.show.name);
    const title = to ? to.name : later[next]?.show.title;
    return title === show.title && this.mode !== 'ads' ? undefined : title;
  }

  /////////////////////////////////////////////////////////////////////////////
  // One picture after the other
  /////////////////////////////////////////////////////////////////////////////
  /** The one that is on, where there are any. */
  private get show(): Show {
    return this.now.slots[this.now.index].show;
  }

  private step(): void {
    const {mode, back} = this;
    if (mode === 'show' && this.scene < this.show.scenes.length)
      this.playScene();
    else if (mode === 'show' && this.now.zone.ads)
      this.startAds(this.now.zone.ads, this.now.slots[this.now.index].lots);
    else if (mode === 'ads' && this.ads > 0) this.playAd();
    else if (mode === 'ads' && this.last) this.hang(this.last);
    else if (mode === 'ads' && back) {
      this.back = null;
      this.startShow(back.scene, back.late);
    } else if (mode === 'ident') this.start();
    else if (mode === 'midnight' || this.now.isSpecial) this.tune();
    else {
      const next = this.following();
      const to = this.leaves(Date.now(), next.slots[next.index]?.show.name);
      if (to && this.go(to)) return;
      // The name of the channel, and in words already what comes after it.
      this.now = next;
      this.setMode('ident');
      this.until = Date.now() + IDENT * 1000;
      this.began = this.until;
      this.ends = this.began;
      if (next.slots.length) {
        zapping.see(this.show.name);
        this.ends += this.show.seconds * 1000;
      }
      this.say();
    }
  }

  private start(): void {
    if (this.now.slots.length) this.startShow();
    else this.startAds(BREAK);
  }

  private setMode(mode: Mode): void {
    this.mode = mode;
    this.root.dataset.mode = mode;
    this.ident?.classList.toggle('is-on', mode === 'ident');
  }

  private put(spot: HTMLElement | null): void {
    if (this.stop) later(this.stop, FADE);
    this.stop = null;
    this.replay = null;
    this.music?.stop();
    this.music = null;
    this.tube.play(spot);
    if (spot && isLot(spot)) hat.see(spot);
    const kids = spot?.querySelector<HTMLElement>('.kids-count');
    if (kids) this.stop = runKidsCountdown(kids);
    const again = spot?.querySelector<HTMLElement>('[data-replay]');
    if (again) this.replay = played(again, this.late);
    this.late = 0;
    const music = spot?.querySelector<HTMLElement>('[data-mtv]');
    if (music) {
      this.music = new Mtv(music, () => this.say());
      this.until = Number.POSITIVE_INFINITY;
    }
    // They have the sound on, since the song that they have heard before.
    const seconds = spot ? playIn(spot) : 0;
    if (seconds) this.stay(seconds);
    this.say();
  }

  /** What it says of a break. What comes by chance in it is no ad and neither are the real news,
   * and they say so themselves. */
  private get words(): string {
    const list = this.root.querySelector<HTMLElement>('[data-tv-list]');
    const {spot} = this.tube;
    const isNoAd = spot && (isLot(spot) || spot.dataset.kind === REAL);
    return (isNoAd && spot.dataset.title) || list?.dataset.ads || '';
  }

  /** What is on, in words, and the buttons that make sense with it. */
  private say(): void {
    const {mode, now, music} = this;
    const isAds = mode === 'ads';
    const isMatch = mode === 'match';
    const hasNoShow = !now.slots.length;
    // Under the picture: there is an ad that is a button itself.
    const [what, why, skip, more, fast] = [
      'what',
      'why',
      'skip',
      'more',
      'fast',
    ].map((name) =>
      this.root.querySelector<HTMLElement>(`.tv-under [data-tv-${name}]`),
    );
    if (what) {
      const players = all('.tv-match .lb-name', this.root);
      const names = players.map((one) => one.textContent?.trim()).join(' – ');
      const title = hasNoShow ? now.zone.title : this.show.title;
      what.textContent = isMatch ? names : isAds ? this.words : title;
    }
    // An ad and a scene bring their own (Tube).
    if (why && (isMatch || mode === 'ident')) why.textContent = '';
    if (skip) skip.hidden = !isAds;
    const isFixed = isMatch || mode === 'midnight';
    if (more) more.hidden = hasNoShow || isFixed || isApart(this.channel);
    for (const one of all('.tv-under [data-tv-music]', this.root))
      one.hidden = !music;
    if (music) {
      if (what) what.textContent = music.title;
      if (why) why.textContent = music.about;
      for (const one of all('[data-tv-loud]', this.root))
        one.setAttribute('aria-pressed', String(music.isLoud));
    }
    if (fast) {
      fast.hidden = !this.replay;
      fast.setAttribute('aria-pressed', String(this.replay?.isFast ?? false));
    }
  }

  /** The show of this slot, from one of its scenes on. late: how long that has been on. */
  private startShow(from = 0, late = 0): void {
    const {name, scenes, seconds} = this.show;
    const scene = Math.min(from, scenes.length - 1);
    zapping.see(name);
    this.scene = scene;
    this.next = null;
    this.late = late;
    prepare(scenes);
    this.began = Date.now() - sum(scenes.slice(0, scene).map(secondsOf)) * 1000;
    this.ends = this.began + seconds * 1000;
    this.playScene();
  }

  /** Two minutes in all the clubs, and one of wishes. It goes by the clock and never waits. */
  private startChange(): void {
    const {slots, into} = this.now;
    const {show, seconds} = slots[0];
    this.setMode('midnight');
    this.began = Date.now() - into * 1000;
    this.until = this.began + seconds * 1000;
    this.ends = this.until;
    const spot = document.importNode(show.scenes.at(-1) as HTMLElement, true);
    const clubs = spot.querySelector<HTMLElement>('[data-midnight]');
    if (clubs)
      clubs.dataset.at = new Date(
        this.began + ROUND_BEFORE * 1000,
      ).toISOString();
    this.put(spot);
  }

  /** The next scene. A work of art or a segment that they have had is another one of its kind
   * now, for as long. */
  private bring(): HTMLElement {
    const {scenes} = this.show;
    const scene = scenes[this.scene];
    const {art, segments} = this.programme;
    const others = [...art, ...segments].filter(
      (one) =>
        kindOf(one) === kindOf(scene) &&
        secondsOf(one) <= secondsOf(scene) &&
        !scenes.some((other) => nameOf(other) === nameOf(one)),
    );
    const isOld = isLot(scene) && hat.has(scene);
    const next =
      (isOld && this.pickLot(others)) || document.importNode(scene, true);
    next.dataset.seconds = scene.dataset.seconds;
    return next;
  }

  private playScene(): void {
    const scene = this.next ?? this.bring();
    this.scene += 1;
    this.setMode('show');
    this.until = Date.now() + secondsOf(scene) * 1000;
    const next = this.programme.midnight(Date.now());
    if (next && this.show.name === MIDNIGHT) this.dress(scene, next);
    // The paparazzi know since when, and tell nobody else.
    const minutes = String(Math.floor((Date.now() - sofa) / 60_000));
    for (const line of all('[data-tv-sofa]', scene))
      if (Number(minutes) > 1)
        line.textContent = String(line.dataset.tvSofa).replace('{n}', minutes);
    this.put(scene);
    this.next = this.scene < this.show.scenes.length ? this.bring() : null;
  }

  private startAds(count: number, lots: HTMLElement[] = []): void {
    this.setMode('ads');
    this.ads = count;
    this.last = this.pickLot(lots);
    this.began = Date.now();
    const rest = this.last ? secondsOf(this.last) : 0;
    this.ends = this.began + (count * AD + rest) * 1000;
    this.playAd();
  }

  /** Which of the shows of a zone is the next one. from: the one whose turn it is. */
  private pick(slots: Slot[], from: number): number {
    const names = slots.map(({show}) => show.name);
    return zapping.isOn && slots.length ? zapping.pick(names, from) : from;
  }

  /** The next one that comes by chance: our own work of art first, and then any that they haven't
   * had. It is on in half a minute, and its pictures come in the meantime. */
  private pickLot(lots: HTMLElement[]): HTMLElement | null {
    const ours = lots.find((one) => !nameOf(one) && !hat.has(one));
    const one = ours ?? hat.draw(lots);
    return one ? document.importNode(one, true) : null;
  }

  /** It comes out of nowhere, for no reason at all. */
  private hang(spot: HTMLElement): void {
    this.last = null;
    const image = spot.querySelector('img');
    if (image && !image.naturalWidth) {
      this.step(); // there is no signal, or not much of it
      return;
    }
    this.until = Date.now() + secondsOf(spot) * 1000;
    this.put(spot);
  }

  /** The next one, without what the shows have already. */
  private playAd(): void {
    const isTold = (kind: string): boolean =>
      this.now.slots.length > 0 && this.programme.repeats.includes(kind);
    const spot = this.channel.key === KIDS ? null : this.spots.next(isTold);
    if (!spot) {
      // They are on their way, or there is no signal: the name of the channel stays.
      this.ads = 0;
      this.last = null;
      this.step();
      return;
    }
    this.ads -= 1;
    this.until = Date.now() + secondsOf(spot) * 1000;
    this.put(spot);
  }

  /** The next show, or the first one of the zone that has just begun. By its name: the programme
   * may be another one by now, with a show more or less, and a zone may have a show twice. */
  private following(at = new Date()): Now {
    const {zone, slots, index} = this.now;
    const now = this.programme.now(this.channel, at);
    const isSame =
      now.zone.start === zone.start && now.zone.title === zone.title;
    if (!isSame || !now.slots.length) return {...now, index: 0};
    const isOn = ({show}: Slot): boolean =>
      show.name === slots[index]?.show.name;
    const last = now.slots[index] && isOn(now.slots[index]) ? index : -1;
    const next = (last < 0 ? now.slots.findIndex(isOn) : last) + 1;
    return {...now, index: this.pick(now.slots, next % now.slots.length)};
  }

  /** Somewhere it is almost midnight, and whatever is on stops for it. */
  private strike(next: Midnight): void {
    this.struck = next.at;
    // What was on just before it: after the one at home everybody is in bed.
    const now = this.programme.now(this.channel, new Date(next.at - 1000));
    const index = now.slots.findIndex(({show}) => show.name === MIDNIGHT);
    const scene = now.slots[index]?.show.scenes.at(-1);
    if (!scene) return; // they are asleep
    this.now = {...now, index};
    this.setMode('midnight');
    this.began = Date.now();
    this.until = next.at + AFTER * 1000;
    this.ends = this.until;
    const spot = scene.cloneNode(true) as HTMLElement;
    this.dress(spot, next);
    this.put(spot);
  }

  /** When it is, and where. At home it needs no flag. */
  private dress(scene: HTMLElement, {at, flag}: Midnight): void {
    const kids = scene.querySelector<HTMLElement>('.kids-count');
    if (!kids) return;
    kids.dataset.at = new Date(at).toISOString();
    const sign = kids.querySelector<HTMLElement>('[data-tv-flag]');
    const place = kids.querySelector<HTMLElement>('[data-tv-place]');
    if (!sign || !place) return;
    sign.hidden = !flag;
    if (!flag) return;
    sign.classList.add(`fi-${flag}`);
    const names = new Intl.DisplayNames([document.documentElement.lang], {
      type: 'region',
    });
    place.textContent = names.of(flag.toUpperCase()) || '';
    place.style.setProperty('--letters', String(place.textContent.length));
  }
}

///////////////////////////////////////////////////////////////////////////////
// The channels
///////////////////////////////////////////////////////////////////////////////
const remember = (key: string): void => {
  // The kids turned it there, nobody wants to be woken up by a guitar, and the ads are only for as
  // long as something else is on.
  if ([KIDS, MTV, TRAILERS].includes(key)) return;
  try {
    localStorage.setItem(LAST, key);
  } catch {
    // Private mode: it opens on the first one.
  }
};

const lastOne = (): string | null => {
  try {
    return localStorage.getItem(LAST);
  } catch {
    return null;
  }
};

/** The channels as the page has them, for as long as there is no programme. */
const onPage = (list: HTMLElement): Channel[] =>
  all<HTMLAnchorElement>('.tv-channel', list).map((link, index) => ({
    key: link.dataset.tvChannel || '',
    number: index + 1,
    name: link.querySelector('.tv-name')?.firstChild?.textContent?.trim() || '',
    href: link.href,
    zones: [
      {
        start: 0,
        title: '',
        shows: [],
        ads: 0,
        days: null,
        date: null,
        bell: null,
      },
    ],
    best: [],
    bells: [],
  }));

const hourOf = ({start}: Zone): string =>
  `${String(start).padStart(2, '0')}:00`;

/** "Sunday", "Friday and Saturday", or "31 December", in the language of the page. */
const daysOf = ({days, date}: Zone): string => {
  const {lang} = document.documentElement;
  const [month, day] = (date || '').split('-').map(Number);
  if (day)
    return new Intl.DateTimeFormat(lang, {
      day: 'numeric',
      month: 'long',
    }).format(new Date(2024, month - 1, day));
  const name = new Intl.DateTimeFormat(lang, {weekday: 'long'});
  // The first of September 2024 was a Sunday.
  const names = (days || []).map((n) => name.format(new Date(2024, 8, 1 + n)));
  return new Intl.ListFormat(lang).format(names);
};

/** Writes only what has changed: there is a line for every channel, every second. */
const write = (element: Element | null, text: string): void => {
  if (element && element.textContent !== text) element.textContent = text;
};

type Room = {
  tag: string; // of the programme as it is now
  styles: string; // of the site as it is now
  look: string; // of the first channel, and the name on its court
  event: string;
  points: [string, string][]; // what the next match can end: who plays it, and its page
  on: string; // which match is on the channel, and if it is over
  live: boolean;
  match: string;
  counts: Record<string, number>;
  names: string[] | null;
  more: number;
};

/** The list next to the set, and under a live match, where there is no set: what is on, what
 * comes next and who watches. */
export class Guide {
  programme: Programme;
  match = ''; // who plays on the first channel
  private readonly list: HTMLElement;
  private readonly seat = seatOf();
  private counts: Room['counts'] = {}; // how many watch each channel

  constructor(list: HTMLElement, programme: Programme) {
    this.list = list;
    this.programme = programme;
  }

  /** player: the channel that is on here goes by what it plays, and not by the clock. */
  draw(player?: Player): void {
    this.drawCounts();
    for (const link of all('.tv-channel', this.list)) {
      const channel = this.programme.channel(link.dataset.tvChannel);
      if (!channel) continue;
      const isMatch = channel.key === TENNIS && Boolean(this.match);
      const isHere = player?.channel === channel;
      const line = isHere ? player.line() : this.programme.line(channel);
      const {title, done, next, at} = line;
      const [on, then, bar] = ['on', 'then', 'bar'].map((name) =>
        link.querySelector<HTMLElement>(`[data-tv-${name}]`),
      );
      write(on, isMatch ? this.match : title);
      const time = next ? `${clockText(new Date(at))} ` : '';
      write(then, isMatch || !next ? '\u00a0' : time + next);
      bar?.style.setProperty('--done', isMatch ? '1' : done.toFixed(3));
    }
  }

  /** The bell of the channel, and when each of the others rings. */
  drawBells({name, best, bells, zones}: Channel): void {
    for (const zone of zones)
      if (zone.bell) setHour(zone.bell, hourOf(zone), daysOf(zone));
    setChannel(name, best, bells);
    paintBells();
  }

  /** All that the channel has today, under the set, and what comes on some other day. */
  drawDay(channel: Channel): void {
    const day = document.querySelector<HTMLElement>('[data-tv-day]');
    const week = day?.querySelector<HTMLElement>('[data-tv-week]');
    if (!day || !week) return;
    const now = this.programme.now(channel).zone;
    const zones = zonesOn(channel.zones, new Date());
    const soon = this.programme.soon(channel);
    day.querySelector('ol')?.replaceChildren(
      ...zones.map((zone) => {
        const line = this.zoneLine(zone);
        line.classList.toggle('is-now', zone.start === now.start);
        line.classList.toggle('is-over', zone.start < now.start);
        return line;
      }),
    );
    week
      .querySelector('ol')
      ?.replaceChildren(
        ...soon.map((zone) => this.zoneLine(zone, `${daysOf(zone)}, `)),
      );
    day.hidden = zones.length < 2;
    week.hidden = !soon.length;
    this.drawBells(channel);
  }

  private zoneLine(zone: Zone, day = ''): HTMLElement {
    const line = document.createElement('li');
    const [time, title, shows] = ['time', 'b', 'span'].map((name) =>
      document.createElement(name),
    );
    const names = zone.shows.flatMap(
      (name) => this.programme.show(name)?.title || [],
    );
    time.textContent = day + hourOf(zone);
    title.textContent = zone.title;
    shows.textContent = [...new Set(names)].join(' · ');
    line.append(time, title, shows, ...bellFor(zone.bell, zone.title));
    return line;
  }

  /** How many watch this channel. */
  watching({key}: Channel): number {
    return this.counts[key] || 0;
  }

  drawCounts(): void {
    // Under a match its picture has the number too, and counts more often than we ask.
    const onAir = document.querySelector('.live-eyes [data-viewers]');
    if (onAir) this.counts[TENNIS] = Number(onAir.textContent);
    for (const link of all('.tv-channel', this.list)) {
      const eyes = link.querySelector<HTMLElement>('[data-tv-count]');
      const count = this.counts[link.dataset.tvChannel || ''] || 0;
      if (eyes) eyes.hidden = !count;
      write(eyes?.lastElementChild ?? null, String(count));
    }
  }

  /** They have turned from one channel to another: that much is known before the answer. */
  move(from: Channel, to: Channel): void {
    this.counts[from.key] = Math.max(0, this.watching(from) - 1);
    this.counts[to.key] = this.watching(to) + 1;
  }

  private urlOf(channel = '', was = ''): URL {
    const url = new URL(this.list.dataset.room || '', location.href);
    const values = {c: channel, was, v: this.seat};
    url.search = new URLSearchParams(values).toString();
    return url;
  }

  /** The page goes, and nobody waits until the server has missed them. */
  leave({key}: Channel): void {
    const answer = fetch(this.urlOf('', key), {
      credentials: 'same-origin',
      keepalive: true,
    });
    answer.catch(() => {}); // no signal: it misses them in a while
  }

  /** Says that they are here, and asks who else is. was: the channel that they left. */
  async ask(channel?: Channel, was = ''): Promise<Room | null> {
    const asked = Date.now();
    try {
      const response = await fetch(this.urlOf(channel?.key, was), {
        credentials: 'same-origin',
        signal: pageSignal(),
      });
      hearTime(response, asked);
      if (!response.ok) return null;
      const room: Room = await response.json();
      wear(room.styles);
      this.fillRoom(room, channel);
      return room;
    } catch {
      return null; // no signal: whoever was there is still there
    }
  }

  private fillRoom(room: Room, channel?: Channel): void {
    this.match = room.match;
    this.counts = room.counts;
    // Whoever reads it is one of them.
    if (channel) this.counts[channel.key] ||= 1;
    this.drawCounts();
    this.list
      .querySelector(`.tv-channel[data-tv-channel=${TENNIS}]`)
      ?.classList.toggle('is-live', room.live);
    const line = this.list.querySelector<HTMLElement>('[data-tv-room]');
    if (!line || !channel) return;
    // The number is on the channel already. Here are the names, for whoever may see them.
    const {names, more} = room;
    line.hidden = !names?.length && !line.querySelector('small');
    const last = names?.length && more ? ` +${more}` : '';
    write(line.querySelector('b'), (names || []).join(', ') + last);
  }
}

///////////////////////////////////////////////////////////////////////////////
// The set
///////////////////////////////////////////////////////////////////////////////
export const ask = async (list: HTMLElement): Promise<Programme> => {
  let html = '';
  const asked = Date.now();
  try {
    // This script has the player for the music (mtv.ts). An older one, on a page that has been
    // open for long, doesn't say so and never hears of that channel.
    const response = await fetch(`${list.dataset.programme}?music`, {
      credentials: 'same-origin',
      signal: pageSignal(),
    });
    hearTime(response, asked);
    if (response.ok) html = await response.text();
  } catch {
    // No signal.
  }
  return new Programme(html, onPage(list));
};

/** Under a live match, and in the rest of the page that has no set. */
const initList = async (list: HTMLElement): Promise<void> => {
  const signal = pageSignal();
  const guide = new Guide(list, await ask(list));
  if (signal.aborted) return;
  const first = guide.programme.channel(TENNIS);
  if (first) guide.drawBells(first);
  const draw = (): void => guide.draw();
  void guide.ask().then(draw);
  draw();
  every(draw, 1000);
  every(() => void (document.hidden || guide.ask()), ROOM_EVERY);
};

/** The last evening of a year has a clock in the corner that counts down to the next one, by the
 * time of whoever watches. Its last two minutes have clocks of their own (clubs-midnight.ts). */
const waitForYear = (root: HTMLElement): void => {
  const clock = root.querySelector<HTMLElement>('[data-tv-eve]');
  if (!clock) return;
  const midnight = new Date(Number(clock.dataset.tvEve), 0, 1).getTime();
  const left = Math.ceil((midnight - Date.now()) / 1000);
  clock.hidden = left <= ROUND_BEFORE || left > 24 * 3600;
  const [hours, minutes, seconds] = [3600, 60, 1].map(
    (unit, n) => Math.floor(left / unit) % (n ? 60 : 24),
  );
  write(
    clock.querySelector('time'),
    `${hours}:${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`,
  );
};

const initSet = async (root: HTMLElement, list: HTMLElement): Promise<void> => {
  const signal = pageSignal();
  const isPage = root.dataset.tvPage !== undefined;
  const screen = root.querySelector('.tv-screen') as HTMLElement;
  const hello = Date.now();
  if (!sofa) sofa = hello;
  const lamp = root.querySelector<HTMLAnchorElement>('[data-tv-light]');
  let away = 0;
  let isInView = true;
  let on = root.dataset.on || '';
  let points: Room['points'] = [];
  if (lamp && !lamp.hidden)
    points = [[lamp.querySelector('span')?.textContent || '', lamp.href]];

  const guide = new Guide(list, await ask(list));
  if (signal.aborted) return;
  const first = guide.programme.channel(root.dataset.channel);
  if (!first) return;
  // The channel of the address, or the last one they were on. A match comes before both.
  const args = new URLSearchParams(location.search);
  // Whoever comes to the address of another channel has picked it. The small window goes on as
  // the TV that it came out of.
  const isFirst = first.key === TENNIS;
  zapping.isOn = args.has('zap') ? args.get('zap') === '1' : isFirst;
  zapping.arrive();
  zapping.touch();
  if (args.has('loud')) want(true);
  const isFree = isFirst && !on && !args.has('c');
  const start = (isFree && guide.programme.channel(lastOne())) || first;
  const player = new Player(root, guide.programme, start);
  // A match that they came to see again: it has an address of its own.
  const found = root.querySelector<HTMLTemplateElement>('[data-tv-show]');
  const picked = found && readShow(found);
  let isShowing = Boolean(picked);
  // Somebody plays, and it is on the page of the first channel. When this is that page, and it
  // has none of it, there is nothing to go to.
  const hasMatch = root.querySelector('.tv-match') !== null;
  const known = isFirst && !hasMatch ? on : '';
  const isLive = (): boolean => on !== '' && on !== known;
  const isElsewhere = (): boolean => isLive() && !hasMatch;

  /** What runs along the bottom. It goes on from where it was when it is still the same. */
  let told = '';
  const tell = (key: string): void => {
    const lines = guide.programme.tickers[key] || [];
    const ticker = root.querySelector<HTMLElement>('.tv-lines p');
    const all = lines.flat().join('');
    if (!ticker || !lines.length || all === told) return;
    told = all;
    ticker.replaceChildren(
      ...lines.map(([label, text]) => {
        const [line, sign] = ['span', 'b'].map((tag) =>
          document.createElement(tag),
        );
        sign.textContent = label;
        sign.classList.toggle('rl-sign', label === MARK);
        line.append(...(label ? [sign, ' '] : []), text);
        return line;
      }),
    );
    ticker.style.setProperty('--letters', String(all.length));
  };

  /** The red light in the corner, for one after the other. The kids have none. */
  const light = (): void => {
    if (!lamp) return;
    const turn = Math.floor(Date.now() / LIGHT) % points.length;
    const [names, href] = points[turn] || ['', ''];
    lamp.hidden = !names || root.dataset.channel === KIDS;
    if (!names) return;
    write(lamp.querySelector('span'), names);
    if (lamp.getAttribute('href') !== href) lamp.setAttribute('href', href);
  };

  /** The key of the zapping is lit while it goes. */
  const paint = (): void => {
    for (const one of all('[data-tv-zapping]', root))
      one.setAttribute('aria-pressed', String(zapping.isOn));
  };

  /** Everything around the picture that says which channel it is. */
  const dress = (channel: Channel): void => {
    const {key, name} = channel;
    // A TV that turns by itself has one address, and that is where it starts again.
    const {href} = (zapping.isOn && guide.programme.channel(TENNIS)) || channel;
    root.dataset.channel = key;
    for (const link of all('[data-tv-channel]', root)) {
      const isOn = link.dataset.tvChannel === key;
      if (isOn) link.setAttribute('aria-current', 'true');
      else link.removeAttribute('aria-current');
      // On a phone they are a strip, which goes to the one that is on.
      const strip = isOn && link.closest('ul');
      if (!strip) continue;
      const left = link.offsetLeft - (strip.clientWidth - link.offsetWidth) / 2;
      strip.scrollTo({left, behavior: isStill() ? 'auto' : 'smooth'});
    }
    for (const one of all('[data-tv-name]')) write(one, name);
    for (const door of all('[data-tv-door]'))
      door.hidden = (door.dataset.tvDoor === MTV) !== (key === MTV);
    tell(key);
    light();
    paint();
    guide.drawDay(channel);
    if (!isPage || isShowing || isHere(href)) return;
    becomePage(href);
    const bare = document.title.replace(/^.* · (?=Poures TV)/, '');
    document.title = key === TENNIS ? bare : `${name} · ${bare}`;
  };

  const isHere = (href: string): boolean => {
    const {pathname, search} = new URL(href, location.href);
    return pathname + search === location.pathname + location.search;
  };

  let isAsking = false;
  let asked = 0; // when
  let wanted = ''; // the tag of the programme that it asked for last
  const renew = async (): Promise<void> => {
    if (isAsking) return;
    isAsking = true;
    asked = Date.now();
    const programme = await ask(list);
    isAsking = false;
    if (signal.aborted) return;
    // Without a signal the old one is still better than nothing.
    const channel = programme.channel(player.channel.key);
    if (!programme.hasShows || !channel) {
      wanted = '';
      return;
    }
    guide.programme = programme;
    player.take(programme, channel);
    tell(channel.key);
    guide.drawDay(channel);
  };

  /** On the screen, and in the list next to it. */
  const count = (): void => {
    guide.drawCounts();
    showWatching(screen, guide.watching(player.channel));
  };

  const look = async (was = ''): Promise<void> => {
    const room = await guide.ask(player.channel, was);
    if (!room) return;
    count();
    points = room.points;
    light();
    if (room.look) root.dataset.look = room.look;
    else delete root.dataset.look;
    write(root.querySelector('[data-tv-event]'), room.event);
    // Once for each: whatever is wrong, nobody asks for all of it every few seconds.
    if (room.tag !== guide.programme.tag && room.tag !== wanted) {
      wanted = room.tag;
      void renew();
    }
    // Whoever came to see an old match sees all of it first. Only not where the cards are: from
    // the big button on, everything there is about that.
    const isNow = room.on === NOW;
    if (room.on === on || ((isShowing || player.isAsked) && !isNow)) return;
    // Whatever is wrong, the page doesn't come again and again.
    if (Date.now() - turned < ROOM_EVERY) return;
    on = room.on;
    root.dataset.on = on;
    // Somebody plays, or has just won: that comes first, for whoever is on that channel, and for
    // a TV that turns by itself on any other. Not for whoever wanted music: only the night of the
    // year does, when nobody has touched it for long. And never for whoever wanted the ads.
    const {key} = player.channel;
    let isLeft = zapping.isOn;
    if (key === TRAILERS) isLeft = false;
    else if (isNow) isLeft = key !== KIDS;
    else if (key === MTV) isLeft = on === NIGHT && zapping.isLeft();
    if (key === TENNIS || (isLeft && on)) comeHome();
  };

  /** The page of the first channel, with the match on it. */
  const comeHome = (): void => {
    turned = Date.now();
    const {href} = guide.programme.channel(TENNIS) ?? first;
    if (isPage && !isHere(href)) becomePage(href);
    void refresh(isPage);
  };

  /** isAlone: nobody has pressed anything. */
  const turnTo = (channel: Channel, isAlone = false): void => {
    if (!zapping.isOn) remember(channel.key);
    if (channel === player.channel && !player.isAsked) {
      dress(channel);
      return;
    }
    const was = player.channel.key;
    guide.move(player.channel, channel);
    zapping.arrive();
    player.turnTo(channel, isAlone);
    count();
    isShowing = false;
    dress(channel);
    const zap = root.querySelector<HTMLElement>('[data-tv-zap]');
    write(zap?.querySelector('b') ?? null, String(channel.number));
    write(zap?.querySelector('span') ?? null, channel.name);
    zap?.classList.remove('is-on');
    void zap?.offsetWidth; // so that it plays again
    zap?.classList.add('is-on');
    guide.draw(player);
    void look(was);
  };

  /** What they pressed. A match has the whole page of its channel. The set on another page goes
   * there as well when that was on before they came: only a set that turns by itself doesn't. */
  const press = (channel?: Channel): void => {
    if (!channel) return;
    zapping.isOn = false;
    const hasPage = isElsewhere() || (on !== '' && !hasMatch && !isPage);
    if (channel.key === TENNIS && hasPage) void visit(channel.href);
    else turnTo(channel);
  };

  /** Where the set goes by itself at that time. While somebody plays there is only one place. */
  const nextOne = (at = Date.now()): Channel | undefined =>
    isLive()
      ? guide.programme.channel(TENNIS)
      : guide.programme.next(player.channel, new Date(at));

  player.leaves = (at, show) =>
    zapping.isTime(at, show) ? nextOne(at) : undefined;
  player.go = (channel) => {
    if (channel.key !== TENNIS || !isElsewhere()) {
      turnTo(channel, true);
      return true;
    }
    // Its page is on the way, and in the meantime this one goes on.
    if (Date.now() - turned > ROOM_EVERY) comeHome();
    return false;
  };

  /** The key of the zapping: another channel at once, and then by itself, or it stays here. */
  const zap = (): void => {
    if (player.channel.key === KIDS) return;
    zapping.isOn = !zapping.isOn;
    if (!zapping.isOn) remember(player.channel.key);
    dress(player.channel);
    const channel = zapping.isOn && nextOne();
    if (channel) player.go(channel);
  };

  const step = (by: number): void => {
    const {channels} = guide.programme;
    const at = channels.indexOf(player.channel) + by;
    press(channels[(at + channels.length) % channels.length]);
  };

  // Whoever hears the music may read something else on the page.
  const isWatching = (): boolean =>
    !document.hidden && !isOut() && (isInView || isCinema() || player.isLoud);

  const eye = new IntersectionObserver(
    (entries) => {
      isInView = entries[entries.length - 1].isIntersecting;
    },
    {threshold: 0.2},
  );
  eye.observe(screen);
  signal.addEventListener('abort', () => eye.disconnect());
  // A TV stays on, and this one may be a laptop at the end of a table.
  keepAwake(() => isWatching() && (isPage || isCinema() || isWindow()));

  root.addEventListener('click', (event) => {
    const target = event.target as Element;
    const link = target.closest<HTMLAnchorElement>('[data-tv-channel]');
    const spot = target.closest<HTMLElement>('.tv-spot');
    const song = target.closest<HTMLElement>('[data-tv-song]');
    if (song) {
      event.preventDefault();
      player.stay(sing(song));
    } else if (target.closest('[data-tv-zapping]') && !isOut()) zap();
    else if (target.closest('[data-tv-loud]')) player.press();
    else if (target.closest('[data-tv-next]')) player.skip();
    else if (target.closest('[data-tv-fast]')) player.hurry();
    else if (target.closest('[data-tv-skip]')) player.skip();
    else if (target.closest('[data-tv-more]')) player.more();
    else if (spot?.dataset.kind) learn(spot, 1);
    if (!link || event.metaKey || event.ctrlKey || event.shiftKey) return;
    if (isOut()) return; // it turns the one in the small window
    event.preventDefault();
    press(guide.programme.channel(link.dataset.tvChannel));
    guide.draw(player);
  });
  document.addEventListener(
    'keydown',
    (event) => {
      const {key, target, metaKey, ctrlKey, altKey} = event;
      if (metaKey || ctrlKey || altKey || !isWatching()) return;
      // The line under an old match goes as the match does.
      const field = (target as Element).closest(
        'input, select, textarea, dialog',
      );
      const isLine = field?.matches('[data-rp-seek]');
      if (field && !isLine) return;
      if (isLine && key.startsWith('Arrow')) event.preventDefault();
      const channel = guide.programme.channels[Number(key) - 1];
      if (key === 'ArrowRight') player.leap(1) || player.skip();
      else if (key === 'ArrowLeft') player.leap(-1);
      else if (key === '0') zap();
      else if (key === 'm') player.press();
      else if (channel) press(channel);
      else if (isCinema() && key === 'ArrowUp') step(1);
      else if (isCinema() && key === 'ArrowDown') step(-1);
    },
    {signal},
  );

  // Whatever moves under a mouse is no touch.
  let mouse = '';
  const touch = (event: Event): void => {
    const {type, screenX, screenY} = event as PointerEvent;
    const at = `${screenX} ${screenY}`;
    if (type !== 'pointermove' || at !== mouse) zapping.touch();
    mouse = at;
  };
  for (const type of ['pointerdown', 'pointermove', 'wheel', 'keydown'])
    document.addEventListener(type, touch, {signal, passive: true});

  const tick = (): void => {
    const now = Date.now();
    if (!isWatching()) {
      away ||= now;
      root.classList.add('is-away');
      player.rest();
      return;
    }
    root.classList.remove('is-away');
    if (away && now - away > AWAY && !player.isPatient) player.tune();
    else if (away) player.wait(now - away);
    // The others have come and gone since, and so have they.
    if (away && now - away > ROOM_EVERY) void look();
    if (away) zapping.touch();
    away = 0;
    player.tick();
    see(root.dataset.tally, player.names);
    if (isShowing && !player.isAsked) {
      // It is over, and from here on this is the channel.
      isShowing = false;
      dress(player.channel);
    }
    for (const clock of all('.tv-ticker [data-clock]', root))
      write(clock, clockText(new Date()));
    waitForYear(root);
  };

  const draw = (): void => {
    if (isOut() && !document.hidden) guide.draw();
    if (!isWatching()) return;
    if (!isApart(player.channel)) zapping.wake();
    guide.draw(player);
    light();
    paint();
    const since = Math.max(guide.programme.since + FRESH, asked + AGAIN);
    if (Date.now() > since) void renew();
  };

  const leave = (): void => {
    if (!isOut()) guide.leave(player.channel);
  };
  signal.addEventListener('abort', leave);
  window.addEventListener('pagehide', leave, {signal});

  /** From where they are: the channel by the clock, or the old match that they came for. */
  const play = (at?: number): void => {
    if (picked && at !== undefined) player.open(picked, at);
    else player.tune();
    guide.draw(player);
    tick();
  };

  // The small window (tv-window.ts), and what this one does meanwhile.
  connect({
    on: () => ({
      channel: player.channel.key,
      at: player.seen,
      isZapping: zapping.isOn,
      isLoud: player.isLoud,
    }),
    left: () => {
      hush();
      player.rest();
    },
    follow: (one) => {
      const channel = guide.programme.channel(one.channel);
      const isSame = one.isZapping === zapping.isOn;
      zapping.isOn = one.isZapping ?? zapping.isOn;
      const {channel: key} = root.dataset;
      if (channel && !(isSame && channel.key === key)) dress(channel);
    },
    back: (one) => {
      zapping.isOn = one.isZapping ?? zapping.isOn;
      if (one.channel === MTV) want(one.isLoud ?? false);
      zapping.touch();
      const channel = guide.programme.channel(one.channel) ?? player.channel;
      const isElsewhere = channel !== player.channel || player.isAsked;
      away = 0;
      if (one.at === undefined && isElsewhere) {
        turnTo(channel);
        return;
      }
      play(one.at);
      void look();
    },
    turn: (key) => {
      zapping.touch();
      if (key === ZAPPING) zap();
      else press(guide.programme.channel(key));
    },
  });

  dress(start);
  guide.draw();
  if (isOut()) void guide.ask().then(() => guide.draw());
  else void look();
  later(
    () => {
      if (!isOut()) play(picked ? Number(args.get('at')) : undefined);
      every(tick, 250);
      every(() => void (isWatching() && player.roll()), ROLL_EVERY);
      every(draw, 1000);
      every(() => {
        if (isWatching()) void look();
        else if (isOut() && !document.hidden) void guide.ask();
      }, ROOM_EVERY);
    },
    Math.max(0, HELLO - (Date.now() - hello)),
  );
};

/** One show or one ad on a small screen, round and round, for whoever decides if it goes on
 * (templates/tv/preview.html). */
export const initPreview = (root: HTMLElement): void => {
  const tube = new Tube(root);
  const inside = root.querySelector<HTMLTemplateElement>('template');
  const scenes = inside ? all('.tv-spot', inside.content) : [];
  let next = 0;
  let until = 0;
  let replay: Played | null = null;
  const play = (): void => {
    if (!root.isConnected) return; // it was in a box that they have shut
    if (!scenes.length || document.hidden) return;
    replay?.tick();
    replay?.show();
    if (replay ? !replay.isOver : Date.now() < until) return;
    const scene = scenes[next % scenes.length].cloneNode(true) as HTMLElement;
    next += 1;
    until = Date.now() + secondsOf(scene) * 1000;
    tube.play(scene);
    const again = scene.querySelector<HTMLElement>('[data-replay]');
    replay = again && played(again);
  };
  root.addEventListener('click', (event) => {
    const target = event.target as Element;
    const song = target.closest<HTMLElement>('[data-tv-song]');
    if (!song) return;
    event.preventDefault();
    until = Date.now() + sing(song) * 1000;
  });
  play();
  every(play, ROLL_EVERY);
};

export const initTv = (): void => {
  for (const root of all('[data-tv-preview]')) initPreview(root);
  const root = document.querySelector<HTMLElement>('[data-tv]');
  const list = document.querySelector<HTMLElement>('[data-tv-list]');
  if (root && list) void initSet(root, list);
  else if (list) void initList(list);
};
