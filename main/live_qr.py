"""The QR code of a live match, drawn the club's way: rounded lines, the colour of the
court in the corners and a tennis ball in the middle. A third of a code can be
missing (error='h') and it still scans, which leaves room for the ball. The frames of
the corners stay square: some readers don't find round ones. Plain module: no App
Engine imports.
"""

import segno

MARGIN = 3  # squares of white around it: a camera needs them to find the code
EYE = 7  # squares: the three corners
BALL = 0.24  # of the width, for the ball and the white around it

# Open Color, as in open-color.css: gray-9, blue-7, orange-8, green-8.
INK = '#212529'
COURTS = {'hard': '#1c7ed6', 'clay': '#e8590c', 'grass': '#2f9e44'}


def svg(link, surface='hard'):
  squares = [bytes(row) for row in segno.make(link, error='h', micro=False).matrix]
  size = len(squares)
  court = COURTS.get(surface, INK)
  hole = round(size * BALL / 2)
  middle = range(size // 2 - hole, size // 2 + hole + 1)

  def dark(row, column):
    in_eye = (row < EYE or row >= size - EYE) and (column < EYE or column >= size - EYE)
    if in_eye and not (row >= size - EYE and column >= size - EYE):
      return False  # drawn by themselves
    return not (row in middle and column in middle) and squares[row][column]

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
    '<rect x="2" y="2" width="3" height="3" rx=".9" fill="%s"/></g>' % (x, y, INK, court)
    for x, y in ((0, 0), (size - EYE, 0), (0, size - EYE))
  )
  wide = size + 2 * MARGIN
  ball = len(middle) - 1.2
  return (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="%d %d %d %d">'
    '<rect x="%d" y="%d" width="%d" height="%d" fill="#fff"/>'
    '<path d="%s" stroke="%s" stroke-width=".94" stroke-linecap="round" fill="none"/>%s'
    '<g transform="translate(%s %s) scale(%s)">'
    '<rect x="-1" y="-1" width="2" height="2" rx="1" fill="#c0eb75" stroke="%s" stroke-width=".12"/>'
    '<path d="M-.66 -.72q.62 .72 0 1.44M.66 -.72q-.62 .72 0 1.44" fill="none" stroke="#fff"'
    ' stroke-width=".17" stroke-linecap="round"/></g></svg>'
  ) % (
    -MARGIN,
    -MARGIN,
    wide,
    wide,
    -MARGIN,
    -MARGIN,
    wide,
    wide,
    ''.join(lines),
    INK,
    eyes,
    size / 2,
    size / 2,
    round(ball / 2, 2),
    INK,
  )
