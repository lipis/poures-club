// One of their Google Contacts, into the form of whoever adds a person
// (control/contact_pick.py). The button opens a sheet with them over the page, and a
// tap on one writes in the form what Google knows. Nothing is saved until they send it.
//
// Google asks for the permission on a page of its own. What was typed waits here for
// them to come back, and then the sheet opens by itself.
import {all} from '../common/dom';
import {visit} from '../common/nav';
import {pageSignal} from '../common/page';
import {finds} from './greeklish';
import {initListSearch} from './list-search';

type Field = HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement;
type Typed = [name: string, value: string, ticked: boolean];

interface Waiting {
  path: string;
  contacts: string; // the button's, and which one it is of those with the same
  at: number;
  typed?: Typed[];
  pick?: string; // the contact they chose already, on another page
}

const WAITING = 'contact-pick';
const SAID_YES = '#from-contacts'; // in the address, straight from Google
const NO_YEAR = '--'; // in front of a birthday that is only a day and a month

// While the page is open: the sheets it has had, so that the next one is there at once,
// what the last pick wrote, to go when they pick somebody else, and whoever has come back
// here until their button is on the page.
let sheets = new Map<string, string>();
let written = new Map<string, string>();
let back: (Waiting & {saidYes: boolean}) | null = null;

const here = (): string => location.pathname + location.search;

const keep = (waiting: Waiting): void => {
  try {
    sessionStorage.setItem(WAITING, JSON.stringify(waiting));
  } catch {
    // Private mode: they type it again.
  }
};

const takeWaiting = (): Waiting | null => {
  try {
    const saved = sessionStorage.getItem(WAITING);
    sessionStorage.removeItem(WAITING);
    return saved && JSON.parse(saved);
  } catch {
    return null;
  }
};

const buttonsOf = (contacts?: string): HTMLButtonElement[] =>
  all<HTMLButtonElement>('[data-contacts]').filter(
    (button) => button.dataset.contacts === contacts,
  );

///////////////////////////////////////////////////////////////////////////////
// The form
///////////////////////////////////////////////////////////////////////////////
/** What it has that can be typed or picked. */
const fieldsOf = (form: HTMLFormElement): Field[] =>
  ([...form.elements] as Field[]).filter(
    ({name, type}) => name && !/^(hidden|submit|button|file)$/.test(type),
  );

const fieldOf = (form: HTMLFormElement, name: string): Field | undefined =>
  fieldsOf(form).find((field) => field.name === name);

const isTick = (field: Field): field is HTMLInputElement =>
  field.type === 'radio' || field.type === 'checkbox';

const isEmpty = (form: HTMLFormElement, name: string): boolean => {
  const field = fieldOf(form, name);
  return !!field && !isTick(field) && !field.value.trim();
};

/** For whatever else on the page follows it. */
const say = (field: Field): void => {
  field.dispatchEvent(new Event('input', {bubbles: true}));
  field.dispatchEvent(new Event('change', {bubbles: true}));
};

/** Writes in a field, whatever it is. False when the form has no place for it. */
const write = (form: HTMLFormElement, name: string, value: string): boolean => {
  const field = fieldsOf(form).find(
    (one) => one.name === name && (!isTick(one) || one.value === value),
  );
  if (!field) return false;
  if (isTick(field)) {
    field.checked = true;
  } else {
    const before = field.value;
    field.value = value;
    if (field.value !== value && field instanceof HTMLSelectElement) {
      field.value = before; // not one of those in the list
      return false;
    }
  }
  const hidden = field.closest<HTMLElement>('[hidden]');
  if (hidden) hidden.hidden = false;
  const shown: HTMLElement = (isTick(field) && field.closest('label')) || field;
  shown.classList.remove('is-from-contacts');
  void shown.offsetWidth; // from its start again, for the second one they try
  shown.classList.add('is-from-contacts');
  say(field);
  return true;
};

/** Takes out what the last pick wrote, unless they changed it. */
const unwrite = (form: HTMLFormElement): void => {
  for (const label of all('.contact-ask-year', form)) label.remove();
  for (const [name, value] of written) {
    const field = fieldOf(form, name);
    if (!field || isTick(field) || field.value !== value) continue;
    if (field instanceof HTMLSelectElement) {
      const first = [...field.options].find((one) => one.defaultSelected);
      field.value = (first || field.options[0]).value;
    } else {
      field.value = '';
    }
    field.classList.remove('is-from-contacts');
    say(field);
  }
  written = new Map();
};

/** Google knows the day and not the year: a small box asks for it. */
const askYear = (
  form: HTMLFormElement,
  name: string,
  day: string,
  question: string,
): void => {
  const field = fieldOf(form, name);
  if (!field) return;
  field.value = '';
  const label = document.createElement('label');
  label.className = 'contact-ask-year';
  const box = document.createElement('input');
  box.className = 'form-control';
  box.inputMode = 'numeric';
  box.maxLength = 4;
  box.autocomplete = 'off';
  label.append(question, box);
  field.after(label);
  box.addEventListener('input', () => {
    if (!/^\d{4}$/.test(box.value)) return;
    field.value = box.value + day.slice(1);
    if (!field.value) return; // 29 February isn't in every year
    write(form, name, field.value);
    written.set(name, field.value);
    label.remove();
    field.focus();
  });
  // They typed all of it instead.
  field.addEventListener('input', () => label.remove(), {once: true});
};

