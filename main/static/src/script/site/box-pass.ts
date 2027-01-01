// The pass on /box/ (macro/box_pass.html) follows what they write and tap next to it: the
// name, the flag, and what they do. The photo has a way of its own (photo.ts). The form is
// folded once it has been saved, but not for whoever comes from their own page to change it.
import {all} from '../common/dom';

/** The last word big, as the site writes it (macro/team.html, full_name). */
const writeName = (target: HTMLElement, name: string): void => {
  const words = name.split(/\s+/);
  const last = target.querySelector('b');
  const first = target.querySelector('.staff-first');
  const surname = words.pop() ?? '';
  if (last) last.textContent = surname;
  if (first) first.textContent = words.join(' ');
  const letters = Math.max(...surname.split('-').map((part) => part.length));
  target.style.setProperty('--letters', String(letters || 1));
};

/** What is on: the icon and the text of a button in macro/team.html (pick). */
const picked = (box: HTMLElement, name: string): HTMLElement | null =>
  box.querySelector(`[name="${name}"]:checked + span`);

export const initBoxPass = (): void => {
  const pass = document.querySelector<HTMLElement>('.box-pass');
  if (!pass) return;

  const form = document.querySelector<HTMLDetailsElement>('#profile');
  if (form && window.location.hash === '#profile') form.open = true;

  const name = document.querySelector<HTMLInputElement>('[data-pass="name"]');
  const shown = pass.querySelector<HTMLElement>('[data-pass-name]');
  if (name && shown) {
    name.addEventListener('input', () => {
      writeName(shown, name.value.trim() || name.defaultValue);
    });
  }

  const flags = document.querySelector<HTMLSelectElement>('[data-pass="flag"]');
  const flag = pass.querySelector('[data-pass-flag]');
  flags?.addEventListener('change', () => {
    if (flag)
      flag.className = flag.className.replace(/\bfi-\S+/, `fi-${flags.value}`);
  });

  const work = document.querySelector<HTMLElement>('.box-desk .team-work');
  work?.addEventListener('change', () => {
    const sport = work.querySelector<HTMLInputElement>(
      '[name="sport"]:checked',
    );
    const role = picked(work, `role-${sport?.value}`);
    const texts = [
      ['[data-pass-role]', role],
      ['[data-pass-sport]', picked(work, 'sport')],
    ] as const;
    for (const [where, from] of texts) {
      const target = pass.querySelector(where);
      if (target && from) target.textContent = from.textContent?.trim() ?? '';
    }
    const icon = role?.querySelector('.bi')?.className;
    for (const one of all('[data-pass-icon]', pass)) {
      if (icon) one.className = icon;
    }
  });
};
