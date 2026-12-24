// Poker nights (control/poker.py): the live part of a night on every phone.
//
// The phones ask /poker/<ref>/live/?step=N every few seconds; the server says
// 204 while nothing changed, or sends the live part again, which is swapped
// in. Every tap posts its form with fetch and gets the live part back, so the
// page never reloads. Without scripts the forms still post and come back.
import {refresh} from '../common/nav';
import {every, pageSignal} from '../common/page';

export const initPoker = (): void => {
  const root = document.querySelector<HTMLElement>('[data-poker]');
  if (!root) return;
  const live = root.querySelector<HTMLElement>('[data-poker-live]');
  if (!live) return;
  const EVERY = 3000;
  let step = root.dataset.step || '0';
  let busy = false;

  // Someone is typing an amount or a name, or moving one with −5 / +5:
  // don't pull it from under them.
  let editedAt = 0;
  const typing = (): boolean => {
    if (Date.now() - editedAt < 15000) return true;
    const el = document.activeElement;
    return (
      el instanceof HTMLInputElement &&
      live.contains(el) &&
      el.value !== el.defaultValue
    );
  };
  live.addEventListener('input', () => {
    editedAt = Date.now();
  });

  // −5 / +5 next to an amount: in fives, from 0 up to the pot.
  live.addEventListener('click', (event: MouseEvent) => {
    const button = (event.target as Element | null)?.closest<HTMLElement>(
      '[data-poker-nudge]',
    );
    if (!button) return;
    const input = button
      .closest('.input-group')
      ?.querySelector<HTMLInputElement>('input');
    if (!input) return;
    const by = Number(button.dataset.pokerNudge);
    const now = Number(input.value.replace(',', '.')) || 0;
    const top = Number(input.max) || Number.POSITIVE_INFINITY;
    // From an odd amount, the first tap lands on the five next to it.
    const next =
      by > 0 ? Math.floor(now / 5) * 5 + by : Math.ceil(now / 5) * 5 + by;
    input.value = String(Math.min(top, Math.max(0, next)));
    editedAt = Date.now();
  });

  // The add box: type, Enter adds the marked one, arrows move the mark.
  const plain = (text: string): string =>
    text.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase().trim();
  const mark = (form: HTMLElement, button?: HTMLElement): void => {
    for (const el of form.querySelectorAll('.is-picked')) {
      el.classList.remove('is-picked');
    }
    button?.classList.add('is-picked');
  };
  // What Enter can pick: the members that match, then "guest".
  const picks = (form: HTMLElement): HTMLElement[] => [
    ...form.querySelectorAll<HTMLElement>('[data-add-member]:not([hidden])'),
    ...form.querySelectorAll<HTMLElement>('[data-add-guest]'),
  ];
  live.addEventListener('input', (event: Event) => {
    const input = event.target;
    if (!(input instanceof HTMLInputElement)) return;
    const form = input.closest<HTMLElement>('[data-poker-add]');
    if (!form) return;
    const typed = plain(input.value);
    for (const el of form.querySelectorAll<HTMLElement>('[data-add-member]')) {
      // The start of any of their names.
      const names = ` ${plain(el.dataset.addMember || '')}`;
      el.hidden = typed
        ? !names.includes(` ${typed}`)
        : !el.hasAttribute('data-add-club');
    }
    mark(form, typed ? picks(form)[0] : undefined);
  });
  live.addEventListener('keydown', (event: KeyboardEvent) => {
    const input = event.target;
    if (!(input instanceof HTMLInputElement) || event.isComposing) return;
    const form = input.closest<HTMLElement>('[data-poker-add]');
    if (!form) return;
    const list = picks(form);
    const at = list.findIndex((el) => el.classList.contains('is-picked'));
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      const by = event.key === 'ArrowDown' ? 1 : -1;
      const next = at < 0 && by < 0 ? list.length - 1 : at + by;
      mark(form, list[(next + list.length) % list.length]);
      editedAt = Date.now();
    } else if (event.key === 'Enter') {
      event.preventDefault();
      if (at >= 0) list[at].click();
    }
  });

  // Tap a player's row to open (or fold) their actions (Lipis, 2026-12-20).
  live.addEventListener('click', (event: MouseEvent) => {
    const target = event.target as Element | null;
    if (!target || target.closest('a, button, input, label, summary, form')) {
      return;
    }
    const row = target.closest('.poker-row');
    const details = row?.querySelector<HTMLDetailsElement>(
      ':scope > details.poker-row-act',
    );
    if (!details || details.contains(target)) return;
    details.open = !details.open;
  });

  // A box that saves itself once changed (the host's max buy-in).
  live.addEventListener('change', (event: Event) => {
    const form = (event.target as Element | null)?.closest<HTMLFormElement>(
      'form[data-poker-autosave]',
    );
    form?.requestSubmit();
  });

  // What is around the live part (the badge, the buy-in, the invite) goes by
  // the night's status: when it starts, closes or opens again, the whole page
  // is asked for once more, in place. Not while the QR code or a player's
  // buttons are open: the next round tries again.
  const catchUp = (): boolean => {
    const now = live.querySelector<HTMLElement>('[data-poker-status]')?.dataset
      .pokerStatus;
    if (!now || !root.dataset.status || now === root.dataset.status) {
      return false;
    }
    if (document.querySelector('dialog[open], .poker-row-act[open]')) {
      return false;
    }
    void refresh();
    return true;
  };

  // Keep open what was open (a player's buttons), except the one just
  // tapped in: done for that player, it folds away (Lipis, 2026-12-20).
  const swap = (html: string, done = ''): void => {
    const open = [...live.querySelectorAll('details[open][id]')]
      .map((el) => el.id)
      .filter((id) => id !== done);
    live.innerHTML = html;
    for (const id of open) {
      const el = document.getElementById(id);
      if (el instanceof HTMLDetailsElement) el.open = true;
    }
    const mark = live.querySelector<HTMLElement>('[data-poker-step]');
    if (mark) step = mark.dataset.pokerStep || '';
    shownAt = Date.now();
    tick();
    catchUp();
  };

  // How long the night has been on, counted up from its start: hours and
  // minutes, and the seconds too on a cash night.
  const tickTimer = (): void => {
    const timer = live.querySelector<HTMLElement>('[data-poker-timer]');
    const text = timer?.querySelector('[data-timer-text]');
    if (!timer || !text) return;
    const gone = Math.max(
      0,
      Math.floor(Date.now() / 1000) - Number(timer.dataset.pokerTimer),
    );
    const two = (n: number): string => String(n).padStart(2, '0');
    const minutes = `${Math.floor(gone / 3600)}:${two(Math.floor(gone / 60) % 60)}`;
    text.textContent = timer.hasAttribute('data-short')
      ? minutes
      : `${minutes}:${two(gone % 60)}`;
  };

  // A tournament's clock counts down here between answers; the server
  // keeps the real one. Past the end of a level, ask at once.
  let shownAt = Date.now();
  let asked = false;
  const tick = (): void => {
    tickTimer();
    const clock = live.querySelector<HTMLElement>('[data-poker-clock]');
    if (clock?.dataset.running !== '1') return;
    const left = Math.max(
      0,
      Number(clock.dataset.left) - Math.floor((Date.now() - shownAt) / 1000),
    );
    const text = clock.querySelector('[data-clock-text]');
    if (text) {
      text.textContent = `${Math.floor(left / 60)}:${String(left % 60).padStart(2, '0')}`;
    }
    const pause = clock.querySelector<HTMLElement>('[data-break-in]');
    if (pause) {
      const gone = (Date.now() - shownAt) / 1000;
      const secs = Math.max(0, Number(pause.dataset.breakIn) - gone);
      pause.textContent = String(Math.ceil(secs / 60));
    }
    clock.classList.toggle(
      'is-warning',
      left > 0 && left <= Number(clock.dataset.warning),
    );
    if (left === 0 && !asked) {
      asked = true;
      setTimeout(() => {
        asked = false;
        void poll();
      }, 1200);
    }
  };
  every(tick, 1000);
  tick();

  const poll = async (): Promise<void> => {
    // Not under an open question either: its button would be gone. The QR
    // code can stay open while people sit down.
    const asking = document.querySelector('dialog[open]:not(#poker-qr)');
    if (busy || asking || document.hidden || typing()) return;
    if (catchUp()) return;
    busy = true;
    try {
      const url = root.dataset.live || '';
      const join = url.includes('?') ? '&' : '?';
      const response = await fetch(`${url}${join}step=${step}`, {
        headers: {'X-Poker': '1'},
        credentials: 'same-origin',
      });
      if (response.status === 200) swap(await response.text());
    } catch {
      // Offline for a moment: the next round tries again.
    } finally {
      busy = false;
    }
  };

  live.addEventListener('submit', async (event: SubmitEvent) => {
    const target = event.target as Element | null;
    const form = target?.closest<HTMLFormElement>('[data-poker-form]');
    if (!form) return;
    event.preventDefault();
    editedAt = 0;
    const data = new FormData(form, event.submitter);
    const keyboard =
      form.hasAttribute('data-poker-add') &&
      document.activeElement?.id === 'poker-add-name';
    const buttons = form.querySelectorAll('button');
    for (const button of buttons) button.disabled = true;
    busy = true;
    try {
      const response = await fetch(form.action, {
        method: 'POST',
        body: data,
        headers: {'X-Poker': '1'},
        credentials: 'same-origin',
      });
      if (!response.ok) throw new Error(String(response.status));
      swap(await response.text(), form.closest('details')?.id || '');
      // Ready for the next name; a tap on a phone doesn't open the keyboard.
      if (keyboard) document.getElementById('poker-add-name')?.focus();
    } catch {
      form.submit(); // let the page do it the old way
    } finally {
      busy = false;
      for (const button of buttons) button.disabled = false;
    }
  });

  every(poll, EVERY);
  document.addEventListener(
    'visibilitychange',
    () => {
      if (!document.hidden) poll();
    },
    {signal: pageSignal()},
  );

  // The table's link: copy it, or hand it to the phone's share sheet.
  for (const button of root.querySelectorAll<HTMLElement>(
    '[data-poker-copy]',
  )) {
    button.addEventListener('click', async () => {
      const link = button.dataset.pokerCopy || '';
      try {
        if (navigator.share && window.matchMedia('(pointer: coarse)').matches) {
          const text = button.dataset.text;
          await navigator.share(text ? {text, url: link} : {url: link});
          return;
        }
        await navigator.clipboard.writeText(link);
        button.textContent = button.dataset.done || '';
      } catch {
        // Cancelled, or no clipboard: the link is in the box next to it.
      }
    });
  }

  initChips(root);
  if (root.hasAttribute('data-poker-big')) initBig(root);
};

