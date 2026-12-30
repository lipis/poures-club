"""Where everything stands on the broadcast of a live match.

The court is drawn as a TV camera sees it, from high behind one baseline. Meters
in, pixels of a WIDTH x HEIGHT picture out, so a line, a player and the ball are
all put down with the same camera, here and in site/live-stage.ts, which gets
CAMERA from the page. (The tall picture for a story has a camera of its own, in
live_story.py.) On phones only the SQUARE in the middle shows, so whatever matters
is inside it, and what is around the court goes on past the picture on every side
(ROUND), for screens of another shape. Plain module: no App Engine imports.

x goes from left to right, y from the net away from the camera, z up. The umpire
sits on the right of the picture, by the net, so whoever plays on the left of the
chair is at the near end.
"""

import math
import random

WIDTH, HEIGHT = 1600, 900
SQUARE = 900
ROUND = 500  # pixels more on every side
BACK, HIGH, DOWN = 34, 13, 21  # meters behind the net and up, and degrees down
ZOOM, HORIZON = 1980, 450
CAMERA = [BACK, HIGH, DOWN, ZOOM, HORIZON]

# Half of what a tennis court measures, in meters.
SINGLES, DOUBLES, BASELINE, SERVICE = 4.115, 5.485, 11.885, 6.4
NET, NET_MIDDLE, POST = 1.07, 0.914, 6.4
SIDE_WALL, BACK_WALL, FRONT = 9.6, 18.5, -20  # the ground around it
WALL = 1.15  # how high the boards are
CHAIR = 7.1
LANES = 13  # of the mower, from wall to wall
LANE = 2 * SIDE_WALL / LANES

SEATS, ROWS = 14, 3  # in the stand behind the far baseline
FAR_ROWS = 14  # and the empty ones above them
SIDE_ROWS, SIDE_STEP = 9, 1.35  # the empty stands along the sides, a seat every so many meters


