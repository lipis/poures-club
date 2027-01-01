// A member's own poker place (control/poker_house.py). On its form a rule that is
// tapped moves into the house and is dealt on a card of the hand, or around the table
// when it isn't one of the first five, and tapped again it goes. Each tap is saved as
// it is made, and the last ones can be taken back. So is where it is, when it is written,
// in a form of its own. Whatever moves in says hello. On the page of the swap, what the
// hand would be with the two cards that are picked. Without scripts both forms work the
// same, only blind.
import {all} from '../common/dom';
import {later, pageSignal} from '../common/page';
import {hello} from './house-sound';

const ON_BALCONY = 'smoke-out';
// They hang around the table themselves.
const PETS = ['pets-dog', 'pets-cat', 'pets-guinea'];
const PATIENCE = 15000; // for one answer
const AGAIN = 2000; // before what didn't get through is sent again
const SAID = 5000; // that it is saved, with the way to take it back

const subject = (rule: string): string => rule.split('-')[0];

// The parts of the house that go with what is tapped (poker_home.shows()).
const build = (form: HTMLFormElement): void => {
  const tapped = all<HTMLInputElement>(':checked', form);
  const holds = new Set(
    tapped.flatMap((box) => [box.value, subject(box.value)]),
  );
  // What the house covers is there until they say that there is none.
  for (const none of all<HTMLInputElement>('[value=none]', form)) {
    if (!none.checked) holds.add(none.name);
  }
  for (const part of all<SVGGElement>('[data-home]')) {
    const words = (part.dataset.home || '').split(' ');
    const there = words.every(
      (word) => word.startsWith('!') !== holds.has(word.replace('!', '')),
    );
    part.classList.toggle('is-off', !there);
  }
};

interface Keeper {
  /** Something has been tapped. */
  save: () => void;
  /** What is still on its way, if anything: whether all of it got there in the end. */
  going: () => Promise<boolean> | null;
}

/** Saves the form as it is by then, one at a time, so that however fast they tap the last
 * word is theirs. What doesn't get through is sent again until it does, also from the next
 * page. `says` which of the three it is, and `took` gets each answer. */
const keeper = (
  url: string,
  data: () => FormData,
  says: (state: 'saving' | 'lost' | 'saved') => void,
  took: (html: string) => void,
): Keeper => {
  const left = pageSignal();
  let more = false;
  let going: Promise<boolean> | null = null;

  const send = async (): Promise<{status: number; html: string}> => {
    try {
      const response = await fetch(url, {
        method: 'POST',
        body: data(),
        credentials: 'same-origin',
        keepalive: true,
        signal: AbortSignal.timeout(PATIENCE),
      });
      // A signed-out session redirects to the sign-in page: not saved.
      const status = response.redirected ? 401 : response.status;
      return {status, html: await response.text()};
    } catch {
      return {status: 0, html: ''}; // no signal
    }
  };
  const run = async (): Promise<boolean> => {
    while (more) {
      more = false;
      const {status, html} = await send();
      if (!status || status >= 500) {
        more = true;
        says('lost');
        await new Promise((resolve) => window.setTimeout(resolve, AGAIN));
      } else if (status >= 400) {
        // Signed out, or the place has changed from somewhere else: the page as it is now.
        if (!left.aborted) location.reload();
        return false;
      } else {
        took(html);
      }
    }
    says('saved');
    return true;
  };
  // Whoever closes it right after a tap has that one saved as well.
  document.addEventListener(
    'visibilitychange',
    () => {
      if (document.hidden && more) void send();
    },
    {signal: left},
  );

  return {
    save: () => {
      more = true;
      says('saving');
      going ??= run().finally(() => {
        going = null;
      });
    },
    going: () => going,
  };
};

