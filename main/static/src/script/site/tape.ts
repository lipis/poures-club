// A video in the player of YouTube (announcer.py, mtv.ts). It is told what to do with messages, so
// no script of theirs runs on our page. It has rules of its own: nothing of ours lies over it, a
// tap on it is for it alone, and its picture and its sound stay together.

const HOST = 'https://www.youtube-nocookie.com';
const HELLO = 250; // ms from one hello to the next, until it answers
const QUIET = 1.5; // seconds without a word, and nobody knows where it is any more
const SOON = 1000; // ms after it was made loud
const LOUD = 100;
const OVER = 0;
const PLAYING = 1;
const PAUSED = 2;
const CUED = 5; // it has its picture, and waits

interface Info {
  currentTime?: number;
  playerState?: number;
  duration?: number;
  videoData?: {title?: string};
}
/** What a video is called and how long it is, in seconds. */
export type Told = {title: string; seconds: number};
type Order = [func: string, ...args: (number | string)[]];

export class Tape {
  readonly player = document.createElement('iframe');
  isReady = false; // it has answered
  isStuck = false; // the browser lets it play only once somebody has tapped on it
  isBroken = false; // there is no such video any more, or not for us
  isRefused = false; // the browser gives its sound only to whoever taps on the video itself
  private readonly over = new AbortController();
  private readonly orders: Order[] = []; // until it is ready
  private state = -1;
  private last = 0;
  private heardAt = 0;
  private loudAt = -SOON;

  /** isWaiting: it plays only when it is told to, and it never writes what is said in it. about:
   * hears what the player knows of the video, as soon as it knows it. */
  constructor(
    video: string,
    title: string,
    from: number,
    isLoud: boolean,
    isWaiting = false,
    private readonly about?: (told: Told) => void,
  ) {
    const url = new URL(`/embed/${video}`, HOST);
    const wishes = {
      autoplay: isWaiting ? 0 : 1,
      start: Math.floor(from),
      controls: 0,
      disablekb: 1,
      fs: 0,
      iv_load_policy: 3,
      playsinline: 1,
      rel: 0,
      enablejsapi: 1,
      origin: location.origin,
      hl: document.documentElement.lang || 'en',
      ...(!isLoud && {mute: 1}),
      // Whoever doesn't hear it can read it.
      ...(!isLoud && !isWaiting && {cc_load_policy: 1, cc_lang_pref: 'en'}),
    };
    for (const [name, value] of Object.entries(wishes))
      url.searchParams.set(name, String(value));
    this.player.src = url.href;
    this.player.title = title;
    this.player.allow = 'autoplay; encrypted-media; picture-in-picture';
    // It doesn't play for a page that won't say where it is.
    this.player.referrerPolicy = 'strict-origin-when-cross-origin';
    window.addEventListener('message', this.hear, {signal: this.over.signal});
    const hello = window.setInterval(() => {
      if (this.isReady) window.clearInterval(hello);
      else this.send({event: 'listening'});
    }, HELLO);
    this.over.signal.addEventListener('abort', () =>
      window.clearInterval(hello),
    );
    // As loud as it gets, whatever it was the last time that somebody used it.
    if (isLoud) this.tell('setVolume', LOUD);
  }

  /** The second of the video that is on right now, or null while it doesn't play. */
  get second(): number | null {
    if (this.state !== PLAYING || !this.heardAt) return null;
    const gone = (performance.now() - this.heardAt) / 1000;
    return gone > QUIET ? null : this.last + gone;
  }

  loud(isLoud: boolean): void {
    this.isRefused = false;
    this.isStuck = false; // that was how it was before, and without its sound it may play
    this.tell(isLoud ? 'unMute' : 'mute');
    if (!isLoud) return;
    this.tell('setVolume', LOUD);
    this.loudAt = performance.now();
  }

  /** How loud, from 0 to 100. */
  volume(much: number): void {
    this.tell('setVolume', much);
  }

  get isPlaying(): boolean {
    return this.state === PLAYING;
  }

  get isPaused(): boolean {
    return this.state === PAUSED;
  }

  get isOver(): boolean {
    return this.state === OVER;
  }

  /** It was told to play, and nothing has happened. */
  get isIdle(): boolean {
    return this.state === CUED || this.state === -1;
  }

  /** Another video in its place, in the same player: a browser that lets this one be heard lets
   * the next one too. It waits for play(). */
  cue(video: string, from: number): void {
    this.isBroken = false;
    this.isStuck = false;
    this.heardAt = 0;
    this.state = CUED;
    this.loudAt = -SOON;
    this.tell('cueVideoById', video, Math.floor(from));
  }

  play(): void {
    this.tell('playVideo');
  }

  pause(): void {
    this.loudAt = -SOON; // that is us, and not the browser
    this.tell('pauseVideo');
  }

  /** Without its sound: every browser lets it play then. */
  whisper(): void {
    this.tell('mute');
    this.tell('playVideo');
  }

  stop(): void {
    this.over.abort();
    this.player.remove();
  }

  /** An order that comes before it is ready leaves it silent for good, so it waits. */
  private tell(...order: Order): void {
    const [func, ...args] = order;
    if (this.isReady) this.send({event: 'command', func, args});
    else this.orders.push(order);
  }

  private send(what: object): void {
    this.player.contentWindow?.postMessage(
      JSON.stringify({...what, id: 'tape', channel: 'widget'}),
      HOST,
    );
  }

  private readonly hear = ({data, origin, source}: MessageEvent): void => {
    if (origin !== HOST || source !== this.player.contentWindow) return;
    let news: {event?: string; info?: Info | number};
    try {
      news = JSON.parse(data);
    } catch {
      return;
    }
    const {event, info} = news;
    if (!this.isReady) {
      this.isReady = true;
      for (const name of ['onStateChange', 'onError', 'onAutoplayBlocked'])
        this.send({event: 'command', func: 'addEventListener', args: [name]});
      for (const order of this.orders) this.tell(...order);
    }
    if (event === 'onError') this.isBroken = true;
    if (event === 'onAutoplayBlocked') this.isStuck = true;
    if (event === 'onStateChange') this.turn(Number(info));
    if (typeof info !== 'object' || !info) return;
    if (info.playerState !== undefined) this.turn(info.playerState);
    if (info.videoData?.title || info.duration)
      this.about?.({
        title: info.videoData?.title ?? '',
        seconds: info.duration ?? 0,
      });
    if (info.currentTime === undefined) return;
    this.last = info.currentTime;
    this.heardAt = performance.now();
  };

  private turn(state: number): void {
    // Some browsers stop it when it gets loud without a tap on it: better quiet than still.
    if (state === PAUSED && performance.now() - this.loudAt < SOON) {
      this.isRefused = true;
      this.whisper();
    }
    if (state === PLAYING) this.isStuck = false;
    this.state = state;
  }
}
