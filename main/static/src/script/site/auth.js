window.initAuth = () => {
  // "Keep me signed in" adds remember=true to every provider link.
  $('.remember').change(() => {
    const remember = $('.remember input').is(':checked');
    for (const button of $('.auth-provider').toArray()) {
      const href = $(button).prop('href').replace('&remember=true', '');
      $(button).prop('href', remember ? `${href}&remember=true` : href);
    }
  });
  $('.remember').change();
};
