// The tour of the clubs (/tour/): one slide at a time. Tap the right side,
// swipe or press the right arrow for the next one, the left side to go back.
// The slide you leave on is kept in this browser, so the tour carries on
// from there; that it was started is saved on the member's account, and the
// homepage stops offering it.
import {all} from '../common/dom';
import {visit} from '../common/nav';
import {every, pageSignal} from '../common/page';

const PLACE_KEY = 'tour-at';
// How much of the screen, from the left, goes back instead of on.
const BACK_SHARE = 0.3;
const SWIPE = 45;
const RAIN = 'ΠΟΥΡΕΣアカサタナハマヤラワ0123456789';
const RAIN_SIZE = 18;

// The page before this one was the homepage: closing the tour goes there.
let fromHome = false;
// Left through a link in the tour: coming back opens the same slide.
let leftThroughLink = false;

const seen = (): void => {
  window
    .fetch('/tour/seen/', {method: 'POST', credentials: 'same-origin'})
    .catch(() => {});
};

const savedPlace = (): string => {
  try {
    return localStorage.getItem(PLACE_KEY) || '';
  } catch {
    return '';
  }
};

const savePlace = (id: string): void => {
  try {
    if (id) localStorage.setItem(PLACE_KEY, id);
    else localStorage.removeItem(PLACE_KEY);
  } catch {
    // Private mode: the tour starts from the beginning next time.
  }
};

// Digital rain behind the Agents cover, drawn only while it's on screen.
const initRain = (tour: HTMLElement): void => {
  const canvas = tour.querySelector<HTMLCanvasElement>('[data-tour-rain]');
  const pen = canvas?.getContext('2d');
  if (!canvas || !pen) return;
  let drops: number[] = [];
  const frame = () => {
    if (!canvas.offsetWidth || document.hidden) return;
    if (
      canvas.width !== canvas.offsetWidth ||
      canvas.height !== canvas.offsetHeight
    ) {
      canvas.width = canvas.offsetWidth;
      canvas.height = canvas.offsetHeight;
      const rows = canvas.height / RAIN_SIZE;
      drops = Array.from(
        {length: Math.ceil(canvas.width / RAIN_SIZE)},
        () => Math.random() * rows,
      );
      // It has been raining for a while.
      for (let i = 0; i < 40; i += 1) rain();
    }
    if (!still) rain();
  };
  const rain = () => {
    pen.fillStyle = 'rgba(33, 37, 41, 0.14)'; // oc-gray-9
    pen.fillRect(0, 0, canvas.width, canvas.height);
    pen.font = `${RAIN_SIZE}px monospace`;
    drops.forEach((drop, i) => {
      pen.fillStyle = Math.random() < 0.06 ? '#d3f9d8' : '#40c057'; // oc-green-1, oc-green-6
      const glyph = RAIN[Math.floor(Math.random() * RAIN.length)];
      pen.fillText(glyph, i * RAIN_SIZE, drop * RAIN_SIZE);
      const out = drop * RAIN_SIZE > canvas.height && Math.random() > 0.97;
      drops[i] = out ? 0 : drop + 1;
    });
  };
  const still = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  every(frame, 60);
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

const initCard = (): void => {
  const card = document.querySelector<HTMLElement>('[data-tour-card]');
  card?.querySelector('[data-tour-no]')?.addEventListener('click', () => {
    card.remove();
    seen();
  });
};

export const initTour = (): void => {
  initCard();
  const tour = document.querySelector<HTMLElement>('[data-tour]');
  if (!tour) {
    fromHome = location.pathname === '/';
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
  let at = 0;
  let told = tour.dataset.signedIn !== '1';

  if (close && fromHome) close.href = '/';
  const leave = () => void visit(close?.href || '/clubs/');

  // The first slide of the next stop: another club, or the end.
  const nextStop = (): number =>
    slides.findIndex(
      (slide, i) => i > at && slide.dataset.club !== slides[at].dataset.club,
    );

  const show = (index: number, focus = true): void => {
    at = Math.max(0, Math.min(index, slides.length - 1));
    const last = at === slides.length - 1;
    slides.forEach((slide, i) => {
      slide.hidden = i !== at;
    });
    bars.forEach((bar, i) => {
      bar.classList.toggle('done', i <= at);
    });
    if (count) count.textContent = `${at + 1} / ${slides.length}`;
    if (prev) prev.disabled = at === 0;
    // Nothing to skip before the first club or once they are all behind.
    if (skip) skip.hidden = !slides[at].dataset.club;
    next?.querySelector('[data-next]')?.toggleAttribute('hidden', last);
    next?.querySelector('[data-finish]')?.toggleAttribute('hidden', !last);
    if (focus) {
      slides[at].scrollTop = 0;
      slides[at].querySelector<HTMLElement>('h1')?.focus({preventScroll: true});
    }
    // Get the next picture ready.
    const scene = slides[at + 1]?.querySelector<HTMLImageElement>('img');
    if (scene?.src) new Image().src = scene.src;
    if (at > 0) {
      savePlace(last ? '' : slides[at].dataset.tourSlide || '');
      if (!told) {
        told = true;
        seen();
      }
    }
  };
  const go = (step: number): void => {
    if (at + step >= slides.length) leave();
    else if (at + step >= 0) show(at + step);
  };

  const signal = pageSignal();
  let startX: number | null = null;
  let startY = 0;
  let swiped = false;
  tour.addEventListener('pointerdown', (event) => {
    swiped = false;
    startX = event.pointerType === 'mouse' ? null : event.clientX;
    startY = event.clientY;
  });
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
    if (link) leftThroughLink = !link.hasAttribute('data-tour-close');
    // Buttons and links do their own thing, and so does the top row.
    if (swiped || target.closest('a, button, .tour-top')) return;
    // Selecting text is not a tap.
    if (window.getSelection()?.toString()) return;
    go(event.clientX < window.innerWidth * BACK_SHARE ? -1 : 1);
  });
  prev?.addEventListener('click', () => go(-1));
  next?.addEventListener('click', () => go(1));
  skip?.addEventListener('click', () => show(nextStop()));
  find('again')?.addEventListener('click', () => show(0));
  document.addEventListener(
    'keydown',
    (event) => {
      if (event.altKey || event.ctrlKey || event.metaKey) return;
      if (event.key === 'ArrowRight') go(1);
      else if (event.key === 'ArrowLeft') go(-1);
      else if (event.key === 'Escape') leave();
    },
    {signal},
  );

  initRain(tour);
  initRaces(tour);

  const place = savedPlace();
  const saved = slides.findIndex((slide) => slide.dataset.tourSlide === place);
  if (saved > 0 && leftThroughLink) {
    show(saved, false);
  } else {
    show(0, false);
    if (saved > 0 && resume) {
      const name = find('resume-name');
      if (name) {
        name.textContent = slides[saved].dataset.name || String(saved + 1);
      }
      resume.hidden = false;
      resume.addEventListener('click', () => show(saved));
    }
  }
  leftThroughLink = false;
};
