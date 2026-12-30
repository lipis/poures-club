// Wherever there is a button of Google to sign in with. Inside another app it can't work, so
// the way out of the app takes its place (way_out in macro/utils.html).
import {all, on} from '../common/dom';
import {insideApp, wayOut} from '../common/in-app';

export const initAuth = (): void => {
  if (!insideApp()) return;
  for (const button of all('.auth-provider, [data-to-google]'))
    button.hidden = true;
  for (const box of all('.auth-inside')) box.hidden = false;
  for (const link of all<HTMLAnchorElement>('[data-way-out]')) {
    link.href = wayOut();
  }
  // The one on top goes straight to Google: here to the page that says why not.
  const top = document.querySelector<HTMLAnchorElement>('.topbar-signin');
  if (top) top.href = top.href.replace(/\/signin\/\w+\//, '/signin/');
};

export const initAuthOnce = (): void => {
  on('click', '[data-copy-page]', async (_event, button) => {
    try {
      await navigator.clipboard.writeText(location.href);
      button.textContent = button.dataset.copied || '';
    } catch {
      window.prompt('', location.href);
    }
  });
};