class Camera:
  """Meters in, pixels out. It stands so many meters behind the net and up and looks so
  many degrees down, and what is straight ahead of it is on the pixel (middle, horizon)."""

  def __init__(self, back, high, down, zoom, middle, horizon):
    self.back, self.high, self.zoom = back, high, zoom
    self.turn = math.radians(down)
    self.middle, self.horizon = middle, horizon

  def place(self, x, y, z=0):
    """(x, y) of a point on the picture and how many pixels a meter is there."""
    ahead, up = y + self.back, self.high - z
    depth = ahead * math.cos(self.turn) + up * math.sin(self.turn)
    rise = ahead * math.sin(self.turn) - up * math.cos(self.turn)
    meter = self.zoom / depth
    return self.middle + x * meter, self.horizon - rise * meter, meter

  def path(self, *points):
    """An SVG path around some points."""
    return 'M%sZ' % 'L'.join('%.1f %.1f' % self.place(*point)[:2] for point in points)

  def box(self, x1, y1, x2, y2):
    return self.path((x1, y1), (x2, y1), (x2, y2), (x1, y2))

  def box_up(self, x1, x2, z1, z2):
    """A shape that stands in the plane of the net."""
    return self.path((x1, 0, z1), (x2, 0, z1), (x2, 0, z2), (x1, 0, z2))

  def line_across(self, y, half, wide=0.06):
    return self.box(-half, y - wide, half, y + wide)

  def line_along(self, x, y1, y2, wide=0.045):
    return self.box(x - wide, y1, x + wide, y2)

  def court(self):
    """The shapes of a court and what is around it, by name."""
    lines = [
      self.line_across(-BASELINE, DOUBLES, 0.07),
      self.line_across(BASELINE, DOUBLES, 0.07),
      self.line_across(-SERVICE, SINGLES),
      self.line_across(SERVICE, SINGLES),
      self.line_along(0, -SERVICE, SERVICE),
      self.line_along(0, -BASELINE, -BASELINE + 0.35),
      self.line_along(0, BASELINE - 0.35, BASELINE),
    ]
    for half in (SINGLES, DOUBLES):
      lines += [self.line_along(side * half, -BASELINE, BASELINE) for side in (-1, 1)]
    step = BASELINE / 5
    return {
      'side_stands': ' '.join(
        self.path(
          (side * SIDE_WALL, BACK_WALL, 0),
          (side * SIDE_WALL, FRONT, 0),
          (side * (SIDE_WALL + 12), FRONT, 10),
          (side * (SIDE_WALL + 12), BACK_WALL, 10),
        )
        for side in (-1, 1)
      ),
      'ground': self.box(-SIDE_WALL, FRONT, SIDE_WALL, BACK_WALL),
      'court': self.box(-DOUBLES, -BASELINE, DOUBLES, BASELINE),
      # The way grass is mown.
      'stripes': ' '.join(
        self.box(-DOUBLES, -BASELINE + step * band, DOUBLES, -BASELINE + step * (band + 1))
        for band in range(0, 10, 2)
      ),
      'lines': ' '.join(lines),
      'net': self.path((-POST, 0), (-POST, 0, NET), (0, 0, NET_MIDDLE), (POST, 0, NET), (POST, 0)),
      'band': self.path(
        (-POST, 0, NET),
        (0, 0, NET_MIDDLE),
        (POST, 0, NET),
        (POST, 0, NET - 0.13),
        (0, 0, NET_MIDDLE - 0.13),
        (-POST, 0, NET - 0.13),
      ),
      'strap': self.box_up(-0.03, 0.03, 0, NET_MIDDLE),
      'posts': ' '.join(self.box_up(x - 0.05, x + 0.05, 0, NET + 0.03) for x in (-POST, POST)),
      'net_shadow': self.box(-POST, -0.75, POST, 0),
      'back_wall': self.path(
        (-SIDE_WALL, BACK_WALL),
        (SIDE_WALL, BACK_WALL),
        (SIDE_WALL, BACK_WALL, WALL),
        (-SIDE_WALL, BACK_WALL, WALL),
      ),
      'side_walls': ' '.join(
        self.path((x, BACK_WALL), (x, FRONT), (x, FRONT, WALL), (x, BACK_WALL, WALL))
        for x in (-SIDE_WALL, SIDE_WALL)
      ),
      # The edge of the boards, and the way that the grass of Centre Court is mown.
      'trim': ' '.join(
        self.path((*a, WALL), (*b, WALL), (*b, WALL - 0.1), (*a, WALL - 0.1))
        for a, b in (
          ((-SIDE_WALL, BACK_WALL), (SIDE_WALL, BACK_WALL)),
          ((-SIDE_WALL, BACK_WALL), (-SIDE_WALL, FRONT)),
          ((SIDE_WALL, BACK_WALL), (SIDE_WALL, FRONT)),
        )
      ),
      'lanes': ' '.join(
        self.box(-SIDE_WALL + LANE * lane, FRONT, -SIDE_WALL + LANE * (lane + 1), BACK_WALL)
        for lane in range(0, LANES, 2)
      ),
    }


TV = Camera(BACK, HIGH, DOWN, ZOOM, WIDTH / 2, HORIZON)
place, path = TV.place, TV.path


def court():
  """The shapes that never move, by name."""
  return dict(TV.court(), far_seats=' '.join(empty_seats()), side_seats=' '.join(side_seats()))


def seats():
  """The places of the stand behind the far baseline, the best ones first: the
  front row from the middle out, then the rows behind it. (x, y, size)."""
  left, bottom, meter = place(-SIDE_WALL, BACK_WALL, WALL)
  wide = 2 * SIDE_WALL * meter / SEATS
  size = wide * 0.86
  middle = (SEATS - 1) / 2
  order = sorted(range(SEATS), key=lambda seat: (abs(seat - middle), seat))
  return [
    (left + wide * seat + (wide - size) / 2, bottom - (row + 1) * wide + 1, size)
    for row in range(ROWS)
    for seat in order
  ]


def empty_seats(rows=FAR_ROWS):
  """The far stand, from one edge to the other."""
  row = sorted(seats()[:SEATS])
  x, _y, size = row[0]
  step = row[1][0] - x
  first = x - step * math.ceil((x + ROUND) / step)
  for number in range(rows):
    top = row[0][1] - number * step + size * 0.36
    for seat in range(math.ceil((WIDTH + 2 * ROUND) / step) + 1):
      left, wide, high = first + seat * step + size * 0.14, size * 0.72, size * 0.64
      yield 'M%.0f %.0fh%.0fv%.0fh-%.0fz' % (left, top, wide, high, wide)


