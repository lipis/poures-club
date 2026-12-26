// The admins' Share in the phones' bottom bar (bit/header.html): it opens the
// phone's own share sheet with the address of the page they are on. The
// address is read at the tap, because pages change it as they go (filters,
// a #section). A browser that can't share copies it, and the icon says so
// with a tick.
import {on} from '../common/dom';

export const initSharePage = (): void => {
  on('click', '[data-share-page]', (_event, button) => {
    const url = window.location.href;
    if (navigator.share) {
      // Closing the share sheet is no error.
      navigator.share({title: document.title, url}).catch(() => undefined);
      return;
    }
    const icon = button.querySelector('.bi');
    const tick = (copied: boolean): void => {
      icon?.classList.toggle('bi-check-lg', copied);
      icon?.classList.toggle('bi-share', !copied);
    };
    void navigator.clipboard?.writeText(url).then(
      () => {
        tick(true);
        window.setTimeout(() => tick(false), 1600);
      },
      () => undefined,
    );
  });
};