// The set-up form's starting stack: the usual ones to tap, "Other" opens the
// box. The add-on follows the stack by itself (poker_tour.addon_for); its
// Edit opens a box for the night that wants another. A freezeout has none.
export const initPokerForm = (): void => {
  // When: a day to tap fills the box in; one typed there lets go of the days.
  const start = document.querySelector<HTMLElement>('[data-start]');
  const when = start?.querySelector<HTMLInputElement>('[name="starts_at"]');
  const days = [
    ...(start?.querySelectorAll<HTMLInputElement>('[name="start_pick"]') || []),
  ];
  const day = start?.querySelector<HTMLElement>('[data-start-text]');
  const showDay = (): void => {
    const picked = days.find((pick) => pick.checked);
    if (!day || !when) return;
    // The box has Greek time in it, shown as it is.
    day.textContent =
      picked?.dataset.text ||
      (when.value &&
        new Date(when.value).toLocaleString(document.documentElement.lang, {
          weekday: 'long',
          day: 'numeric',
          month: 'long',
          hour: '2-digit',
          minute: '2-digit',
          hour12: false,
        }));
  };
  for (const pick of days) {
    pick.addEventListener('change', () => {
      if (when) when.value = pick.value;
      showDay();
    });
  }
  when?.addEventListener('input', () => {
    for (const pick of days) pick.checked = pick.value === when.value;
    showDay();
  });
  // Where: the host's places fill the box in; it only shows for another one.
  const where = document.querySelector<HTMLElement>('[data-place]');
  const place = where?.querySelector<HTMLInputElement>('[name="place"]');
  const box = where?.querySelector<HTMLElement>('[data-elsewhere]');
  const places = [
    ...(where?.querySelectorAll<HTMLInputElement>('[name="place_pick"]') || []),
  ];
  const elsewhere = (): boolean =>
    places.some((pick) => pick.checked && !pick.value);
  let typed = elsewhere() ? place?.value || '' : '';
  const showPlace = (): void => {
    if (box && places.length) box.hidden = !elsewhere();
  };
  for (const pick of places) {
    pick.addEventListener('change', () => {
      if (!place) return;
      place.value = pick.value || typed;
      showPlace();
      if (!pick.value) place.focus();
    });
  }
  place?.addEventListener('input', () => {
    typed = place.value;
  });
  showPlace();
  // Demo or real: the button says which one it makes, and another kind keeps it.
  const demo = document.querySelector<HTMLInputElement>(
    '.poker-set-demo [name="demo"]',
  );
  const showDemo = (): void => {
    if (!demo) return;
    for (const label of document.querySelectorAll<HTMLElement>(
      '[data-makes]',
    )) {
      label.hidden = (label.dataset.makes === 'demo') !== demo.checked;
    }
    for (const kind of document.querySelectorAll<HTMLAnchorElement>(
      '[data-poker-kinds] a',
    )) {
      const url = new URL(kind.href);
      if (demo.checked) url.searchParams.set('demo', '1');
      else url.searchParams.delete('demo');
      kind.href = url.href;
    }
  };
  demo?.addEventListener('change', showDemo);
  showDemo(); // a page gone back to may have the switch as it was left
  const stack = document.querySelector<HTMLInputElement>('[data-night-stack]');
  if (!stack) return;
  // Late registration: the line says what is picked under it.
  const late = document.querySelector<HTMLElement>('[data-late-text]');
  late?.closest('details')?.addEventListener('change', (event: Event) => {
    if (event.target instanceof HTMLInputElement) {
      late.textContent = event.target.value;
    }
  });
  const picks = [
    ...document.querySelectorAll<HTMLInputElement>('[data-stack-pick]'),
  ];
  const line = document.querySelector<HTMLElement>('[data-night-addon-line]');
  const addon = line?.querySelector<HTMLInputElement>('[data-night-addon]');
  const text = line?.querySelector<HTMLElement>('[data-addon-text]');
  const edit = line?.querySelector<HTMLElement>('[data-addon-edit]');
  const known = JSON.parse(line?.dataset.addonChips || '{}') as Record<
    string,
    number
  >;
  const usual = (): string => {
    const size = Number(stack.value) || 0;
    if (!size) return '';
    return String(
      known[size] || Math.max(1, Math.floor(size / 300 + 0.5)) * 500,
    );
  };
  // Open from the start when the night has its own number.
  let own = addon ? addon.value !== usual() : false;
  const show = (): void => {
    stack.hidden = !picks.some((pick) => pick.checked && !pick.value);
    if (!line || !addon || !text || !edit) return;
    line.hidden = !own && !addon.value;
    addon.hidden = !own;
    text.hidden = own;
    edit.hidden = own;
    text.textContent = Number(addon.value).toLocaleString(
      document.documentElement.lang,
    );
  };
  const changed = (): void => {
    own = false;
    if (addon) addon.value = usual();
    show();
  };
  for (const pick of picks) {
    pick.addEventListener('change', () => {
      stack.value = pick.value;
      changed();
      if (!pick.value) stack.focus();
    });
  }
  stack.addEventListener('input', changed);
  // The levels and the length under the form follow what is picked.
  const levels = document.querySelector<HTMLElement>('[data-form-levels]');
  let asked = 0;
  stack.form?.addEventListener('change', async () => {
    if (!levels || !stack.form) return;
    asked += 1;
    const mine = asked;
    const query = new URLSearchParams();
    for (const [name, value] of new FormData(stack.form)) {
      // The place may be a home: it stays out of the address.
      if (
        typeof value === 'string' &&
        !['csrf_token', 'place', 'place_pick'].includes(name)
      ) {
        query.append(name, value);
      }
    }
    try {
      const response = await fetch(`${levels.dataset.formLevels}?${query}`, {
        credentials: 'same-origin',
      });
      if (response.ok && mine === asked) {
        levels.innerHTML = await response.text();
      }
    } catch {
      // Offline for a moment: the old ones stay.
    }
  });
  edit?.addEventListener('click', () => {
    own = true;
    show();
    addon?.select();
  });
  show();
};

