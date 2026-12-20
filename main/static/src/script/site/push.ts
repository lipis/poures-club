// Phone notifications (push.py) for challenges and matches: the one switch on /profile/.
// - Android and computers: one tap, the browser asks, done.
// - iPhone/iPad: only once the site is on the Home Screen (iOS 16.4+), so outside
//   the app the box says how, with a link to /app/.
// - Turning them on saves this device (POST /app/push/) and the server sends a first
//   notification right away; turning them off deletes this device only.
// The box states (data-state): ios, denied, off, on; .busy while it works. No box: not supported.
export const initPush = (): void => {
  const box = document.getElementById('push');
  if (!box) return;
  const nav = window.navigator;
  const isIOS =
    /iphone|ipad|ipod/i.test(nav.userAgent) ||
    (nav.platform === 'MacIntel' && nav.maxTouchPoints > 1);
  const standalone =
    window.matchMedia('(display-mode: standalone)').matches ||
    nav.standalone === true;
  const supported =
    'serviceWorker' in nav &&
    'PushManager' in window &&
    'Notification' in window;
  const button = box.querySelector<HTMLButtonElement>('[data-push-toggle]');
  if (!button) return;
  const set = (state: string): void => {
    box.dataset.state = state;
    box.hidden = false;
    box.classList.remove('busy');
    button.disabled = false;
  };
  const busy = (): void => {
    box.classList.add('busy');
    button.disabled = true;
  };

  if (!supported) {
    if (isIOS && !standalone) set('ios');
    return;
  }
  if (window.Notification.permission === 'denied') {
    set('denied');
    return;
  }

  const raw = box.dataset.key || '';
  const key = Uint8Array.from(
    window.atob(
      raw.replace(/-/g, '+').replace(/_/g, '/') +
        '='.repeat((4 - (raw.length % 4)) % 4),
    ),
    (c) => c.charCodeAt(0),
  );
  const save = (body: object): Promise<void> =>
    window
      .fetch('/app/push/', {
        method: 'POST',
        credentials: 'same-origin',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(body),
      })
      .then((response) => {
        if (!response.ok) throw new Error(String(response.status));
      });
  const registration = () =>
    nav.serviceWorker
      .register('/sw.js', {scope: '/'})
      .then(() => nav.serviceWorker.ready);

  registration()
    .then((reg) => reg.pushManager.getSubscription())
    .then((sub) => {
      // Keep the server in step: a device that's on here is saved there too.
      if (sub)
        save({on: true, subscription: sub.toJSON(), quiet: true}).catch(
          () => {},
        );
      set(sub ? 'on' : 'off');
    })
    .catch(() => set('off'));

  button.addEventListener('click', () => {
    const turnOn = box.dataset.state !== 'on';
    busy();
    if (turnOn) {
      // Ask in the tap itself: Safari only asks from a tap.
      window.Notification.requestPermission()
        .then((permission) => {
          if (permission !== 'granted') throw new Error(permission);
          return registration();
        })
        .then((reg) =>
          reg.pushManager.subscribe({
            userVisibleOnly: true,
            applicationServerKey: key,
          }),
        )
        .then((sub) => save({on: true, subscription: sub.toJSON()}))
        .then(() => set('on'))
        .catch(() =>
          set(window.Notification.permission === 'denied' ? 'denied' : 'off'),
        );
    } else {
      registration()
        .then((reg) => reg.pushManager.getSubscription())
        .then((sub) => {
          if (!sub) return null;
          const endpoint = sub.endpoint;
          return sub
            .unsubscribe()
            .then(() => save({on: false, endpoint: endpoint}));
        })
        .then(() => set('off'))
        .catch(() => set('on'));
    }
  });
};
