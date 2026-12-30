// The support (templates/support/). On the phone a key goes in with a tap and the words come next,
// without another page. A conversation asks for its lines every few seconds, and what is written
// there is sent without leaving it, so that on a phone the keyboard stays where it is. All of it
// works without this, as pages.
//
// Whatever somebody has written and not sent is there when they come back to the page, also in
// another language.
import {all} from '../common/dom';
import {morph, parse} from '../common/morph';
import {visit} from '../common/nav';
import {later, pageSignal} from '../common/page';
import {savedNote} from '../common/saved';
import {inTheWay, onPush, pushOn, subscribe, subscription, tell} from './push';

const WRITES_MS = 5000; // since the last letter: they are still writing
const DRAFT = 'support-draft:'; // sessionStorage, and then the address of the page
const SAID_YES = 'support-bell'; // in localStorage: this browser rings with the answers
const NEAR = 160; // pixels that the end is off the screen: whoever is further up is reading

const keepDraft = (text: string, path = location.pathname): void => {
  try {
    if (text) sessionStorage.setItem(DRAFT + path, text);
    else sessionStorage.removeItem(DRAFT + path);
  } catch {} // private mode
};

const readDraft = (): string => {
  try {
    return sessionStorage.getItem(DRAFT + location.pathname) || '';
  } catch {
    return '';
  }
};

/** How long until a page asks again: `since` something was last said or written. Whoever leaves
 *  one open for hours isn't waiting for the next second. */
const pace = (since: number): number => {
  const minutes = (Date.now() - since) / 60_000;
  return minutes < 3 ? 3000 : minutes < 15 ? 10_000 : 30_000;
};

/** Calls it again and again for as long as the page is open. */
const again = (ask: () => Promise<void>, since: () => number): void => {
  later(async () => {
    await ask();
    again(ask, since);
  }, pace(since()));
};

/** As tall as what is in it, where the browser doesn't do that by itself (field-sizing). */
const fit = (text: HTMLTextAreaElement): void => {
  if (CSS.supports('field-sizing', 'content')) return;
  text.style.height = 'auto';
  text.style.height = `${text.scrollHeight}px`;
};

const write = (text: HTMLTextAreaElement, value: string): void => {
  text.value = value;
  keepDraft(value);
  fit(text);
};

const initText = (text: HTMLTextAreaElement): void => {
  if (!text.value) text.value = readDraft();
  fit(text);
  text.addEventListener('input', () => {
    keepDraft(text.value);
    fit(text);
  });
  // With a real keyboard Enter sends, and Shift+Enter is one more line.
  text.addEventListener('keydown', (event) => {
    if (event.key !== 'Enter' || event.shiftKey || event.isComposing) return;
    if (!window.matchMedia('(hover: hover) and (pointer: fine)').matches)
      return;
    event.preventDefault();
    if (text.value.trim()) text.form?.requestSubmit();
  });
  // A tap on Send leaves the keyboard of a phone open.
  text.form
    ?.querySelector('[data-support-send]')
    ?.addEventListener('pointerdown', (event) => event.preventDefault());
};

///////////////////////////////////////////////////////////////////////////////
// The phone
///////////////////////////////////////////////////////////////////////////////
const initPhone = (phone: HTMLFormElement, text: HTMLTextAreaElement): void => {
  // The other keys go by themselves (support.css), and the next thing is to write.
  phone.addEventListener('change', (event) => {
    if (!(event.target as Element).matches('[name=about]')) return;
    if ((event.target as HTMLInputElement).value === 'join') return;
    text.focus({preventScroll: true});
    text.parentElement?.scrollIntoView({block: 'nearest'});
  });
  phone.addEventListener(
    'click',
    (event) => {
      if (!(event.target as Element).closest('[data-support-change]')) return;
      event.preventDefault();
      event.stopImmediatePropagation(); // before the link of it
      for (const key of all<HTMLInputElement>('[name=about]', phone)) {
        key.checked = false;
      }
    },
    true,
  );
  phone.addEventListener('submit', () => keepDraft(''));
};

