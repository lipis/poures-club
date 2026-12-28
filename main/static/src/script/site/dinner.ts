// The table of a bet (bit/bet_table.html) for whoever is at it, or may come: what the others
// change shows up by itself, and what they tap themselves shows at once.
//
// Every button and form in there says how things should be, not what to add, so a tap that
// has to be sent again, because the signal at a table may be bad, changes nothing twice.
import {all} from '../common/dom';
import {every, later, pageSignal} from '../common/page';
import {initPolaroid} from './bets';
import {calm} from './my-runs';

const LOOK_MS = 5000;
const AGAIN_MS = 3000; // after a tap that found no signal
const SETTLE_MS = 600; // the taps on one plus or minus go together

type Tap = {url: string; body: FormData; closes?: Element | null};

const CODE = '#bet-order';

// The notification at the start of the dinner opens the code for the waiter, once.
const openCode = (): void => {
  const code = document.querySelector(CODE);
  if (location.hash !== CODE || !(code instanceof HTMLDialogElement)) return;
  if (!code.open) code.showModal();
  history.replaceState(history.state, '', location.pathname + location.search);
};

// A button that is one of a few: whether it's the one. With data-other a second tap takes the
// first one back, and what it says from then on is the opposite.
const flip = (button: HTMLButtonElement, on: boolean): void => {
  if (button.getAttribute('aria-pressed') === String(on)) return;
  button.setAttribute('aria-pressed', String(on));
  const {name} = button;
  if (button.dataset.other) {
    button.name = button.dataset.other;
    button.dataset.other = name;
  }
};

const press = (form: HTMLFormElement, button: HTMLButtonElement): void => {
  if (!button.hasAttribute('aria-pressed')) return;
  const isOn = button.getAttribute('aria-pressed') === 'true';
  if (!form.hasAttribute('data-many')) {
    for (const other of all<HTMLButtonElement>('[aria-pressed]', form)) {
      if (other !== button) flip(other, false);
    }
  }
  flip(button, !(isOn && button.dataset.other));
};

const seats = (table: HTMLElement): HTMLElement[] => all('[data-seat]', table);

