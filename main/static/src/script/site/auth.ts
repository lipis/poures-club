import {all} from '../common/dom';

export const initAuth = (): void => {
  // "Keep me signed in" adds remember=true to every provider link.
  const box = document.querySelector<HTMLInputElement>('.remember input');
  if (!box) return;
  const update = (): void => {
    for (const link of all<HTMLAnchorElement>('.auth-provider')) {
      const href = link.href.replace('&remember=true', '');
      link.href = box.checked ? `${href}&remember=true` : href;
    }
  };
  box.addEventListener('change', update);
  update();
};
