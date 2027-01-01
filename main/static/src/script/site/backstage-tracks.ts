// The songs in the room of the band (tracks.py, backstage.html): MP3s come in, one after the
// other, and each has the seconds that the channel plays, its title and the switch of the one
// who made it. Whatever they touch is saved at once.
import htmx from 'htmx.org';
import {all} from '../common/dom';
import {fetchDocument, refresh} from '../common/nav';
import {initMp3s} from './mp3-drop';
import {toggle} from './tv-sound';

const clock = (seconds: number): string =>
  `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, '0')}`;

const initSong = (song: HTMLElement, token: string): void => {
  const {track = '', part = ''} = song.dataset;
  const play = song.querySelector<HTMLElement>('[data-tv-song]');
  const from = song.querySelector<HTMLInputElement>('[data-track-from]');
  const when = song.querySelector<HTMLElement>('[data-track-when]');
  const title = song.querySelector<HTMLInputElement>('[name=title]');

  const save = async (name: string, value: string): Promise<boolean> => {
    const data = new FormData();
    data.set('csrf_token', token);
    data.set(name, value);
    song.classList.add('is-saving');
    try {
      const response = await fetch(track, {
        body: data,
        credentials: 'same-origin',
        method: 'POST',
      });
      return response.ok;
    } catch {
      return false;
    } finally {
      song.classList.remove('is-saving');
    }
  };

  play?.addEventListener('click', () => toggle(play));

  from?.addEventListener('input', () => {
    const second = Number(from.value);
    const length = Number(when?.dataset.length);
    if (when) when.textContent = `${clock(second)} – ${clock(second + length)}`;
    const box = from.parentElement as HTMLElement;
    const whole = Number(from.max) + length;
    box.style.setProperty('--from', String(second / whole));
  });
  from?.addEventListener('change', () => {
    void save('from', from.value);
    if (!play) return;
    // They hear what they have picked.
    if (song.classList.contains('is-singing')) toggle(play);
    play.dataset.src = part.replace(/0\.mp3$/, `${from.value}.mp3`);
    toggle(play);
  });

  title?.addEventListener('change', async () => {
    if (title.value.trim() && (await save('title', title.value))) return;
    title.value = title.defaultValue;
  });
  title?.addEventListener('keydown', (event) => {
    if (event.key === 'Enter') title.blur();
  });

  for (const yes of all('[data-track-yes]', song)) {
    yes.addEventListener('click', async () => {
      const isOn = yes.getAttribute('aria-checked') === 'true';
      yes.setAttribute('aria-checked', String(!isOn));
      // The TV on top has it, or not any more.
      if (await save(yes.dataset.trackYes || '', isOn ? '0' : '1'))
        void refresh();
      else yes.setAttribute('aria-checked', String(isOn));
    });
  }
};

export const initTracks = (desk: HTMLElement): void => {
  const token =
    document.querySelector<HTMLInputElement>('[name=csrf_token]')?.value || '';
  for (const song of all('[data-track]', desk)) initSong(song, token);
  // The page comes back with it. Until then it shows that they have touched it.
  const yes = desk.querySelector('.sg-all [role=switch]');
  yes?.addEventListener('click', () => {
    const isOn = yes.getAttribute('aria-checked') === 'true';
    yes.setAttribute('aria-checked', String(!isOn));
  });

  /** Only the list is new: what went wrong stays there until they have read it. */
  const showNew = async (): Promise<void> => {
    const fresh = await fetchDocument(location.href);
    const list = fresh?.querySelector('.sg-list');
    if (!list || !desk.isConnected) return;
    desk.querySelector('.sg-list')?.remove();
    desk.append(document.adoptNode(list));
    htmx.process(list);
    for (const song of all('[data-track]', desk)) initSong(song, token);
  };
  initMp3s(desk, () => desk.dataset.url || '', token, showNew);
};
