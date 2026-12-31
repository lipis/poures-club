// A new one of the Bulldogs (bulldogs_evening.html): nobody eats at the hour of the beers, so
// until they pick an hour it is the usual one of whatever they say that it is.
export const initBulldogs = (): void => {
  const form = document.querySelector<HTMLFormElement>('[data-dogs-new]');
  const at = form?.querySelector<HTMLSelectElement>('[name="at"]');
  const was = form?.querySelector<HTMLInputElement>('[name="at_was"]');
  if (!form || !at || !was) return;
  form.addEventListener('change', (event) => {
    const pick = event.target;
    if (!(pick instanceof HTMLInputElement) || !pick.dataset.at) return;
    if (at.value === was.value) at.value = was.value = pick.dataset.at;
  });
};
