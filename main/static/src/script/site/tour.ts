// The tour of the clubs (/tour/): one slide at a time. A slide moves on by
// itself once there was time to read it: its bar and the Next button fill up
// until then. Holding a finger on it, the pause button or the space bar stop
// that. Tap the right side, swipe or press the right arrow for the next one
// now, the left side to go back.
// The slide you leave on is kept in this browser, so the tour carries on
// from there; that it was started is saved on the member's account, and the
// homepage stops offering it.
// A member's own year (/2026/mine/, templates/my_year.html) is the same kind
// of slides, and so is the family's own (/family/tour/, templates/family_tour.html).
// data-tour-place is the name its place is kept under (none: it always starts
// from the beginning), data-tour-seen where to say that it was started,
// data-tour-pace how many times longer than usual a slide stays, and data-tour-stay
// on a slide how many seconds that one does: something happens on it.
import {all} from '../common/dom';
import {visit} from '../common/nav';
import {pageSignal} from '../common/page';
import {readyPicture} from '../common/share';

// How much of the screen, from the left, goes back instead of on.
const BACK_SHARE = 0.3;
const SWIPE = 45;
// Pressed for longer than this is holding the slide, not a tap.
const HOLD_MS = 350;
// How long a slide stays: a look at the picture and time for its words.
const LOOK_MS = 3000;
const WORD_MS = 200;
const SHORTEST_MS = 5000;
const LONGEST_MS = 9000;

// The page before this one was the homepage: closing the tour goes there.
let fromHome = false;
// Left through a link in the tour: coming back opens the same slide.
let leftThroughLink = false;

const tell = (url = ''): void => {
  if (!url) return;
  window
    .fetch(url, {method: 'POST', credentials: 'same-origin'})
    .catch(() => {});
};

const savedPlace = (key = ''): string => {
  try {
    return (key && localStorage.getItem(key)) || '';
  } catch {
    return '';
  }
};

const savePlace = (key = '', id = ''): void => {
  if (!key) return;
  try {
    if (id) localStorage.setItem(key, id);
    else localStorage.removeItem(key);
  } catch {
    // Private mode: the tour starts from the beginning next time.
  }
};

const readingTime = (slide: HTMLElement, pace: number): number => {
  if (slide.dataset.tourStay) return Number(slide.dataset.tourStay) * 1000;
  const words = all('h1, h1 + p', slide)
    .map((part) => part.textContent?.trim().split(/\s+/).length || 0)
    .reduce((sum, some) => sum + some, 0);
  const time = LOOK_MS + words * WORD_MS;
  return pace * Math.max(SHORTEST_MS, Math.min(time, LONGEST_MS));
};

// Try a Warcraft III race on: only the card on the slide changes.
const initRaces = (tour: HTMLElement): void => {
  const card = tour.querySelector<HTMLElement>('[data-tour-gamer]');
  const name = tour.querySelector('[data-tour-race-name]');
  const buttons = all<HTMLButtonElement>('[data-tour-race]', tour);
  for (const button of buttons) {
    button.addEventListener('click', () => {
      card?.style.setProperty(
        '--scene',
        `url('/p/img/races/${button.dataset.tourRace}-scene.svg')`,
      );
      if (name) name.textContent = button.textContent?.trim() || '';
      for (const other of buttons) {
        other.setAttribute('aria-pressed', String(other === button));
      }
    });
  }
};

// The week of the Bulldogs: a tap on a glass and you are in, another one and you are out.
const initGlasses = (tour: HTMLElement): void => {
  for (const glass of all('[data-tour-glass]', tour)) {
    glass.addEventListener('click', () => {
      const isIn = glass.getAttribute('aria-pressed') === 'true';
      glass.setAttribute('aria-pressed', String(!isIn));
    });
  }
};

