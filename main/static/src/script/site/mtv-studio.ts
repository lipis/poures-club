// The studio of Poures MTV (templates/tv/studio.html and tv/studio_band.html): the channel as a line
// that moves, the clock of a premiere, and the page of a band. There whatever they touch is saved
// at once, and the monitor next to it shows it (mtv-monitor.ts). MP3s come in as in the room of the
// band (mp3-drop.ts), and a video tells by itself what it is called and how long it is (tape.ts).
import htmx from 'htmx.org';
import {hearTime, siteNow} from '../common/clock';
import {all, fit} from '../common/dom';
import {fetchDocument, refresh} from '../common/nav';
import {every, later, pageSignal} from '../common/page';
import {initMp3s} from './mp3-drop';
import {airOf, type Band} from './mtv-air';
import {Monitor} from './mtv-monitor';
import {type Turn, turnAt} from './mtv-order';
import {Tape} from './tape';
import {toggle} from './tv-sound';

const SCALE = 2.2; // pixels of the line for every second
const BEFORE = 90; // seconds of it that are over, and
const AFTER = 12 * 60; // so many that are still to come
const PLAYHEAD = 0.15; // of its width, as in mtv-studio.css
const EYES = 15_000; // ms from one count of whoever watches to the next
const TYPED = 500; // ms after the last letter
const AGAIN = 5000; // ms without a signal, and what they have written goes again
const MINUTE = 60_000;
const DAY = 24 * 60 * MINUTE;
const PAINTS = 5;
const MTV = 'mtv';
const YES = ['yes', 'deal']; // of a band, here and on its desk in the Studio (studio/desk.html)

const clock = (at: number): string =>
  new Date(at).toLocaleTimeString([], {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  });

const countdown = (ms: number): string => {
  const whole = Math.max(0, Math.ceil(ms / 1000));
  const two = (n: number): string => String(n).padStart(2, '0');
  const [h, m, s] = [whole / 3600, (whole / 60) % 60, whole % 60].map(
    Math.floor,
  );
  return h ? `${h}:${two(m)}:${two(s)}` : `${m}:${two(s)}`;
};

///////////////////////////////////////////////////////////////////////////////
// On the air
///////////////////////////////////////////////////////////////////////////////
/** What is on and what comes, as a line under one hand of a clock. */
const initAir = (box: HTMLElement): void => {
  const {bands, songs, premiere} = airOf(box);
  const line = box.querySelector<HTMLElement>('[data-ms-line]');
  const title = box.querySelector<HTMLElement>('[data-ms-title]');
  const band = box.querySelector<HTMLElement>('[data-ms-band]');
  const eyes = box.querySelector<HTMLElement>('[data-ms-eyes]');
  if (!line || !title || !band) return;
  let from = 0; // when the line begins
  let drawn = 0;

  const block = (turn: Turn): HTMLElement => {
    const song = songs[turn.song];
    const one = document.createElement('div');
    one.className = `ms-turn ms-paint${turn.isPremiere ? ' is-premiere' : ''}`;
    one.dataset.paint = String(song.band % PAINTS);
    one.style.setProperty(
      '--from',
      (((turn.starts - from) / 1000) * SCALE).toFixed(1),
    );
    one.style.setProperty(
      '--long',
      (((turn.ends - turn.starts) / 1000) * SCALE).toFixed(1),
    );
    const [name, who] = ['b', 'small'].map((tag) =>
      document.createElement(tag),
    );
    name.textContent = song.title;
    who.textContent = bands[song.band].name;
    one.append(name, who);
    return one;
  };

  const draw = (now: number): void => {
    from = now - BEFORE * 1000;
    drawn = now;
    const until = now + AFTER * 1000;
    const all: HTMLElement[] = [];
    for (let at = from; at < until; ) {
      const turn = turnAt(songs, at, premiere);
      all.push(block(turn));
      at = turn.ends;
    }
    for (let at = Math.ceil(from / MINUTE) * MINUTE; at < until; at += MINUTE) {
      const mark = document.createElement('span');
      mark.className = 'ms-minute';
      mark.textContent = clock(at);
      mark.style.setProperty(
        '--from',
        (((at - from) / 1000) * SCALE).toFixed(1),
      );
      all.push(mark);
    }
    line.classList.add('is-new');
    line.replaceChildren(...all);
  };

  const tick = (): void => {
    const now = siteNow();
    // It is earlier once this device has heard that its clock is wrong.
    const isNew = now > drawn + (AFTER * 1000) / 2 || now < drawn;
    if (isNew) draw(now);
    const on = songs[turnAt(songs, now, premiere).song];
    title.textContent = on.title;
    band.textContent = bands[on.band].name;
    const at = ((now - from) / 1000) * SCALE - box.offsetWidth * PLAYHEAD;
    line.style.setProperty('--at', at.toFixed(1));
    // The first picture of a new line is where it has to be, and then it moves.
    if (isNew) later(() => line.classList.remove('is-new'), 50);
  };

  const count = async (): Promise<void> => {
    if (document.hidden || !eyes || !box.dataset.room) return;
    const asked = Date.now();
    try {
      const response = await fetch(box.dataset.room, {
        credentials: 'same-origin',
        signal: pageSignal(),
      });
      hearTime(response, asked);
      const {counts = {}} = response.ok ? await response.json() : {};
      eyes.textContent = String(counts[MTV] ?? 0);
    } catch {
      // No signal: as many as before.
    }
  };
  tick();
  void count();
  every(tick, 1000);
  every(() => void count(), EYES);
};

