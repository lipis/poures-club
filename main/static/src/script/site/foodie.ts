// The hidden page of foodie.py: the bell brings a slip with a place to eat tonight,
// another one each time, and a plate on the table says where it is from. A tap on the
// photo at the stove lets some more fall from the hand onto the dish.
import {all} from '../common/dom';
import {pageSignal} from '../common/page';
import {calm} from './my-runs';
import {play, wakeSound} from './pock';

interface Place {
  name: string;
  where: string;
  stars: number;
  text: string;
  link: string;
  sure: boolean;
  picture: string;
}

// The bell of a counter: its notes in Hz, how loud and how long in seconds.
const NOTES = [
  [2093, 0.22, 1.5],
  [4186, 0.08, 0.9],
  [5588, 0.05, 0.5],
];
const RING_MS = 1700;

// Of what falls on the dish: how much with every tap, how much stays there, and after how
// many taps it's enough.
const PINCH = 36;
const MOST = 360;
const ENOUGH = 6;
// Falling, the way that things do.
const FALL = 'cubic-bezier(0.33, 0, 0.67, 0.33)';
const FALL_MS = 640;

const ring = (): void => {
  void play((context, at) => {
    for (const [pitch, loud, long] of NOTES) {
      const note = context.createOscillator();
      const gain = context.createGain();
      note.frequency.value = pitch;
      gain.gain.setValueAtTime(0.0001, at);
      gain.gain.exponentialRampToValueAtTime(loud, at + 0.004);
      gain.gain.exponentialRampToValueAtTime(0.0001, at + long);
      note.connect(gain).connect(context.destination);
      note.start(at);
      note.stop(at + long);
    }
  }, RING_MS);
};

/** The numbers in another order. */
const shuffled = (numbers: number[]): number[] => {
  const some = [...numbers];
  for (let i = some.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [some[i], some[j]] = [some[j], some[i]];
  }
  return some;
};

/** On a phone the menu is as tall as the page of it that shows. */
const fitMenu = (menu: HTMLElement): void => {
  let page: Element | null = null;
  const fit = (): void => {
    if (page) menu.style.setProperty('--tall', `${page.scrollHeight}px`);
  };
  const seen = new IntersectionObserver(
    (entries) => {
      const shown = entries.find((entry) => entry.isIntersecting);
      if (!shown || shown.target.parentElement === page) return;
      const turned = page !== null;
      page = shown.target.parentElement;
      fit();
      // From the end of a long page to the start of the next one.
      if (turned && menu.getBoundingClientRect().top < 0) {
        menu.scrollIntoView({behavior: 'smooth'});
      }
    },
    {root: menu, threshold: 0.8},
  );
  const grew = new ResizeObserver(fit);
  for (const title of all('h3', menu)) {
    seen.observe(title);
    if (title.parentElement) grew.observe(title.parentElement);
  }
};

/** A pinch falls from the hand of the photo, and stays on the dish. */
const sprinkle = (photo: HTMLElement, hand: number[], dish: number[]): void => {
  const [left, start, right, end, tall] = dish;
  for (let n = 0; n < PINCH; n += 1) {
    // Anywhere on the dish, which is round and seen from the side.
    const angle = Math.random() * 2 * Math.PI;
    const far = Math.sqrt(Math.random()) / 2;
    const along = 0.5 + far * Math.cos(angle);
    const x = left + (right - left) * along;
    const y = start + (end - start) * along + tall * far * Math.sin(angle);
    const turn = Math.random() * 180;
    const bit = document.createElement('i');
    bit.style.left = `${x}%`;
    bit.style.top = `${y}%`;
    bit.style.transform = `rotate(${turn}deg)`;
    photo.append(bit);
    if (calm()) continue;
    const across = ((hand[0] - x) / 100) * photo.offsetWidth;
    const up = ((hand[1] - y) / 100) * photo.offsetHeight;
    const time = {
      delay: Math.random() * FALL_MS,
      duration: FALL_MS * (0.85 + Math.random() * 0.3),
      fill: 'backwards',
    } as const;
    bit.animate({translate: [`0 ${up}px`, '0 0']}, {...time, easing: FALL});
    bit.animate(
      {
        opacity: [0, 1, 1, 1, 1],
        transform: [
          `translateX(${across}px) rotate(${turn + 360}deg)`,
          `rotate(${turn}deg)`,
        ],
      },
      time,
    );
  }
  for (const old of all('i', photo).slice(0, -MOST)) old.remove();
};

/** The photo at the stove: a pinch by itself the first time it shows, and one more with
 * every tap. */
