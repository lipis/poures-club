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

  $('html.profile-update').each(() => {
    initImageUpload();
  });
});