/** How long until everybody hears it. */
const initPremiere = (box: HTMLElement): void => {
  const count = box.querySelector<HTMLElement>('[data-ms-count]');
  const hour = box.querySelector<HTMLElement>('[data-ms-hour]');
  const at = Date.parse(box.dataset.at || '');
  if (!count || !hour || !at) return;
  hour.textContent = clock(at);
  const tick = (): void => {
    const left = at - siteNow();
    count.textContent = left > 0 ? countdown(left) : count.dataset.on || '';
  };
  tick();
  every(tick, 1000);
};

///////////////////////////////////////////////////////////////////////////////
// The page of a band
///////////////////////////////////////////////////////////////////////////////
/** What was wrong with it, or '' when it is saved. null: nobody has heard anything. failed: what to
 * say of what can't be saved at all. */
const save = async (
  url: string,
  values: Record<string, string>,
  token: string,
  failed: string,
): Promise<string | null> => {
  const data = new FormData();
  data.set('csrf_token', token);
  for (const [name, value] of Object.entries(values)) data.set(name, value);
  try {
    const response = await fetch(url, {
      body: data,
      credentials: 'same-origin',
      method: 'POST',
    });
    if (response.ok) return (await response.json()).error || '';
    return response.status < 500 ? failed : null;
  } catch {
    return null;
  }
};

