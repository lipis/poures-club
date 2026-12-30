"""What the server needs to know about an MP3 (tracks.py): how long it is, at which byte each of
its seconds begins, and what it is called. Without a library, and without the sound of it: an MP3
is a row of small frames, 26 ms each, and the head of every one says how long it is.

So a part of a song is only a part of its file, from the byte that a second begins at."""

import collections
import re

# What the head of a frame has numbers for: kbps, and samples in a second. MPEG 2 is the one
# with the low rates, and 2.5 has them lower still.
BITRATES = {
  True: (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320),
  False: (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160),
}
RATES = {3: (44100, 48000, 32000), 2: (22050, 24000, 16000), 0: (11025, 12000, 8000)}
MPEG_1 = 3
LAYER_3 = 1
SEARCH = 64 * 1024  # bytes without a frame, and it isn't an MP3
SHORTEST = 5  # seconds

# at: its first byte. end: the one after its last. seconds: how long it plays.
Frame = collections.namedtuple('Frame', 'at end seconds')
# marks: the byte that each second begins at, and at the end the one after the last. title: what
# the file calls it, or ''.
Song = collections.namedtuple('Song', 'seconds marks title')


def frame_at(data, at):
  """The Frame that begins there, or None."""
  if at + 4 > len(data) or data[at] != 0xFF or data[at + 1] & 0xE0 != 0xE0:
    return None
  version, layer = data[at + 1] >> 3 & 3, data[at + 1] >> 1 & 3
  bitrate, rate = data[at + 2] >> 4, data[at + 2] >> 2 & 3
  if version not in RATES or layer != LAYER_3 or bitrate in (0, 15) or rate == 3:
    return None
  samples = 1152 if version == MPEG_1 else 576
  bits = BITRATES[version == MPEG_1][bitrate] * 1000
  end = at + samples // 8 * bits // RATES[version][rate] + (data[at + 2] >> 1 & 1)
  return Frame(at, end, samples / RATES[version][rate]) if end <= len(data) else None


def number(raw):
  """The four bytes that the ID3 tag has for a length, 7 bits in each."""
  return sum((byte & 0x7F) << shift for byte, shift in zip(raw, (21, 14, 7, 0)))


def tag_end(data):
  """Where the sound can begin: after what is written in front of it."""
  at = 0
  while data[at : at + 3] == b'ID3' and at + 10 <= len(data):
    at += 10 + number(data[at + 6 : at + 10]) + (10 if data[at + 5] & 0x10 else 0)
  return at


def frames(data):
  """Every frame of the file. Between two of them there may be something else."""
  at, missed = tag_end(data), 0
  while 0 <= at < len(data) and missed < SEARCH:
    found = frame_at(data, at)
    # By chance anything can look like one, and then there is none after it.
    if found and (not missed or frame_at(data, found.end)):
      yield found
      at, missed = found.end, 0
    else:
      after = data.find(b'\xff', at + 1)
      at, missed = after, missed + after - at


def is_table(data, frame):
  """A first frame without a sound, only with a list of what comes after it."""
  return any(word in data[frame.at : frame.at + 64] for word in (b'Xing', b'Info', b'VBRI'))


def text_of(raw):
  """The text in a field of the ID3 tag, whose first byte says how it is written."""
  codings = {0: 'latin-1', 1: 'utf-16', 2: 'utf-16-be', 3: 'utf-8'}
  if not raw or raw[0] not in codings:
    return ''
  text = raw[1:].decode(codings[raw[0]], 'ignore').split('\0')[0]
  return ' '.join(text.split())


def title(data):
  """What the ID3 tag calls it, or ''."""
  if data[:3] != b'ID3':
    return ''
  version, end, at = data[3], min(tag_end(data), len(data)), 10
  name, length, head = (b'TT2', 3, 6) if version == 2 else (b'TIT2', 4, 10)
  while at + head < end and data[at : at + 1].isalnum():
    raw = data[at + len(name) : at + len(name) + length]
    size = number(raw) if version == 4 else int.from_bytes(raw, 'big')
    if data[at : at + len(name)] == name:
      return text_of(data[at + head : at + head + size])
    at += head + size
  return ''


def read(data):
  """The Song in the bytes of an MP3, or ValueError."""
  found = list(frames(data))
  if found and is_table(data, found[0]):
    found = found[1:]
  marks, seconds = [], 0
  for frame in found:
    if seconds >= len(marks):
      marks.append(frame.at)
    seconds += frame.seconds
  if seconds < SHORTEST:
    raise ValueError('Not an MP3')
  return Song(seconds, [*marks, found[-1].end], title(data))


def name_of(file_name):
  """What to call a file without a title: its name, without the number in front of it."""
  name = re.split(r'[\\/]', file_name or '')[-1]
  name = ' '.join(re.sub(r'\.mp3$', '', name, flags=re.IGNORECASE).replace('_', ' ').split())
  return re.sub(r'^(\d{1,3} ?[.)-] ?|0\d )(?=\S)', '', name)
