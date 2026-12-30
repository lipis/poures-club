// A page can say that somebody has it in front of them, which the server can't know: it may
// only have been fetched ahead (nav.ts). It has a form with data-opened, and that goes by itself.
export const initOpened = (): void => {
  const form = document.querySelector<HTMLFormElement>('[data-opened]');
  if (!form) return;
  window
    .fetch(form.action, {
      method: 'POST',
      body: new FormData(form),
      credentials: 'same-origin',
      keepalive: true,
    })
    .catch(() => {});
};
