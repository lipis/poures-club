// A mark next to the name of somebody, wherever it stands on a page (annex_guests.marks()). The
// page says whose, and only to whoever may see it. Names that come in later get theirs too.
import {pageSignal} from '../common/page';

const SKIPPED = 'script, style, textarea, title, svg, option, .annex-mark';
const TAPPED = 'a, button, label, summary';

export const initMarks = (): void => {
  const says = document.querySelector<HTMLElement>('[data-annex-marks]');
  if (!says) return;
  const names = new Set<string>(JSON.parse(says.dataset.annexMarks ?? '[]'));

  const markOf = (inside: boolean): HTMLElement => {
    // Within a link there can be no button, so there it only has a title.
    const mark = document.createElement(inside ? 'span' : 'button');
    mark.className = 'annex-mark bi bi-door-closed-fill';
    mark.title = says.textContent?.trim() ?? '';
    mark.setAttribute('aria-label', mark.title);
    if (inside) mark.setAttribute('role', 'img');
    else {
      mark.setAttribute('type', 'button');
      mark.setAttribute('popovertarget', says.id);
    }
    return mark;
  };

  const look = (): void => {
    const walker = document.createTreeWalker(
      document.body,
      NodeFilter.SHOW_TEXT,
    );
    const found: Text[] = [];
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
      if (names.has(node.nodeValue?.trim() ?? '')) found.push(node as Text);
    }
    for (const node of found) {
      const parent = node.parentElement;
      const next = node.nextSibling;
      if (!parent || parent.closest(SKIPPED)) continue;
      if (next instanceof Element && next.matches('.annex-mark')) continue;
      node.after(markOf(Boolean(parent.closest(TAPPED))));
    }
  };

  let waits = 0;
  const observer = new MutationObserver(() => {
    window.clearTimeout(waits);
    waits = window.setTimeout(look, 60);
  });
  look();
  observer.observe(document.body, {childList: true, subtree: true});
  pageSignal().addEventListener('abort', () => {
    window.clearTimeout(waits);
    observer.disconnect();
  });
};
