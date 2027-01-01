// Poker nights (control/poker.py): the live part of a night on every phone.
//
// The phones ask /poker/<ref>/live/?step=N every few seconds; the server says
// 204 while nothing changed, or sends the live part again, which is swapped
// in. Every tap posts its form with fetch and gets the live part back, so the
// page never reloads. With no signal the page says so, and sends the tap again
// by itself. Without scripts the forms still post and come back.
import {all} from '../common/dom';
import {refresh} from '../common/nav';
import {every, later, pageSignal} from '../common/page';
import {showClock} from './clock24';
import {celebrate, showDeal} from './deal-show';
import {initGus, showGus} from './gus';
import {seeBag} from './night-left';
import {isPokerFull} from './poker-full';

export const initPoker = (): void => {
  const root = document.querySelector<HTMLElement>('[data-poker]');
  if (!root) return;
  const live = root.querySelector<HTMLElement>('[data-poker-live]');
  if (!live) return;
  const EVERY = 3000;
  const HURRY = 1200; // while a hand against Gus is on the table
  const PRESS = 1500; // the longest that a finger is taken to be on its way to a tap
  const PATIENCE = 8000; // for one answer
  const TAP_PATIENCE = 15000;
  const AGAIN = 2000; // before a lost tap is sent again
  const GIVE_UP = 60000; // on a lost tap
  const STAYS = 15000; // the news that it never went, once there is signal
  const HEADER = 72; // pixels at the top that the page's own header takes
  const SURE = 1000; // ms that two clocks may differ
  const LOADS = 2; // seconds before the announcer, for his video
  const MISSED = 30; // and after him: too late to begin with him
  let step = root.dataset.step || '0';
  let ahead = 0; // ms, the clock of the server of that of this device
  let polling = false;
  let waiting = 0; // taps on their way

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
  live.addEventListener('input', (event: Event) => {
    // A box that is ticked waits for nobody: swap() leaves it as it is.
    const {type} = event.target as HTMLInputElement;
    if (type === 'checkbox' || type === 'radio') return;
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
    showLeaves(input);
  });

  // The button to leave says with how much, as the server writes it
  // (money() in control/poker.py). The 0 in the box goes with the first digit.
  const showLeaves = (input: HTMLInputElement): void => {
    const text = input.form?.querySelector('[data-poker-leaves]');
    if (!text) return;
    const euros = input.valueAsNumber;
    const amount = Number.isNaN(euros)
      ? '…'
      : euros.toLocaleString(document.documentElement.lang, {
          minimumFractionDigits: euros % 1 ? 2 : 0,
          useGrouping: false,
        });
    text.textContent = `${amount}\u00a0€`;
  };
  const leaveBox = (event: Event): HTMLInputElement | null =>
    (event.target as Element).closest<HTMLInputElement>('[data-poker-leave]');
  live.addEventListener('input', (event: Event) => {
    const input = leaveBox(event);
    if (input) showLeaves(input);
  });
  live.addEventListener('focusin', (event: FocusEvent) =>
    leaveBox(event)?.select(),
  );

  // A deal: what is left goes in the one box nobody typed in, and follows the
  // others. With two players, each one's box follows the other's.
  const cents = (text: string): number =>
    Math.round(Number(text.trim().replace(',', '.')) * 100);
  live.addEventListener('input', (event: Event) => {
    const input = event.target;
    if (!(input instanceof HTMLInputElement)) return;
    const form = input.closest<HTMLElement>('[data-poker-deal]');
    if (!form) return;
    const boxes = [
      ...form.querySelectorAll<HTMLInputElement>('[name^="deal-"]'),
    ];
    // An emptied box is free again, but not for as long as it's typed in.
    for (const box of boxes) {
      if (box === input) box.dataset.typed = '';
      else if (!box.value || boxes.length === 2) delete box.dataset.typed;
    }
    const free = boxes.filter((box) => box.dataset.typed === undefined);
    if (free.length !== 1) return;
    const others = boxes.filter((box) => box !== free[0]);
    const rest = others.reduce(
      (sum, box) => sum - cents(box.value),
      Number(form.dataset.pokerDeal),
    );
    const ready = others.every((box) => box.value.trim()) && rest >= 0; // not NaN
    const text = (rest / 100).toFixed(rest % 100 ? 2 : 0);
    const comma = others.some((box) => box.value.includes(','));
    free[0].value = !ready ? '' : comma ? text.replace('.', ',') : text;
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
  // What Enter can pick: the members that show, then "guest".
  const picks = (form: HTMLElement): HTMLElement[] =>
    ['[data-add-member]', '[data-add-guest]'].flatMap((which) =>
      [...form.querySelectorAll<HTMLElement>(which)].filter(
        (el) => el.offsetParent,
      ),
    );
  live.addEventListener('input', (event: Event) => {
    const input = event.target;
    if (!(input instanceof HTMLInputElement) || input.dataset.more === '') {
      return;
    }
    const form = input.closest<HTMLElement>('[data-poker-add]');
    if (!form) return;
    const typed = plain(input.value);
    form.classList.toggle('is-typed', Boolean(typed));
    for (const el of form.querySelectorAll<HTMLElement>('[data-add-member]')) {
      // The start of any of their names.
      const names = ` ${plain(el.dataset.addMember || '')}`;
      el.hidden = !names.includes(` ${typed}`);
    }
    mark(form, typed ? picks(form)[0] : undefined);
  });
  live.addEventListener('keydown', (event: KeyboardEvent) => {
    const input = event.target;
    if (!(input instanceof HTMLInputElement) || event.isComposing) return;
    if (input.dataset.more === '') {
      if (event.key !== 'Enter') return;
      event.preventDefault(); // the "+3" is no name to send
      input.click();
      return;
    }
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
  // the night's status and its host: when it starts, closes, opens again or
  // changes hands, the whole page is asked for once more, in place. Not while
  // the QR code or a player's buttons are open: the next round tries again.
  //
  // A new demo takes the old one's place at the same address: that is another
  // page, from its top, and a player's open buttons go with the old one. The
  // big clock has nothing around it, so it stays (a new page would take it off
  // full screen), unless the new demo is a cash game, which has no clock.
  const catchUp = (): boolean => {
    const now = live.querySelector<HTMLElement>('[data-poker-step]')?.dataset;
    if (!now || document.querySelector('dialog[open]')) return false;
    if (waiting) return false; // the next page would drop them
    const another = now.pokerMade !== root.dataset.made;
    if (another) {
      if (live.querySelector('.poker-big-clock')) return false;
    } else {
      const was = root.dataset.status;
      if (!now.pokerStatus || !was || now.pokerStatus === was) return false;
      if (document.querySelector('.poker-row-act[open]')) return false;
    }
    // An invitation with its answer is another page as well.
    void refresh(another || root.classList.contains('invite'));
    return true;
  };

  // On the bubble: another face of who is still in, at random, never the same
  // twice in a row. The CSS fades them. With reduced motion one face stays.
  const still = window.matchMedia('(prefers-reduced-motion: reduce)');
  const showFace = (): void => {
    const faces = [
      ...live.querySelectorAll<HTMLElement>('[data-bubble-faces] > *'),
    ];
    const last = faces.find((face) => face.classList.contains('is-on'));
    if (last && still.matches) return;
    const others = faces.filter((face) => face !== last);
    if (!others.length) return;
    last?.classList.remove('is-on');
    others[Math.floor(Math.random() * others.length)].classList.add('is-on');
  };
  every(showFace, 3200);
  showFace();

  // Keep open what was open (a player's buttons), except the one just tapped
  // in: done for that player, it folds away (Lipis, 2026-12-20). A box stays
  // as it was tapped too: the rules of the house that are open on a phone,
  // and what whoever lives there says of it but hasn't saved yet. So does an amount
  // to leave with, or it would be 0 again while they count. Whoever has come
  // in since then walks into the house (macro/poker_home.html).
  const inside = (): HTMLElement[] => [
    ...live.querySelectorAll<HTMLElement>('[data-home-face]'),
  ];
  const swap = (html: string, done = ''): void => {
    const were = new Set(inside().map((face) => face.dataset.homeFace));
    const open = [...live.querySelectorAll('details[open][id]')]
      .map((el) => el.id)
      .filter((id) => id !== done);
    const boxes = [
      ...live.querySelectorAll<HTMLInputElement>(
        ':is([type="checkbox"], [type="radio"])[id]',
      ),
    ].filter((box) => box.checked !== box.defaultChecked);
    const leaving = [
      ...live.querySelectorAll<HTMLInputElement>('[data-poker-leave]'),
    ].filter((box) => {
      const row = box.closest('details');
      const stays = !row || (row.open && row.id !== done);
      return stays && box.value !== box.defaultValue;
    });
    live.innerHTML = html;
    live.dataset.swapped = '';
    for (const face of inside()) {
      face.classList.toggle('is-new', !were.has(face.dataset.homeFace));
    }
    for (const id of open) {
      const el = document.getElementById(id);
      if (el instanceof HTMLDetailsElement) el.open = true;
    }
    for (const {id, checked} of boxes) {
      const box = document.getElementById(id);
      if (box instanceof HTMLInputElement) box.checked = checked;
    }
    for (const {id, value, defaultValue} of leaving) {
      const box = document.getElementById(id);
      // Not for whoever is the last one by now: theirs is the pot.
      if (
        !(box instanceof HTMLInputElement) ||
        box.defaultValue !== defaultValue
      )
        continue;
      box.value = value;
      showLeaves(box);
    }
    const mark = live.querySelector<HTMLElement>('[data-poker-step]');
    if (mark) step = mark.dataset.pokerStep || '';
    shownAt = Date.now();
    tick();
    count();
    showFace();
    showGus(live);
    seeBag(live, root.dataset.made || '');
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

  // The champagne at the edge of the felt (poker/night_glasses.html) waits for the change of
  // the year.
  const pop = (): void => {
    const bar = live.querySelector<HTMLElement>('[data-pops-at]:not(.is-open)');
    if (bar && Date.now() + ahead >= Number(bar.dataset.popsAt))
      bar.classList.add('is-open', 'is-popping');
  };

  // A tournament's clock counts down here between answers; the server
  // keeps the real one. Past the end of a level, ask at once.
  let shownAt = Date.now();
  let asked = false;
  const tick = (): void => {
    tickTimer();
    pop();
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

  // One question to the server. A phone that is losing the signal can leave
  // one hanging for minutes, so it is dropped after a while.
  const ask = async (
    url: string,
    body?: FormData,
  ): Promise<{status: number; html: string}> => {
    const stop = new AbortController();
    const sent = Date.now();
    const timer = window.setTimeout(
      () => stop.abort(),
      body ? TAP_PATIENCE : PATIENCE,
    );
    try {
      const response = await fetch(url, {
        method: body ? 'POST' : 'GET',
        body,
        headers: {'X-Poker': '3'}, // it knows a countdown, and came with the looks of one table
        credentials: 'same-origin',
        signal: stop.signal,
      });
      // A device can have any time at all. It has the right one when the answer was written
      // between the question and now.
      const date = Date.parse(response.headers.get('Date') || '');
      const got = Date.now();
      if (date)
        ahead =
          date + 1000 > sent - SURE && date < got + SURE
            ? 0
            : date + 500 - (sent + got) / 2;
      const html = response.status === 200 ? await response.text() : '';
      return {status: response.status, html};
    } catch {
      return {status: 0, html: ''}; // no signal
    } finally {
      window.clearTimeout(timer);
    }
  };

  // The line that says there is no signal: 'view' (what shows may be old),
  // 'tap' (one is being sent again), 'failed' (it never got there), '' (all is
  // well).
  const lost = root.querySelector<HTMLElement>('[data-poker-lost]');
  let lostNow = '';
  const showLost = (what: string): void => {
    lostNow = what;
    if (!lost) return;
    for (const line of lost.querySelectorAll<HTMLElement>('[data-lost]')) {
      line.hidden = line.dataset.lost !== what;
    }
    lost.hidden = !what;
  };

  // Between a finger going down and coming up nothing is swapped in, or the button
  // under it would be gone before its tap counts. When a menu opens instead, nothing
  // says that it came up, so a long press is over by itself.
  let pressedAt = -PRESS;
  const pressed = (): boolean => performance.now() - pressedAt < PRESS;
  live.addEventListener('pointerdown', () => {
    pressedAt = performance.now();
  });
  for (const lifted of ['pointerup', 'pointercancel']) {
    document.addEventListener(
      lifted,
      () => later(() => (pressedAt = -PRESS), 100), // its click comes right after
      {signal: pageSignal()},
    );
  }

  let misses = 0; // questions in a row with no answer
  let taps = 0; // how many were ever sent
  const poll = async (): Promise<void> => {
    // Not under an open question either: its button would be gone. The QR
    // codes can stay open while people sit down.
    const asking = document.querySelector(
      'dialog[open]:not(#poker-qr, #big-tv)',
    );
    if (polling || waiting || asking || document.hidden || typing()) return;
    if (isPokerFull()) return; // the next page would take the whole screen away
    if (catchUp()) return;
    polling = true;
    const before = taps;
    const url = root.dataset.live || '';
    const join = url.includes('?') ? '&' : '?';
    const {status, html} = await ask(`${url}${join}step=${step}`);
    polling = false;
    // A tap went out in the meantime: its answer is the newer one.
    if (taps !== before || pressed()) return;
    if (!status || status >= 500) {
      misses += 1;
      if (misses > 1) showLost('view');
      return;
    }
    misses = 0;
    // Off the list since then, or the night is gone: so is its page.
    if (status === 403 || status === 404) {
      location.reload();
      return;
    }
    // A tap that never went stays said for a while, or nobody would know.
    if (lostNow !== 'failed') showLost('');
    else later(() => lostNow === 'failed' && showLost(''), STAYS);
    if (status === 200) swap(html);
  };

  // A tap that doesn't get through is sent again by itself until it does. It
  // may have got there with only its answer lost, so it says that it's the
  // same one again, and the server never counts it twice (poker.tapped()).
  const left = pageSignal();
  const send = async (url: string, data: FormData): Promise<string | null> => {
    const until = Date.now() + GIVE_UP;
    while (!left.aborted) {
      const {status, html} = await ask(url, data);
      if (left.aborted) return null;
      if (status === 200) {
        misses = 0;
        showLost('');
        return html;
      }
      if (status && status < 500) {
        location.reload(); // signed out, or the night is gone
        return null;
      }
      if (Date.now() > until) {
        showLost('failed');
        return null;
      }
      showLost('tap');
      data.set('again', '1');
      await new Promise<void>((resolve) => later(resolve, AGAIN));
    }
    return null;
  };

  // One tap at a time, in the order they were made.
  let queue: Promise<void> = Promise.resolve();
  const tap = (form: HTMLFormElement, by?: HTMLElement | null): void => {
    editedAt = 0;
    const data = new FormData(form, by);
    const done = form.closest('details')?.id || '';
    const keyboard =
      form.hasAttribute('data-poker-add') &&
      document.activeElement?.id === 'poker-add-name';
    const buttons = [...form.querySelectorAll('button')].filter(
      (button) => !button.disabled,
    );
    for (const button of buttons) button.disabled = true;
    taps += 1;
    waiting += 1;
    queue = queue.then(async () => {
      const html = await send(form.action, data);
      waiting -= 1;
      if (html !== null) {
        swap(html, done);
        // Ready for the next name; a tap on a phone doesn't open the keyboard.
        if (keyboard) document.getElementById('poker-add-name')?.focus();
      }
      for (const button of buttons) button.disabled = false;
    });
  };

  // The big start of a special night (deal-show.ts), with whoever plays as they are at this
  // moment. The night begins in the middle of it, and until then one tap stops it all. The
  // screens in the room hear of the announcer apart from it: nothing waits for their answer.
  // late: it should have begun so many seconds ago.
  const deal = async (
    form: HTMLFormElement | null,
    late = 0,
  ): Promise<void> => {
    const box = root.querySelector<HTMLDialogElement>('[data-deal]');
    if (!box) {
      if (form) tap(form);
      return;
    }
    for (const part of all<HTMLTemplateElement>('[data-deal-part]', live)) {
      box
        .querySelector(`[data-deal-${part.dataset.dealPart}]`)
        ?.replaceChildren(part.content.cloneNode(true));
    }
    await showDeal(
      box,
      form && {
        curtain: (gone) => {
          const data = new FormData(form);
          data.set('do', 'curtain');
          data.set('gone', gone === null ? '' : gone.toFixed(2));
          void ask(form.action, data);
        },
        begin: () => tap(form),
        hold: () => {
          const stop = live.querySelector<HTMLFormElement>('[data-poker-hold]');
          if (stop) tap(stop);
        },
      },
      late,
    );
    if (form) {
      // The felt first, and right under it the buy-in of whoever pressed the button.
      const top = live.getBoundingClientRect().top + window.scrollY - HEADER;
      window.scrollTo({top, behavior: 'instant'});
    }
    catchUp();
  };

  // The countdown after the big button (poker/night_count.html): the same on every page of the
  // night, by the clock of the server. At zero the announcer comes on, from the device that it
  // was started on. One that wakes up a little later finds him in the middle of it.
  let played = '';
  let isAwake = false;
  const counting = (): HTMLElement | null =>
    live.querySelector<HTMLElement>('[data-show-at]');
  const count = (): void => {
    const box = counting();
    if (!box) return;
    const {showAt = ''} = box.dataset;
    const left = (Number(showAt) - Date.now() - ahead) / 1000;
    for (const face of all('.clock24', box)) showClock(face, Math.ceil(left));
    box.classList.toggle('is-zero', left <= 0);
    if (!box.hasAttribute('data-mine') || document.hidden) return;
    if (!isAwake) stayAwake();
    isAwake = true;
    const form = box.querySelector<HTMLFormElement>('[data-poker-begin]');
    if (!form || left > LOADS || played === showAt) return;
    played = showAt;
    if (-left < MISSED) void deal(form, Math.max(0, -left));
  };
  count();
  every(count, 200);

  live.addEventListener('submit', (event: SubmitEvent) => {
    const target = event.target as Element | null;
    const form = target?.closest<HTMLFormElement>('[data-poker-form]');
    if (!form) return;
    event.preventDefault();
    tap(form, event.submitter);
  });
  live.addEventListener('click', (event: MouseEvent) => {
    if ((event.target as Element | null)?.closest('[data-deal-try]'))
      void deal(null);
  });

  every(poll, EVERY);
  every(() => {
    if (live.querySelector('[data-gus="thinking"]')) void poll();
  }, HURRY);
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
        const {text, copyText} = button.dataset;
        await navigator.clipboard.writeText(
          text && copyText !== undefined ? `${text} ${link}` : link,
        );
        button.textContent = button.dataset.done || '';
      } catch {
        // Cancelled, or no clipboard: the link is in the box next to it.
      }
    });
  }

  initGus(live);
  seeBag(live, root.dataset.made || '');
  celebrate(root);
  if (root.hasAttribute('data-poker-big')) initBig(root);
};

// The names they play with online (/clubs/poker/): a tap copies one, to look for
// it on the site.
export const initPokerNames = (): void => {
  for (const button of document.querySelectorAll<HTMLElement>(
    '[data-copy-name]',
  )) {
    const name = button.dataset.copyName || '';
    const label = button.querySelector('.poker-name-online');
    const say = (copied: boolean): void => {
      if (label) label.textContent = copied ? button.dataset.done || '' : name;
      button.classList.toggle('is-copied', copied);
    };
    button.addEventListener('click', async () => {
      try {
        await navigator.clipboard.writeText(name);
      } catch {
        return; // no clipboard here: the name is there to read
      }
      say(true);
      later(() => say(false), 1500);
    });
  }
};

// The set-up form: every choice is a tap, and what hangs on it follows.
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
    // The box has Greek time in it, shown as it is. The small hours say so, as
    // the server does (poker_store.clock_text()).
    const typed =
      when.value &&
      new Date(when.value)
        .toLocaleString(document.documentElement.lang, {
          weekday: 'long',
          day: 'numeric',
          month: 'long',
          hour: '2-digit',
          minute: '2-digit',
          hour12: false,
        })
        .replace(/0[0-5][:.]\d\d$/, (time) =>
          (day.dataset.late || '{time}')
            .replace('{time}', time)
            .replaceAll(' ', '\u00a0'),
        );
    day.textContent = picked?.dataset.text || typed;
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
  // Elsewhere: straight to typing where.
  document
    .querySelector('[name="where"][value="other"]')
    ?.addEventListener('change', () => {
      document.querySelector<HTMLInputElement>('[name="place"]')?.focus();
    });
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
  // The stack picked brings its add-on.
  const addon = document.querySelector<HTMLElement>('[data-addon-text]');
  const stacks = [
    ...document.querySelectorAll<HTMLInputElement>('[name="stack"]'),
  ];
  const showAddon = (): void => {
    const picked = stacks.find((pick) => pick.checked);
    if (addon && picked) addon.textContent = picked.dataset.addon || '';
  };
  for (const pick of stacks) pick.addEventListener('change', showAddon);
  showAddon();
  // The levels and the length under the form follow what is picked.
  const levels = document.querySelector<HTMLElement>('[data-form-levels]');
  const form = levels?.closest('form');
  if (!levels || !form) return;
  let asked = 0;
  form.addEventListener('change', async () => {
    asked += 1;
    const mine = asked;
    // Only what they are made of: the rest, the place too, stays out of the
    // address.
    const query = new URLSearchParams();
    const values = new FormData(form);
    for (const name of ['kind', 'stack', 'minutes', 'levels']) {
      query.set(name, String(values.get(name)));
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
};

// The big clock: full screen on a tap, and the screen stays on.
const initBig = (root: HTMLElement): void => {
  root.addEventListener('click', (event: MouseEvent) => {
    const target = event.target as Element | null;
    if (!target?.closest('[data-poker-fullscreen]')) return;
    if (document.fullscreenElement) void document.exitFullscreen();
    else void root.requestFullscreen?.();
  });
  stayAwake();
};

/** The screen doesn't go to sleep on this page. */
const stayAwake = (): void => {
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
