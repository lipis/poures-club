// Install the site as an app (PWA), and keep the installed app up to date.
// - Registers the service worker (/sw.js, a new one with every deploy).
// - Android and desktop Chrome/Edge: keeps the browser's install prompt and fires it
//   from our own buttons (header chip, sheet, /app/ page) in one tap.
// - iPhone/iPad: no prompt exists, so the sheet shows the Share > Add to Home Screen
//   steps, with the Share button's place for each browser. Safari moved it into a
//   menu next to the address in iOS 26 (•••) and iOS 27 (three lines), unless the
//   tab bar is set to Bottom or Top. No button of ours can stand in for it: the
//   share sheet a page opens isn't known to have Add to Home Screen.
// - In-app browsers (Instagram, Facebook, Gmail...) can't install: ask to open the
//   page in Safari/Chrome and offer to copy the link.
// - Only signed-in members get the prompts: the header chip (always, until they install),
//   the homepage card and, on phones, the sheet popping up. Closing the card or the sheet
//   is saved on their account (POST /app/state/) and both come back after 7 days;
//   once the app is installed or opened as an app, everything stops for good.
// - New versions apply on their own, with no prompt: the next page load is the new
//   version, and an app left open in the background reloads when it comes back,
//   unless the player has started filling in a form, is watching a chess game or has
//   something open over the page.
// Nothing install-related shows inside the installed app.
interface BeforeInstallPromptEvent extends Event {
  prompt(): Promise<void>;
  userChoice: Promise<{outcome: 'accepted' | 'dismissed'}>;
}

import {isCovered, on} from '../common/dom';

// Shows the right install buttons on a page that htmx just swapped in.
let refreshInstall = (): void => {};
export const installPage = (): void => {
  inUse = false;
  refreshInstall();
};

// Something on this page would be lost with a reload.
let inUse = false;