// The chip helper: an amount (chips, or euros on a cash night) into chips
// of each value. Same split as poker_tour.chips_for().
const CHIPS = [25, 100, 500, 1000];

export const chipsFor = (
  amount: number,
  black = true,
): Array<[number, number]> => {
  // The club's way (poker_tour.chips_for): 8 red 25s, 8 blue 100s, one
  // black 1000 in a tournament (not on a cash night), the rest in green 500s.
  const total = Math.max(0, Math.floor(amount / 25) * 25);
  if (!total) return [];
  let small = Math.min(8, Math.floor(total / 25));
  let rest = total - 25 * small;
  let hundreds = Math.min(8, Math.floor(rest / 100));
  rest -= 100 * hundreds;
  const thousands = black ? Math.min(1, Math.floor(rest / 1000)) : 0;
  rest -= 1000 * thousands;
  const fives = Math.floor(rest / 500);
  rest -= 500 * fives;
  hundreds += Math.floor(rest / 100);
  rest -= 100 * Math.floor(rest / 100);
  small += Math.floor(rest / 25);
  const count = new Map<number, number>([
    [25, small],
    [100, hundreds],
    [500, fives],
    [1000, thousands],
  ]);
  return CHIPS.filter((chip) => count.get(chip)).map((chip) => [
    chip,
    count.get(chip) || 0,
  ]);
};

