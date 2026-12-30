// A page that is open inside another app, like Instagram or Viber, and not in a browser.
// Google signs nobody in from there. main/iphone.py has the same rule for iPhones.
const APPS =
  /FBAN|FBAV|FB_IAB|Instagram|GSA\/|LinkedInApp|Snapchat|TikTok|Twitter|Line\/|MicroMessenger|; ?wv\)/i;

const isIOS = (): boolean =>
  /iphone|ipad|ipod/i.test(navigator.userAgent) ||
  (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);

export const insideApp = (): boolean => {
  // Our own, from the Home Screen: it doesn't say Safari either.
  if (
    navigator.standalone === true ||
    matchMedia('(display-mode: standalone)').matches
  ) {
    return false;
  }
  const ua = navigator.userAgent;
  return APPS.test(ua) || (isIOS() && !/Safari\//.test(ua));
};

/** The address that opens this one in the phone's browser. Not every app lets it, so a
 * link to copy goes next to it. */
export const wayOut = (address = location.href): string => {
  const rest = address.replace(/^https?:\/\//, '');
  if (isIOS()) return `x-safari-https://${rest}`;
  if (!/android/i.test(navigator.userAgent)) return address;
  const [page] = rest.split('#');
  return `intent://${page}#Intent;scheme=https;action=android.intent.action.VIEW;category=android.intent.category.BROWSABLE;end`;
};
