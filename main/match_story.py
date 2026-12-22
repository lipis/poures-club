"""The story picture of a match: tall, 1080x1920 (9:16), the size of an
Instagram story. The court from above in the colour of its surface, a player
on each side of the net and the score hung on the net, a ball between the
two numbers.

A match of a Slam gets a look of its own: a night session. The ground around
the court is the dark blue of the Slam page, the court is lit, the Slam's
name stands over it with the trophy, the round hangs on the near baseline
and the winner is in the gold of the seeds.

Drawn on request like the share images and with their tools (og_image.py).
Nothing here knows about matches or Slams: control/match.py hands in the
names and the lines, already in the reader's language.

Instagram lays its own buttons over the top and the bottom of a story, so
everything that says something stays between SAFE_TOP and SAFE_BOTTOM.
"""

import collections
import functools

from PIL import Image
from PIL import ImageDraw
from PIL import ImageFilter

import og_image
import slam_poster

WIDTH, HEIGHT = 1080, 1920
SAFE_TOP, SAFE_BOTTOM = 250, 1700
PAD = 64

WHITE = (255, 255, 255)  # oc-white
DARK = (33, 37, 41)  # oc-gray-9
LIME = (169, 227, 75)  # oc-lime-4: the ball, and the winner
GOLD = slam_poster.SEED  # the winner of a Slam's match
QUIET = (206, 212, 218)  # oc-gray-4
LINE = (255, 255, 255, 235)

# surface: (the court, the ground around it)
SURFACES = {
  'clay': ((247, 103, 7), (217, 72, 15)),  # oc-orange-7, oc-orange-9
  'hard': ((28, 126, 214), (24, 100, 171)),  # oc-blue-7, oc-blue-9
  'grass': ((55, 178, 77), (43, 138, 62)),  # oc-green-7, oc-green-9
}

# A court is 23.77 m long and 10.97 m wide with the doubles alleys (1.37 m
# each); the service lines are 6.40 m from the net.
LENGTH, BREADTH, ALLEY, SERVICE = 23.77, 10.97, 1.37, 6.40
STROKE = 7
POST = 46  # how far the net runs past the court
SCORE = 92  # half the height of the score's plate

# far, near: the two baselines of the court; photo: the size of a player's.
Layout = collections.namedtuple('Layout', 'far near photo')
PLAIN = Layout(372, 1572, 250)
SLAM = Layout(440, 1560, 220)  # shorter: the Slam's name goes over the court


def _plate(img, box, radius, fill, blur=18, drop=12, shade=70):
  """A rounded plate with a soft shadow under it."""
  left, top, right, bottom = (int(round(value)) for value in box)
  wide, high = right - left, bottom - top
  room = blur * 3  # around the plate, for the shadow to fade out in
  patch = Image.new('RGBA', (wide + room * 2, high + room * 2 + drop), (0, 0, 0, 0))
  ImageDraw.Draw(patch).rounded_rectangle(
    [room, room + drop, room + wide, room + drop + high], radius=radius, fill=(0, 0, 0, shade)
  )
  patch = patch.filter(ImageFilter.GaussianBlur(blur))
  plate = Image.new('RGBA', patch.size, (0, 0, 0, 0))
  ImageDraw.Draw(plate).rounded_rectangle(
    [room, room, room + wide, room + high], radius=radius, fill=fill
  )
  patch.alpha_composite(plate)
  img.alpha_composite(patch, (left - room, top - room))


@functools.cache
def _ball(size):
  """A tennis ball: drawn bigger and scaled down, for a smooth edge."""
  big = size * 4
  shape = Image.new('L', (big, big), 0)
  ImageDraw.Draw(shape).ellipse([0, 0, big - 1, big - 1], fill=255)
  # The seam: the arcs of two rings that sit left and right of the ball.
  felt = Image.new('RGBA', (big, big), LIME + (255,))
  pen = ImageDraw.Draw(felt)
  reach = big * 0.62
  for x in (-big * 0.3, big * 1.3):
    pen.ellipse(
      [x - reach, big / 2 - reach, x + reach, big / 2 + reach], outline=WHITE, width=big // 11
    )
  felt.putalpha(shape)
  return felt.resize((size, size), Image.LANCZOS)


