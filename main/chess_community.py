"""The people of chess that we watch (Lipis, 2026-12-30: "we are big fans of the community"), on
the chess page under the posters of our own gods: who they are, in one line of ours, and where
to find them. No words of their own, and nothing but their chess.

All of it is pure."""

import collections

from legends import Photo

# role: next to the name. url: where to watch them.
Star = collections.namedtuple('Star', 'name role line url photo')

STARS = (
  Star(
    'Hikaru Nakamura',
    'GMHikaru',
    'Παίζει με τους κορυφαίους του κόσμου το πρωί, και το βράδυ τα εξηγεί όλα στο stream.',
    'https://www.twitch.tv/gmhikaru',
    Photo(
      'hikaru.jpg',
      'Ο Hikaru Nakamura πάνω από τη σκακιέρα.',
      'Hikaru Nakamura at the 2026 Naroditsky Memorial Rapid and Blitz (v2).jpg',
      'ChessKelly',
      'CC BY 4.0',
    ),
  ),
  Star(
    'Levy Rozman',
    'GothamChess',
    'Ο δάσκαλος του ίντερνετ. Με τις δικές μας παρτίδες θα έβγαζε σεζόν ολόκληρη.',
    'https://www.youtube.com/channel/UCQHX6ViZmPsWiYSFAyS0a3Q',
    Photo(
      'levy.jpg',
      'Ο Levy Rozman μιλάει σε κοινό.',
      'Levy Rozman at Collision 2024 (cropped).jpg',
      'Collision Conf',
      'CC BY 2.0',
    ),
  ),
  Star(
    'Tania Sachdev',
    'IM · WGM',
    'Χρυσό με την Ινδία στην Ολυμπιάδα, και η φωνή μας σε κάθε μεγάλη μετάδοση.',
    'https://www.chess.com/players/tania-sachdev',
    Photo(
      'tania.jpg',
      'Η Tania Sachdev πάνω από τη σκακιέρα.',
      'Tania Sachdev (29793031373) (cropped).jpg',
      'Andreas Kontokanis',
      'CC BY-SA 2.0',
    ),
  ),
  Star(
    'Daniel Naroditsky',
    '1995–2025',
    'Ο Danya μας. Σε μάθαινε να σκέφτεσαι, με την ησυχία του και με χιούμορ. Μας λείπει.',
    'https://www.youtube.com/@DanielNaroditskyGM',
    Photo(
      'danya.jpg',
      'Ο Daniel Naroditsky πάνω από τη σκακιέρα.',
      'Daniel Naroditsky in November 2024.jpg',
      'ChessKelly',
      'CC BY 4.0',
    ),
  ),
)
