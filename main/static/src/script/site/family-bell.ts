// The bell of the house (family_bell.html). A small one rings it and takes a selfie with
// the phone they hold: it is big in the middle while it goes up, as whoever is inside
// sees it, and then it flies to their window, the light comes on and the door opens.
import {later, pageSignal} from '../common/page';
import {savedNote} from '../common/saved';
import {chime, fly, middle} from './family-toys';
import {calm} from './my-runs';

const SIDE = 672; // pixels: the server makes it a little smaller
const LOOKS_MS = 1100; // at least: they see themselves first
const FLIES_MS = 750;
const OPENS_MS = 900; // from the light in the window to the open door
const BITS = '🎉 ⭐ 💛 ✨ 🎈 🌟'.split(' ');

const wait = (ms: number): Promise<void> =>
  new Promise((resolve) => {
    window.setTimeout(resolve, calm() ? 0 : ms);
  });

/** The square of a photo where the face is. When the browser can't read it, it goes up as
 *  it is and the server cuts it the same way (main/photo.py). */
const square = async (file: File): Promise<Blob> => {
  const image = new Image();
  image.src = URL.createObjectURL(file);
  try {
    await image.decode();
    const {naturalWidth: width, naturalHeight: height} = image;
    const side = Math.min(width, height);
    const canvas = document.createElement('canvas');
    canvas.width = Math.min(side, SIDE);
    canvas.height = canvas.width;
    const context = canvas.getContext('2d');
    if (!context) return file;
    context.imageSmoothingQuality = 'high';
    const [left, top] = [(width - side) / 2, (height - side) * 0.4];
    context.drawImage(
      image,
      left,
      top,
      side,
      side,
      0,
      0,
      canvas.width,
      canvas.width,
    );
    return await new Promise((resolve) => {
      canvas.toBlob((blob) => resolve(blob || file), 'image/jpeg', 0.92);
    });
  } catch {
    return file;
  } finally {
    URL.revokeObjectURL(image.src);
  }
};

/** From the middle of the screen into their window. */
const goHome = async (mirror: HTMLElement, home: Element): Promise<void> => {
  if (calm()) return;
  const [x, y] = middle(mirror);
  const [homeX, homeY] = middle(home);
  const small = home.clientWidth / mirror.offsetWidth;
  const to = `translate(${homeX - x}px, ${homeY - y}px) scale(${small})`;
  await mirror.animate([{}, {transform: to}], {
    duration: FLIES_MS,
    easing: 'cubic-bezier(0.5, 0, 0.6, 1)',
    fill: 'forwards',
  }).finished;
};

export const initFamilyBell = (): void => {
  const main = document.querySelector<HTMLElement>('[data-bell]');
  const form = main?.querySelector('form');
  const input = form?.querySelector<HTMLInputElement>('input[type=file]');
  const home = main?.querySelector('.front-window.is-theirs');
  const door = main?.querySelector('.front-door');
  if (!main || !form || !input || !home || !door) return;
  const signal = pageSignal();
  const say = savedNote(form);

  const party = (from: Element, far: number): void => {
    if (!calm()) fly([...BITS, ...BITS], ...middle(from), far);
  };

  const comeIn = (picture: string): void => {
    const face = new Image();
    face.className = 'family-face';
    face.alt = '';
    face.src = picture;
    home.replaceChildren(face);
    home.classList.remove('is-dark', 'is-fresh');
    void home.clientWidth; // another one lights it again
    home.classList.add('is-fresh');
    void chime('C5 E5 G5 C6', 0.13);
    navigator.vibrate?.([40, 60, 160]);
    party(home, 130);
    const again = main.classList.contains('is-in');
    main.classList.add('is-in');
    main.querySelector<HTMLElement>('.bell-knows h1')?.focus();
    if (!again) later(() => party(door, 240), OPENS_MS);
  };

  const show = async (file: File): Promise<void> => {
    main.classList.add('is-looking');
    const photo = await square(file);
    const mirror = new Image();
    mirror.className = 'bell-mirror';
    mirror.alt = '';
    mirror.src = URL.createObjectURL(photo);
    main.append(mirror);
    const looked = wait(LOOKS_MS);
    const data = new FormData(form);
    data.set('photo', photo, 'photo.jpg');
    try {
      const response = await fetch(form.action, {
        method: 'POST',
        body: data,
        credentials: 'same-origin',
      });
      // A signed-out session redirects to the sign-in page: not kept.
      if (!response.ok || response.redirected) {
        throw new Error(String(response.status));
      }
      const {picture} = await response.json();
      await looked;
      if (signal.aborted) return;
      home.scrollIntoView({block: 'nearest'});
      main.classList.remove('is-looking');
      await goHome(mirror, home);
      if (!signal.aborted) comeIn(picture);
    } catch {
      if (!signal.aborted) say(form.dataset.failed || '', true);
    } finally {
      main.classList.remove('is-looking');
      mirror.remove();
      URL.revokeObjectURL(mirror.src);
    }
  };

  input.addEventListener('click', () => void chime('E5 C5', 0.42));
  input.addEventListener('change', () => {
    const file = input.files?.[0];
    input.value = '';
    if (file) void show(file);
  });
  main.querySelector('.house-front')?.addEventListener('click', () => {
    // Without the camera of a phone there is nothing to open (family-bell.css).
    if (input.offsetParent && !main.classList.contains('is-in')) input.click();
  });
};