const fill = (button: HTMLButtonElement, row: HTMLElement): void => {
  const {form} = button;
  if (!form) return;
  unwrite(form);
  const fields: Record<string, string> = JSON.parse(row.dataset.fields || '{}');
  for (const [name, value] of Object.entries(fields)) {
    // Whoever is here already keeps all they have.
    if (button.dataset.who && !isEmpty(form, name)) continue;
    if (value.startsWith(NO_YEAR)) {
      const day = row.querySelector(`[data-field="${name}"]`)?.textContent;
      const year = row.closest<HTMLElement>('#ul-list')?.dataset.year;
      askYear(form, name, value, `${day?.trim()}. ${year}`);
    } else if (write(form, name, value)) {
      written.set(name, fieldOf(form, name)?.value || '');
    }
  }
};

const restore = (form: HTMLFormElement, typed: Typed[]): void => {
  const left = [...typed];
  for (const field of fieldsOf(form)) {
    const at = left.findIndex(
      ([name, value]) =>
        name === field.name && (!isTick(field) || value === field.value),
    );
    if (at < 0) continue;
    const [[, value, ticked]] = left.splice(at, 1);
    if (isTick(field)) {
      if (field.checked === ticked) continue;
      field.checked = ticked;
    } else {
      if (field.value === value) continue;
      field.value = value;
    }
    say(field);
  }
};

///////////////////////////////////////////////////////////////////////////////
// The sheet
///////////////////////////////////////////////////////////////////////////////
/** Each row says only what it would write, and closes when that is nothing. */
const settle = (sheet: HTMLElement, {form, dataset}: HTMLButtonElement) => {
  for (const row of all<HTMLButtonElement>('[data-pick]', sheet)) {
    let names = Object.keys(JSON.parse(row.dataset.fields || '{}'));
    if (form && dataset.who) {
      const isOther = row.dataset.who && row.dataset.who !== dataset.who;
      names = names.filter((name) => !isOther && isEmpty(form, name));
      for (const news of all('[data-field]', row)) {
        news.hidden = !names.includes(news.dataset.field || '');
      }
    }
    row.disabled = !names.length;
    row.closest('.ul-row')?.classList.toggle('is-inactive', row.disabled);
  }
};

/** On top goes whoever the form is about, or those with a name, a phone or an email
 * like what is typed already. */
const likelyFirst = (sheet: HTMLElement, button: HTMLButtonElement): void => {
  const list = sheet.querySelector<HTMLElement>('#ul-list');
  const {form} = button;
  if (!list || !form) return;
  const {who} = button.dataset;
  const typed = (name: string): string => fieldOf(form, name)?.value || '';
  const words = new Set([
    ...`${typed('nickname')} ${typed('name')}`.split(/\s+/),
    typed('phone').replace(/[^\d+]/g, ''),
    typed('email').trim(),
  ]);
  const search = [...words].filter((word) => word.length > 2);
  const likely: {row: HTMLElement; count: number}[] = [];
  for (const row of all('.ul-row', list)) {
    const pick = row.querySelector<HTMLButtonElement>('[data-pick]');
    const isThem = !!who && pick?.dataset.who === who;
    if (who && pick?.disabled && !isThem) continue;
    const has = finds(row.dataset.search || '');
    const count = isThem ? Infinity : search.filter(has).length;
    if (count) likely.push({row, count});
  }
  if (!likely.length) return;
  likely.sort((a, b) => b.count - a.count);
  const heading = (text = ''): HTMLElement => {
    const group = document.createElement('li');
    group.className = 'ul-group';
    group.textContent = text;
    return group;
  };
  list.prepend(
    heading(list.dataset.likely),
    ...likely.map(({row}) => row),
    heading(list.dataset.rest),
  );
};

/** Off to Google, with what they have typed kept for when they are back. */
const leave = (button: HTMLButtonElement, ask: HTMLFormElement): void => {
  const {contacts = ''} = button.dataset;
  const typed = button.form
    ? fieldsOf(button.form).map(
        (field): Typed => [
          field.name,
          field.value,
          isTick(field) && field.checked,
        ],
      )
    : [];
  const at = buttonsOf(contacts).indexOf(button);
  keep({path: here(), contacts, at, typed});
  const next = ask.querySelector<HTMLInputElement>('[name=next]');
  if (next) next.value = here();
  // They turn back, and the browser shows the page the way they left it.
  const sheet = ask.closest('dialog');
  window.addEventListener(
    'pageshow',
    () => {
      takeWaiting();
      sheet?.close();
    },
    {once: true, signal: pageSignal()},
  );
  ask.submit();
};

