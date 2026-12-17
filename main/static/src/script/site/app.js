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

  $('html.profile-update').each(() => {
    initImageUpload();
  });
});
