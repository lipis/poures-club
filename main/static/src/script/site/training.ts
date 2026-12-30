// The training for a part of the club (training.html). Every step is tried on somebody who
// doesn't exist: a tap shows what it does, the Undo takes it back, and none of it leaves the
// page. The step about the notifications is done by itself once they are on (push.ts). And the
// one who gave them the contract at the end of it sees that they have opened it.
import {all} from '../common/dom';
import {later, pageSignal} from '../common/page';

const SEEN_MS = 900; // that they are on, before the step folds

/** The button that says "I did it" stands out once they have tried it. */
const callFor = (box: Element, tried: boolean): void => {
  const button = box
    .closest('.training-step')
    ?.querySelector('.training-taps > form .btn');
  button?.classList.toggle('btn-primary', tried);
  button?.classList.toggle('btn-default', !tried);
};

const initTry = (box: HTMLElement): void => {
  const text = box.querySelector<HTMLTextAreaElement>('[data-try-text]');
  const said = box.querySelector('[data-try-said]');
  const undo = box.querySelector<HTMLElement>('[data-try-undo]');
  const show = (chosen: Element | null): void => {
    for (const row of all('li', box)) {
      row.classList.toggle('is-chosen', row === chosen?.closest('li'));
    }
    box.classList.toggle('is-tried', Boolean(chosen));
    callFor(box, Boolean(chosen));
  };
  for (const button of all('[data-try-do]', box)) {
    button.addEventListener('click', (event) => {
      if (text && said) {
        said.textContent = text.value.trim() || text.defaultValue;
      }
      show(button);
      // Whoever goes by the keyboard goes on from the button that is there now.
      if (event.detail === 0) undo?.focus({preventScroll: true});
    });
  }
  undo?.addEventListener('click', (event) => {
    show(null);
    if (event.detail === 0) {
      box
        .querySelector<HTMLElement>('[data-try-do]')
        ?.focus({preventScroll: true});
    }
  });
};

const initPhone = (): void => {
  const form = document.querySelector<HTMLFormElement>('[data-step-phone]');
  const box = document.getElementById('push');
  if (!form || !box) return;
  const look = (): void => {
    if (box.hidden || box.dataset.state !== 'on') return;
    observer.disconnect();
    later(() => form.requestSubmit(), SEEN_MS);
  };
  const observer = new MutationObserver(look);
  observer.observe(box, {attributeFilter: ['data-state', 'hidden']});
  pageSignal().addEventListener('abort', () => observer.disconnect());
  look();
};

const initOpened = (): void => {
  const form = document.querySelector<HTMLFormElement>(
    '[data-contract-opened]',
  );
  if (!form) return;
  window
    .fetch(form.action, {
      method: 'POST',
      body: new FormData(form),
      credentials: 'same-origin',
      keepalive: true,
    })
    .catch(() => {});
};

export const initTraining = (): void => {
  for (const box of all('[data-try]')) initTry(box);
  initPhone();
  initOpened();
  // A notification that leads to a step that is folded.
  const step = document.getElementById(window.location.hash.slice(1));
  const fold = step?.matches('.training-step')
    ? step.querySelector('details')
    : null;
  if (fold) fold.open = true;
};