@functools.cache
def _court(surface, slam):
  """The empty court of a surface with its net, by day or as a Slam's night."""
  inside, around = SURFACES.get(surface) or SURFACES['hard']
  far, near = (SLAM if slam else PLAIN)[:2]
  size = (WIDTH, HEIGHT)
  top, bottom = (slam_poster.TOP, DARK) if slam else (around, tuple(int(c * 0.82) for c in around))
  img = Image.composite(
    Image.new('RGB', size, bottom),
    Image.new('RGB', size, top),
    Image.linear_gradient('L').resize(size),
  ).convert('RGBA')

  scale = (near - far) / LENGTH
  left, right = (WIDTH - BREADTH * scale) / 2, (WIDTH + BREADTH * scale) / 2
  net = (far + near) / 2
  if slam:
    # The floodlights: the ground is lit around the court.
    light = Image.new('RGBA', size, (0, 0, 0, 0))
    ImageDraw.Draw(light).rounded_rectangle(
      [left - 70, far - 70, right + 70, near + 70], radius=60, fill=inside + (120,)
    )
    img.alpha_composite(light.filter(ImageFilter.GaussianBlur(70)))
  draw = ImageDraw.Draw(img)
  draw.rectangle([left, far, right, near], fill=inside)
  if surface == 'grass':
    # Mown in bands.
    band = (near - far) / 12
    lighter = tuple(min(255, c + 14) for c in inside)
    for i in range(0, 12, 2):
      draw.rectangle([left, far + i * band, right, far + (i + 1) * band], fill=lighter)

  lines = Image.new('RGBA', size, (0, 0, 0, 0))
  pen = ImageDraw.Draw(lines)
  alley, service = ALLEY * scale, SERVICE * scale
  pen.rectangle([left, far, right, near], outline=LINE, width=STROKE)
  for x in (left + alley, right - alley):
    pen.line([x, far, x, near], fill=LINE, width=STROKE)
  for y in (net - service, net + service):
    pen.line([left + alley, y, right - alley, y], fill=LINE, width=STROKE)
  pen.line([WIDTH / 2, net - service, WIDTH / 2, net + service], fill=LINE, width=STROKE)
  for y in (far, near - 22):  # the centre marks of the baselines
    pen.line([WIDTH / 2, y, WIDTH / 2, y + 22], fill=LINE, width=STROKE)
  img.alpha_composite(lines)

  shadow = Image.new('RGBA', size, (0, 0, 0, 0))
  ImageDraw.Draw(shadow).rectangle(
    [left - POST, net + 6, right + POST, net + 26], fill=(0, 0, 0, 90)
  )
  img.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(10)))
  draw = ImageDraw.Draw(img)
  draw.rectangle([left - POST, net - 7, right + POST, net + 7], fill=DARK)
  draw.rectangle([left - POST, net - 7, right + POST, net - 3], fill=WHITE)
  for x in (left - POST, right + POST):
    draw.rounded_rectangle([x - 11, net - 16, x + 11, net + 16], radius=6, fill=DARK)
  return img


def _player(img, draw, player, top, size, accent, win):
  """A player on their side: the photo, and a plate with the name and the line."""
  left = (WIDTH - size) // 2
  border = 10
  _plate(
    img,
    [left - border, top - border, left + size + border, top + size + border],
    size // 6 + border,
    (accent if player.get('won') else WHITE) + (255,),
  )
  name = player.get('name') or '?'
  img.alpha_composite(og_image.avatar(size, player.get('photo'), name), (left, top))

  text, font = og_image._fit(draw, name, 'bold', 62, 520, min_size=36)
  line = player.get('line') or ''
  small = og_image._font('medium', 30)
  wide = max(draw.textlength(text, font=font), draw.textlength(line, font=small))
  y = top + size + 34
  high = 22 + font.size + (40 if line else 0) + 24
  box = [WIDTH / 2 - wide / 2 - 36, y, WIDTH / 2 + wide / 2 + 36, y + high]
  _plate(img, box, 24, DARK + (235,), blur=14, drop=8, shade=60)
  draw.text((WIDTH / 2, y + 22), text, font=font, fill=WHITE, anchor='mt')
  if line:
    draw.text(
      (WIDTH / 2, box[3] - 22),
      line,
      font=small,
      fill=accent if player.get('won') else QUIET,
      anchor='mb',
    )
  if player.get('won') and win:
    # On the corner of the photo; a long word sits in the middle instead.
    font = og_image._font('bold', 28)
    long = draw.textlength(og_image._caps(win), font=font) + 36 > size * 0.7
    og_image._pill(
      draw,
      WIDTH / 2 if long else left + size + 4,
      top - 30,
      og_image._caps(win),
      font,
      accent,
      DARK,
      anchor='c' if long else 'r',
      height=54,
      pad=18,
    )


