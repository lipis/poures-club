// The Bootstrap 3 plugins the site used, without jQuery: the account
// dropdown, the collapsing admin panels, closing alerts and the "Please
// wait" buttons. They keep Bootstrap's markup and classes (.open, .in,
// .collapsing), so the frozen Bootstrap CSS styles them as before.
import {all, on} from './dom';

// Dropdown ---------------------------------------------------------------------
const closeDropdowns = (except?: Element): void => {
  for (const toggle of all('[data-toggle="dropdown"]')) {
    const parent = toggle.parentElement;
    if (!parent || parent === except || !parent.classList.contains('open')) {
      continue;
    }
    parent.classList.remove('open');
    toggle.setAttribute('aria-expanded', 'false');
  }
};

const initDropdown = (): void => {
  document.addEventListener('click', (event) => {
    const target = event.target as Element | null;
    const toggle = target?.closest<HTMLElement>('[data-toggle="dropdown"]');
    if (!toggle) {
      // A click on a form inside a menu keeps it open, like Bootstrap, and so
      // does unfolding a part of it.
      if (!target?.closest('.dropdown form, .dropdown summary')) {
        closeDropdowns();
      }
      return;
    }
    event.preventDefault();
    const parent = toggle.parentElement;
    if (!parent) return;
    closeDropdowns(parent);
    const open = parent.classList.toggle('open');
    toggle.setAttribute('aria-expanded', String(open));
    if (open) toggle.focus();
  });

  document.addEventListener('keydown', (event) => {
    const target = event.target as Element | null;
    const parent = target?.closest('.dropdown.open, .btn-group.open');
    if (!parent) return;
    const toggle = parent.querySelector<HTMLElement>(
      '[data-toggle="dropdown"]',
    );
    if (event.key === 'Escape') {
      closeDropdowns();
      toggle?.focus();
      return;
    }
    if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return;
    event.preventDefault();
    const items = all<HTMLElement>(
      '.dropdown-menu li:not(.disabled) a, .dropdown-menu button',
      parent,
    ).filter((item) => item.offsetParent !== null);
    if (!items.length) return;
    const index = items.indexOf(target as HTMLElement);
    const step = event.key === 'ArrowDown' ? 1 : -1;
    const next =
      index < 0 ? 0 : Math.min(items.length - 1, Math.max(0, index + step));
    items[next].focus();
  });
};

// Collapse ---------------------------------------------------------------------
const TRANSITION_MS = 350;

const setCollapse = (panel: HTMLElement, show: boolean): void => {
  if (panel.classList.contains('collapsing')) return;
  if (show === panel.classList.contains('in')) return;
  const from = show ? 0 : panel.scrollHeight;
  panel.classList.remove('collapse', 'in');
  panel.classList.add('collapsing');
  panel.style.height = `${from}px`;
  panel.getBoundingClientRect(); // Start the transition from there.
  panel.style.height = show ? `${panel.scrollHeight}px` : '0px';
  for (const trigger of all(
    `[data-toggle="collapse"][href="#${panel.id}"], [data-toggle="collapse"][data-target="#${panel.id}"]`,
  )) {
    trigger.classList.toggle('collapsed', !show);
    trigger.setAttribute('aria-expanded', String(show));
  }
  window.setTimeout(() => {
    panel.classList.remove('collapsing');
    panel.classList.add('collapse');
    panel.classList.toggle('in', show);
    panel.style.height = '';
  }, TRANSITION_MS);
};

const initCollapse = (): void => {
  on('click', '[data-toggle="collapse"]', (event, trigger) => {
    event.preventDefault();
    const selector =
      trigger.dataset.target || trigger.getAttribute('href') || '';
    const panel = selector
      ? document.querySelector<HTMLElement>(selector)
      : null;
    if (!panel) return;
    const show = !panel.classList.contains('in');
    // An accordion: opening one panel closes the others in it.
    const group = trigger.dataset.parent
      ? trigger.closest(trigger.dataset.parent)
      : null;
    if (show && group) {
      for (const other of all('.panel > .collapse.in', group)) {
        if (other !== panel) setCollapse(other, false);
      }
    }
    setCollapse(panel, show);
  });
};

// Alerts and buttons -----------------------------------------------------------
const initAlert = (): void => {
  on('click', '[data-dismiss="alert"]', (event, button) => {
    event.preventDefault();
    button.closest('.alert')?.remove();
  });
};

/** Puts a button in its "Please wait" state (data-loading-text). */
export const setLoading = (button: HTMLElement): void => {
  const text = button.dataset.loadingText;
  // Later, so a submit button still submits its form.
  window.setTimeout(() => {
    if (text != null) button.innerHTML = text;
    button.classList.add('disabled');
    button.setAttribute('disabled', 'disabled');
  });
};

export const initBootstrap = (): void => {
  initDropdown();
  initCollapse();
  initAlert();
};
