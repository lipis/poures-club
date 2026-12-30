import {every, pageSignal} from './page';

const LOOK_EVERY = 5000;

/** The screen doesn't go to sleep for as long as this says so, or until the page is left. It is
 * asked for again and again: the browser takes it back by itself as soon as nobody sees the
 * page, and doesn't give it when the battery is low. */
export const keepAwake = (isOn: () => boolean = () => true): void => {
  const signal = pageSignal();
  let lock: WakeLockSentinel | undefined;
  let isAsking = false;
  const look = async (): Promise<void> => {
    if (isAsking) return;
    if (signal.aborted || document.hidden || !isOn()) {
      void lock?.release();
      lock = undefined;
      return;
    }
    if (lock && !lock.released) return;
    isAsking = true;
    lock = await navigator.wakeLock?.request('screen').catch(() => undefined);
    isAsking = false;
    if (signal.aborted) void lock?.release();
  };
  void look();
  every(() => void look(), LOOK_EVERY);
  document.addEventListener('visibilitychange', () => void look(), {signal});
  signal.addEventListener('abort', () => void look());
};