const initChips = (root: HTMLElement): void => {
  const help = root.querySelector<HTMLElement>('[data-chips-help]');
  const input = help?.querySelector<HTMLInputElement>('[data-chips-amount]');
  const out = help?.querySelector<HTMLElement>('[data-chips-out]');
  if (!help || !input || !out) return;
  const scale = Number(help.dataset.scale || 1);
  input.addEventListener('input', () => {
    const amount = Number(input.value.replace(',', '.')) * scale;
    out.replaceChildren(
      ...chipsFor(Number.isFinite(amount) ? amount : 0, scale === 1).map(
        ([chip, n]) => {
          const span = document.createElement('span');
          span.className = `poker-pile-chip chip-${chip}`;
          const b = document.createElement('b');
          b.textContent = String(n);
          span.append(b, ` × ${chip}`);
          return span;
        },
      ),
    );
  });
};

// The big clock: full screen on a tap, and the screen stays on.
const initBig = (root: HTMLElement): void => {
  const button = root.querySelector<HTMLElement>('[data-poker-fullscreen]');
  button?.addEventListener('click', () => {
    if (document.fullscreenElement) void document.exitFullscreen();
    else void root.requestFullscreen?.();
  });
  const keepAwake = async (): Promise<void> => {
    try {
      await navigator.wakeLock?.request('screen');
    } catch {
      // Not allowed now (battery saver, hidden tab): the screen may sleep.
    }
  };
  void keepAwake();
  document.addEventListener(
    'visibilitychange',
    () => {
      if (!document.hidden) void keepAwake();
    },
    {signal: pageSignal()},
  );
};