/** The sheet over the page, with nothing in it yet but that it's on its way. */
const newSheet = (button: HTMLButtonElement) => {
  const sheet = document.createElement('dialog');
  sheet.className = 'ask contact-sheet';
  sheet.setAttribute('aria-labelledby', 'contact-sheet-title');
  // Without a focus of its own the cross would have it, with a ring around it.
  sheet.innerHTML = `
    <div class="contact-sheet-head">
      <h2 id="contact-sheet-title" tabindex="-1" autofocus></h2>
      <button type="button" class="contact-sheet-close" data-ask-close>
        <span class="bi bi-x-lg" aria-hidden="true"></span>
      </button>
    </div>
    <div class="contact-sheet-body contacts">
      <p class="contact-sheet-says" role="status"></p>
    </div>`;
  const part = (what: string): HTMLElement =>
    sheet.querySelector(what) as HTMLElement;
  const {title, dataset} = button;
  part('h2').textContent = title;
  part('button').setAttribute('aria-label', dataset.close || '');
  const says = part('.contact-sheet-says');
  says.textContent = dataset.wait || '';
  document.body.append(sheet);
  sheet.addEventListener('close', () => sheet.remove());
  sheet.showModal();
  return {sheet, body: part('.contact-sheet-body'), says};
};

/** tapped: they ask for it now, so it may go to Google for the permission. pick: the
 * contact they chose already, on another page. */
const open = async (
  button: HTMLButtonElement,
  tapped: boolean,
  pick = '',
): Promise<void> => {
  const {contacts = '', sorry = ''} = button.dataset;
  const at = buttonsOf(contacts).indexOf(button);
  // The page may change under the sheet, as that of a poker night does.
  const now = (): HTMLButtonElement =>
    button.isConnected ? button : buttonsOf(contacts)[at] || button;
  const signal = pageSignal();
  const {sheet, body, says} = newSheet(button);

  let html = sheets.get(contacts) || '';
  if (!html) {
    try {
      const response = await fetch(contacts, {signal});
      if (response.redirected) {
        location.reload(); // signed out in the meantime, and the page says so
        return;
      }
      if (response.ok) html = await response.text();
    } catch {
      // No signal: it says so below.
    }
    if (signal.aborted || !sheet.open) return;
  }

  body.innerHTML = html;
  body.addEventListener('submit', (event) => {
    event.preventDefault();
    leave(now(), event.target as HTMLFormElement);
  });
  const go = body.querySelector<HTMLElement>('[data-go]');
  const ask = go?.querySelector('form');
  if (go && ask && tapped) {
    go.hidden = true;
    body.append(says);
    leave(now(), ask);
    return;
  }
  if (go || !html) {
    says.textContent = sorry;
    body.prepend(says);
    return;
  }

  if (body.querySelector('[data-pick]')) sheets.set(contacts, html);
  settle(body, now());
  likelyFirst(body, now());
  initListSearch(body);
  // On a phone the keyboard would hide half of them.
  if (matchMedia('(pointer: fine)').matches) {
    body.querySelector<HTMLInputElement>('#ul-search')?.focus();
  }
  const choose = (row: HTMLElement): void => {
    const {url} = row.dataset;
    sheet.close();
    if (url && !now().dataset.who) {
      // They are here already: what is missing goes in on their own page.
      const path = new URL(url, location.href).pathname;
      keep({path, contacts, at: 0, pick: row.dataset.pick});
      void visit(url);
      return;
    }
    fill(now(), row);
  };
  body.addEventListener('click', (event) => {
    const row = (event.target as Element).closest<HTMLElement>('[data-pick]');
    if (row) choose(row);
  });
  const chosen = all<HTMLButtonElement>('[data-pick]', body).find(
    (row) => row.dataset.pick === pick && !row.disabled,
  );
  if (chosen) choose(chosen);
};

/** They are back from Google, or here for somebody they picked on another page. */
const comeBack = (): void => {
  const saidYes = location.hash === SAID_YES;
  if (saidYes) history.replaceState(history.state, '', here());
  // On the way there, on the page that says why (auth/google_asks.html).
  if (document.querySelector('[data-to-google]')) return;
  const waiting = takeWaiting();
  back = waiting?.path === here() ? {...waiting, saidYes} : null;
  carryOn();
};

/** They are back, and the form that they left isn't on the page yet. Whoever brings it
 * calls carryOn(), as the box of the umpire does (live-pad.ts). */
export const isFormMissing = (): boolean => !!back;

export const carryOn = (): void => {
  if (!back) return;
  const {contacts, at, typed, pick, saidYes} = back;
  const button = buttonsOf(contacts)[at];
  if (!button) return;
  back = null;
  let box = button.closest('details');
  while (box) {
    box.open = true;
    box = box.parentElement?.closest('details') || null;
  }
  if (button.form && typed) restore(button.form, typed);
  button.scrollIntoView({block: 'center'});
  if (saidYes || pick) void open(button, false, pick);
};

export const initContactPick = (): void => {
  sheets = new Map();
  written = new Map();
  comeBack();
  document.addEventListener(
    'click',
    (event) => {
      const button = (event.target as Element).closest<HTMLButtonElement>(
        '[data-contacts]',
      );
      if (button) void open(button, true);
    },
    {signal: pageSignal()},
  );
};
