// The spots of Poures TV that stand still on a page (macro/still.html), at any size: in the
// room of the band and on its tour.
import {all} from '../common/dom';
import {pageSignal} from '../common/page';
import {fit} from './tv';

export const initStills = (): void => {
  const spots = all('.bk-screen .tv-spot');
  if (!spots.length) return;
  const watch = new ResizeObserver((entries) => {
    for (const {target} of entries) fit(target as HTMLElement);
  });
  for (const spot of spots) watch.observe(spot);
  pageSignal().addEventListener('abort', () => watch.disconnect());
};
