// Makes one piece of the page look like another, touching only what differs. What
// stays keeps its element, so CSS can move it to its new place, and a picture isn't
// loaded again. Children are matched by id, then in order. Whatever a script draws by
// itself carries data-keep, and is left alone. What somebody has opened stays open.
const same = (a: Node, b: Node): boolean =>
  a.nodeName === b.nodeName &&
  (!(a instanceof Element) || a.id === (b as Element).id);

const morphAttributes = (old: Element, fresh: Element): void => {
  const canOpen = old.matches('dialog, details');
  for (const {name} of Array.from(old.attributes)) {
    if (name === 'open' && canOpen) continue;
    if (!fresh.hasAttribute(name)) old.removeAttribute(name);
  }
  for (const {name, value} of Array.from(fresh.attributes)) {
    if (old.getAttribute(name) !== value) old.setAttribute(name, value);
  }
};

export const morph = (old: Element, fresh: Element): void => {
  if (old.hasAttribute('data-keep')) return;
  morphAttributes(old, fresh);
  let at = old.firstChild;
  for (const child of Array.from(fresh.childNodes)) {
    let match: ChildNode | null = at && same(at, child) ? at : null;
    if (!match && child instanceof Element && child.id) {
      match =
        Array.from(old.children).find((element) => element.id === child.id) ??
        null;
    }
    if (!match) {
      old.insertBefore(document.importNode(child, true), at);
      continue;
    }
    if (match === at) at = at.nextSibling;
    else old.insertBefore(match, at);
    if (match instanceof Element) morph(match, child as Element);
    else if (match.nodeValue !== child.nodeValue) {
      match.nodeValue = child.nodeValue;
    }
  }
  while (at) {
    const next: ChildNode | null = at.nextSibling;
    at.remove();
    at = next;
  }
};

/** The one element some HTML is, ready to be morphed into. */
export const parse = (html: string): HTMLElement | null => {
  const template = document.createElement('template');
  template.innerHTML = html;
  return template.content.firstElementChild as HTMLElement | null;
};
