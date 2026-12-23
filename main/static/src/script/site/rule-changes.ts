// Ideas for changing the poker rules (control/rule_change.py): while the page
// is open, votes and comments of the others show up by themselves. The page
// asks every few seconds; the server says 204 while nothing changed.
import htmx from 'htmx.org';
import {every, pageSignal} from '../common/page';

export const initRuleChanges = (): void => {
  const list = document.querySelector<HTMLElement>('[data-rule-changes]');
  if (!list) return;
  const signal = pageSignal();
  let busy = false;

  // Someone is writing, or a tap of theirs is on its way: leave it alone.
  const inUse = (): boolean =>
    Boolean(list.querySelector('.htmx-request, .rc-edit[open] textarea')) ||
    [...list.querySelectorAll('textarea')].some(
      (el) => el === document.activeElement || el.value !== el.defaultValue,
    );

  const refresh = async (): Promise<void> => {
    if (busy || document.hidden || inUse()) return;
    busy = true;
    try {
      const step =
        list.querySelector<HTMLElement>('[data-step]')?.dataset.step || '';
      const response = await fetch(
        `${list.dataset.ruleChanges}?step=${encodeURIComponent(step)}`,
        {signal},
      );
      if (response.status !== 200) return;
      const html = await response.text();
      if (inUse()) return;
      const open = [...list.querySelectorAll('details[open][id]')].map(
        (el) => el.id,
      );
      list.innerHTML = html;
      for (const id of open) {
        document.getElementById(id)?.setAttribute('open', '');
      }
      htmx.process(list);
    } catch {
      // Offline, or the page was left: the next round tries again.
    } finally {
      busy = false;
    }
  };

  // A vote turns at the tap instead of when the server answers. The step is
  // emptied, so if the vote never made it the next round brings the true state.
  const press = (button: HTMLElement, on: boolean): void => {
    if ((button.getAttribute('aria-pressed') === 'true') === on) return;
    button.setAttribute('aria-pressed', String(on));
    const icon = button.querySelector('.bi');
    for (const name of ['bi-hand-thumbs-up', 'bi-hand-thumbs-down']) {
      if (icon?.classList.contains(on ? name : `${name}-fill`)) {
        icon.classList.replace(
          on ? name : `${name}-fill`,
          on ? `${name}-fill` : name,
        );
      }
    }
    const count = button.querySelector('b');
    if (count)
      count.textContent = String(Number(count.textContent) + (on ? 1 : -1));
  };
  list.addEventListener(
    'submit',
    (event) => {
      const {submitter, target} = event;
      if (!submitter?.matches('.rc-vote') || !(target instanceof Element))
        return;
      const on = submitter.getAttribute('aria-pressed') !== 'true';
      for (const button of target.querySelectorAll<HTMLElement>('.rc-vote')) {
        press(button, on && button === submitter);
      }
      const mark = list.querySelector<HTMLElement>('[data-step]');
      if (mark) mark.dataset.step = '';
    },
    {signal},
  );

  // Enter sends a comment, there is no button. A new line rather than the key,
  // which phone keyboards don't always name.
  list.addEventListener(
    'beforeinput',
    (event) => {
      const {target, inputType} = event;
      if (!(target instanceof HTMLTextAreaElement)) return;
      if (inputType !== 'insertLineBreak' && inputType !== 'insertParagraph') {
        return;
      }
      const form = target.closest<HTMLFormElement>('.rc-comment');
      if (!form) return;
      event.preventDefault();
      if (!target.value.trim() || form.classList.contains('htmx-request'))
        return;
      form.requestSubmit();
    },
    {signal},
  );

  every(() => void refresh(), 4000);
  document.addEventListener('visibilitychange', () => void refresh(), {signal});
};
