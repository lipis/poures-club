// The homepage's matches: the page comes with the newest ones, and the rest
// are added under them when you scroll near the end of the list.
import htmx from 'htmx.org';
import {becomePage, fetchDocument, visit} from '../common/nav';
import {pageSignal} from '../common/page';

// How far before the end of the list the rest is asked for.
const AHEAD = '800px';

const lastMatch = (list: Element | undefined): string | undefined =>
  Array.from(
    list?.querySelectorAll<HTMLAnchorElement>('.score-h2h') || [],
  ).pop()?.pathname;

export const initMatches = (): void => {
  const more = document.querySelector<HTMLAnchorElement>('[data-matches-more]');
  const shown = document.querySelector('.home-matches .match-list');
  if (!more || !shown) return;
  const signal = pageSignal();
  let loading = false;

  const load = async (): Promise<boolean> => {
    if (loading) return true;
    loading = true;
    more.classList.add('loading');
    const page = await fetchDocument(more.href);
    loading = false;
    more.classList.remove('loading');
    if (signal.aborted) return true;
    const lists = Array.from(
      page?.querySelectorAll('.home-matches .match-list') || [],
    );
    const end = page?.querySelector('[data-matches-end]');
    if (!lists.length || !end) return false;
    observer.disconnect();
    // What is on screen stays as it is, unless a match was added or removed
    // since and the lists no longer meet.
    if (lastMatch(shown) === lastMatch(lists[0])) lists.shift();
    else shown.remove();
    const added = [...lists, end].map((el) => document.importNode(el, true));
    more.replaceWith(...added);
    for (const el of added) htmx.process(el);
    becomePage(more.href);
    return true;
  };

  // Stays on until it works: offline, it tries again the next time you get
  // here.
  const observer = new IntersectionObserver(
    (entries) => {
      if (entries.some((entry) => entry.isIntersecting)) void load();
    },
    {rootMargin: `0px 0px ${AHEAD} 0px`},
  );
  observer.observe(more);
  signal.addEventListener('abort', () => observer.disconnect());

  more.addEventListener('click', (event) => {
    if (event.metaKey || event.ctrlKey || event.shiftKey) return;
    event.preventDefault();
    event.stopImmediatePropagation();
    void load().then((ok) => {
      if (!ok) void visit(more.href);
    });
  });
};