const initBand = (page: HTMLElement): void => {
  const token =
    document.querySelector<HTMLInputElement>('[name=csrf_token]')?.value || '';
  const wrong = page.querySelector<HTMLElement>('[data-ms-wrong]');
  const {url: home = '', failed = '', lost = ''} = page.dataset;
  const screen = page.querySelector<HTMLElement>('[data-ms-monitor]');
  const mtv = screen?.querySelector<HTMLElement>('[data-mtv]');
  const monitor = screen && mtv ? new Monitor(mtv, screen) : null;
  if (monitor) {
    every(() => monitor.tick(), 250);
    const roll = (): void => {
      if (pageSignal().aborted || !screen?.isConnected) return;
      if (!document.hidden) monitor.roll();
      requestAnimationFrame(roll);
    };
    roll();
  }
  const desk = page.querySelector<HTMLElement>('.is-look');
  if (desk) {
    const fit = new ResizeObserver(() =>
      desk.style.setProperty('--tall', `${desk.offsetHeight}px`),
    );
    fit.observe(desk);
    pageSignal().addEventListener('abort', () => fit.disconnect());
  }

  let about: HTMLElement | null = null;
  /** Right under what they have touched, until that is saved. */
  const complain = (text: string, of: HTMLElement): void => {
    // Something else may be saved in the meantime, and this one still isn't.
    if (!wrong || (!text && of !== about)) return;
    about = text ? of : null;
    if (text) (of.closest('li, label, header') ?? of).after(wrong);
    wrong.textContent = text;
    wrong.hidden = !text;
  };

  /** What the monitor has to know of something that they have written. */
  const shown = (name: string, text: string): Partial<Band> | null => {
    if (name === 'name' || name === 'line') return {[name]: text.trim()};
    if (name !== 'facts') return null;
    const who = document.querySelector<HTMLInputElement>('.ms-name');
    const said = who?.value || monitor?.name || '';
    const lines = text.split('\n').map((one) => one.trim());
    return {stories: lines.filter(Boolean).map((one) => [one, said])};
  };

  /** A long title has as many lines as it needs, in every browser. */
  const grow = (inside: ParentNode = document): void => {
    for (const text of all<HTMLTextAreaElement>('[rows]', inside)) fit(text);
  };
  window.addEventListener('resize', () => grow(), {signal: pageSignal()});
  void document.fonts.ready.then(() => grow());

  /** Everything in here that is saved as soon as they touch it. */
  const wire = (inside: ParentNode): void => {
    grow(inside);
    for (const field of all<HTMLInputElement | HTMLTextAreaElement>(
      '[data-ms-save]',
      inside,
    )) {
      let waits = 0;
      let again = 0;
      const show = (): void => {
        const what = shown(field.dataset.msShows || '', field.value);
        if (what) monitor?.change(what);
      };
      const keep = async (): Promise<void> => {
        window.clearTimeout(again);
        field.classList.add('is-saving');
        const {name, value, dataset} = field;
        const values = {[name]: value};
        const error = await save(dataset.url || '', values, token, failed);
        complain(error ?? lost, field);
        if (error === null) {
          // What they have written stays, and goes again by itself.
          again = later(() => void keep(), AGAIN);
          return;
        }
        field.classList.remove('is-saving');
        if (!error) field.defaultValue = value;
        // Unless they are writing something else by now.
        else if (field.value === value) {
          field.value = field.defaultValue;
          show();
          grow(field.parentElement ?? page);
        }
      };
      field.addEventListener('input', () => {
        grow(field.parentElement ?? page);
        window.clearTimeout(waits);
        waits = window.setTimeout(show, TYPED);
      });
      field.addEventListener('change', () => void keep());
      field.addEventListener('keydown', (event) => {
        // Only one of them has more than one line.
        const isEnter = (event as KeyboardEvent).key === 'Enter';
        if (isEnter && !field.matches('.ms-lines')) {
          event.preventDefault();
          field.blur();
        }
      });
    }

    for (const on of all('[data-ms-switch]', inside)) {
      on.addEventListener('click', async () => {
        const {url = '', msSwitch = ''} = on.dataset;
        const isOn = on.getAttribute('aria-checked') !== 'true';
        on.setAttribute('aria-checked', String(isOn));
        const values = {[msSwitch]: isOn ? '1' : '0'};
        const error = await save(url, values, token, failed);
        complain(error ?? failed, on);
        if (error !== '') on.setAttribute('aria-checked', String(!isOn));
        else if (!YES.includes(msSwitch)) await showSongs();
        else {
          // A band that goes on the air with its own yes: the lights go on (mtv-pass.css).
          const isTheirs = isOn && document.querySelector('.bp-hall') !== null;
          await refresh(isTheirs);
          if (isTheirs)
            document.querySelector('.bp-hall.is-on')?.classList.add('is-new');
        }
      });
    }
    for (const play of all('[data-tv-song]', inside))
      play.addEventListener('click', () => toggle(play));
  };

  const looks = all('[data-ms-look]', page);
  for (const one of looks) {
    one.addEventListener('click', async () => {
      const was = looks.find(
        (it) => it.getAttribute('aria-checked') === 'true',
      );
      const pick = (which?: HTMLElement): void => {
        for (const it of looks)
          it.setAttribute('aria-checked', String(it === which));
        monitor?.change({look: which?.dataset.msLook || ''});
      };
      pick(one);
      const look = one.dataset.msLook || '';
      const error = await save(home, {look}, token, failed);
      complain(error ?? failed, one.parentElement ?? one);
      if (error !== '') pick(was);
    });
  }

  /** The songs again, as they are now. What they are writing stays. */
  const showSongs = async (): Promise<void> => {
    const fresh = await fetchDocument(location.href);
    const shelf = fresh?.querySelector<HTMLElement>('[data-ms-shelf]');
    const old = page.querySelector('[data-ms-shelf]');
    if (!shelf || !old || !page.isConnected) return;
    if (old.contains(document.activeElement))
      (document.activeElement as HTMLElement).blur();
    const made = document.adoptNode(shelf);
    old.replaceWith(made);
    htmx.process(made);
    wire(made);
  };
  wire(document);

  const songs = page.querySelector<HTMLElement>('[data-ms-songs]');
  if (songs?.dataset.url) {
    const {url} = songs.dataset;
    // The first ones are on the monitor too, and the page says what is missing. They go in after
    // whoever has dropped them has left as well, and then the page that is there stays as it is.
    initMp3s(
      songs,
      () => url,
      token,
      async () => {
        if (songs.isConnected) await refresh();
      },
    );
  }
  const video = page.querySelector<HTMLFormElement>('[data-ms-video]');
  if (video) initVideo(video, token, failed);
  const list = page.querySelector<HTMLFormElement>('[data-ms-list]');
  if (list) initList(list, token, failed);
  const stars = page.querySelector<HTMLFormElement>('[data-ms-stars]');
  if (stars) initStars(stars);
};

