// The control room of Poures TV (templates/tv/control.html). The list of the channels says what is
// on each of them now, as next to the set, and a tap on one opens its wall: a small screen for
// every show, with a picture of it that comes together and then stands still, until somebody
// points at it. A switch turns where it is, and a tap on a screen opens it big (tv/look.html).
import htmx from 'htmx.org';
import {all} from '../common/dom';
import {every, later, pageSignal} from '../common/page';
import {Tube} from './tv';
import {ask, Guide, initPreview} from './tv-programme';

const SETTLES = 3200; // ms until a picture stands still
const ROOM_EVERY = 15_000;

let chosen = ''; // the channel whose wall is open, from one page to the next

/** The picture of a show or an ad. A show begins with a card that has its name, which is under
 * the screen anyway, and a trailer with a countdown and its name at the end. */
const pictureOf = (scenes: HTMLElement[]): HTMLElement | undefined =>
  scenes[0]?.matches('.sh-title') && scenes.length > 1
    ? scenes[1]
    : scenes.at(-1);

class Screen {
  readonly tile: HTMLElement;
  readonly name: string; // 'show/cats', the same on two channels
  isSeen = false;
  private readonly tube: Tube;

  constructor(tile: HTMLElement) {
    this.tile = tile;
    this.name = tile.dataset.tcTile || '';
    this.tube = new Tube(tile.querySelector('.tc-set') as HTMLElement);
  }

  get isEmpty(): boolean {
    return !this.tube.spot;
  }

  /** What an ad has here from the beginning. */
  get own(): HTMLElement[] {
    const still =
      this.tile.querySelector<HTMLTemplateElement>('[data-tc-still]');
    const inside = still?.content.querySelector('template');
    return inside ? all('.tv-spot', inside.content) : [];
  }

  play(picture?: HTMLElement): void {
    if (!picture) return;
    this.tube.play(picture.cloneNode(true) as HTMLElement);
    later(() => this.tile.classList.add('is-still'), SETTLES);
  }
}

export const initTvControl = (): void => {
  const root = document.querySelector<HTMLElement>('[data-tv-control]');
  const list = root?.querySelector<HTMLElement>('[data-tc-list]');
  const box = root?.querySelector<HTMLDialogElement>('[data-tc-monitor]');
  if (!root || !list || !box) return;
  const signal = pageSignal();
  const token = root.querySelector<HTMLInputElement>('[name=csrf_token]');
  const screens = all('.tc-tile', root).map((tile) => new Screen(tile));
  let guide: Guide | null = null;

  /** A picture on every screen that is in front of them and isn't dark. */
  const light = (): void => {
    for (const screen of screens) {
      const isDark = screen.tile.classList.contains('is-out');
      if (!screen.isSeen || !screen.isEmpty || isDark) continue;
      const [kind, name] = screen.name.split('/');
      const isShow = kind === 'show';
      const scenes = isShow ? guide?.programme.show(name)?.scenes : screen.own;
      screen.play(pictureOf(scenes || []));
    }
  };

  const eye = new IntersectionObserver((entries) => {
    for (const {target, isIntersecting} of entries) {
      const screen = screens.find(({tile}) => tile === target);
      if (screen && isIntersecting) screen.isSeen = true;
    }
    light();
  });
  for (const {tile} of screens) eye.observe(tile);
  signal.addEventListener('abort', () => eye.disconnect());

  /** What the channels have now, after every change as well. */
  const renew = async (): Promise<void> => {
    const programme = await ask(list);
    if (signal.aborted) return;
    if (!guide) guide = new Guide(list, programme);
    else if (programme.hasShows) guide.programme = programme;
    guide.draw();
    light();
  };

  const choose = (key: string): void => {
    chosen = key;
    for (const link of all('.tv-channel', list)) {
      if (link.dataset.tvChannel === key)
        link.setAttribute('aria-current', 'true');
      else link.removeAttribute('aria-current');
    }
    for (const wall of all('[data-tc-wall]', root))
      wall.hidden = wall.id !== key;
  };
  const first = [location.hash.slice(1), chosen].find((key) =>
    list.querySelector(`[data-tv-channel="${key}"]`),
  );
  if (first) choose(first);

  /** By itself, or not all of it. */
  const state = root.querySelector('[data-tc-state]');
  const say = (): void => {
    const isOut = Boolean(root.querySelector('.tc-tile.is-out'));
    state?.classList.toggle(
      'is-touched',
      isOut || root.dataset.dressed !== undefined,
    );
  };

  /** Every switch of it: two channels can have it, and the big screen has one too. */
  const paint = (name: string, isOn: boolean): void => {
    for (const tile of all(`[data-tc-tile="${name}"]`, root)) {
      tile.classList.toggle('is-out', !isOn);
      tile.classList.add('is-turning');
      tile
        .querySelector('[data-tc-turn]')
        ?.setAttribute('aria-checked', String(isOn));
    }
    say();
    light();
  };

  const turn = async (button: HTMLElement): Promise<void> => {
    const tile = button.closest<HTMLElement>('[data-tc-tile]');
    const name = tile?.dataset.tcTile || '';
    const isOn = button.getAttribute('aria-checked') !== 'true';
    paint(name, isOn);
    const body = new FormData();
    body.set('csrf_token', token?.value || '');
    body.set('on', isOn ? '1' : '');
    try {
      const response = await fetch(button.dataset.tcTurn || '', {
        method: 'POST',
        body,
        credentials: 'same-origin',
      });
      if (!response.ok) throw new Error(String(response.status));
      await renew();
    } catch {
      if (!signal.aborted) paint(name, !isOn); // no signal: it is as it was
    }
  };

  const open = async (url: string): Promise<void> => {
    box.replaceChildren();
    box.showModal();
    const response = await fetch(url, {credentials: 'same-origin', signal});
    if (!response.ok) {
      box.close();
      return;
    }
    box.innerHTML = await response.text();
    htmx.process(box);
    const preview = box.querySelector<HTMLElement>('[data-tv-preview]');
    if (preview) initPreview(preview);
  };

  root.addEventListener('click', (event) => {
    const target = event.target as Element;
    const channel = target.closest<HTMLElement>('.tv-channel');
    const button = target.closest<HTMLElement>('[data-tc-turn]');
    const screen = target.closest<HTMLElement>('[data-tc-open]');
    if (channel) {
      event.preventDefault();
      choose(channel.dataset.tvChannel || '');
    } else if (button) void turn(button);
    else if (screen)
      void open(screen.dataset.tcOpen || '').catch(() => box.close());
  });
  box.addEventListener('close', () => box.replaceChildren());

  /** Somebody has put a show on: how long until it begins, and then until it is over. */
  const air = root.querySelector<HTMLElement>('[data-tc-air]');
  const count = (): void => {
    if (!air) return;
    const at = Date.parse(air.dataset.at || '');
    const show = guide?.programme.show(air.dataset.tcAir || '');
    const now = Date.now();
    const isOn = now >= at;
    const left = isOn ? at + (show?.seconds || 0) * 1000 - now : at - now;
    air.classList.toggle('is-on', isOn);
    if (isOn && guide && left <= 0) air.hidden = true;
    const seconds = Math.max(0, Math.ceil(left / 1000));
    const text = `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
    const when = air.querySelector('[data-tc-when]');
    if (when && when.textContent !== text) when.textContent = text;
  };

  void renew().then(() => {
    if (signal.aborted || !guide) return;
    const room = (): void => void guide?.ask();
    room();
    every(() => {
      guide?.draw();
      count();
    }, 1000);
    every(() => document.hidden || room(), ROOM_EVERY);
  });
  count();
};
