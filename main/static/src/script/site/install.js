// Install the site as an app (PWA).
// - Registers the service worker, which makes the site installable.
// - Android and desktop Chrome/Edge: keeps the browser's install prompt and
//   fires it from our own "Εγκατάσταση" button.
// - iPhone/iPad: there is no prompt, so it shows the Share > Add to Home Screen steps.
// The sheet opens by itself once on phones (again 3 weeks after it was closed)
// and any time from the footer link. It never shows inside the installed app.
window.initInstall = () => {
  const DISMISS_KEY = 'install-dismissed';
  const DISMISS_DAYS = 21;
  const sheet = document.getElementById('install-sheet');
  const standalone = window.matchMedia('(display-mode: standalone)').matches || window.navigator.standalone === true;
  const ua = window.navigator.userAgent;
  const isIOS = /iphone|ipad|ipod/i.test(ua) || (window.navigator.platform === 'MacIntel' && window.navigator.maxTouchPoints > 1);
  const isPhone = window.matchMedia('(pointer: coarse)').matches && window.innerWidth < 900;
  let deferredPrompt = null;

  if ('serviceWorker' in window.navigator) {
    window.addEventListener('load', () => {
      window.navigator.serviceWorker.register('/sw.js').catch(() => {});
    });
  }

  if (standalone) {
    document.documentElement.classList.add('is-app');
    return;
  }
  if (!sheet) return;

  const recentlyDismissed = () => {
    try {
      const at = parseInt(window.localStorage.getItem(DISMISS_KEY) || '0', 10);
      return Date.now() - at < DISMISS_DAYS * 24 * 3600 * 1000;
    } catch (e) {
      return false;
    }
  };

  const mode = () => {
    if (deferredPrompt) return 'prompt';
    if (isIOS) return 'ios';
    return 'manual';
  };

  const show = () => {
    sheet.setAttribute('data-mode', mode());
    sheet.hidden = false;
    window.requestAnimationFrame(() => sheet.classList.add('open'));
  };

  const hide = (remember) => {
    sheet.classList.remove('open');
    window.setTimeout(() => { sheet.hidden = true; }, 250);
    if (remember) {
      try { window.localStorage.setItem(DISMISS_KEY, String(Date.now())); } catch (e) {}
    }
  };

  const autoShow = () => {
    if (isPhone && !recentlyDismissed()) window.setTimeout(show, 2500);
  };

  window.addEventListener('beforeinstallprompt', (event) => {
    event.preventDefault();
    deferredPrompt = event;
    if (!sheet.hidden) sheet.setAttribute('data-mode', 'prompt');
    autoShow();
  });

  window.addEventListener('appinstalled', () => {
    deferredPrompt = null;
    hide(true);
  });

  if (isIOS) autoShow();

  sheet.querySelector('[data-install-close]').addEventListener('click', () => hide(true));
  sheet.querySelector('[data-install-go]').addEventListener('click', () => {
    if (!deferredPrompt) return;
    deferredPrompt.prompt();
    deferredPrompt.userChoice.then(() => {
      deferredPrompt = null;
      hide(true);
    });
  });

  document.querySelectorAll('[data-install-open]').forEach((link) => {
    link.addEventListener('click', (event) => {
      event.preventDefault();
      show();
    });
  });
};