const follow = (table: HTMLElement): void => {
  const signal = pageSignal();
  const picked = new Map<string, Tap>(); // of a plus or a minus, still settling
  const taps: Tap[] = []; // on their way, the oldest first
  let settling = 0;
  let sending = false;
  let looking = false;

  const typing = (): boolean =>
    all<HTMLInputElement>('input:not([type=hidden])', table).some(
      (el) => el === document.activeElement || el.value !== el.defaultValue,
    );
  const inUse = (): boolean =>
    sending || picked.size > 0 || taps.length > 0 || typing();

  const show = (html: string): void => {
    // What they opened or closed themselves, and with data-stay also what is open anyway: it
    // doesn't close on somebody who isn't done with it. The rest is as the server has it now.
    const moved = all<HTMLDetailsElement>('details[id]', table).filter(
      (el) =>
        el.open !== el.hasAttribute('data-open') ||
        (el.open && el.hasAttribute('data-stay')),
    );
    const seated = seats(table).map((seat) => seat.dataset.seat);
    const here = document.activeElement?.closest<HTMLElement>('[data-by]');
    const line = here?.closest<HTMLElement>('[data-pick]');
    const place = line && all('[data-pick]', table).indexOf(line);
    const hadBill = table.querySelector('.bet-receipt');
    table.innerHTML = html;
    for (const {id, open} of moved) {
      document.getElementById(id)?.toggleAttribute('open', open);
    }
    if (here && typeof place === 'number') {
      all('[data-pick]', table)
        [place]?.querySelector<HTMLElement>(`[data-by="${here.dataset.by}"]`)
        ?.focus({preventScroll: true});
    }
    if (!hadBill && !calm()) {
      table.querySelector('.bet-receipt')?.classList.add('is-new');
    }
    for (const seat of calm() ? [] : seats(table)) {
      seat.classList.toggle('is-new', !seated.includes(seat.dataset.seat));
    }
    // The Polaroid says what is still missing, or somebody just added its picture.
    const old = document.querySelector('.polaroid.is-big');
    const now = table.querySelector<HTMLTemplateElement>('[data-polaroid]');
    const polaroid = now?.content.firstElementChild;
    if (old && polaroid && !old.isEqualNode(polaroid)) {
      old.replaceWith(polaroid);
      initPolaroid();
    }
  };

  const look = async (): Promise<void> => {
    if (looking || document.hidden || inUse()) return;
    looking = true;
    const step = table.querySelector<HTMLElement>('[data-step]')?.dataset.step;
    try {
      const response = await fetch(`${table.dataset.table}?step=${step}`, {
        signal,
      });
      // A redirect is the sign-in page: not something to put in here.
      if (response.status === 200 && !response.redirected) {
        const html = await response.text();
        if (!inUse()) show(html);
      }
    } catch {
      // No signal, or the page was left: the next look brings it.
    }
    looking = false;
  };

  const post = ({url, body}: Tap): Promise<Response> =>
    fetch(url, {
      method: 'POST',
      body,
      headers: {'X-Table': '1'},
      keepalive: true,
    });

  const send = async (): Promise<void> => {
    if (sending) return;
    sending = true;
    let html = '';
    while (taps.length) {
      const response = await post(taps[0]).catch(() => null);
      if (!response || response.status >= 500) {
        await new Promise((done) => setTimeout(done, AGAIN_MS));
        continue;
      }
      // They are signed out, or the table isn't there any more.
      if (!response.ok || response.redirected) {
        if (!signal.aborted) location.reload();
        return;
      }
      html = await response.text().catch(() => '');
      taps.shift()?.closes?.removeAttribute('open');
    }
    sending = false;
    if (html && !signal.aborted && !inUse()) show(html);
  };

  const settle = (): void => {
    window.clearTimeout(settling);
    taps.push(...picked.values());
    picked.clear();
    void send();
  };

  // Whoever leaves right after a tap has still tapped.
  const leave = (): void => {
    const waiting = sending ? taps.slice(1) : [];
    waiting.push(...picked.values());
    picked.clear();
    for (const tap of waiting) void post(tap).catch(() => null);
  };

  // One more or one less, right there; the last number is the one that goes.
  const pick = (form: HTMLFormElement, button: HTMLButtonElement): void => {
    const line = button.closest<HTMLElement>('[data-pick]');
    const count = line?.querySelector('output');
    if (!line || !count) return;
    const body = new FormData(form);
    body.set('put', button.value);
    picked.set(`${body.get('who')} ${line.dataset.pick}`, {
      url: form.action,
      body,
    });
    const many = Number.parseInt(button.value, 10);
    count.textContent = String(many);
    line.classList.toggle('is-on', many > 0);
    for (const other of all<HTMLButtonElement>('[data-by]', line)) {
      const next = many + Number(other.dataset.by);
      other.value = `${next} ${line.dataset.pick}`;
      other.disabled = next < 0 || next > Number(line.dataset.most);
    }
    window.clearTimeout(settling);
    settling = later(settle, SETTLE_MS);
  };

  table.addEventListener(
    'submit',
    (event) => {
      const {target: form, submitter} = event;
      if (!(form instanceof HTMLFormElement)) return;
      event.preventDefault();
      const button = submitter instanceof HTMLButtonElement ? submitter : null;
      if (button?.dataset.by) {
        pick(form, button);
        return;
      }
      const body = new FormData(form);
      if (button?.name) body.set(button.name, button.value);
      taps.push({
        url: form.action,
        body,
        closes: form.hasAttribute('data-closes')
          ? form.closest('details')
          : null,
      });
      if (button) press(form, button);
      // What they typed is on its way: the answer may take its place.
      for (const el of all<HTMLInputElement>('input', form)) {
        el.defaultValue = el.value;
        el.blur();
      }
      settle();
    },
    {signal},
  );

  openCode();
  window.addEventListener('hashchange', openCode, {signal});
  every(() => void look(), LOOK_MS);
  document.addEventListener('visibilitychange', () => void look(), {signal});
  window.addEventListener('pagehide', leave, {signal});
  signal.addEventListener('abort', leave);
};

export const initDinner = (): void =>
  all('[data-table]').forEach((table) => {
    follow(table);
  });
