"""The picture at the end of a member's own year in review (my_year.py):
tall, 1080x1920, the size of an Instagram story, in the look of a match's
story (match_story.py). The court from above, in the colour of the surface
they played most: they stand on the far side, the year hangs on the net where
the score goes, and their numbers are on the near side.

Nothing here knows about members or matches: control/my_year.py hands in the
lines, already in the reader's language.
"""

from PIL import Image
from PIL import ImageDraw

import match_story
import og_image

WIDTH, HEIGHT = match_story.WIDTH, match_story.HEIGHT
TILE = (330, 148)  # one number with its word
GAP = 18


def _tile(img, draw, left, top, value, word, accent=False):
  wide, high = TILE
  match_story._plate(
    img,
    [left, top, left + wide, top + high],
    26,
    match_story.DARK + (240,),
    blur=14,
    drop=8,
    shade=60,
  )
  text, font = og_image._fit(draw, value, 'bold', 76, wide - 40, min_size=40)
  draw.text(
    (left + wide / 2, top + 58),
    text,
    font=font,
    fill=match_story.LIME if accent else match_story.WHITE,
    anchor='mm',
  )
  text, font = og_image._fit(draw, word, 'medium', 30, wide - 32, min_size=20)
  draw.text((left + wide / 2, top + 116), text, font=font, fill=match_story.QUIET, anchor='mm')


def story(
  year,
  name,
  line,
  surface,
  tiles,
  rival,
  rival_line,
  rival_score='',
  facts='',
  ground='',
  brand='',
  link='',
  photo=None,
  rival_photo=None,
):
  """PNG bytes. tiles: four (number, word). rival: who they played most, with
  rival_line under the name and the wins of each at the end. facts and ground: the two lines under the court.
  photo, rival_photo: JPEG bytes or None."""
  layout = match_story.PLAIN
  img = match_story._court(surface, False).copy()
  over = Image.new('RGBA', (WIDTH, HEIGHT), (0, 0, 0, 0))
  draw = ImageDraw.Draw(over)
  pad, white = match_story.PAD, match_story.WHITE

  top = match_story.SAFE_TOP + 18
  img.alpha_composite(og_image._logo(72), (pad, top))
  draw.text((pad + 90, top + 36), brand, font=og_image._font('bold', 38), fill=white, anchor='lm')
  draw.text((WIDTH - pad, top + 36), link, font=og_image._font('bold', 34), fill=white, anchor='rm')

  net = (layout.far + layout.near) / 2
  high = match_story.SCORE
  slack = net - high - layout.far - (layout.photo + 182)
  match_story._player(
    img,
    draw,
    dict(name=name, line=line, photo=photo, won=True),
    int(layout.far + slack * 0.6),
    layout.photo,
    match_story.LIME,
    '',
  )

  # The year on the net, a ball between its two halves.
  match_story._plate(
    img,
    [WIDTH / 2 - 250, net - high, WIDTH / 2 + 250, net + high],
    30,
    match_story.DARK + (250,),
  )
  big = og_image._font('bold', 132)
  first, second = divmod(year, 100)
  draw.text((WIDTH / 2 - 36, net - 4), '%02d' % first, font=big, fill=white, anchor='rm')
  draw.text(
    (WIDTH / 2 + 36, net - 4), '%02d' % second, font=big, fill=match_story.LIME, anchor='lm'
  )
  over.alpha_composite(match_story._ball(48), (WIDTH // 2 - 24, int(net) - 24))

  # Their numbers, two by two, and who they played most.
  wide, tall = TILE
  left = (WIDTH - wide * 2 - GAP) / 2
  top = net + high + 24
  for i, (value, word) in enumerate(tiles):
    x, y = left + (i % 2) * (wide + GAP), top + (i // 2) * (tall + GAP)
    _tile(img, draw, x, y, value, word, accent=i == 1)
  top += 2 * (tall + GAP)
  right = WIDTH - left
  match_story._plate(
    img, [left, top, right, top + 124], 26, match_story.WHITE + (255,), blur=14, drop=8, shade=60
  )
  img.alpha_composite(og_image.avatar(92, rival_photo, rival), (int(left) + 16, int(top) + 16))
  score_font = og_image._font('bold', 46)
  draw.text(
    (right - 28, top + 62), rival_score, font=score_font, fill=match_story.DARK, anchor='rm'
  )
  room = right - left - 180 - draw.textlength(rival_score, font=score_font)
  text, font = og_image._fit(draw, rival, 'bold', 40, room, min_size=26)
  draw.text((left + 130, top + 44), text, font=font, fill=match_story.DARK, anchor='lm')
  text, font = og_image._fit(draw, rival_line, 'medium', 30, room, min_size=22)
  draw.text((left + 130, top + 88), text, font=font, fill=(73, 80, 87), anchor='lm')  # oc-gray-7

  y = layout.near + 36
  for text, weight, size in ((facts, 'bold', 36), (ground, 'medium', 32)):
    if text:
      text, font = og_image._fit(draw, text, weight, size, WIDTH - pad * 2, min_size=22)
      draw.text((WIDTH / 2, y), text, font=font, fill=white, anchor='mt')
      y += 54

  img.alpha_composite(over)
  return og_image._png(img)
