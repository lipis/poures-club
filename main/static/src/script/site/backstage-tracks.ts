// The songs in the room of the band (tracks.py, backstage.html): MP3s come in, one after the
// other, and each has the seconds that the channel plays, its title and the switch of the one
// who made it. Whatever they touch is saved at once.
import htmx from 'htmx.org';
import {all} from '../common/dom';
import {fetchDocument, refresh} from '../common/nav';
import {toggle} from './tv-sound';

const EVERY = 8; // values of the loudness in a second (tracks.py)
const TOP = 35; // the loudest of them, a z
const RATE = 8000; // enough to know how loud it is

/** How loud a song is, EVERY times a second, a letter for each. Only a browser can open the
 * sound of an MP3; when it can't, the room goes on without. */
const loudnessOf = async (file: File): Promise<string> => {
  try {
    const context = new OfflineAudioContext(1, 1, RATE);
    const sound = await context.decodeAudioData(await file.arrayBuffer());
    const step = sound.sampleRate / EVERY;
    const sums = new Float64Array(Math.max(1, Math.floor(sound.length / step)));
    for (let channel = 0; channel < sound.numberOfChannels; channel++) {
      const samples = sound.getChannelData(channel);
      for (let at = 0; at < samples.length; at++) {
        const part = Math.floor(at / step);
        if (part < sums.length) sums[part] += samples[at] ** 2;
      }
    }
    const most = Math.sqrt(sums.reduce((a, b) => Math.max(a, b), 0)) || 1;
    return Array.from(sums, (sum) =>
      Math.round((TOP * Math.sqrt(sum)) / most).toString(TOP + 1),
    ).join('');
  } catch {
    return '';
  }
};

/** What went wrong, or '' when it is in. */
const send = (
  url: string,
  data: FormData,
  tell: (share: number) => void,
  failed: string,
): Promise<string> =>
  new Promise((resolve) => {
    // fetch() doesn't say how much of it has gone.
    const request = new XMLHttpRequest();
    request.open('POST', url);
    request.responseType = 'json';
    request.upload.addEventListener('progress', (event) => {
      if (event.lengthComputable) tell(event.loaded / event.total);
    });
    request.addEventListener('load', () => {
      const {done, error} = request.response ?? {};
      resolve(done ? '' : error || failed);
    });
    request.addEventListener('error', () => resolve(failed));
    request.send(data);
  });

const clock = (seconds: number): string =>
  `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, '0')}`;

const initSong = (song: HTMLElement, token: string): void => {
  const {track = '', part = ''} = song.dataset;
  const play = song.querySelector<HTMLElement>('[data-tv-song]');
  const from = song.querySelector<HTMLInputElement>('[data-track-from]');
  const when = song.querySelector<HTMLElement>('[data-track-when]');
  const title = song.querySelector<HTMLInputElement>('[name=title]');
  const on = song.querySelector<HTMLElement>('[data-track-on]');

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

  on?.addEventListener('click', async () => {
    const isOn = on.getAttribute('aria-checked') === 'true';
    on.setAttribute('aria-checked', String(!isOn));
    // The TV on top has it, or not any more.
    if (await save('on', isOn ? '0' : '1')) void refresh();
    else on.setAttribute('aria-checked', String(isOn));
  });
};

export const initTracks = (desk: HTMLElement): void => {
  const token =
    document.querySelector<HTMLInputElement>('[name=csrf_token]')?.value || '';
  const pick = desk.querySelector<HTMLInputElement>('[data-tracks-pick]');
  const drop = desk.querySelector<HTMLElement>('[data-tracks-drop]');
  const coming = desk.querySelector<HTMLElement>('[data-tracks-coming]');
  for (const song of all('[data-track]', desk)) initSong(song, token);
  if (!pick || !drop || !coming) return;
  const {failed = '', heavy = '', listens = '', most} = coming.dataset;
  const waiting: [File, HTMLElement][] = [];
  let isBusy = false;

  const bringIn = async (): Promise<void> => {
    if (isBusy) return;
    isBusy = true;
    let isNew = false;
    for (let next = waiting.shift(); next; next = waiting.shift()) {
      const [file, row] = next;
      const says = row.querySelector('span') as HTMLElement;
      const tell = (share: number): void => {
        row.style.setProperty('--share', share.toFixed(3));
        says.textContent = `${Math.round(share * 100)}%`;
      };
      let wrong = file.size > Number(most) ? heavy : '';
      if (!wrong) {
        says.textContent = listens;
        const data = new FormData();
        data.set('csrf_token', token);
        data.set('loud', await loudnessOf(file));
        data.set('mp3', file, file.name);
        wrong = await send(desk.dataset.url || '', data, tell, failed);
      }
      row.classList.toggle('is-wrong', Boolean(wrong));
      if (wrong) says.textContent = wrong;
      else {
        isNew = true;
        row.remove();
      }
    }
    isBusy = false;
    if (isNew) await showNew();
  };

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

  const take = (files: Iterable<File>): void => {
    for (const file of files) {
      const row = document.createElement('li');
      const name = document.createElement('b');
      name.textContent = file.name;
      row.append(name, document.createElement('span'));
      coming.append(row);
      waiting.push([file, row]);
    }
    void bringIn();
  };

  pick.addEventListener('change', () => {
    take(Array.from(pick.files ?? []));
    pick.value = '';
  });
  const over = (event: DragEvent): void => {
    event.preventDefault();
    drop.classList.add('is-over');
  };
  drop.addEventListener('dragenter', over);
  drop.addEventListener('dragover', over);
  drop.addEventListener('dragleave', () => drop.classList.remove('is-over'));
  drop.addEventListener('drop', (event) => {
    event.preventDefault();
    drop.classList.remove('is-over');
    take(Array.from(event.dataTransfer?.files ?? []));
  });
};
