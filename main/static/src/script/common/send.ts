// Sends an address to somebody: with the phone's own share sheet, or, in a browser
// without one, as a copy, and then the button says so with a tick for its icon.
const COPIED_MS = 1600;

const sayCopied = (button: HTMLElement): void => {
  const icon = button.querySelector('.bi');
  const tick = (copied: boolean): void => {
    icon?.classList.toggle('bi-check-lg', copied);
    icon?.classList.toggle('bi-share', !copied);
  };
  tick(true);
  window.setTimeout(() => tick(false), COPIED_MS);
};

/** Call it right at the tap, or the browser won't share. */
export const send = async (
  button: HTMLElement,
  url: string,
  text?: string,
): Promise<void> => {
  if (navigator.share) {
    const title = button.dataset.title || document.title;
    try {
      await navigator.share(text ? {text, url} : {title, url});
      return;
    } catch (error) {
      // They closed the share sheet, or it is open already.
      const {name} = error as Error;
      if (name === 'AbortError' || name === 'InvalidStateError') return;
    }
  }
  try {
    await navigator.clipboard.writeText(text ? `${text} ${url}` : url);
  } catch {
    return;
  }
  sayCopied(button);
};