// Runs once per visit: the sheet and the toast are kept across page swaps
// (hx-preserve), and the buttons in the pages are handled by delegation.
export const initInstall = (): void => {
  const nav = window.navigator;
  const ua = nav.userAgent;
  const html = document.documentElement;
  const sheet = document.getElementById('install-sheet');
  const toast = document.getElementById('app-toast');
  const strings = document.getElementById('app-strings')?.dataset ?? {};
  const standalone =
    window.matchMedia('(display-mode: standalone)').matches ||
    nav.standalone === true;
  const isIOS =
    /iphone|ipad|ipod/i.test(ua) ||
    (nav.platform === 'MacIntel' && nav.maxTouchPoints > 1);
  const isAndroid = /android/i.test(ua);
  const isPhone =
    window.matchMedia('(pointer: coarse)').matches && window.innerWidth < 900;
  const inApp =
    /FBAN|FBAV|FB_IAB|Instagram|Line\/|MicroMessenger|GSA\/|LinkedInApp|Snapchat|TikTok|Twitter|\bwv\)/i.test(
      ua,
    );
  // Safari's own version is the true one: the iOS in its user agent is frozen.
  const safari = Number(/iphone.*version\/(\d+)/i.exec(ua)?.[1] ?? 0);
  const iosBrowser = /EdgiOS/.test(ua)
    ? 'edge'
    : /CriOS|FxiOS/.test(ua)
      ? 'chrome'
      : safari >= 27
        ? 'safari27'
        : safari === 26
          ? 'safari26'
          : 'safari';
  let deferredPrompt: BeforeInstallPromptEvent | null = null;
  let installed = standalone;

  // Toast ---------------------------------------------------------------------
  const showToast = (text = ''): void => {
    if (!toast) return;
    const label = toast.querySelector('[data-toast-text]');
    if (label) label.textContent = text;
    toast.hidden = false;
    window.requestAnimationFrame(() => toast.classList.add('open'));
    window.setTimeout(() => {
      toast.classList.remove('open');
      window.setTimeout(() => {
        toast.hidden = true;
      }, 250);
    }, 4000);
  };

  // Service worker and updates -----------------------------------------------
  // A new worker takes over by itself (sw.js). Links and the next app launch load
  // the new version anyway; here we only catch the page that stays open: when it
  // comes back to the screen after an update, reload it, unless the player has
  // typed or picked something in a form on it (e.g. logging a match) or moved a
  // chess game along (site/replay.ts), which would start over.
  if ('serviceWorker' in nav) {
    let controlled = !!nav.serviceWorker.controller;
    let updated = false;
    // Typing, picking or tapping anything inside one (the match form uses buttons).
    const touched = (event: Event): void => {
      const target = event.target as Element | null;
      if (target?.closest?.('form, [data-replay]')) inUse = true;
    };
    ['input', 'change', 'click'].forEach((type) =>
      document.addEventListener(type, touched, true),
    );
    document.addEventListener(
      'submit',
      () => {
        inUse = false;
      },
      true,
    );
    let returnedAt = 0;
    const reloadIfIdle = () => {
      if (!inUse && !isCovered()) window.location.reload();
    };
    nav.serviceWorker.addEventListener('controllerchange', () => {
      // The first install also claims the page: that is not an update.
      if (!controlled) {
        controlled = true;
        return;
      }
      updated = true;
      // The update was found just as the app came back: nobody has used it yet.
      if (Date.now() - returnedAt < 10000) reloadIfIdle();
    });
    const register = () => {
      nav.serviceWorker
        .register('/sw.js')
        .then((registration) => {
          // Installed apps stay open for days: look for a new version when they come back.
          document.addEventListener('visibilitychange', () => {
            if (document.visibilityState !== 'visible') return;
            if (updated) {
              reloadIfIdle();
              return;
            }
            returnedAt = Date.now();
            registration.update().catch(() => {});
          });
        })
        .catch(() => {});
    };
    // Register after the page has loaded (this may run after 'load' already fired).
    if (document.readyState === 'complete') register();
    else window.addEventListener('load', register);
  }

  // Install --------------------------------------------------------------------
  const platform = isIOS ? 'ios' : isAndroid ? 'android' : 'desktop';
  html.classList.add(`platform-${platform}`);
  if (standalone) {
    html.classList.add('is-app');
    // Opened from the home screen: remember it, so the prompts stop everywhere.
    if (sheet && sheet.dataset.signedIn === '1') {
      try {
        if (!window.sessionStorage.getItem('app-installed-saved')) {
          window.sessionStorage.setItem('app-installed-saved', '1');
          window
            .fetch('/app/state/', {
              method: 'POST',
              credentials: 'same-origin',
              headers: {'Content-Type': 'application/json'},
              body: '{"state": "installed"}',
            })
            .catch(() => {});
        }
      } catch (_e) {}
    }
  }

  const signedIn = !!sheet && sheet.dataset.signedIn === '1';
  let autoOpen = !!sheet && sheet.dataset.auto === '1';
  const saveState = (state: string): void => {
    if (!signedIn) return;
    window
      .fetch('/app/state/', {
        method: 'POST',
        credentials: 'same-origin',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({state: state}),
      })
      .catch(() => {});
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
    document
      .querySelectorAll<HTMLElement>('[data-install-go]')
      .forEach((button) => {
        if (!sheet?.contains(button)) button.hidden = !deferredPrompt;
      });
    document
      .querySelectorAll<HTMLElement>('[data-app-installed]')
      .forEach((el) => {
        el.hidden = !installed;
      });
    document
      .querySelectorAll(`.app-platform[data-platform="${platform}"]`)
      .forEach((el) => {
        el.classList.add('current');
        const you = el.querySelector<HTMLElement>('.app-platform-you');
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

  const hideCard = () => {
    const card = document.querySelector<HTMLElement>('[data-install-card]');
    if (!card) return;
    card.classList.add('is-leaving');
    window.setTimeout(() => {
      card.hidden = true;
    }, 250);
  };

  const hide = (remember: boolean): void => {
    if (!sheet) return;
    sheet.classList.remove('open');
    window.setTimeout(() => {
      sheet.hidden = true;
    }, 250);
    if (remember && !installed) {
      hideCard();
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
    sheet
      .querySelectorAll<HTMLElement>('[data-install-share]')
      .forEach((step) => {
        step.hidden = step.dataset.installShare !== iosBrowser;
      });
    // The drawings are of an iPhone's bars; an iPad's are laid out differently.
    if (!/iphone/i.test(ua))
      sheet.querySelectorAll('.install-bar').forEach((bar) => {
        bar.remove();
      });
    const browser = sheet.querySelector('[data-install-browser]');
    if (browser) browser.textContent = isIOS ? 'Safari' : 'Chrome';
    sheet
      .querySelector('[data-install-close]')
      ?.addEventListener('click', () => hide(true));
    // The sheet is kept across pages: it would cover the guide it opens.
    sheet
      .querySelector('.install-more')
      ?.addEventListener('click', () => hide(false));
    const copy = sheet.querySelector<HTMLElement>('[data-install-copy]');
    if (copy) {
      copy.addEventListener('click', () => {
        const url = `${window.location.origin}/`;
        const done = () => {
          copy.textContent = copy.dataset.copied || '';
        };
        if (nav.clipboard)
          nav.clipboard.writeText(url).then(done, () => window.prompt('', url));
        else window.prompt('', url);
      });
    }
  }

  on('click', '[data-install-go]', install);
  on('click', '[data-install-later]', () => {
    hideCard();
    autoOpen = false;
    saveState('hidden');
  });
  // The homepage card already asks: don't pop the sheet up on top of it.
  if (document.querySelector('[data-install-card]') && !standalone) {
    autoOpen = false;
  }
  on('click', '[data-install-open]', (event) => {
    if (!sheet) return;
    event.preventDefault();
    if (deferredPrompt) install();
    else show();
  });

  window.addEventListener('beforeinstallprompt', (event) => {
    event.preventDefault();
    deferredPrompt = event as BeforeInstallPromptEvent;
    refreshPage();
    if (
      isPhone &&
      !standalone &&
      autoOpen &&
      !html.classList.contains('app-page')
    ) {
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
    hideCard();
    showToast(strings.installed);
  });

  refreshInstall = refreshPage;
  refreshPage();
  if (
    !standalone &&
    (isIOS || inApp) &&
    isPhone &&
    autoOpen &&
    !html.classList.contains('app-page')
  ) {
    window.setTimeout(show, 2500);
  }
};
