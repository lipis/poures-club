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

  every(() => void refresh(), 4000);
  document.addEventListener('visibilitychange', () => void refresh(), {signal});
};