// The end of the tour: the clubs are buttons, a tap knocks at the door of one and
// another takes it back (/profile/auto/). Whoever is in is offered the page that asks
// for the rest, and whoever waits for a Garmin club the one their Garmin opens.
const initPicks = (tour: HTMLElement): void => {
  const box = tour.querySelector<HTMLElement>('[data-tour-picks]');
  if (!box) return;
  const failed = box.querySelector<HTMLElement>('[data-tour-failed]');
  const token = box.querySelector<HTMLInputElement>('[name=csrf_token]');
  const tiles = all('[data-tour-club]', tour);
  const settle = (tile: HTMLElement, stand: string): void => {
    tile.dataset.stand = stand;
    tile.setAttribute('aria-pressed', String(stand !== 'out'));
    for (const link of all<HTMLAnchorElement>('[data-tour-needs]', box)) {
      const {tourNeeds = '', tourAt = ''} = link.dataset;
      const needs = tiles.find(
        ({dataset}) =>
          tourNeeds.split(' ').includes(dataset.tourClub || '') &&
          tourAt.split(' ').includes(dataset.stand || ''),
      );
      link.hidden = !needs;
      if (needs) link.href = `/clubs/${needs.dataset.tourClub}/`;
    }
  };
  const save = async (tile: HTMLElement): Promise<void> => {
    const was = tile.dataset.stand || '';
    const on = was === 'out';
    settle(
      tile,
      !on ? 'out' : tile.dataset.opens === undefined ? 'waits' : 'in',
    );
    const data = new FormData();
    data.set('csrf_token', token?.value || '');
    data.set('name', 'clubs');
    data.set('value', tile.dataset.tourClub || '');
    data.set('on', on ? '1' : '');
    let stand = '';
    try {
      const response = await fetch(box.dataset.tourPicks || '', {
        method: 'POST',
        body: data,
        credentials: 'same-origin',
      });
      // A signed-out session redirects to the sign-in page: not saved.
      if (response.ok && !response.redirected) {
        stand = ((await response.json()) as {club?: string}).club || '';
      }
    } catch {
      // Offline.
    }
    if (failed) failed.hidden = Boolean(stand);
    settle(tile, stand || was);
  };
  // One at a time, in the order they were tapped.
  let queue: Promise<void> = Promise.resolve();
  for (const tile of tiles.filter((one) => one.matches('button'))) {
    tile.addEventListener('click', () => {
      queue = queue.then(() => save(tile));
    });
  }
};

const initCard = (): void => {
  for (const card of all('[data-tour-card]')) {
    card.querySelector('[data-tour-no]')?.addEventListener('click', () => {
      card.remove();
      tell(card.dataset.tourCard);
    });
  }
};

