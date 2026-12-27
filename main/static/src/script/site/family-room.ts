// The room of a small one (family_life.html). Whoever does it up picks a colour or an
// animal with one tap, and takes it back with the same: the paint runs down the wall, the
// animal is on the road, and it is kept at once. And what they have drawn draws itself
// again, line by line, when it comes on the screen and with every tap on it. So does the
// one in the family's tour.
import {all} from '../common/dom';
import {pageSignal} from '../common/page';
import {savedNote} from '../common/saved';
import {cheer} from './family-toys';
import {calm} from './my-runs';

type Picked = {hue: string; animal: string};

const PAINT = '🎨 💧 ✨ 🖍️'.split(' ');

const initDoing = (form: HTMLFormElement): void => {
  const room = form.closest<HTMLElement>('.family-room');
  if (!room) return;
  const look = room.dataset.look || '';
  const road = room.querySelector<HTMLElement>('.family-road');
  const figure = road?.querySelector('.road-toy span');
  const goal = road?.querySelector('.road-goal');
  const crayons = all('.doing-crayons .crayon', form);
  const button = form.querySelector('.doing-animal');
  const say = savedNote(form);

  // One box is open at a time, and its button closes it.
  const ways = all('[data-opens]', form);
  for (const way of ways) {
    way.addEventListener('click', () => {
      const opens = way.getAttribute('aria-expanded') === 'false';
      for (const one of ways) {
        const isOpen = opens && one === way;
        one.setAttribute('aria-expanded', String(isOpen));
        const box = document.getElementById(one.dataset.opens || '');
        if (box) box.hidden = !isOpen;
      }
    });
  }

  const buttons = (name: keyof Picked): HTMLButtonElement[] =>
    all<HTMLButtonElement>(`button[name=${name}]`, form);
  const pressed = (name: keyof Picked): string =>
    buttons(name).find((one) => one.getAttribute('aria-pressed') === 'true')
      ?.value || '';
  const kept: Picked = {hue: pressed('hue'), animal: pressed('animal')};
  const wanted: Picked = {...kept};

  const paint = (hue: string): void => {
    // Theirs is the one in the middle, as in family_life.html.
    const middle = hue || 'yellow';
    const beside = ['red', 'blue', 'yellow'].filter((one) => one !== middle);
    const three = [beside[0], middle, beside[1]];
    for (const [n, one] of crayons.entries()) one.dataset.hue = three[n];
    for (const coat of all('.room-paint', room)) coat.remove();
    const dry = (): void => {
      if (hue) room.dataset.hue = hue;
      else delete room.dataset.hue;
    };
    if (calm()) {
      dry();
      return;
    }
    const coat = document.createElement('span');
    coat.className = 'room-paint';
    coat.dataset.look = look;
    if (hue) coat.dataset.hue = hue;
    coat.addEventListener('animationend', () => {
      dry();
      coat.remove();
    });
    room.append(coat);
  };
  const walk = (animal: string): void => {
    if (!road || !figure || !goal) return;
    road.classList.toggle('has-animal', Boolean(animal));
    figure.textContent = animal || room.dataset.figure || '';
    // On the first day of school everybody goes to school.
    const goes = buttons('animal').find((one) => one.value === animal);
    goal.textContent =
      room.dataset.goesTo || goes?.dataset.goal || room.dataset.goal || '';
    if (button) button.textContent = animal || '🐾';
  };
  const show = (name: keyof Picked): void => {
    for (const one of buttons(name)) {
      one.setAttribute('aria-pressed', String(one.value === wanted[name]));
    }
    if (name === 'hue') paint(wanted.hue);
    else walk(wanted.animal);
  };

  // Only what they want in the end has to get there, however fast they tap.
  let going = false;
  const keep = async (): Promise<void> => {
    if (going) return;
    going = true;
    const names = ['hue', 'animal'] as const;
    for (;;) {
      const sent = {...wanted};
      const changed = names.filter((name) => sent[name] !== kept[name]);
      if (!changed.length) break;
      const data = new FormData(form);
      for (const name of changed) data.set(name, sent[name]);
      try {
        const response = await fetch(form.action, {
          method: 'POST',
          body: data,
          credentials: 'same-origin',
          keepalive: true,
        });
        // A signed-out session redirects to the sign-in page: not kept.
        if (!response.ok || response.redirected) {
          throw new Error(String(response.status));
        }
        Object.assign(kept, sent);
      } catch {
        for (const name of names) {
          if (wanted[name] === kept[name]) continue;
          wanted[name] = kept[name];
          show(name);
        }
        say(form.dataset.failed || '', true);
        break;
      }
    }
    going = false;
  };

  for (const name of ['hue', 'animal'] as const) {
    for (const [n, one] of buttons(name).entries()) {
      one.addEventListener('click', () => {
        wanted[name] = wanted[name] === one.value ? '' : one.value;
        show(name);
        const {goal: eats} = one.dataset;
        cheer(look, n, one, eats ? [eats, '✨', eats, one.value] : PAINT);
        void keep();
      });
    }
  }
  form.addEventListener('submit', (event) => event.preventDefault());
};

const initArt = (frame: HTMLElement): void => {
  // A very big one is there at once (control/family_room.py).
  if (!frame.querySelector('g > [style]') || calm()) return;
  const play = (): void => {
    frame.classList.remove('is-playing');
    void frame.offsetWidth; // from the start
    frame.classList.add('is-playing');
  };
  frame.addEventListener('click', play);
  const seen = new IntersectionObserver(
    ([entry]) => {
      if (!entry.isIntersecting) return;
      seen.disconnect();
      play();
    },
    {threshold: 0.5},
  );
  seen.observe(frame);
  pageSignal().addEventListener('abort', () => seen.disconnect());
};

export const initFamilyRoom = (): void => {
  const form = document.querySelector<HTMLFormElement>('.room-doing');
  if (form) initDoing(form);
  for (const frame of all('[data-draws]')) initArt(frame);
};