const initCook = (print: HTMLElement): void => {
  const photo = print.querySelector<HTMLElement>('.foodie-print-photo');
  const says = print.querySelector<HTMLElement>('.foodie-print-says');
  if (!photo || !says) return;
  const hand: number[] = JSON.parse(print.dataset.hand || '[]');
  const dish: number[] = JSON.parse(print.dataset.dish || '[]');
  let taps = 0;
  print.addEventListener('click', () => {
    sprinkle(photo, hand, dish);
    taps += 1;
    if (taps === ENOUGH) says.textContent = print.dataset.foodieCook || '';
  });
  if (calm()) return;
  // All the way from the hand to the dish has to show, between the bars of the site.
  const way = document.createElement('span');
  way.style.top = `${hand[1]}%`;
  way.style.bottom = `${100 - Math.max(dish[1], dish[3])}%`;
  photo.append(way);
  const seen = new IntersectionObserver(
    (entries) => {
      if (!entries.some((entry) => entry.intersectionRatio >= 0.9)) return;
      seen.disconnect();
      sprinkle(photo, hand, dish);
    },
    {threshold: 0.9, rootMargin: '-60px 0px -70px'},
  );
  seen.observe(way);
  pageSignal().addEventListener('abort', () => seen.disconnect());
};

export const initFoodie = (): void => {
  const root = document.querySelector<HTMLElement>('.foodie');
  const table = root?.querySelector<HTMLElement>('[data-foodie-table]');
  const slip = table?.querySelector<HTMLElement>('[data-foodie-slip]');
  const bell = table?.querySelector<HTMLElement>('[data-foodie-bell]');
  if (!root || !table || !slip || !bell) return;
  const places: Record<number, Place> = JSON.parse(root.dataset.places || '{}');
  const tonight: number[] = JSON.parse(root.dataset.tonight || '[]');
  const part = <T extends HTMLElement>(name: string): T | null =>
    slip.querySelector<T>(`[data-foodie-${name}]`);
  const when = part('when');
  const tonightSays = when?.textContent || '';
  let next: number[] = [];

  const show = (number: number, isTonight: boolean): void => {
    const place = places[number];
    if (!place) return;
    const say = (name: string, text: string): void => {
      const element = part(name);
      if (element) element.textContent = text;
    };
    say('name', place.name);
    say('where', place.where);
    say('text', place.text && `«${place.text}»`);
    const stars = part('stars');
    if (stars) stars.hidden = !place.stars;
    all('.foodie-stars .bi', slip).forEach((star, n) =>
      star.classList.toggle('is-off', n >= place.stars),
    );
    const link = part<HTMLAnchorElement>('link');
    if (link) link.href = place.link;
    const picture = part<HTMLImageElement>('picture');
    if (picture) {
      picture.hidden = !place.picture;
      if (place.picture) picture.src = place.picture;
    }
    say('when', isTonight ? tonightSays : when?.dataset.plate || '');
    slip.classList.toggle('is-sure', place.sure);
    // Off and on again, so that it comes out from its start.
    slip.hidden = true;
    void slip.offsetWidth;
    slip.hidden = false;
    slip.scrollIntoView({block: 'nearest', behavior: 'smooth'});
  };

  bell.addEventListener('click', () => {
    wakeSound();
    ring();
    bell.classList.remove('is-rung');
    void bell.offsetWidth;
    bell.classList.add('is-rung');
    // Each of them once, before any comes again.
    if (!next.length) next = shuffled(tonight);
    const number = next.pop();
    if (number !== undefined) show(number, true);
    const word = bell.querySelector('span:last-child');
    if (word) word.textContent = bell.dataset.again || '';
  });
  for (const plate of all('[data-foodie-plate]', table)) {
    plate.addEventListener('click', () =>
      show(Number(plate.dataset.foodiePlate), false),
    );
  }
  const menu = root.querySelector<HTMLElement>('.foodie-menu-columns');
  if (menu) fitMenu(menu);
  const print = root.querySelector<HTMLElement>('[data-foodie-cook]');
  if (print) initCook(print);
  // One stain of the maps at a time, until a tap anywhere else.
  const stains = all<HTMLDetailsElement>('details.foodie-stain', root);
  root.addEventListener('click', (event) => {
    for (const stain of stains) {
      if (!stain.contains(event.target as Element)) stain.open = false;
    }
  });
  // The slip leaves with a tap on the cloth.
  table.addEventListener('click', (event) => {
    const on = event.target as Element;
    if (!on.closest('[data-foodie-slip], button')) slip.hidden = true;
  });
};
