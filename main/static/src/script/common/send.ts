// Sends an address to somebody: with the phone's own share sheet, or, in a browser
// without one, as a copy, and then the button says so: a tick for its icon and, with
// data-copied, those words for its own.
const COPIED_MS = 1600;

const sayCopied = async (button: HTMLElement): Promise<void> => {
  const icon = button.querySelector('.bi');
  if (icon?.classList.contains('bi-check-lg')) return; // it does already
  const tick = (copied: boolean): void => {
    icon?.classList.toggle('bi-check-lg', copied);
    icon?.classList.toggle('bi-share', !copied);
  };
  const {copied} = button.dataset;
  const label = copied ? button.querySelector('span:last-child') : null;
  const words = label?.textContent ?? '';
  tick(true);
  if (label) label.textContent = copied ?? '';
  await new Promise((done) => window.setTimeout(done, COPIED_MS));
  tick(false);
  if (label) label.textContent = words;
};

/** Whether it went out. Call it right at the tap, or the browser won't share. */
export const send = async (
  button: HTMLElement,
  url: string,
  text?: string,
): Promise<boolean> => {
  if (navigator.share) {
    const title = button.dataset.title || document.title;
    try {
      await navigator.share(text ? {text, url} : {title, url});
      return true;
    } catch (error) {
      // They closed the share sheet, or it is open already.
      const {name} = error as Error;
      if (name === 'AbortError' || name === 'InvalidStateError') return false;
    }
  }
  try {
    await navigator.clipboard.writeText(text ? `${text} ${url}` : url);
  } catch {
    return false;
  }
  await sayCopied(button);
  return true;
};
