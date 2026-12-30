// The door of the casino (macro/casino.html): a knock shakes it, somebody has a look
// through the slot, and the bouncer has another answer.
import {later} from '../common/page';

const LOOK = 1900; // how long the slot stays open

export const initCasino = (): void => {
  for (const front of document.querySelectorAll<HTMLElement>('[data-casino]')) {
    const door = front.querySelector<HTMLElement>('[data-casino-door]');
    const says = [...front.querySelectorAll<HTMLElement>('[data-casino-says]')];
    if (!door || !says.length) continue;
    let said = 0;
    let knocks = 0;
    door.addEventListener('click', () => {
      const mine = ++knocks;
      door.classList.remove('is-knocked');
      void door.offsetWidth; // so that it shakes again
      door.classList.add('is-knocked', 'is-open');
      said = (said + 1) % says.length;
      for (const [index, line] of says.entries()) line.hidden = index !== said;
      later(() => {
        if (mine === knocks) door.classList.remove('is-knocked', 'is-open');
      }, LOOK);
    });
  }
};
