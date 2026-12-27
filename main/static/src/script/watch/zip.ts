// A .zip read where it lies, on the member's own device: what is in it, and the
// bytes of one of its files a piece at a time. The one of a watch can be a
// gigabyte or two once it is open, so it is never whole in memory.
//
// A zip has its list at its end. The numbers that don't fit in it (4 GB or more)
// are in the ZIP64 fields next to it.

export type Bytes = Uint8Array<ArrayBuffer>;
export type Entry = {name: string; size: number; at: number; packed: boolean};

const PIECE = 1 << 20;
const END = 0x06054b50;
const END_64 = 0x06064b50;
const LISTED = 0x02014b50;
const FULL = 0xffffffff;
// The end of the list, with the longest comment that can come after it.
const TAIL = 22 + 0xffff;

const part = async (
  file: Blob,
  from: number,
  to: number,
): Promise<DataView<ArrayBuffer>> =>
  new DataView(await file.slice(from, to).arrayBuffer());

/** The files in it, or nothing when it isn't a zip. */
export const entries = async (file: Blob): Promise<Entry[]> => {
  const start = Math.max(0, file.size - TAIL);
  const tail = await part(file, start, file.size);
  let end = tail.byteLength - 22;
  while (end >= 0 && tail.getUint32(end, true) !== END) end--;
  if (end < 0) return [];
  let size = tail.getUint32(end + 12, true);
  let at = tail.getUint32(end + 16, true);
  // Just before it, the ZIP64 one says where to find its own end.
  if ((at === FULL || size === FULL) && end >= 20) {
    const from = Number(tail.getBigUint64(end - 12, true));
    const more = await part(file, from, from + 56);
    if (more.getUint32(0, true) !== END_64) return [];
    size = Number(more.getBigUint64(40, true));
    at = Number(more.getBigUint64(48, true));
  }

  const list = await part(file, at, at + size);
  const text = new TextDecoder();
  const found: Entry[] = [];
  let row = 0;
  while (row + 46 <= list.byteLength && list.getUint32(row, true) === LISTED) {
    const name = list.getUint16(row + 28, true);
    const extra = list.getUint16(row + 30, true);
    const entry = {
      name: text.decode(new Uint8Array(list.buffer, row + 46, name)),
      size: list.getUint32(row + 20, true),
      at: list.getUint32(row + 42, true),
      packed: list.getUint16(row + 10, true) !== 0,
    };
    let field = row + 46 + name;
    const last = field + extra;
    while (field + 4 <= last) {
      if (list.getUint16(field, true) === 1) {
        // Only the numbers that were too big are here, always in this order.
        let next = field + 4;
        if (list.getUint32(row + 24, true) === FULL) next += 8;
        if (entry.size === FULL) {
          entry.size = Number(list.getBigUint64(next, true));
          next += 8;
        }
        if (entry.at === FULL) {
          entry.at = Number(list.getBigUint64(next, true));
        }
      }
      field += 4 + list.getUint16(field + 2, true);
    }
    // A Mac adds its own notes on each file.
    if (!entry.name.startsWith('__MACOSX/')) found.push(entry);
    row = last + list.getUint16(row + 32, true);
  }
  return found;
};

/** The bytes of a file as somebody asks for them, a piece at a time. */
export const pieces = (
  file: Blob,
  onRead: (bytes: number) => void = () => {},
): ReadableStream<Bytes> => {
  let at = 0;
  return new ReadableStream(
    {
      async pull(stream) {
        if (at >= file.size) return stream.close();
        const piece = file.slice(at, at + PIECE);
        at += PIECE;
        const bytes = new Uint8Array(await piece.arrayBuffer());
        onRead(bytes.length);
        stream.enqueue(bytes);
      },
    },
    {highWaterMark: 0},
  );
};

/** One of the files in it, open. onRead hears how many of the zip's bytes were
 * read each time. */
export const open = async (
  zip: Blob,
  {at, size, packed}: Entry,
  onRead?: (bytes: number) => void,
): Promise<ReadableStream<Bytes>> => {
  // The name and the extras can be longer here than they are in the list.
  const head = await part(zip, at, at + 30);
  const start = at + 30 + head.getUint16(26, true) + head.getUint16(28, true);
  const bytes = pieces(zip.slice(start, start + size), onRead);
  return packed
    ? bytes.pipeThrough(new DecompressionStream('deflate-raw'))
    : bytes;
};

export const whole = async (stream: ReadableStream<Bytes>): Promise<Bytes> =>
  new Uint8Array(await new Response(stream).arrayBuffer());

export const gunzip = (bytes: Bytes): Promise<Bytes> =>
  whole(pieces(new Blob([bytes])).pipeThrough(new DecompressionStream('gzip')));
