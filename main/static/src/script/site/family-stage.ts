// The theatre's page (family_stage.html). In the dressing room each arrow changes a head, the
// clothes or what a hand holds, in the mirror and on the stage. On the desk the play is what
// is on the screen: a line is said by whoever's face is next to it, Enter starts the next one,
// and all of it is sent every time that something has changed.
import {all} from '../common/dom';
import {later} from '../common/page';
import {savedNote} from '../common/saved';
import {speaker} from './film-sound';
import {calm} from './my-runs';
import {boing, tick} from './stage-sound';

type Pieces = Record<string, [key: string, name: string][]>;

const DANCE = 'dance';
const THEATRE = 'theatre';
const SAVE_MS = 700;
const BACK_MS = 6000; // to have something back
const ROLLS = 9;
const MOST = {acts: 8, lines: 16}; // as in family_stage.py

/** Sends it when nothing has changed for a moment, and only the last of many. */
const keeper = (form: HTMLFormElement, data: () => FormData): (() => void) => {
  const say = savedNote(form);
  let id = 0;
  let going: Promise<void> | null = null;
  let again = false;
  const send = async (): Promise<void> => {
    if (going) {
      again = true;
      return;
    }
    try {
      const response = await fetch(form.action, {
        method: 'POST',
        body: data(),
        credentials: 'same-origin',
        keepalive: true,
      });
      // A signed-out session redirects to the sign-in page: not kept.
      if (!response.ok || response.redirected) {
        throw new Error(String(response.status));
      }
      if (!again) say(form.dataset.saved || '');
    } catch {
      say(form.dataset.failed || '', true);
    }
  };
  const run = (): void => {
    const mine = send();
    going = mine;
    void mine.then(() => {
      going = null;
      if (!again) return;
      again = false;
      run();
    });
  };
  // Whoever leaves right after the last letter has it kept as well.
  const now = (): void => {
    if (!id) return;
    window.clearTimeout(id);
    id = 0;
    if (going) again = true;
    else run();
  };
  form.addEventListener('focusout', () => later(now, 0));
  window.addEventListener('pagehide', now, {once: true});
  return () => {
    window.clearTimeout(id);
    id = window.setTimeout(() => {
      id = 0;
      if (going) again = true;
      else run();
    }, SAVE_MS);
  };
};

const restart = (element: Element, name: string, ms: number): void => {
  element.classList.remove(name);
  void (element as HTMLElement).offsetWidth; // so that it starts over
  element.classList.add(name);
  later(() => element.classList.remove(name), ms);
};

const initDressing = (
  form: HTMLFormElement,
  pieces: Pieces,
  hear: ReturnType<typeof speaker>,
): void => {
  const id = form.dataset.dressing;
  const save = keeper(form, () => new FormData(form));
  const field = (row: string): HTMLInputElement =>
    form.elements.namedItem(row) as HTMLInputElement;

  const wear = (row: string, by: number): void => {
    const many = pieces[row];
    const at = many.findIndex(([key]) => key === field(row).value);
    const [key, name] = many[(at + by + many.length) % many.length];
    field(row).value = key;
    for (const doll of all(`[data-doll="${id}"]`)) {
      for (const use of all<SVGUseElement>(`use[data-row=${row}]`, doll)) {
        use.setAttribute('href', `#s-${key}${use.dataset.end || ''}`);
      }
      restart(doll, 'is-new', 520);
    }
    const word = form.querySelector(`.part-is [data-row=${row}]`);
    if (word) word.textContent = name;
  };

  for (const way of all('.dress-way', form)) {
    way.addEventListener('click', () => {
      wear(way.dataset.row || '', Number(way.dataset.by));
      hear([0, tick]);
      navigator.vibrate?.(12);
      save();
    });
  }
  const dice = form.querySelector('.dress-dice');
  const mirror = form.querySelector('.dressing-mirror');
  dice?.addEventListener('click', () => {
    if (mirror?.classList.contains('is-rolling')) return;
    const roll = (left: number): void => {
      for (const [row, many] of Object.entries(pieces)) {
        wear(row, 1 + Math.floor(Math.random() * (many.length - 1)));
      }
      hear([0, left ? tick : boing]);
      if (left) later(() => roll(left - 1), 90 + (ROLLS - left) * 14);
      else {
        mirror?.classList.remove('is-rolling');
        save();
      }
    };
    mirror?.classList.add('is-rolling');
    roll(calm() ? 0 : ROLLS);
  });
  form.addEventListener('input', save);
  form.addEventListener('submit', (event) => {
    event.preventDefault();
    (document.activeElement as HTMLElement | null)?.blur();
  });
};

