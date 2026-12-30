"""The QR codes of a live match, drawn the club's way: rounded lines and the colour of the
court in the corners. A third of a code can be missing (error='h') and it still scans, so
there is room in the middle for the two who play, with a ball between them, or for the
umpire: the page puts them there (templates/live/poster.html). The frames of the corners
stay square: some readers don't find round ones. Plain module: no App Engine imports.
"""

import segno

MARGIN = 3  # squares of white around it: a camera needs them to find the code
EYE = 7  # squares: the three corners

# What stays empty in the middle: its width and its height, as a part of the code.
FACES = (0.5, 0.2)
UMPIRE = (0.27, 0.27)

# Open Color, as in open-color.css: gray-9, blue-7, orange-8 and green-8, and for the courts of
# the Slams (seasons.py, LOOKS) blue-8, orange-9, violet-8, indigo-9 and grape-8.
INK = '#212529'
COURTS = {
  'hard': '#1c7ed6',
  'clay': '#e8590c',
  'grass': '#2f9e44',
  'melbourne': '#1971c2',
  'paris': '#d9480f',
  'london': '#6741d9',
  'new-york': '#364fc7',
  'finals': '#9c36b5',
}


def svg(link, court='hard', hole=FACES):
  squares = [bytes(row) for row in segno.make(link, error='h', micro=False).matrix]
  size = len(squares)
  # From the middle to its edges: to the sides, and up and down.
  across, along = (round(size * part / 2) for part in hole)

  def dark(row, column):
    in_eye = (row < EYE or row >= size - EYE) and (column < EYE or column >= size - EYE)
    if in_eye and not (row >= size - EYE and column >= size - EYE):
      return False  # drawn by themselves
    in_hole = abs(row - size // 2) <= along and abs(column - size // 2) <= across
    return not in_hole and squares[row][column]

  lines = []
  for row in range(size):
    column = 0
    while column < size:
      start = column
      while column < size and dark(row, column):
        column += 1
      if column > start:
        # Squares next to each other are one line. Its round ends stick out by half
        # its width, so it starts and stops half a square inside.
        lines.append('M%s %sh%s' % (start + 0.5, row + 0.5, column - start - 0.99))
      column += 1
  eyes = ''.join(
    '<g transform="translate(%d %d)">'
    '<rect x=".5" y=".5" width="6" height="6" fill="none" stroke="%s"/>'
    '<rect x="2" y="2" width="3" height="3" rx=".9" fill="%s"/></g>'
    % (x, y, INK, COURTS.get(court, INK))
    for x, y in ((0, 0), (size - EYE, 0), (0, size - EYE))
  )
  box = (-MARGIN, -MARGIN, size + 2 * MARGIN, size + 2 * MARGIN)
  return (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="%d %d %d %d">'
    '<rect x="%d" y="%d" width="%d" height="%d" fill="#fff"/>'
    '<path d="%s" stroke="%s" stroke-width=".94" stroke-linecap="round" fill="none"/>%s</svg>'
  ) % (*box, *box, ''.join(lines), INK, eyes)