///////////////////////////////////////////////////////////////////////////////
// A conversation
///////////////////////////////////////////////////////////////////////////////
const initTalk = (talk: HTMLElement): void => {
  const lines = talk.querySelector<HTMLElement>('.support-lines');
  const act = document.querySelector<HTMLFormElement>('#support-act');
  if (!lines || !act) return;
  const signal = pageSignal();
  const say = talk.querySelector<HTMLFormElement>('[data-support-say]');
  const text = say?.querySelector<HTMLTextAreaElement>('[data-support-text]');
  const note = savedNote(talk);
  const {live = '', read = '', failed = ''} = talk.dataset;
  let sending = 0;
  let stirred = Date.now();
  let wrote = 0;

  /** The last thing that was said, in sight over the place where they write. */
  const toEnd = (): void => {
    lines.style.scrollMarginBottom = `${(say?.offsetHeight ?? 0) + 24}px`;
    lines.scrollIntoView({block: 'end'});
  };

  const atTheEnd = (): boolean =>
    lines.getBoundingClientRect().bottom < window.innerHeight + NEAR;

  /** They have what is new in front of them. */
  const haveRead = (): void => {
    if (!lines.hasAttribute('data-new') || document.hidden) return;
    lines.removeAttribute('data-new');
    fetch(read, {method: 'POST', body: new FormData(act), signal}).catch(
      () => {}, // the next answer says it again
    );
  };

  const show = (html: string, follow: boolean): void => {
    const fresh = parse(html);
    if (!fresh?.matches('.support-lines')) return;
    morph(lines, fresh);
    stirred = Date.now();
    if (follow) toEnd();
    haveRead();
  };

  const ask = async (): Promise<void> => {
    if (document.hidden || sending) return;
    const writes = text?.value && Date.now() - wrote < WRITES_MS;
    const url = `${live}?step=${lines.dataset.step}${writes ? '&writes=1' : ''}`;
    try {
      const response = await fetch(url, {signal});
      if (response.status !== 200 || sending) return;
      show(await response.text(), atTheEnd());
    } catch {} // offline, or the page was left
  };

  /** A tap, without leaving the page. The server tells one tap from the same one again by its
   * mark, so that whatever got lost on the way can be sent once more. Returns whether it is in
   * the lines. taken: the words that they take back. */
  const send = async (
    form: HTMLFormElement,
    url: string,
    taken = '',
  ): Promise<boolean> => {
    const body = new FormData(form);
    body.set('live', '1');
    sending += 1;
    try {
      const response = await fetch(url, {method: 'POST', body, signal});
      if (!response.ok) throw new Error(String(response.status));
      // Nothing is left of the conversation, or they are signed out.
      if (response.redirected) {
        keepDraft(taken, new URL(response.url).pathname);
        void visit(response.url);
        return false;
      }
      show(await response.text(), true);
      return true;
    } catch {
      if (!signal.aborted) note(failed, true);
      return false;
    } finally {
      sending -= 1;
    }
  };

  text?.addEventListener('input', () => {
    wrote = Date.now();
    stirred = wrote;
  });
  say?.addEventListener('submit', async (event) => {
    event.preventDefault();
    const words = text?.value.trim();
    if (!text || !words) return;
    const mark = say.querySelector<HTMLInputElement>('[name=mark]');
    const sent = send(say, say.action);
    write(text, '');
    if (await sent) {
      if (mark) mark.value = Math.random().toString(16).slice(2, 14);
    } else if (!text.value) {
      write(text, words);
    }
  });

  act.addEventListener('submit', async (event) => {
    event.preventDefault();
    const tapped = event.submitter as HTMLButtonElement | null;
    if (!tapped) return;
    // What they take back is there to be written again.
    const last = lines.querySelector('.support-foot')?.previousElementSibling;
    const taken =
      tapped.formAction.endsWith('/back/') &&
      last?.matches('.support-said') &&
      last.querySelector('p')?.textContent;
    const sent = await send(act, tapped.formAction, taken || '');
    if (!sent || !taken || !text || text.value) return;
    write(text, taken);
    text.focus({preventScroll: true});
  });

  again(ask, () => stirred);
  document.addEventListener(
    'visibilitychange',
    () => {
      stirred = Date.now();
      haveRead();
      void ask();
    },
    {signal},
  );
  later(() => {
    toEnd();
    haveRead();
  });
};

///////////////////////////////////////////////////////////////////////////////
// The bell
///////////////////////////////////////////////////////////////////////////////
// A member has the one of the club, and once that is on there is nothing to ask. Shown and then
// on, it is what they have just tapped.
onPush((now) => {
  const bell = document.querySelector<HTMLElement>(
    '[data-support-bell]:not([data-url])',
  );
  if (!bell) return;
  if (now === 'on') bell.dataset.state = 'on';
  else bell.hidden = now !== 'off';
});

const hasSaidYes = (): boolean => {
  try {
    return localStorage.getItem(SAID_YES) !== null;
  } catch {
    return false;
  }
};

const initBell = async (bell: HTMLElement): Promise<void> => {
  const {key = '', url} = bell.dataset;
  const button = bell.querySelector('button');
  if (!url) {
    button?.addEventListener('click', pushOn);
    return;
  }
  // On an iPhone nothing rings outside the app, and a no is a no: the answer waits here.
  if (inTheWay() !== '') return;
  const turnOn = async (): Promise<void> => {
    try {
      const sub = await subscribe(key);
      await tell(url, {subscription: sub.toJSON()});
      bell.dataset.state = 'on';
      localStorage.setItem(SAID_YES, '1');
    } catch {
      if (inTheWay()) bell.hidden = true;
    }
  };
  button?.addEventListener('click', () => void turnOn());
  bell.hidden = false;
  // The next thing that they ask rings as well.
  if (hasSaidYes() && (await subscription().catch(() => null))) void turnOn();
};

///////////////////////////////////////////////////////////////////////////////
// The desk
///////////////////////////////////////////////////////////////////////////////
const initDesk = (desk: HTMLElement): void => {
  const signal = pageSignal();
  let stirred = Date.now();
  const ask = async (): Promise<void> => {
    const rows = desk.firstElementChild as HTMLElement | null;
    if (document.hidden || !rows) return;
    try {
      const response = await fetch(
        `${desk.dataset.supportDesk}?step=${rows.dataset.step}`,
        {signal},
      );
      if (response.status !== 200) return;
      const fresh = parse(await response.text());
      if (fresh?.id === rows.id) morph(rows, fresh);
      stirred = Date.now();
    } catch {} // offline, or the page was left
  };
  again(ask, () => stirred);
  document.addEventListener(
    'visibilitychange',
    () => {
      stirred = Date.now();
      void ask();
    },
    {signal},
  );
};

export const initSupport = (): void => {
  for (const text of all<HTMLTextAreaElement>('[data-support-text]')) {
    initText(text);
    const phone = text.closest<HTMLFormElement>('[data-support-phone]');
    if (phone) initPhone(phone, text);
  }
  const talk = document.querySelector<HTMLElement>('[data-support-talk]');
  if (talk) initTalk(talk);
  const bell = document.querySelector<HTMLElement>('[data-support-bell]');
  if (bell) void initBell(bell);
  const desk = document.querySelector<HTMLElement>('[data-support-desk]');
  if (desk) initDesk(desk);
};
