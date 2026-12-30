// The pages that change the profile of a player (/profile/tennis/, /profile/chess/). A tap
// picks, the top of the page shows it at once, as their profile will, and it is saved. The
// dice goes through a few flags before it stops at one.
import {all} from '../common/dom';
import {later} from '../common/page';
import {savedNote} from '../common/saved';
import {finds} from './list-search';

/** How long each flag stays before the next one, until the one that the dice picked. */
const ROLL = [50, 50, 60, 70, 90, 120, 160, 220];

/** Puts what they tapped on the top of the page. */
const show = (pick: HTMLButtonElement): void => {
  if (pick.dataset.pick === 'flag') {
    for (const flag of all('[data-my-flag]'))
      flag.className = flag.className.replace(/\bfi-\S+/, `fi-${pick.value}`);
  }
  const field = pick.dataset.pick === 'flag' ? 'nation' : pick.dataset.pick;
  const text = document.querySelector<HTMLElement>(`[data-my-${field}]`);
  if (!text) return;
  text.textContent = pick.dataset.says ?? (pick.textContent || '').trim();
  text.hidden = false;
};

/** All the flags by their name in the language of the page (teams.ts), the club's own
 * first, and the search over them. */
const initWorld = (form: HTMLFormElement): void => {
  const input = form.querySelector<HTMLInputElement>('[data-find-flag]');
  const {compare} = new Intl.Collator(document.documentElement.lang);
  const [ours, ...rest] = all<HTMLButtonElement>(
    '.nations-all [data-pick]',
    form,
  ).map((row) => {
    const nation = row.querySelector<HTMLElement>('[data-nation]');
    const name = nation?.textContent || '';
    return {row, name, has: finds(`${name} ${nation?.title}`)};
  });
  const rows = [ours, ...rest.sort((a, b) => compare(a.name, b.name))];
  ours.row.parentElement?.append(...rows.map(({row}) => row));
  input?.addEventListener('input', () => {
    for (const {row, has} of rows) row.hidden = !has(input.value.trim());
  });
  // Enter takes the first one that is left.
  input?.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter') return;
    event.preventDefault();
    if (input.value) rows.find(({row}) => !row.hidden)?.row.click();
  });
  input?.closest('details')?.addEventListener('toggle', () => input.focus());
};

export const initPicks = (): void => {
  const form = document.querySelector<HTMLFormElement>('[data-picks-save]');
  if (!form) return;
  const say = savedNote(form);
  const {picksSave = '', saved = '', failed = ''} = form.dataset;

  const save = async (pick: HTMLButtonElement): Promise<void> => {
    const data = new FormData(form);
    data.set('name', pick.dataset.pick || '');
    data.set('value', pick.value);
    try {
      const response = await fetch(picksSave, {
        method: 'POST',
        body: data,
        credentials: 'same-origin',
      });
      // A signed-out session redirects to the sign-in page: not saved.
      if (!response.ok || response.redirected) {
        throw new Error(String(response.status));
      }
      say(`✓ ${saved}`);
    } catch {
      say(failed, true);
    }
  };

  // One at a time, in the order they were tapped.
  let queue: Promise<void> = Promise.resolve();
  const take = (pick: HTMLButtonElement): void => {
    // A flag may be there twice: with the first ones, and with all of them.
    for (const one of all<HTMLButtonElement>('[data-pick]', form)) {
      if (one.dataset.pick !== pick.dataset.pick) continue;
      one.setAttribute('aria-pressed', String(one.value === pick.value));
    }
    show(pick);
    queue = queue.then(() => save(pick));
  };

  let rolls = 0;
  form.addEventListener('click', (event) => {
    const pick = (event.target as Element).closest<HTMLButtonElement>(
      '[data-pick]',
    );
    if (!pick) return;
    rolls += 1; // the dice stops where it is
    take(pick);
  });

  const world = all<HTMLButtonElement>('.nations-all [data-pick]', form);
  const first = all<HTMLButtonElement>('.nations-first [data-pick]', form);
  form.querySelector('[data-any-flag]')?.addEventListener('click', () => {
    rolls += 1;
    const mine = rolls;
    const now = document.querySelector('[data-my-flag]')?.className || '';
    const others = world.filter(
      (one) => !now.split(' ').includes(`fi-${one.value}`),
    );
    const picked = others[Math.floor(Math.random() * others.length)];
    const isStill = matchMedia('(prefers-reduced-motion: reduce)').matches;
    let wait = 0;
    for (const [n, ms] of (isStill ? [] : ROLL).entries()) {
      later(() => {
        if (mine === rolls) show(first[(mine + n) % first.length]);
      }, wait);
      wait += ms;
    }
    later(() => {
      if (mine === rolls) take(picked);
    }, wait);
  });
  initWorld(form);
};
