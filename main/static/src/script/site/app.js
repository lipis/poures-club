// Homepage "+" button on phones: it steps aside while the big "Log a match"
// button is on screen and while scrolling down, so it doesn't sit on top of
// the ranking and the match cards. It comes back on the way up.
const initHomeFab = () => {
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

$(() => {
  initCommon();
  initInstall();

  $('html.auth').each(() => {
    initAuth();
  });

  $('html.user-list').each(() => {
    initUserList();
  });

  $('html.user-merge').each(() => {
    initUserMerge();
  });

  // Head-to-head picker: changing either player opens that matchup.
  $('[data-h2h-pick]').on('change', 'select', function () {
    const form = $(this).closest('form');
    const p1 = form.find('[name=p1]').val();
    const p2 = form.find('[name=p2]').val();
    if (p1 && p2 && p1 !== p2) {
      window.location.href = `/${encodeURIComponent(p1)}/${encodeURIComponent(p2)}/`;
    }
  });

  initHomeFab();
  initImageUpload();
  initPhotoNudge();
  initPush();
  initPoker();
  initSlam();
  initSlamForm();
});
