// A picture to pass around: a Slam's poster, a match's story. It sits in a
// box (a <dialog class="ask">) that a button with data-picture-open opens,
// and its Share button has data-picture-share with data-url (the picture),
// data-file (the name it goes under), data-title and data-page (the
// address of its page).
//
// Share sends the picture itself where the phone can share files, else the
// page's address (or copies it). The picture is fetched when the box opens,
// so it is at hand when Share is pressed: a share must start right with
// the tap.
//
// data-picture on the button that opens the box: its picture as it is now, for one
// that changes while the page is open, such as that of a live match. A box that many
// buttons open has another picture for each, and then data-picture-file, -title and -page
// say the rest of it.
//
// data-copy: the page's address is copied at the tap as well, and the
// picture goes alone. For Instagram, which takes a story's link only by its
// own Link sticker: the address is then ready to paste there.
//
// data-story-tags: whom to tag in it (macro/story.html). A tap copies the
// names, and until a picture has gone out Share leaves them there and copies
// nothing.
import {on} from './dom';

// The last picture asked for: one is enough, a page has one box.
let kept: {url: string; picture: Promise<File | null>} | null = null;

const fetchPicture = (button: HTMLElement): Promise<File | null> => {
  const {url = '', file = 'picture.png'} = button.dataset;
  if (kept?.url === url) return kept.picture;
  const picture = fetch(url)
    .then((answer) => (answer.ok ? answer.blob() : null))
    .then((blob) => (blob ? new File([blob], file, {type: blob.type}) : null))
    .catch(() => null);
  kept = {url, picture};
  // One that didn't come is asked for again at the next tap.
  void picture.then((found) => {
    if (!found && kept?.picture === picture) kept = null;
  });
  return picture;
};

// A picture that is already on the page, not in a box: fetched ahead too.
export const readyPicture = (root: ParentNode | undefined): void => {
  const button = root?.querySelector<HTMLElement>('[data-picture-share]');
  if (button) void fetchPicture(button);
};

// What the Share button says: its own word, or that the address is copied.
const label = (button: Element | null | undefined, text?: string): void => {
  const found = button?.querySelector<HTMLElement>(
    '[data-picture-share-label]',
  );
  if (!found) return;
  found.dataset.label ??= found.textContent ?? '';
  found.textContent = text ?? found.dataset.label;
};

// A page may have more than one box, and the year has none.
const boxOf = (button: Element): ParentNode =>
  button.closest('.story-box') ?? document;

// Something else is on the clipboard now, or the names have done their job.
const forgetTags = (): void => {
  for (const tags of document.querySelectorAll('[data-story-tags]')) {
    tags.classList.remove('is-copied');
  }
};

const renew = (
  box: HTMLElement,
  button: HTMLElement,
  opener: DOMStringMap,
): void => {
  const {picture: url = '', pictureFile, pictureTitle, picturePage} = opener;
  if (button.dataset.url === url) return;
  button.dataset.url = url;
  const picture = box.querySelector<HTMLImageElement>('.picture-view img');
  const save = box.querySelector('a[download]');
  box.querySelector('.picture-view')?.setAttribute('href', url);
  save?.setAttribute('href', `${url}&download=1`);
  if (pictureFile) {
    // Another one: nothing of the last one is there while it comes.
    picture?.removeAttribute('src');
    picture?.setAttribute('alt', pictureTitle || '');
    save?.setAttribute('download', pictureFile);
    Object.assign(button.dataset, {
      file: pictureFile,
      title: pictureTitle,
      page: picturePage,
    });
    forgetTags();
    label(button);
  }
  picture?.setAttribute('src', url);
};

export const initPictureShare = (): void => {
  on('click', '[data-picture-open]', (_event, opener) => {
    const box = document.getElementById(opener.dataset.ask || '');
    const button = box?.querySelector<HTMLElement>('[data-picture-share]');
    if (!box || !button) return;
    if (opener.dataset.picture) renew(box, button, opener.dataset);
    void fetchPicture(button);
  });

  on('click', '[data-picture-share]', (_event, button) => {
    const {title = '', page = '', copied = ''} = button.dataset;
    const alone = 'copy' in button.dataset;
    const tags = boxOf(button).querySelector('[data-story-tags].is-copied');
    const say = (): void => {
      forgetTags();
      label(button, copied);
    };
    const copy = (): Promise<void> =>
      navigator.clipboard
        ? navigator.clipboard.writeText(page).then(say)
        : Promise.resolve();
    // Copied first, while the tap still counts: sharing uses it up.
    const ready = alone && !tags ? copy().catch(() => undefined) : null;
    void fetchPicture(button)
      .then((found) => {
        if (found && navigator.canShare?.({files: [found]})) {
          return navigator
            .share(
              alone
                ? {files: [found]}
                : {files: [found], title, text: `${title} ${page}`},
            )
            .then(forgetTags);
        }
        if (alone) return ready ?? copy();
        if (navigator.share) return navigator.share({title, url: page});
        return copy();
      })
      // Closing the share sheet is no error.
      .catch(() => undefined);
  });

  on('click', '[data-story-tags]', (_event, button) => {
    void navigator.clipboard
      ?.writeText(button.dataset.storyTags || '')
      .then(() => {
        forgetTags();
        button.classList.add('is-copied');
        label(boxOf(button).querySelector('[data-picture-share]'));
      })
      .catch(() => undefined); // the names are there to read
  });
};
