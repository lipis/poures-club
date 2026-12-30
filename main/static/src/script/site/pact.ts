// The word of two members (control/pact.py), on every page: alone in any box that they send, or
// typed on a computer with no box at all. The page has only its prints (pacts.prints_of()), so
// what they type gets one of its own, and nothing of it leaves the page unless it is the word.
import {all} from '../common/dom';
import {plain, wordIn} from './pact-word';

const LEAST = 4;
const LONGEST = 40;
const BOX = 'textarea, input:not([type]), input[type=text], input[type=search]';
const STILL_MS = 5000; // without a connection nothing comes after it

type Box = HTMLInputElement | HTMLTextAreaElement;

const itsForm = (): HTMLFormElement | null =>
  document.querySelector<HTMLFormElement>('[data-pact]');

const wordHere = (texts: string[]): Promise<string | undefined> =>
  wordIn(itsForm()?.dataset.pact ?? '', texts);

/** Everything on the page stops, and the next one says so. */
const say = (word: string): void => {
  const form = itsForm();
  const field = form?.querySelector<HTMLInputElement>('[name=word]');
  if (!form || !field) return;
  field.value = word;
  const {classList} = document.documentElement;
  classList.add('pact-still');
  window.setTimeout(() => classList.remove('pact-still'), STILL_MS);
  form.requestSubmit();
};

///////////////////////////////////////////////////////////////////////////////
// Alone in a box
///////////////////////////////////////////////////////////////////////////////
// Known by the time that they send it, as a form doesn't wait.
const known = new WeakMap<Box, string>();
const hasWord = (box: Box): boolean => known.get(box) === box.value;

const isElsewhere = (box: Box): boolean =>
  itsForm() !== null && !box.closest('form[action^="/pact/"]');

const onInput = async ({target}: Event): Promise<void> => {
  if (!(target instanceof Element) || !target.matches(BOX)) return;
  const box = target as Box;
  const {value} = box;
  const text = plain(value);
  if (!isElsewhere(box) || text.length < LEAST || text.length > LONGEST) return;
  if (await wordHere([text])) known.set(box, value);
};

/** It is said, and isn't sent to wherever that box goes. */
const sayInstead = (event: Event, box: Box): void => {
  event.preventDefault();
  event.stopImmediatePropagation();
  const word = box.value;
  box.value = '';
  // Whatever follows the box, as a draft or a list, knows that it is empty.
  box.dispatchEvent(new Event('input', {bubbles: true}));
  box.blur();
  say(word);
};

const onSubmit = (event: SubmitEvent): void => {
  const box = all<Box>(BOX, event.target as HTMLFormElement).find(hasWord);
  if (box && isElsewhere(box)) sayInstead(event, box);
};

///////////////////////////////////////////////////////////////////////////////
// With no box
///////////////////////////////////////////////////////////////////////////////
let typed = '';
const onKey = async (event: KeyboardEvent): Promise<void> => {
  const target = event.target as Element | null;
  const field = target?.closest?.<HTMLElement>(
    'input, textarea, select, [contenteditable]',
  );
  if (field) {
    const box = field.matches(BOX) ? (field as Box) : null;
    if (!box || event.key !== 'Enter' || event.isComposing) return;
    if (hasWord(box) && isElsewhere(box)) sayInstead(event, box);
    return;
  }
  if (event.ctrlKey || event.metaKey || event.altKey) return;
  if (event.key.length !== 1 || !itsForm()) return;
  typed = (typed + plain(event.key)).slice(-LONGEST);
  const ends = Array.from(
    {length: Math.max(typed.length - LEAST + 1, 0)},
    (_end, n) => typed.slice(n),
  );
  const word = await wordHere(ends);
  if (!word || !typed) return;
  typed = '';
  say(word);
};

export const initPactOnce = (): void => {
  document.addEventListener('input', (event) => void onInput(event));
  document.addEventListener('submit', onSubmit, {capture: true});
  document.addEventListener('keydown', (event) => void onKey(event), {
    capture: true,
  });
};

///////////////////////////////////////////////////////////////////////////////
// Its page
///////////////////////////////////////////////////////////////////////////////
// What they last saw there: the two halves move only for what is new to them.
let stage = '';

export const initPact = (): void => {
  document.documentElement.classList.remove('pact-still');
  const page = document.querySelector<HTMLElement>('[data-pact-stage]');
  const now = page?.dataset.pactStage;
  if (!page || !now) return;
  const isNew = now !== stage && (stage !== '' || page.matches('.pact-out'));
  page.classList.toggle('is-new', isNew);
  stage = now;
};
