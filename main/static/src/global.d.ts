import type {every, pageSignal} from './script/common/page';
import type {EloChart, initSeg} from './script/site/elo-chart';

declare global {
  interface Window {
    EloChart: typeof EloChart;
    initSeg: typeof initSeg;
    page: {every: typeof every; signal: typeof pageSignal};
  }
  interface Navigator {
    /** iOS Safari: true when opened from the Home Screen. */
    standalone?: boolean;
  }
}
