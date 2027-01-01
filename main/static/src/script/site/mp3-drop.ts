// MP3s come in, one after the other, on every desk that takes them: in the room of the band
// (backstage-tracks.ts) and in the studio of the channel with the music (mtv-studio.ts). They drop as
// many as they like, a whole folder too, or pick them. Each has a line of its own until it is in, and
// one that didn't make it keeps its line, with what went wrong.
import {loudnessOf} from './loud';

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

// A Mac puts one with a dot in front next to each, and there is no music in it.
const MP3 = /^[^.].*\.mp3$/i;

/** The MP3s in a folder and in the ones inside it, as they are called, or the file that it is. */
const filesOf = async (entry: FileSystemEntry): Promise<File[]> => {
  if (entry.isFile) {
    const file = entry as FileSystemFileEntry;
    return [await new Promise<File>((...both) => file.file(...both))];
  }
  const reader = (entry as FileSystemDirectoryEntry).createReader();
  const found: File[] = [];
  // It gives some of them at a time, and none when that was all.
  for (;;) {
    const some = await new Promise<FileSystemEntry[]>((...both) =>
      reader.readEntries(...both),
    );
    if (!some.length) break;
    for (const one of some) {
      if (one.isDirectory || MP3.test(one.name))
        found.push(...(await filesOf(one)));
    }
  }
  return found.sort((one, other) =>
    one.name.localeCompare(other.name, undefined, {numeric: true}),
  );
};

/** url: where one goes, asked again for each. showNew: some more of them are in. */
export const initMp3s = (
  desk: HTMLElement,
  url: () => string,
  token: string,
  showNew: () => Promise<void>,
): void => {
  const pick = desk.querySelector<HTMLInputElement>('[data-tracks-pick]');
  const drop = desk.querySelector<HTMLElement>('[data-tracks-drop]');
  const coming = desk.querySelector<HTMLElement>('[data-tracks-coming]');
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
        wrong = await send(url(), data, tell, failed);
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
  drop.addEventListener('drop', async (event) => {
    event.preventDefault();
    drop.classList.remove('is-over');
    const {items, files} = event.dataTransfer ?? {};
    // Both are gone after this moment.
    const entries = Array.from(items ?? [], (item) => item.webkitGetAsEntry());
    const list = Array.from(files ?? []);
    if (!entries.some((entry) => entry?.isDirectory)) return take(list);
    const all = entries.map((entry) => (entry ? filesOf(entry) : []));
    take((await Promise.all(all)).flat());
  });
};