def terrace(people):
  """The far stand of a court with a city behind it (live/looks.html): only the rows that
  so many people need. The path of the seats, and where the first of the rows starts."""
  rows = min(ROWS, max(1, math.ceil(people / SEATS)))
  return ' '.join(empty_seats(rows)), seats()[SEATS * (rows - 1)][1] - 7


def lettering(words, y, tall, most):
  """The SVG matrix of words that are painted on the ground, y meters from the net, in
  letters so many meters tall. For a font of 100 pixels, whose capitals are 72 of them and
  as wide with the space after them. Many letters get narrower, to fit in most meters."""
  middle, foot, meter = place(0, y)
  high = foot - place(0, y + tall)[1]
  wide = min(tall / 72, most / (76 * len(words)))
  return 'matrix(%.3f 0 0 %.3f %.1f %.1f)' % (meter * wide, high / 72, middle, foot)


def worn():
  """Where the grass wears out: (x, y, half the width, half the height), behind each of the
  baselines."""
  for y in (12.5, -12.5):
    x, middle, meter = place(0, y)
    yield x, middle, 4.4 * meter, (place(0, y - 1.3)[1] - place(0, y + 1.3)[1]) / 2


def marks(score, most=96):
  """What the ball and the feet leave on clay, until they sweep it after the set: the path of
  the far half and that of the near one. Each mark stays where it is for the whole set."""
  dice = random.Random(len(score.sets))
  found = [], []
  for number in range(min(most, 6 * sum(score.games) + sum(score.points))):
    end = dice.choice((-1, 1))
    if number % 4:
      x, y = dice.uniform(-4.6, 4.6), dice.choice((dice.uniform(3, 6.6), dice.uniform(8, 12.4)))
      away = dice.uniform(-0.08, 0.08), 0.3
    else:
      # Somebody slides into a shot.
      x, y = dice.uniform(-4.5, 4.5), dice.uniform(11.8, 13.2)
      away = dice.choice((-1, 1)) * dice.uniform(0.5, 1.1), dice.uniform(-0.1, 0.1)
    line = place(x, end * y)[:2], place(x + away[0], end * y + away[1])[:2]
    found[end < 0].append('M%.0f %.0fL%.0f %.0f' % (*line[0], *line[1]))
  return [''.join(half) for half in found]


def crown(spot):
  """Where the crown of the Finals sits on whoever stands there: the CSS transform of it."""
  x, y, meter = place(*spot[:2])
  return 'translate(%.0fpx, %.0fpx) scale(%.2f)' % (x, y - 1.96 * meter, meter / 56)


def side_seats():
  """The stands along the sides, row after row up to the edge."""
  for side in (-1, 1):
    for row in range(SIDE_ROWS):
      x, z = side * (SIDE_WALL + 1.1 + row * 1.2), 1.5 + row
      y = BACK_WALL - 0.6
      while y > FRONT + 6:
        spot = place(x, y, z)
        if -ROUND < spot[0] < WIDTH + ROUND and spot[1] < HEIGHT + ROUND:
          yield path((x, y, z), (x, y - 0.95, z), (x, y - 0.95, z + 0.75), (x, y, z + 0.75))
        y -= SIDE_STEP


def spots(score, is_closed=False):
  """Where the two players stand: [(x, y, what they do)] in meters. The server and
  the receiver by the rules, on their benches in a break and when everybody has forgotten
  the match (is_closed), at the net in the end."""
  near = score.left
  if score.winner is not None:
    # Next to each other on this side of the net, for the photo, and low enough for
    # the umpire's last words to fit over them.
    return [
      (-1.3 if side == near else 1.3, -11.3, 'won' if side == score.winner else 'lost')
      for side in (0, 1)
    ]
  if score.pause or is_closed:
    # On either side of the umpire. score.left is already where they go from here.
    return [(*((6.45, -4.6) if side == near else (6.2, 5.2)), 'rest') for side in (0, 1)]
  if score.serving is None:
    return [(0, -12.6 if side == near else 12.6, 'wait') for side in (0, 1)]
  found = []
  for side in (0, 1):
    # The deuce court is on a player's own right: x > 0 at the near end.
    end = 1 if side == near else -1
    right = -1 if score.ad_court else 1
    if side == score.serving:
      found.append((end * right * 1.3, -end * 12.6, 'serve'))
    else:
      found.append((end * right * 3.5, -end * 12.8, 'receive'))
  return found
