"""What the server reads in an MP3 (mp3.py). None of these has a sound: they are only the frames
that one is made of."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import mp3  # noqa: E402

# Frames of 24 ms with 24 bytes each: MPEG 2, 8 kbps, 24 kHz.
SMALL = bytes((0xFF, 0xF3, 0x14, 0)) + b'\x55' * 20
# And of 26 ms with 417: MPEG 1, 128 kbps, 44.1 kHz. The other one is a byte longer.
USUAL = bytes((0xFF, 0xFB, 0x90, 0)) + b'\x55' * 413
LONGER = bytes((0xFF, 0xFB, 0x92, 0)) + b'\x55' * 414


def an_mp3(seconds, title='', number=0):
  """A song of so many seconds. number: another one makes it another file."""
  frame = SMALL[:-1] + bytes((number,))
  return (a_tag(field(b'TIT2', b'\x03' + title.encode())) if title else b'') + frame * int(
    seconds / 0.024 + 1
  )


def seven_bits(number):
  return bytes(number >> shift & 0x7F for shift in (21, 14, 7, 0))


def field(name, text, size=None):
  return name + (size or len(text).to_bytes(4, 'big')) + b'\0\0' + text


def a_tag(fields, version=3):
  return b'ID3' + bytes((version, 0, 0)) + seven_bits(len(fields)) + fields


class Mp3Test(unittest.TestCase):
  def test_how_long_it_is(self):
    for frames, seconds in (
      (an_mp3(60), 60),
      (USUAL * 383, 10),
      ((USUAL + LONGER) * 200, 10.4),
      # Each with a bitrate of its own.
      ((USUAL + bytes((0xFF, 0xFB, 0x50, 0)) + b'\x55' * 204) * 200, 10.4),
    ):
      with self.subTest(seconds=seconds):
        self.assertAlmostEqual(mp3.read(frames).seconds, seconds, delta=0.1)

  def test_where_each_second_begins(self):
    data = a_tag(b'\xff\xfb' * 300) + (USUAL + LONGER) * 400
    song = mp3.read(data)
    self.assertEqual(len(song.marks), 22)  # 20.9 seconds, and the end
    self.assertEqual(song.marks[-1], len(data))
    self.assertEqual(song.marks, sorted(set(song.marks)))
    for mark in song.marks[:-1]:
      self.assertEqual(data[mark : mark + 2], b'\xff\xfb')
    # So any part of it is an MP3 too.
    part = mp3.read(data[song.marks[4] : song.marks[13]])
    self.assertAlmostEqual(part.seconds, 9, delta=0.05)

  def test_what_is_around_the_sound(self):
    table = USUAL[:36] + b'Xing' + USUAL[40:]
    noise = b'\0' * 9 + b'\xff\xfb\x90\0' + b'\0' * 700  # like a frame, with none after it
    end = b'TAG' + b' ' * 125
    song = mp3.read(a_tag(b'') + table + USUAL * 200 + noise + USUAL * 200 + end)
    self.assertAlmostEqual(song.seconds, 400 * 1152 / 44100, places=3)
    self.assertEqual(song.marks[0], 10 + len(table))
    self.assertEqual(song.title, '')

  def test_what_is_not_one(self):
    for data in (
      b'',
      b'this is no song, it is a text' * 1000,
      b'\x89PNG\r\n\x1a\n' + bytes(range(256)) * 500,
      b'\xff' * 5000,
      SMALL * 100,  # not even three seconds
      an_mp3(30)[:3000],
      b'\0' * mp3.SEARCH * 2 + an_mp3(30),
      a_tag(b'x' * 50)[:12],
    ):
      with self.subTest(data[:20]), self.assertRaises(ValueError):
        mp3.read(data)

  def test_what_it_is_called(self):
    cover = field(b'APIC', b'\0image/jpeg\0\3\0' + b'\xff\xd8\xff\xfb' * 90)
    new = 'Νέο'.encode('utf-16')
    for tag, title in (
      (a_tag(field(b'TPE1', b'\0Who') + cover + field(b'TIT2', b'\0So  far ')), 'So far'),
      (a_tag(field(b'TIT2', b'\1' + new)), 'Νέο'),
      (a_tag(field(b'TIT2', b'\3' + 'Νέο\0other'.encode()), version=4), 'Νέο'),
      # The newest kind has the long ones in another way, and the oldest has short names.
      (
        a_tag(
          field(b'APIC', b'\0' * 200, seven_bits(200)) + field(b'TIT2', b'\0Two', seven_bits(4)), 4
        ),
        'Two',
      ),
      (a_tag(b'TT2\0\0\4\0Old', version=2), 'Old'),
      (a_tag(cover), ''),
      (a_tag(field(b'TIT2', b'\7what')), ''),
      (a_tag(field(b'TIT2', b'')), ''),
      (b'', ''),
    ):
      with self.subTest(title=title, tag=tag[:40]):
        self.assertEqual(mp3.read(tag + an_mp3(6)).title, title)

  def test_a_file_without_a_title(self):
    for name, title in (
      ('03 - So far.mp3', 'So far'),
      ('12. So_far.MP3', 'So far'),
      ('07 So far.mp3', 'So far'),
      ('99 Luftballons.mp3', '99 Luftballons'),
      ('1979.mp3', '1979'),
      ('C:\\Music\\So far.mp3', 'So far'),
      ('../So far', 'So far'),
      ('01.mp3', '01'),
      (None, ''),
    ):
      with self.subTest(name):
        self.assertEqual(mp3.name_of(name), title)


if __name__ == '__main__':
  unittest.main()