/** All of the records as a list. What is wrong with a line stands under it, and the rest stays. */
const initList = (
  form: HTMLFormElement,
  token: string,
  failed: string,
): void => {
  const text = form.elements.namedItem('list') as HTMLTextAreaElement;
  const wrong = form.querySelector<HTMLElement>('.ms-wrong');
  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    const url = form.dataset.url || '';
    const error = await save(url, {list: text.value}, token, failed);
    if (error === '') void refresh();
    if (!wrong) return;
    wrong.textContent = error ?? failed;
    wrong.hidden = error === '';
  });
};

/** A link of YouTube. Its player says what the video is called and how long it is, and whoever
 * has pasted it can write it better. */
const initVideo = (
  form: HTMLFormElement,
  token: string,
  failed: string,
): void => {
  const field = (name: string): HTMLInputElement =>
    form.elements.namedItem(name) as HTMLInputElement;
  const found = form.querySelector<HTMLElement>('.ms-found');
  const box = form.querySelector<HTMLElement>('[data-ms-player]');
  const wrong = form.querySelector<HTMLElement>('.ms-wrong');
  let tape: Tape | null = null;
  let id = '';

  const look = (): void => {
    const [, video = ''] =
      /(?:youtu\.be\/|[?&]v=|\/(?:embed|shorts|live)\/)([\w-]{11})/.exec(
        field('link').value,
      ) ?? [];
    if (video === id || !found || !box) return;
    id = video;
    tape?.stop();
    tape = null;
    found.hidden = !video;
    if (!video) return;
    tape = new Tape(video, 'YouTube', 0, false, true, ({title, seconds}) => {
      if (title && !field('title').value) field('title').value = title;
      if (seconds && !field('clock').value)
        field('clock').value = countdown(seconds * 1000);
    });
    box.replaceChildren(tape.player);
  };
  field('link').addEventListener('input', look);
  pageSignal().addEventListener('abort', () => tape?.stop());

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    const names = ['link', 'title', 'clock', 'year'];
    const values = names.map((name) => [name, field(name).value]);
    const url = form.dataset.url || '';
    const error = await save(url, Object.fromEntries(values), token, failed);
    if (error === '') void refresh();
    if (!wrong) return;
    wrong.textContent = error ?? failed;
    wrong.hidden = error === '';
  });
};

/** The hour of a premiere: the next time that a clock says it. */
const initStars = (form: HTMLFormElement): void => {
  const hour = form.querySelector<HTMLInputElement>('[data-ms-hour-in]');
  const title = form.querySelector<HTMLElement>('[data-ms-star-title]');
  const field = (name: string): HTMLInputElement =>
    form.elements.namedItem(name) as HTMLInputElement;
  if (!hour || !title) return;
  document.addEventListener(
    'click',
    (event) => {
      const star = (event.target as HTMLElement).closest?.<HTMLElement>(
        '[data-ms-star]',
      );
      if (!star) return;
      field('song').value = star.dataset.msStar || '';
      title.textContent = star.dataset.title || '';
      const next = new Date(Date.now() + 60 * MINUTE);
      next.setMinutes(0);
      hour.value = clock(next.getTime());
    },
    {capture: true, signal: pageSignal()},
  );
  form.addEventListener('submit', (event) => {
    const isNow = (event.submitter as HTMLButtonElement | null)?.name === 'now';
    const [hours, minutes] = hour.value.split(':').map(Number);
    const at = new Date();
    at.setHours(hours, minutes, 0, 0);
    if (at.getTime() <= Date.now()) at.setTime(at.getTime() + DAY);
    field('at').value = isNow ? '' : at.toISOString();
  });
};

export const initMtvStudio = (): void => {
  const page = document.querySelector<HTMLElement>('[data-mtv-studio]');
  if (!page) return;
  const air = page.querySelector<HTMLElement>('[data-ms-air]');
  if (air) initAir(air);
  const premiere = page.querySelector<HTMLElement>('[data-ms-premiere]');
  if (premiere) initPremiere(premiere);
  if (page.dataset.url) initBand(page);
};