const initRules = (form: HTMLFormElement): void => {
  const boxes = all<HTMLInputElement>('[type=checkbox], [type=radio]', form);
  const rules = boxes.filter((box) => box.name === 'rule');
  const balcony = boxes.find((box) => box.name === 'balcony');
  const left = pageSignal();
  let cards = all('.house-card');
  const rows = all('.house-around');

  // What goes on a card: the button that was tapped has all of it.
  const said = (box: HTMLInputElement): (Node | string)[] => {
    const label = box.nextElementSibling;
    const topic = document.createElement('small');
    topic.textContent =
      box.closest('.house-topic')?.firstElementChild?.textContent || '';
    const words = document.createElement('b');
    words.textContent = label?.textContent?.trim() || '';
    return [label?.querySelector('img')?.cloneNode() || '', topic, words];
  };
  const deal = (card: HTMLElement, box?: HTMLInputElement): void => {
    const rule = box?.value || '';
    if (card.dataset.rule === rule) return;
    card.dataset.rule = rule;
    card.classList.toggle('is-bare', !box);
    card.classList.remove('is-dealt');
    if (!box) return;
    card.querySelector('.house-card-rule')?.replaceChildren(...said(box));
    void card.offsetWidth; // so that the animation starts again
    card.classList.add('is-dealt');
  };
  // A small one, for around the table.
  const small = (box: HTMLInputElement): HTMLElement => {
    const [drawing, ...text] = said(box);
    const words = document.createElement('span');
    words.className = 'house-words';
    words.append(...text);
    const card = document.createElement('li');
    card.className = 'house-mini is-dealt';
    card.dataset.rule = box.value;
    card.tabIndex = 0;
    card.append(drawing, words);
    return card;
  };
  // What is on the cards and what is around them, as in house_rules.laid(). The pets come
  // and go with the parts of the house.
  const lay = (): void => {
    const first = new Map<string, HTMLInputElement>();
    const tapped = rules.filter(
      (box) => box.checked && !PETS.includes(box.value),
    );
    for (const box of tapped) {
      const topic = subject(box.value);
      if (topic !== 'pets' && !first.has(topic)) first.set(topic, box);
    }
    const best = [...first.values()].slice(0, cards.length);
    cards.forEach((card, n) => {
      deal(card, best[n]);
    });
    const there = new Map<string | undefined, HTMLElement>();
    for (const card of all('.house-mini')) {
      card.classList.remove('is-dealt');
      there.set(card.dataset.rule, card);
      card.remove();
    }
    const rest = tapped.filter((box) => !best.includes(box));
    rest.forEach((box, n) => {
      rows[n % 2].append(there.get(box.value) || small(box));
    });
  };
  // The first tap on a new place deals its cards, and they go back in the deck with it.
  const faces = (hand: Element): string =>
    all('.house-card-mark', hand)
      .map((mark) => mark.getAttribute('aria-label'))
      .join();
  const turnUp = (html: string): void => {
    const hand = document.querySelector('.house-hand');
    const dealt = new DOMParser()
      .parseFromString(html, 'text/html')
      .querySelector('.house-hand');
    if (left.aborted || !hand || !dealt || faces(hand) === faces(dealt)) return;
    dealt.classList.add('is-new');
    hand.replaceWith(dealt);
    cards = all('.house-card', dealt);
    lay();
  };

  // The sign of the subway turns over: it is being saved, and then that it is.
  const sign = document.querySelector<HTMLElement>('.home-saved');
  const undo = sign?.querySelector('button');
  const lost = document.querySelector<HTMLElement>('[data-poker-lost]');
  const again = lost?.querySelector<HTMLElement>('[data-lost=tap]');
  if (again) again.hidden = false;
  let turned = 0;
  const turnBack = (): void => {
    window.clearTimeout(turned);
    turned = later(() => {
      if (sign) sign.hidden = true;
    }, SAID);
  };
  const says = (state: 'saving' | 'lost' | 'saved'): void => {
    if (left.aborted || !sign) return;
    window.clearTimeout(turned);
    sign.hidden = false;
    sign.classList.toggle('is-saved', state === 'saved');
    if (lost && state !== 'saving') lost.hidden = state !== 'lost';
    if (state === 'saved') turnBack();
  };
  // Not under the finger that is about to press it.
  for (const near of ['pointermove', 'focusin']) {
    sign?.addEventListener(near, () => {
      if (sign.classList.contains('is-saved')) turnBack();
    });
  }

  // What was tapped before each of the taps, to go back to.
  const before: Set<HTMLInputElement>[] = [];
  const tapped = (): Set<HTMLInputElement> =>
    new Set(boxes.filter((box) => box.checked));
  let now = tapped();
  const keep = keeper(
    form.dataset.house || '',
    () => {
      const data = new FormData(form);
      // Back to a place that nobody had set up.
      if ('new' in form.dataset && !before.length) data.set('undo', '1');
      return data;
    },
    says,
    turnUp,
  );
  const settle = (): void => {
    now = tapped();
    if (undo) undo.hidden = !before.length;
    lay();
    build(form);
    keep.save();
  };
  undo?.addEventListener('click', () => {
    const was = before.pop();
    if (!was) return;
    for (const box of boxes) box.checked = was.has(box);
    settle();
  });
  form.addEventListener('change', (event) => {
    const box = event.target;
    if (!(box instanceof HTMLInputElement)) return;
    before.push(now);
    // Two answers to the same question would fight, but for those that go along.
    if (box.name === 'rule' && box.checked && !('along' in box.dataset)) {
      for (const other of rules) {
        if (other === box || 'along' in other.dataset) continue;
        if (subject(other.value) === subject(box.value)) other.checked = false;
      }
    }
    // Whoever smokes on the balcony needs one.
    if (balcony && box.value === ON_BALCONY && box.checked) {
      balcony.checked = true;
    } else if (box === balcony && !box.checked) {
      for (const rule of rules) {
        if (rule.value === ON_BALCONY) rule.checked = false;
      }
    }
    settle();
  });

  // Whatever leaves the page from here, for the table, the next place or Google Photos, waits
  // until everything there is to save is saved.
  let next: (() => void) | null = null;
  form.closest('.house-edit')?.addEventListener(
    'submit',
    (event) => {
      const going = keep.going();
      const {submitter, target} = event as SubmitEvent;
      if (!going || !(target instanceof HTMLFormElement)) return;
      event.preventDefault();
      event.stopPropagation();
      const waits = next !== null;
      next = () => target.requestSubmit(submitter);
      if (waits) return;
      void going.then((saved) => {
        const go = next;
        next = null;
        if (saved && !left.aborted) go?.();
      });
    },
    true,
  );
  // So the button has nothing to save.
  const saved = document.createElement('input');
  saved.type = 'hidden';
  saved.name = 'saved';
  saved.value = '1';
  form.append(saved);
};

