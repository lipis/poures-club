// Page start-up: every page runs initApp() once it's parsed.
import {initBootstrap} from '../common/bootstrap';
import {initCommon} from '../common/util';
import {initAuth} from './auth';
import {initInstall} from './install';
import {initImageUpload, initPhotoNudge} from './photo';
import {initPoker} from './poker';
import {initPush} from './push';
import {initSlam, initSlamForm} from './slam';
import {initUserList, initUserMerge} from './user';

// Homepage "+" button on phones: it steps aside while the big "Log a match"
// button is on screen and while scrolling down, so it doesn't sit on top of
// the ranking and the match cards. It comes back on the way up.
const initHomeFab = (): void => {
  const fab = document.querySelector('.home-fab');
  if (!fab) return;
  const main = document.querySelector('.home-log');
  let mainVisible = false;
  let scrollingDown = false;
  let lastY = window.scrollY;
  const update = () =>
    fab.classList.toggle('home-fab-away', mainVisible || scrollingDown);
  if (main && 'IntersectionObserver' in window) {
    new IntersectionObserver((entries) => {
      mainVisible = entries[0].isIntersecting;
      update();
    }).observe(main);
  }
  window.addEventListener(
    'scroll',
    () => {
      const y = window.scrollY;
      if (Math.abs(y - lastY) < 8) return;
      scrollingDown = y > lastY;
      lastY = y;
      update();
    },
    {passive: true},
  );
};

export const initApp = (): void => {
  const html = document.documentElement.classList;
  initBootstrap();
  initCommon();
  initInstall();
  if (html.contains('auth')) initAuth();
  if (html.contains('user-list')) initUserList();
  if (html.contains('user-merge')) initUserMerge();

  // Head-to-head picker: changing either player opens that matchup.
  for (const form of document.querySelectorAll<HTMLElement>(
    '[data-h2h-pick]',
  )) {
    form.addEventListener('change', (event) => {
      if (!(event.target instanceof HTMLSelectElement)) return;
      const value = (name: string): string =>
        form.querySelector<HTMLSelectElement>(`[name=${name}]`)?.value || '';
      const p1 = value('p1');
      const p2 = value('p2');
      if (p1 && p2 && p1 !== p2) {
        window.location.href = `/${encodeURIComponent(p1)}/${encodeURIComponent(p2)}/`;
      }
    });
  }

  initHomeFab();
  initImageUpload();
  initPhotoNudge();
  initPush();
  initPoker();
  initSlam();
  initSlamForm();
};