export const initTour = (): void => {
  initCard();
  const tour = document.querySelector<HTMLElement>('[data-tour]');
  if (!tour) {
    // The card is only on homepages, and a club's page can be one.
    fromHome =
      location.pathname === '/' ||
      Boolean(document.querySelector('[data-tour-card]'));
    return;
  }

  const slides = all('[data-tour-slide]', tour);
  const bars = all('.tour-bars span', tour);
  const find = <T extends HTMLElement>(name: string): T | null =>
    tour.querySelector<T>(`[data-tour-${name}]`);
  const count = find('count');
  const skip = find<HTMLButtonElement>('skip');
  const prev = find<HTMLButtonElement>('prev');
  const next = find<HTMLButtonElement>('next');
  const close = find<HTMLAnchorElement>('close');
  const resume = find<HTMLButtonElement>('resume');
  const pause = find<HTMLButtonElement>('pause');
  const signal = pageSignal();
  const pace = Number(tour.dataset.tourPace) || 1;
  let at = 0;
  let told = tour.dataset.signedIn !== '1';

  if (close && fromHome) close.href = '/';
  const leave = () => void visit(close?.href || '/clubs/');

  // The first slide of the next stop: another club, or the end.
  const nextStop = (): number =>
    slides.findIndex(
      (slide, i) => i > at && slide.dataset.club !== slides[at].dataset.club,
    );

  // The countdown to the next slide. Whoever asked for less motion starts
  // it themselves, with the pause button.
  let paused = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  let held = false;
  let countdown: Animation[] = [];
  const stopCountdown = (): void => {
    for (const fill of countdown) fill.cancel();
    countdown = [];
  };
  const syncCountdown = (): void => {
    const run = !paused && !held && !document.hidden;
    for (const fill of countdown) {
      if (run) fill.play();
      else fill.pause();
    }
  };
  const startCountdown = (): void => {
    stopCountdown();
    // The last slide stays, and so does the first while it offers to carry on.
    if (at === slides.length - 1 || (at === 0 && resume && !resume.hidden)) {
      return;
    }
    const duration = readingTime(slides[at], pace);
    countdown = [bars[at], next]
      .filter((element) => element !== null)
      .map((element) =>
        element.animate(
          {transform: ['scaleX(0)', 'scaleX(1)']},
          {duration, fill: 'both', pseudoElement: '::before'},
        ),
      );
    countdown[0].onfinish = () => go(1);
    syncCountdown();
  };
  const setPaused = (value: boolean): void => {
    paused = value;
    pause?.querySelector('[data-pause]')?.toggleAttribute('hidden', paused);
    pause?.querySelector('[data-play]')?.toggleAttribute('hidden', !paused);
    const label = paused ? pause?.dataset.playLabel : pause?.dataset.pauseLabel;
    pause?.setAttribute('aria-label', label || '');
    pause?.setAttribute('title', label || '');
    syncCountdown();
  };
  signal.addEventListener('abort', stopCountdown);

  const show = (index: number, focus = true): void => {
    at = Math.max(0, Math.min(index, slides.length - 1));
    const last = at === slides.length - 1;
    slides.forEach((slide, i) => {
      slide.hidden = i !== at;
    });
    bars.forEach((bar, i) => {
      bar.classList.toggle('done', i < at || last);
    });
    if (count) count.textContent = `${at + 1} / ${slides.length}`;
    if (prev) prev.disabled = at === 0;
    // Nothing to skip before the first club or once they are all behind.
    if (skip) skip.hidden = !slides[at].dataset.club;
    if (pause) pause.hidden = last;
    next?.querySelector('[data-next]')?.toggleAttribute('hidden', last);
    next?.querySelector('[data-finish]')?.toggleAttribute('hidden', !last);
    if (focus) {
      slides[at].scrollTop = 0;
      slides[at].querySelector<HTMLElement>('h1')?.focus({preventScroll: true});
    }
    // Get the next picture ready, and one to share.
    readyPicture(slides[at + 1]);
    const scene = slides[at + 1]?.querySelector<HTMLImageElement>('img');
    if (scene?.src) new Image().src = scene.src;
    if (at > 0) {
      savePlace(
        tour.dataset.tourPlace,
        last ? '' : slides[at].dataset.tourSlide,
      );
      if (!told) {
        told = true;
        tell(tour.dataset.tourSeen);
      }
    }
    startCountdown();
  };
  const go = (step: number): void => {
    if (at + step >= slides.length) leave();
    else if (at + step >= 0) show(at + step);
  };

  let startX: number | null = null;
  let startY = 0;
  let swiped = false;
  let pressedAt = 0;
  const release = (): void => {
    if (!held) return;
    held = false;
    syncCountdown();
  };
  tour.addEventListener('pointerdown', (event) => {
    swiped = false;
    pressedAt = event.timeStamp;
    held = true;
    syncCountdown();
    startX = event.pointerType === 'mouse' ? null : event.clientX;
    startY = event.clientY;
  });
  window.addEventListener('pointerup', release, {signal});
  window.addEventListener('pointercancel', release, {signal});
  document.addEventListener('visibilitychange', syncCountdown, {signal});
  // Scrolling a long slide is still reading it: the time starts over.
  tour.addEventListener('scroll', startCountdown, {capture: true});
  tour.addEventListener('pointerup', (event) => {
    if (startX === null) return;
    const x = event.clientX - startX;
    startX = null;
    if (Math.abs(x) < SWIPE || Math.abs(x) < Math.abs(event.clientY - startY)) {
      return;
    }
    swiped = true;
    go(x < 0 ? 1 : -1);
  });
  tour.addEventListener('click', (event) => {
    const target = event.target as Element;
    const link = target.closest('a');
    if (link) {
      leftThroughLink = !link.hasAttribute('data-tour-close');
      stopCountdown();
    }
    // Trying a race on, or playing with a toy: time to look at it.
    if (
      target.closest(
        '[data-tour-race], [data-tour-glass], [data-tour-try], .road-toy',
      )
    ) {
      startCountdown();
    }
    // Buttons and links do their own thing, and so does the top row.
    const holding = event.timeStamp - pressedAt > HOLD_MS;
    if (swiped || holding || target.closest('a, button, .tour-top')) return;
    // Selecting text is not a tap.
    if (window.getSelection()?.toString()) return;
    go(event.clientX < window.innerWidth * BACK_SHARE ? -1 : 1);
  });
  prev?.addEventListener('click', () => go(-1));
  next?.addEventListener('click', () => go(1));
  skip?.addEventListener('click', () => show(nextStop()));
  pause?.addEventListener('click', () => setPaused(!paused));
  find('again')?.addEventListener('click', () => show(0));
  document.addEventListener(
    'keydown',
    (event) => {
      if (event.altKey || event.ctrlKey || event.metaKey) return;
      // The keys are for the box on top, like the QR code of a year.
      if (document.querySelector('dialog[open]')) return;
      if (event.key === 'ArrowRight') go(1);
      else if (event.key === 'ArrowLeft') go(-1);
      else if (event.key === 'Escape') leave();
      else if (
        event.key === ' ' &&
        !(event.target as Element).closest('a, button')
      ) {
        event.preventDefault();
        setPaused(!paused);
      }
    },
    {signal},
  );

  initRaces(tour);
  initGlasses(tour);
  initPicks(tour);

  setPaused(paused);

  const place = savedPlace(tour.dataset.tourPlace);
  const saved = slides.findIndex((slide) => slide.dataset.tourSlide === place);
  if (location.hash === '#clubs') {
    // Signed in from the end of the tour: back there, to pick the clubs.
    show(slides.length - 1, false);
  } else if (saved > 0 && leftThroughLink) {
    show(saved, false);
  } else {
    show(0, false);
    if (saved > 0 && resume) {
      const name = find('resume-name');
      if (name) {
        name.textContent = slides[saved].dataset.name || String(saved + 1);
      }
      resume.hidden = false;
      stopCountdown();
      resume.addEventListener('click', () => show(saved));
    }
  }
  leftThroughLink = false;
};
