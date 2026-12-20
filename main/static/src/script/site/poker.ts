// Poker nights (control/poker.py): the live part of a night on every phone.
//
// The phones ask /poker/<ref>/live/?step=N every few seconds; the server says
// 204 while nothing changed, or sends the live part again, which is swapped
// in. Every tap posts its form with fetch and gets the live part back, so the
// page never reloads. Without scripts the forms still post and come back.
import {every, pageSignal} from '../common/page';

export const initPoker = (): void => {
  const root = document.querySelector<HTMLElement>('[data-poker]');
  if (!root) return;
  const live = root.querySelector<HTMLElement>('[data-poker-live]');
  if (!live) return;
  const EVERY = 3000;
  let step = Number(root.dataset.step || 0);
  let busy = false;

  // Someone is typing an amount or a name: don't pull it from under them.
  const typing = (): boolean => {
    const el = document.activeElement;
    return (
      el instanceof HTMLInputElement &&
      live.contains(el) &&
      el.value !== el.defaultValue
    );
  };

  const swap = (html: string): void => {
    // Keep open what was open (a player's buttons).
    const open = [...live.querySelectorAll('details[open][id]')].map(
      (el) => el.id,
    );
    live.innerHTML = html;
    for (const id of open) {
      const el = document.getElementById(id);
      if (el instanceof HTMLDetailsElement) el.open = true;
    }
    const mark = live.querySelector<HTMLElement>('[data-poker-step]');
    if (mark) step = Number(mark.dataset.pokerStep);
    shownAt = Date.now();
    tick();
  };

  // A tournament's clock counts down here between answers; the server
  // keeps the real one. Past the end of a level, ask at once.
  let shownAt = Date.now();
  let asked = false;
  const tick = (): void => {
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
  setInterval(tick, 1000);
  tick();

  const poll = async (): Promise<void> => {
    if (busy || document.hidden || typing()) return;
    busy = true;
    try {
      const response = await fetch(`${root.dataset.live}?step=${step}`, {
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
    const data = new FormData(form, event.submitter);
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
      swap(await response.text());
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
          await navigator.share({url: link});
          return;
        }
        await navigator.clipboard.writeText(link);
        button.textContent = button.dataset.done || '';
      } catch {
        // Cancelled, or no clipboard: the link is in the box next to it.
      }
    });
  }
};
