// The question about Instagram on the homepage (bit/instagram_ask.html): the tag on the
// small story is the name as they type it, in the way that it is kept (instagram.py).
const BEFORE = /^.*instagram\.com\/(?:stories\/|_u\/)?/i;

export const initInstagram = (): void => {
  const card = document.querySelector('[data-instagram-ask]');
  const input = card?.querySelector<HTMLInputElement>('input[name=name]');
  const tag = card?.querySelector<HTMLElement>('[data-instagram-tag]');
  if (!input || !tag) return;
  const show = (): void => {
    const [name] = input.value
      .trim()
      .replace(BEFORE, '')
      .replace(/^@+\s*/, '')
      .toLowerCase()
      .split(/[\s/?#]/);
    tag.textContent = `@${name || tag.dataset.empty}`;
  };
  input.addEventListener('input', show);
  show(); // the browser may have kept what they had typed
};
