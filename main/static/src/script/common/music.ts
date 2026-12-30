// One thing with music at a time. Whatever starts says so, and what was on before it, even
// since another page (site/dj-player.ts), hears it and stops.
const STARTS = 'music-starts';

export const musicStarts = (): void => {
  document.dispatchEvent(new Event(STARTS));
};

export const onMusic = (stop: () => void): void =>
  document.addEventListener(STARTS, stop);
