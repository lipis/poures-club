"""A QR code for the pictures that draw their own (macro/qr_card.html and
poker/invitation_qr.svg): its dark squares as one path, a unit for each. The three eyes in
its corners are left out, for the picture to draw them, and so is its middle, for whatever
stands there."""

import segno


def squares_of(link, error, hole):
  """(how many squares a side has, the path of the dark ones). hole: how much of a side the
  middle takes. Its square has to stay far below what error says may be missing."""
  rows = segno.make(link, error=error, micro=False).matrix
  size = len(rows)
  empty = round(size * hole) | 1  # an odd number, like the side, so that it is in the middle
  middle = range((size - empty) // 2, (size + empty) // 2)
  first, last = range(7), range(size - 7, size)

  def drawn(x, y):
    eye = (y in first and (x in first or x in last)) or (y in last and x in first)
    return rows[y][x] and not eye and not (x in middle and y in middle)

  path = ''
  for y in range(size):
    x = 0
    while x < size:
      # Those next to each other are one piece, so that no thin line shows between them.
      wide = 0
      while x + wide < size and drawn(x + wide, y):
        wide += 1
      if wide:
        path += 'M%d %dh%dv1h-%dz' % (x, y, wide, wide)
      x += wide or 1
  return size, path