// Where it really is. The answer to each save is its link to the map, to see that it is the
// right door.
const initAddress = (form: HTMLFormElement): void => {
  const fields = all<HTMLInputElement>('.form-control', form);
  const map = form.querySelector<HTMLAnchorElement>('[data-house-map]');
  const sign = form.querySelector('[role=status]');
  const words = form.querySelector('template')?.dataset || {};
  const lost = document.querySelector<HTMLElement>('[data-poker-lost]');
  const left = pageSignal();
  const written = (): string => fields.map((field) => field.value).join('\n');
  let last = written();
  const keep = keeper(
    form.getAttribute('action') || '',
    () => {
      const data = new FormData(form);
      data.set('auto', '1');
      return data;
    },
    (state) => {
      if (left.aborted) return;
      if (sign)
        sign.textContent = words[state === 'saved' ? 'saved' : 'saving'] || '';
      if (lost && state !== 'saving') lost.hidden = state !== 'lost';
    },
    (url) => {
      if (!map) return;
      map.href = url;
      map.hidden = !url;
    },
  );
  const save = (): void => {
    if (written() === last) return;
    last = written();
    keep.save();
  };
  form.addEventListener('change', save);
  // Whoever closes it without leaving the box has it saved as well.
  document.addEventListener(
    'visibilitychange',
    () => {
      if (document.hidden) save();
    },
    {signal: left},
  );
  form.addEventListener(
    'submit',
    (event) => {
      event.preventDefault();
      event.stopImmediatePropagation();
      save();
    },
    true,
  );
  const button = form.querySelector<HTMLElement>('[type=submit]');
  if (button) button.hidden = true;
};

const initSwap = (form: HTMLFormElement): void => {
  const text = form.querySelector<HTMLElement>('[data-house-makes]');
  if (!text) return;
  const makes: {names: string[]; by: Record<string, number[]>} = JSON.parse(
    text.dataset.houseMakes || '{}',
  );
  const deck = all<HTMLInputElement>('[name=card]', form);
  form.addEventListener('change', () => {
    const out = form.querySelector<HTMLInputElement>('[name=out]:checked');
    const card = deck.findIndex((box) => box.checked);
    if (!out || card < 0) return;
    const hand = makes.names[makes.by[out.value][card]];
    text.textContent = (text.dataset.with || '').replace('{hand}', hand);
    text.classList.add('is-new');
  });
};

// The street of all the places (macro/poker_street.html) starts from its next stop, or
// from one's own. A tap on a house opens its line in the table.
const initStreet = (view: HTMLElement): void => {
  const first =
    view.querySelector('.is-stop') || view.querySelector('.is-mine');
  if (first) {
    const at = first.getBoundingClientRect();
    const {left, width} = view.getBoundingClientRect();
    view.scrollLeft += at.left + at.width / 2 - left - width / 2;
  }
  view.addEventListener('click', (event) => {
    const link = (event.target as Element).closest('[href^="#"]');
    if (!link) return;
    const line = document.querySelector(link.getAttribute('href') || '');
    const details = line?.querySelector('details');
    if (details) details.open = true;
  });
};

// Each thing of a place has its sound, for when it moves in and for a tap on it around the
// table. A night's page brings its place again by itself, so all of the page is listened to.
const initHellos = (): void => {
  const signal = pageSignal();
  document.addEventListener(
    'change',
    ({target: box}) => {
      if (!(box instanceof HTMLInputElement) || !box.checked) return;
      if (box.closest('[data-house], .house-ask')) hello(box.id || box.value);
    },
    {signal},
  );
  document.addEventListener(
    'click',
    ({target}) => {
      const thing = (target as Element).closest<HTMLElement>(
        '[tabindex][data-rule]',
      );
      if (thing) hello(thing.dataset.rule || '');
    },
    {signal},
  );
};

export const initHouse = (): void => {
  initHellos();
  const street = document.querySelector<HTMLElement>('[data-street]');
  if (street) initStreet(street);
  const rules = document.querySelector<HTMLFormElement>('[data-house]');
  if (rules) initRules(rules);
  const address = document.querySelector<HTMLFormElement>(
    '[data-house-address]',
  );
  if (address) initAddress(address);
  const swap = document.querySelector<HTMLFormElement>('[data-house-swap]');
  if (swap) initSwap(swap);
};
