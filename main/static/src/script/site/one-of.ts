// One of a few, never two (macro/one_of.html): after a tap on a pill comes the
// field that goes with it, if there is one, so the cursor goes there.
export const initOneOf = (root: ParentNode = document): void => {
  for (const group of root.querySelectorAll<HTMLElement>('.one-of')) {
    // Only for a tap: the arrow keys go through the pills one by one.
    let tapped = false;
    group.addEventListener('pointerdown', () => {
      tapped = true;
    });
    group.addEventListener('keydown', () => {
      tapped = false;
    });
    group.addEventListener('change', (event) => {
      const pick = event.target;
      if (!tapped || !(pick instanceof HTMLInputElement)) return;
      if (pick.type !== 'radio') return;
      const field = [
        ...group.querySelectorAll<HTMLInputElement>('input[type="text"]'),
      ].find((input) => input.offsetParent);
      // What they had is for the other pick: typing takes its place.
      field?.focus();
      field?.select();
    });
  }
};