const initDesk = (form: HTMLFormElement): void => {
  const doors = JSON.parse(form.dataset.doors || '{}') as Record<
    string,
    number[]
  >;
  const acts = form.querySelector<HTMLElement>('.play-acts');
  const title = form.querySelector<HTMLInputElement>('.play-title input');
  const more = form.querySelector<HTMLButtonElement>('.act-new');
  if (!acts || !title || !more) return;
  const faces = all('[data-face]', form);
  const actsOf = (): HTMLElement[] => all('.play-act:not(.is-gone)', acts);
  const linesOf = (act: Element): HTMLElement[] =>
    all('.play-line:not(.is-gone)', act);

  const written = (): object => ({
    title: title.value,
    acts: actsOf().map((act) => ({
      set: act.dataset.set,
      lines: linesOf(act).map((line) => [
        line.dataset.who,
        line.dataset.who === DANCE
          ? line.dataset.what
          : line.querySelector('textarea')?.value,
      ]),
    })),
  });
  const save = keeper(form, () => {
    const data = new FormData(form);
    data.set('play', JSON.stringify(written()));
    return data;
  });

  /** In the door of each there is the next one, whichever that is by now. */
  const hang = (): void => {
    const all = actsOf();
    for (const [n, act] of all.entries()) {
      const door = doors[act.dataset.set || ''];
      const inner = act.querySelector<SVGSVGElement>('.act-inner');
      const next = all[n + 1]?.dataset.set || '';
      if (!inner) continue;
      inner.dataset.inner = door ? next : '';
      if (!door) continue;
      inner
        .querySelector('use')
        ?.setAttribute('href', `#set-${next || THEATRE}`);
      for (const [k, name] of ['--x', '--y', '--w', '--h', '--r'].entries()) {
        inner.style.setProperty(name, String(door[k]));
      }
    }
    more.hidden = all.length > MOST.acts;
    // One scene has to stay, or there is no play.
    for (const out of acts.querySelectorAll<HTMLElement>('.act-out')) {
      out.hidden = all.length < 3;
    }
    for (const act of all) {
      act
        .querySelector<HTMLElement>('.act-adds')
        ?.toggleAttribute('hidden', linesOf(act).length >= MOST.lines);
    }
  };
  const grow = (field: HTMLTextAreaElement): void => {
    field.style.height = 'auto';
    field.style.height = `${field.scrollHeight + 4}px`;
  };
  const give = (line: HTMLElement, who: string): void => {
    line.dataset.who = who;
    const face = faces.find((one) => one.dataset.face === who);
    const button = line.querySelector('.line-who');
    if (face && button) {
      button.replaceChildren(...face.cloneNode(true).childNodes);
    }
  };
  const fresh = (name: string): HTMLElement => {
    const template = form.querySelector<HTMLTemplateElement>(`.${name}`);
    const copy = document.importNode(template?.content as Node, true);
    return (copy as DocumentFragment).firstElementChild as HTMLElement;
  };

  /** After that one, or at the end. Two who talk take turns. */
  const write = (act: Element, after: HTMLElement | null): void => {
    const before = linesOf(act).filter((one) => one.dataset.who !== DANCE);
    if (linesOf(act).length >= MOST.lines) return;
    const line = fresh('play-line-new');
    const at = after ? before.indexOf(after) : before.length - 1;
    const turn = before[at - 1]?.dataset.who;
    const now = before[at]?.dataset.who;
    const others = faces.map((one) => one.dataset.face || '');
    give(
      line,
      turn && turn !== now ? turn : others.find((one) => one !== now) || '',
    );
    if (after) after.after(line);
    else act.querySelector('.act-lines')?.append(line);
    line.querySelector('textarea')?.focus();
    hang();
  };
  /** It is only folded for a while, with a way back. */
  const remove = (item: HTMLElement): void => {
    item.classList.add('is-gone');
    const back = document.createElement('button');
    back.type = 'button';
    back.className = 'play-back';
    back.textContent = form.dataset.back || '';
    item.append(back);
    const id = later(() => item.remove(), BACK_MS);
    back.addEventListener('click', () => {
      window.clearTimeout(id);
      back.remove();
      item.classList.remove('is-gone');
      hang();
      save();
    });
    hang();
    save();
  };

  acts.addEventListener('click', (event) => {
    const button = (event.target as Element).closest('button');
    const act = button?.closest<HTMLElement>('.play-act');
    if (!button || !act) return;
    const line = button.closest<HTMLElement>('.play-line');
    if (button.classList.contains('line-who') && line) {
      const at = faces.findIndex(
        (one) => one.dataset.face === line.dataset.who,
      );
      give(line, faces[(at + 1) % faces.length].dataset.face || '');
      navigator.vibrate?.(12);
      save();
    } else if (button.classList.contains('line-out') && line) {
      const isEmpty = line.querySelector('textarea')?.value.trim() === '';
      if (isEmpty) {
        line.remove();
        hang();
        save();
      } else remove(line);
    } else if (button.dataset.dance && line) {
      line.dataset.what = button.dataset.dance;
      for (const one of all('[data-dance]', line)) {
        one.setAttribute('aria-pressed', String(one === button));
      }
      save();
    } else if (button.dataset.adds === 'line') {
      write(act, null);
    } else if (button.dataset.adds) {
      act.querySelector('.act-lines')?.append(fresh('play-dance-new'));
      hang();
      save();
    } else if (button.dataset.place) {
      act.dataset.set = button.dataset.place;
      for (const one of all('[data-place]', act)) {
        one.setAttribute('aria-pressed', String(one === button));
      }
      const name = act.querySelector('h3');
      if (name) name.textContent = button.dataset.name || '';
      act
        .querySelector('[data-picture]')
        ?.setAttribute('href', `#set-${button.dataset.place}`);
      hang();
      save();
    } else if (button.classList.contains('act-out')) {
      remove(act);
    } else if (button.classList.contains('act-up')) {
      act.previousElementSibling?.before(act);
      act.scrollIntoView({
        block: 'nearest',
        behavior: calm() ? 'auto' : 'smooth',
      });
      hang();
      save();
    }
  });
  acts.addEventListener('keydown', (event) => {
    const field = event.target as HTMLElement;
    const line = field.closest<HTMLElement>('.play-line');
    const act = field.closest('.play-act');
    if (!(field instanceof HTMLTextAreaElement) || !line || !act) return;
    if (event.key === 'Enter' && !event.isComposing) {
      event.preventDefault();
      if (field.value.trim()) write(act, line);
    } else if (event.key === 'Backspace' && !field.value) {
      event.preventDefault();
      const before = line.previousElementSibling?.querySelector('textarea');
      line.remove();
      before?.focus();
      hang();
      save();
    }
  });
  more.addEventListener('click', () => {
    const act = fresh('play-act-new');
    more.closest('li')?.before(act);
    // A place that isn't in it yet.
    const used = actsOf().map((one) => one !== act && one.dataset.set);
    const place = Object.keys(doors).find((one) => !used.includes(one));
    const first = Object.keys(doors)[0];
    act.querySelector<HTMLElement>(`[data-place=${place || first}]`)?.click();
    act.scrollIntoView({
      block: 'nearest',
      behavior: calm() ? 'auto' : 'smooth',
    });
  });
  form.addEventListener('input', (event) => {
    if (event.target instanceof HTMLTextAreaElement) {
      // On some phones Enter comes as a letter.
      const field = event.target;
      if (field.value.includes('\n')) {
        field.value = field.value.replaceAll('\n', ' ');
      }
      grow(field);
    }
    save();
  });
  title.addEventListener('input', () => {
    const above = document.querySelector('.front-play');
    if (above) above.textContent = title.value;
  });
  form.addEventListener('submit', (event) => {
    event.preventDefault();
    title.blur();
  });
  for (const field of all<HTMLTextAreaElement>('textarea', acts)) grow(field);
  hang();
};

export const initFamilyStage = (): void => {
  const root = document.querySelector<HTMLElement>('[data-stage]');
  if (!root) return;
  const hear = speaker();
  const pieces = JSON.parse(root.dataset.pieces || '{}') as Pieces;
  for (const form of all<HTMLFormElement>('[data-dressing]', root)) {
    initDressing(form, pieces, hear);
  }
  const desk = root.querySelector<HTMLFormElement>('.play-desk');
  if (desk) initDesk(desk);
  for (const doll of all('.front-cast [data-doll]', root)) {
    doll.addEventListener('click', () => {
      hear([0, boing]);
      restart(doll, 'is-tapped', 640);
    });
  }
};
