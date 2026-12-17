// Install the site as an app (PWA), and keep the installed app up to date.
// - Registers the service worker (/sw.js, a new one with every deploy).
// - Android and desktop Chrome/Edge: keeps the browser's install prompt and fires it
//   from our own buttons (header chip, sheet, /app/ page) in one tap.
// - iPhone/iPad: no prompt exists, so the sheet shows the Share > Add to Home Screen
//   steps, with the Share button's place for Safari, Chrome or Firefox.
// - In-app browsers (Instagram, Facebook, Gmail...) can't install: ask to open the
//   page in Safari/Chrome and offer to copy the link.
// - Only signed-in players get the prompts (header button, sheet). Closing the sheet is
//   saved on their account (POST /app/state/) and the prompts come back after 30 days;
//   once the app is installed or opened as an app, they stop for good.
// - When a new version is deployed, the open page offers "Reload".
// Nothing install-related shows inside the installed app.
window.initInstall = () => {
  const nav = window.navigator;
  const ua = nav.userAgent;
  const html = document.documentElement;
  const sheet = document.getElementById('install-sheet');
  const toast = document.getElementById('app-toast');
  const strings = (document.getElementById('app-strings') || {}).dataset || {};
  const standalone = window.matchMedia('(display-mode: standalone)').matches || nav.standalone === true;
  const isIOS = /iphone|ipad|ipod/i.test(ua) || (nav.platform === 'MacIntel' && nav.maxTouchPoints > 1);
  const isAndroid = /android/i.test(ua);
  const isPhone = window.matchMedia('(pointer: coarse)').matches && window.innerWidth < 900;
  const inApp = /FBAN|FBAV|FB_IAB|Instagram|Line\/|MicroMessenger|GSA\/|LinkedInApp|Snapchat|TikTok|Twitter|\bwv\)/i.test(ua);
  const iosBrowser = /CriOS|EdgiOS/.test(ua) ? 'chrome' : (/FxiOS/.test(ua) ? 'firefox' : 'safari');
  let deferredPrompt = null;
  let installed = standalone;

  // Toast ---------------------------------------------------------------------
  const showToast = (text, action) => {
    if (!toast) return;
    toast.querySelector('[data-toast-text]').textContent = text;
    const button = toast.querySelector('[data-toast-action]');
    button.hidden = !action;
    button.onclick = action || null;
    toast.hidden = false;
    window.requestAnimationFrame(() => toast.classList.add('open'));
    if (!action) {
      window.setTimeout(() => {
        toast.classList.remove('open');
        window.setTimeout(() => { toast.hidden = true; }, 250);
      }, 4000);
    }
  };

  // Service worker and updates -----------------------------------------------
  if ('serviceWorker' in nav) {
    const offerReload = (worker) => {
      showToast(strings.update, () => worker.postMessage('skip-waiting'));
    };
    let reloading = false;
    nav.serviceWorker.addEventListener('controllerchange', () => {
      if (reloading) return;
      reloading = true;
      window.location.reload();
    });
    window.addEventListener('load', () => {
      nav.serviceWorker.register('/sw.js').then((registration) => {
        // Only offer a reload when a previous version was running this page.
        if (registration.waiting && nav.serviceWorker.controller) offerReload(registration.waiting);
        registration.addEventListener('updatefound', () => {
          const worker = registration.installing;
          if (!worker) return;
          worker.addEventListener('statechange', () => {
            if (worker.state === 'installed' && nav.serviceWorker.controller) offerReload(worker);
          });
        });
        // Installed apps stay open for days: look for a new version when they come back.
        document.addEventListener('visibilitychange', () => {
          if (document.visibilityState === 'visible') registration.update().catch(() => {});
        });
      }).catch(() => {});
    });
  }

  // Install --------------------------------------------------------------------
  const platform = isIOS ? 'ios' : (isAndroid ? 'android' : 'desktop');
  html.classList.add('platform-' + platform);
  if (standalone) {
    html.classList.add('is-app');
    // Opened from the home screen: remember it, so the prompts stop everywhere.
    if (sheet && sheet.dataset.signedIn === '1') {
      try {
        if (!window.sessionStorage.getItem('app-installed-saved')) {
          window.sessionStorage.setItem('app-installed-saved', '1');
          window.fetch('/app/state/', {
            method: 'POST', credentials: 'same-origin',
            headers: {'Content-Type': 'application/json'}, body: '{"state": "installed"}',
          }).catch(() => {});
        }
      } catch (e) {}
    }
  }

  const signedIn = !!sheet && sheet.dataset.signedIn === '1';
  let autoOpen = !!sheet && sheet.dataset.auto === '1';
  const saveState = (state) => {
    if (!signedIn) return;
    window.fetch('/app/state/', {
      method: 'POST',
      credentials: 'same-origin',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({state: state}),
    }).catch(() => {});
  };

  const mode = () => {
    if (installed) return 'installed';
    if (deferredPrompt) return 'prompt';
    if (inApp) return 'inapp';
    if (isIOS) return 'ios';
    return 'manual';
  };

  const refreshPage = () => {
    // Buttons that fire the browser's prompt, and the /app/ page state.
    document.querySelectorAll('[data-install-go]').forEach((button) => {
      if (!sheet || !sheet.contains(button)) button.hidden = !deferredPrompt;
    });
    document.querySelectorAll('[data-app-installed]').forEach((el) => { el.hidden = !installed; });
    document.querySelectorAll('.app-platform[data-platform="' + platform + '"]').forEach((el) => {
      el.classList.add('current');
      const you = el.querySelector('.app-platform-you');
      if (you) you.hidden = false;
    });
    if (sheet) sheet.setAttribute('data-mode', mode());
  };

  const show = () => {
    if (!sheet) return;
    refreshPage();
    sheet.hidden = false;
    window.requestAnimationFrame(() => sheet.classList.add('open'));
  };

  const hide = (remember) => {
    if (!sheet) return;
    sheet.classList.remove('open');
    window.setTimeout(() => { sheet.hidden = true; }, 250);
    if (remember && !installed) {
      autoOpen = false;
      html.classList.add('install-hidden');
      saveState('hidden');
    }
  };

  const install = () => {
    if (!deferredPrompt) {
      show();
      return;
    }
    deferredPrompt.prompt();
    deferredPrompt.userChoice.then((choice) => {
      deferredPrompt = null;
      if (choice && choice.outcome === 'dismissed') hide(true);
      refreshPage();
    });
  };

  if (sheet) {
    const hint = sheet.querySelector('[data-install-hint]');
    if (hint) hint.textContent = sheet.dataset['hint' + iosBrowser.charAt(0).toUpperCase() + iosBrowser.slice(1)] || '';
    const browser = sheet.querySelector('[data-install-browser]');
    if (browser) browser.textContent = isIOS ? 'Safari' : 'Chrome';
    sheet.querySelector('[data-install-close]').addEventListener('click', () => hide(true));
    const copy = sheet.querySelector('[data-install-copy]');
    if (copy) {
      copy.addEventListener('click', () => {
        const url = window.location.origin + '/';
        const done = () => { copy.textContent = copy.dataset.copied; };
        if (nav.clipboard) nav.clipboard.writeText(url).then(done, () => window.prompt('', url));
        else window.prompt('', url);
      });
    }
  }

  document.querySelectorAll('[data-install-go]').forEach((button) => {
    button.addEventListener('click', install);
  });
  document.querySelectorAll('[data-install-open]').forEach((link) => {
    link.addEventListener('click', (event) => {
      if (!sheet) return;
      event.preventDefault();
      if (deferredPrompt) install();
      else show();
    });
  });

  window.addEventListener('beforeinstallprompt', (event) => {
    event.preventDefault();
    deferredPrompt = event;
    refreshPage();
    if (isPhone && !standalone && autoOpen && !html.classList.contains('app-page')) {
      window.setTimeout(show, 2500);
    }
  });

  window.addEventListener('appinstalled', () => {
    deferredPrompt = null;
    installed = true;
    html.classList.add('is-installed');
    saveState('installed');
    refreshPage();
    hide(false);
    showToast(strings.installed);
  });

  refreshPage();
  if (!standalone && (isIOS || inApp) && isPhone && autoOpen && !html.classList.contains('app-page')) {
    window.setTimeout(show, 2500);
  }
};
