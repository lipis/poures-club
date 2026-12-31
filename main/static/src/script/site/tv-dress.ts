// A TV stays on for a whole evening, and the site gets a new version in the meantime. Whatever is
// new on the channel comes from the server at once, and the page that is open has no styles for it.
// So the server says which ones are of today (/tv/room/) and the page puts them on while it plays:
// first the new ones, and once they are here the old ones go. The script stays the one that the
// page came with, until somebody loads it again.
const STYLES = 'link[rel=stylesheet][href^="/p/dist/"]';

// While a new version goes up the old one still answers now and then, and nobody changes back.
const worn = new Set<string>();

/** href: the styles that every page gets now. Nothing when this one has them. */
export const wear = (href: string): void => {
  const [old, next] = document.head.querySelectorAll<HTMLLinkElement>(STYLES);
  const has = old?.getAttribute('href');
  if (!href || !has || next || href === has || worn.has(href)) return;
  const link = old.cloneNode() as HTMLLinkElement;
  link.href = href;
  link.addEventListener('load', () => {
    worn.add(has);
    old.remove();
  });
  // No signal, or they aren't up yet: the page keeps what it has, and hears of them again.
  link.addEventListener('error', () => link.remove());
  old.after(link);
};
