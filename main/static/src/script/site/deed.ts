// What an athlete did, once more from the start (macro/deed.html): their animal goes from one end
// of the way to the other, past every sign, with the clock and the distance under the ground.
// Whoever has done better since that day has whoever they were behind them. Without this they are
// all at the end already, with everything as it was that day.
import {all} from '../common/dom';
import {ledDigit} from '../common/led';
import {later, whenSeen} from '../common/page';
import {animate, calm, lang} from './my-runs';

const TAKES = 9000; // ms from one end to the other
const CHEERS = 4000;
const JUMP = 1100; // ms in the air, for whoever taps while they run. Nobody is told.

/** 1:02:03 as so many digits as there are on the clock at the end: 010203. */
const digitsOf = (seconds: number, count: number): string => {
  const whole = Math.floor(seconds);
  const parts = [whole / 3600, (whole % 3600) / 60, whole % 60];
  return parts
    .map((part) => String(Math.floor(part)).padStart(2, '0'))
    .join('')
    .slice(-count);
};

const initStage = (stage: HTMLElement): void => {
  const runner = stage.querySelector<HTMLElement>('[data-deed-runner]');
  const ghost = stage.querySelector<HTMLElement>('[data-deed-ghost]');
  const far = stage.querySelector<HTMLElement>('[data-deed-far]');
  const play = stage.querySelector<HTMLElement>('[data-deed-play]');
  if (!runner || !far || !play) return;
  const to = Number(stage.dataset.to);
  const decimals = Number(stage.dataset.decimals);
  const seconds = Number(stage.dataset.seconds);
  const signs = all('[data-deed-at]', stage);
  const digits = [...stage.querySelectorAll('[data-deed-clock] > span')];
  let shown = '';
  let turn = 0; // changes with every start, so the one before stops
  let air = JUMP; // ms since they left the ground: that many, and they are back on it

  const show = (part: number): void => {
    const high = Math.sin((Math.PI * air) / JUMP);
    runner.style.setProperty('--at', String(part * 100));
    runner.style.setProperty('--high', high.toFixed(3));
    // As far as they got that day, at the pace that they had.
    ghost?.style.setProperty(
      '--at',
      String(part * Number(ghost.dataset.deedGhost)),
    );
    far.textContent = (to * part).toLocaleString(lang(), {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    });
    for (const sign of signs) {
      const behind = Number(sign.dataset.deedAt) <= part * 100;
      // What somebody goes over stays as it is.
      if (behind !== sign.classList.contains('is-behind')) {
        sign.classList.toggle('is-over', behind && high > 0.4);
        sign.classList.toggle('is-behind', behind);
      }
    }
    if (!digits.length) return;
    // The last second is the one that the watch has, however it was rounded.
    const text = digitsOf(
      part < 1 ? seconds * part : Math.round(seconds),
      digits.length,
    );
    digits.forEach((digit, n) => {
      if (text[n] !== shown[n]) digit.innerHTML = ledDigit(Number(text[n]));
    });
    shown = text;
  };
  const start = (): void => {
    const mine = ++turn;
    let time = 0;
    stage.classList.remove('is-cheering');
    stage.classList.add('is-on');
    animate((ms) => {
      if (mine !== turn) return false;
      time = Math.min(time + ms, TAKES);
      air = time < TAKES ? Math.min(air + ms, JUMP) : JUMP;
      show(time / TAKES);
      if (time < TAKES) return true;
      stage.classList.remove('is-on');
      stage.classList.add('is-cheering');
      later(() => {
        if (mine === turn) stage.classList.remove('is-cheering');
      }, CHEERS);
      return false;
    });
  };

  play.addEventListener('click', start);
  stage.querySelector('.deed-land')?.addEventListener('pointerdown', () => {
    if (air === JUMP && stage.classList.contains('is-on')) air = 0;
  });
  if (!calm()) whenSeen(stage, 0.6, start);
};

export const initDeed = (): void => {
  all('[data-deed]').forEach(initStage);
};