def story(
  far, near, score, surface='hard', facts='', rivalry='', slam=None, win='', brand='', link=''
):
  """PNG bytes. far and near are the players on the two sides of the net:
  dicts with name, photo (JPEG bytes or None), line (rank and Elo) and won.
  score: the sets of the far and of the near player. facts and rivalry are
  the two lines under the court, win the word on the winner's photo and
  link the address next to the name.

  slam: dict(name, round) for a match of a Slam, which gets the night look.
  """
  layout = SLAM if slam else PLAIN
  accent = GOLD if slam else LIME
  img = _court(surface, bool(slam)).copy()
  over = Image.new('RGBA', (WIDTH, HEIGHT), (0, 0, 0, 0))
  draw = ImageDraw.Draw(over)

  # The logo and the name on the left, the address on the right.
  top = SAFE_TOP + (0 if slam else 18)
  img.alpha_composite(og_image._logo(72), (PAD, top))
  draw.text((PAD + 90, top + 36), brand, font=og_image._font('bold', 38), fill=WHITE, anchor='lm')
  draw.text((WIDTH - PAD, top + 36), link, font=og_image._font('bold', 34), fill=WHITE, anchor='rm')

  if slam:
    # The Slam's name with the trophy, between the name of the site and the court.
    cup = 60
    text, font = og_image._fit(
      draw, slam.get('name') or '', 'bold', 54, WIDTH - PAD * 2 - cup - 20, min_size=32
    )
    wide = cup + 20 + draw.textlength(text, font=font)
    left, middle = (WIDTH - wide) / 2, (top + 72 + layout.far) / 2
    img.alpha_composite(slam_poster._trophy(cup), (int(left), int(middle - cup / 2)))
    draw.text((left + cup + 20, middle), text, font=font, fill=GOLD, anchor='lm')

  # Each player between their baseline and the score, a little off the
  # middle: the far one makes room for the word on the photo.
  net = (layout.far + layout.near) / 2
  slack = net - SCORE - layout.far - (layout.photo + 182)
  _player(img, draw, far, int(layout.far + slack * 0.75), layout.photo, accent, win)
  _player(img, draw, near, int(net + SCORE + slack * 0.33), layout.photo, accent, win)

  # The score, hung on the net, with a ball between the two numbers.
  _plate(img, [WIDTH / 2 - 200, net - SCORE, WIDTH / 2 + 200, net + SCORE], 30, DARK + (250,))
  big = og_image._font('bold', 132)
  for sets, other, x in ((score[0], score[1], -100), (score[1], score[0], 100)):
    draw.text(
      (WIDTH / 2 + x, net - 4),
      str(sets),
      font=big,
      fill=accent if sets > other else WHITE,
      anchor='mm',
    )
  over.alpha_composite(_ball(48), (WIDTH // 2 - 24, int(net) - 24))

  y = layout.near + 32
  if slam and slam.get('round'):
    text, font = og_image._fit(draw, og_image._caps(slam['round']), 'bold', 28, 620, min_size=20)
    og_image._pill(
      draw, WIDTH / 2, layout.near - 28, text, font, GOLD, DARK, 'c', height=56, pad=24
    )
    y += 14
  if facts:
    text, font = og_image._fit(draw, facts, 'bold', 36, WIDTH - PAD * 2, min_size=24)
    draw.text((WIDTH / 2, y), text, font=font, fill=WHITE, anchor='mt')
    y += 56
  if rivalry:
    text, font = og_image._fit(draw, rivalry, 'medium', 32, WIDTH - PAD * 2, min_size=22)
    draw.text((WIDTH / 2, y), text, font=font, fill=(255, 255, 255, 225), anchor='mt')

  img.alpha_composite(over)
  return og_image._png(img)
