import type {EloChart, initSeg} from './script/site/elo-chart';

declare global {
  interface Window {
    EloChart: typeof EloChart;
    initSeg: typeof initSeg;
  }
  interface Navigator {
    /** iOS Safari: true when opened from the Home Screen. */
    standalone?: boolean;
  }
}
