"""The hidden /picasso/: one brush, the same paints, and what you do with them.

Lipis, 2026-12-28: "he used the same tools (paintbrush and colors) but the way you
use them mattered", "also malaga", "and his full name for fun". So the page doesn't
say it, it does it. Every picture on it is made of the same STROKES brush strokes,
which only change places: first the club's potato the way we paint it, then the way
he would, with both eyes on the same side, and then his life from Málaga on. The
visitor gets the same brush, and the page does the same to whatever they draw
(site/cubist.ts). Hidden like the tributes of legends.py: nothing links here.

A picture says where every stroke goes, by its name, from the first to the last one
on the canvas, which is 600 by 600. A stroke is one of two things:

  ('mouth', 'ink', 14, '~253,380 305,393 352,366')              a line and how wide it is
  ('body', 'orange', '40,64 40,330', '232,52 230,330', 0.05)    a wide one, by its two sides

The points are corners, or a curve goes through them when they start with a ~, and a z
at the end closes it. The last number of a line is how much the brush is lifted at its
end, 1 if there is none, and of a wide one how much darker its second side is.
site/brush.ts paints them, and site/easel.ts walks them from one picture to the next.

He died in 1973, so his works belong to his heirs until the end of 2043. Nothing here
is one of them or a copy of one: the pictures are ours, each in the manner of its years.

The facts come from the museums (museocasanatalpicasso.malaga.eu, museupicassobcn.cat,
museoreinasofia.es, artic.edu for the house paint), guinnessworldrecords.com,
timesofisrael.com for the painting he gave to Greece, amigosjabega.org for the eyes of
the boats, life.com and Wikipedia. The full name is the one of his baptism in Málaga on
10 November 1881, as the diocese has it (laopinion.com, 27 October 2012). What he said
about the yellow spot is as Eisenstein wrote it down in The Film Sense, and about the
computers it's The Paris Review 32, of 1964. No App Engine imports.
"""

import collections
import functools
import math

# Open Color's, and at the end four mixed out of them for 'facets'.
PAINTS = {
  'ink': '#212529',
  'white': '#ffffff',
  'lime': '#a9e34b',
  'orange': '#ff922b',
  'peach': '#ffc078',
  'rust': '#e8590c',
  'yellow': '#ffd43b',
  'mist': '#d0ebff',
  'sky': '#74c0fc',
  'azure': '#4dabf7',
  'blue': '#1c7ed6',
  'navy': '#1864ab',
  'hill': '#66a80f',
  'sand': '#ffe8cc',
  'dune': '#ffd8a8',
  'rose': '#fcc2d7',
  'pink': '#f783ac',
  'light': '#ced4da',
  'grey': '#868e96',
  'dusk': '#495057',
  'ochre': '#c39c72',
  'umber': '#8a6448',
  'stone': '#e3dccf',
  'slate': '#b9b2a6',
}

LINE = 'Είχε το ίδιο πινέλο και τα ίδια χρώματα με όλους. Όλα είναι στο πώς.'

# The visitor's box: its paint, and what a screen reader calls it.
BOX = (
  ('#ff922b', 'Πορτοκαλί'),
  ('#e03131', 'Κόκκινο'),
  ('#ffd43b', 'Κίτρινο'),
  ('#1c7ed6', 'Μπλε'),
  ('#212529', 'Μαύρο'),
)


def _disc(x, y, rx, ry=None, tilt=0.0):
  """The two sides of a round one."""
  ry = ry or rx
  sides = []
  for way in (1, -1):
    points = []
    for i in range(7):
      angle = math.pi + way * math.pi * i / 6
      u, v = math.cos(angle) * rx, math.sin(angle) * ry
      across = x + u * math.cos(tilt) - v * math.sin(tilt)
      down = y + u * math.sin(tilt) + v * math.cos(tilt)
      points.append('%d,%d' % (round(across), round(down)))
    sides.append('~' + ' '.join(points))
  return sides


def _box(left, top, right, bottom):
  return [
    '%d,%d %d,%d' % (left, top, left, bottom),
    '%d,%d %d,%d' % (right, top, right, bottom),
  ]


def _diamond(x, y, width, height):
  return [
    '%d,%d %d,%d %d,%d' % (x, y - height, x + side * width, y, x, y + height) for side in (-1, 1)
  ]


# fmt: off
# The club's logo with a brush: a potato with sunglasses on lime.
OURS = (
  ('bg1', 'lime', '40,64 40,330', '232,52 230,330', 0.05),
  ('bg2', 'lime', '215,50 215,330', '405,58 400,330', 0.05),
  ('bg3', 'lime', '390,56 385,330', '562,62 556,330', 0.05),
  ('bg4', 'lime', '44,310 40,556', '240,300 236,560', 0.05),
  ('bg5', 'lime', '225,300 222,552', '400,310 398,560', 0.05),
  ('bg6', 'lime', '385,300 388,556', '558,310 562,540', 0.05),
  ('body', 'orange', '~95,303 106,246 138,196 184,161 240,145 299,148 357,142 415,143 465,172 496,221 504,279', '~95,303 105,360 132,412 178,447 236,448 295,446 353,438 408,417 455,383 489,335 504,279', -0.1),
  ('light', 'peach', '~98,300 110,246 140,200 186,166 240,150 299,152 357,146 410,150 448,174 470,215 476,262', '~98,300 104,345 128,386 170,414 230,418 290,414 345,406 395,384 436,350 464,310 476,262', -0.1),
  ('shine', 'white', 13, '~152,300 156,268 170,238 192,214 219,198'),
  ('mark1', 'rust', 10, '~394,211 404,215 415,212 429,197'),
  ('mark2', 'rust', 10, '~220,401 237,412 257,406'),
  ('outline', 'ink', 19, '~300,147 240,145 184,161 138,196 106,246 95,303 105,360 132,412 178,447 236,448 295,446 353,438 408,417 455,383 489,335 504,279 496,221 465,172 415,143 357,142z', 0.4),
  ('arm1', 'ink', 15, '102,240 188,256', 0),
  ('arm2', 'ink', 15, '496,240 412,256', 0),
  ('bridge', 'ink', 14, '~274,266 300,258 326,266', 0),
  ('lens1', 'ink', '172,250 286,250', '~172,250 177,302 199,326 227,332 256,327 280,304 286,250', 0.1),
  ('lens2', 'ink', '316,250 431,250', '~316,250 322,302 344,327 372,332 401,327 425,304 431,250', 0.1),
  ('lid1', 'ink', 15, '166,246 292,248', 0),
  ('lid2', 'ink', 15, '308,248 437,246', 0),
  ('glint1', 'white', 11, '203,304 235,270'),
  ('glint2', 'white', 11, '348,304 380,270'),
  ('mouth', 'ink', 14, '~253,380 278,391 305,393 331,384 352,366'),
)

# The same strokes and the same paints, his way: a profile that looks left, and both
# eyes on the same side of the nose. The glasses became the eyes, their glints the whites.
HIS = (
  ('bg1', 'lime', '38,46 40,190 46,330', '330,42 170,170 88,320', 0.25),
  ('bg4', 'lime', '44,296 40,430 48,560', '88,316 150,470 336,562', -0.2),
  ('bg2', 'lime', '290,46 430,60 562,42', '300,114 430,106 562,220', 0.25),
  ('bg6', 'lime', '532,318 436,452 280,562', '564,186 560,420 556,558', -0.2),
  ('body', 'orange', '430,104 536,196 530,332 436,456 290,502', '330,100 340,240 360,340 330,420 290,502', 0.25),
  ('bg3', 'lime', '150,196 88,320 144,456 290,502', '322,104 280,240 176,336 236,392 290,502', -0.4),
  ('light', 'peach', '306,110 430,104 480,148 440,350', '320,108 282,226 176,336 270,372 440,350', 0.2),
  ('bg5', 'lime', '176,336 240,396 290,502', '430,350 372,400 290,502', 0.4),
  ('mark2', 'rust', 13, '474,392 440,432 396,454'),
  ('lens1', 'ink', '~316,212 344,176 392,160 446,172 474,206', '~316,212 350,238 396,248 444,238 474,206', 0),
  ('glint1', 'white', '~332,210 352,188 392,176 436,186 460,206', '~332,210 356,226 396,235 434,226 460,206', 0),
  ('arm1', 'ink', *_disc(393, 203, 17, 21, 1.5), 0.1),
  ('lens2', 'ink', '~352,336 376,290 424,268 480,284 510,328', '~352,336 390,366 436,376 482,362 510,328', 0),
  ('glint2', 'white', '~370,334 388,302 424,284 470,296 494,327', '~370,334 396,354 436,363 472,351 494,327', 0),
  ('arm2', 'ink', *_disc(430, 321, 21, 25, 1.7), 0.1),
  ('lid1', 'ink', 15, '306,176 356,138 456,138', 0.6),
  ('lid2', 'ink', 15, '340,296 378,256 506,256', 0.6),
  ('bridge', 'ink', 16, '330,104 282,226 176,336 252,352 232,394 290,500', 0.6),
  ('mouth', 'ink', 16, '236,420 306,436 350,414 384,440', 0.8),
  ('mark1', 'rust', 12, '214,326 238,340'),
  ('shine', 'white', 13, '336,124 410,122 448,150'),
  ('outline', 'ink', 19, '302,110 150,196 88,320 144,456 290,504 436,458 532,332 538,194 430,102z', 0.4),
)

# Málaga: the sun over the sea, the cathedral that never got its second tower (La
# Manquita, the one-armed lady), and on the sand a jábega, the boat with the eyes.
MALAGA = (
  ('bg1', 'mist', '38,46 310,44', '38,196 310,200', -0.1),
  ('bg2', 'mist', '290,46 562,50', '290,200 562,196', -0.1),
  ('light', 'yellow', *_disc(424, 150, 74, 73), 0.1),
  ('bg4', 'sky', '130,186 562,190', '150,278 562,272', 0.1),
  ('bg5', 'blue', '120,262 562,258', '120,410 562,402', 0.25),
  ('bg3', 'hill', '~38,214 90,186 150,196 214,250 262,330 286,380', '38,392 286,400', 0.25),
  ('bg6', 'sand', '~38,352 150,360 290,398 420,408 562,396', '42,558 560,554', -0.2),
  ('glint2', 'white', *_box(112, 236, 206, 372), -0.25),
  ('lens1', 'white', *_box(66, 150, 120, 366), 0.25),
  ('lid1', 'rust', 15, '56,154 93,104 130,154', 0.1),
  ('lid2', 'rust', 14, '118,234 212,234', 0.1),
  ('arm1', 'ink', 15, '93,186 93,214', 0.1),
  ('bridge', 'ink', '~146,366 146,320 158,302 172,320 172,366', '146,366 150,366 158,366 166,366 172,366', 0),
  ('body', 'white', '~196,420 290,456 412,452 540,376', '~226,480 300,520 420,512 500,452', 0.15),
  ('shine', 'rust', 17, '~208,448 304,486 420,480 522,414', 0.1),
  ('outline', 'ink', 14, '~192,410 288,456 412,452 552,362 530,424 486,474 420,514 296,524 222,482z', 0.3),
  ('glint1', 'white', '~420,462 442,444 470,436 496,440', '~420,462 446,470 476,462 496,440', 0),
  ('lens2', 'ink', *_disc(458, 453, 11, 12), 0),
  ('mouth', 'ink', 9, '~414,462 440,440 472,430 502,436', 0.6),
  ('arm2', 'ink', 11, '316,430 210,552', 0.2),
  ('mark1', 'grey', 9, '~232,92 248,78 262,94 276,78 292,90', 0.6),
  ('mark2', 'grey', 9, '~296,140 308,130 319,142 331,130 344,140', 0.6),
)

BLUE = (
  ('bg1', 'navy', '38,46 40,320', '240,42 236,320', 0.1),
  ('bg2', 'navy', '220,44 220,330', '410,46 404,330', -0.1),
  ('bg3', 'navy', '392,46 392,330', '562,44 560,330', -0.2),
  ('bg4', 'blue', '38,300 562,290', '40,430 560,410', 0.2),
  ('bg5', 'blue', '40,400 562,390', '40,500 560,490', 0.1),
  ('bg6', 'navy', '40,480 562,470', '44,558 556,558', 0.1),
  ('light', 'mist', *_disc(150, 128, 44, 44), 0.1),
  ('lens1', 'navy', *_disc(170, 116, 38, 38), 0.1),
  ('body', 'azure', '~196,470 190,400 214,320 270,262 340,250 404,282 440,350 446,420 430,480', '~196,470 230,506 300,520 370,516 430,480', 0.3),
  ('glint1', 'sky', '~206,440 206,380 232,316 282,276 330,270', '~206,440 250,420 300,380 330,330 330,270', 0.35),
  ('mark2', 'mist', 14, '~214,400 224,350 248,312', 0.8),
  ('outline', 'ink', 17, '~340,248 270,260 212,318 188,400 194,470 230,508 300,522 370,518 432,482 448,420 442,350 406,280z', 0.4),
  ('arm1', 'ink', 13, '206,384 252,392', 0),
  ('arm2', 'ink', 13, '440,370 392,388', 0),
  ('lid1', 'ink', 15, '244,398 316,376', 0),
  ('lid2', 'ink', 15, '330,376 402,392', 0),
  ('bridge', 'ink', 12, '~314,380 322,370 334,380', 0),
  ('glint2', 'ink', '246,402 316,380', '~246,402 262,434 292,440 314,418 316,380', 0.1),
  ('lens2', 'ink', '330,380 402,396', '~330,380 332,416 352,440 384,434 402,396', 0.1),
  ('shine', 'mist', 9, '280,424 300,398', 0.3),
  ('mark1', 'mist', 10, '~288,448 283,466 291,478', 0.2),
  ('mouth', 'ink', 13, '~304,490 326,476 352,488', 0.8),
)

# A harlequin: the two horns of his hat with their bells, and the diamonds.
ROSE = (
  ('bg1', 'dune', '38,46 40,340', '236,42 232,340', 0.1),
  ('bg2', 'rose', '216,44 212,340', '562,46 560,340', 0.1),
  ('bg3', 'rose', '38,322 330,326', '40,558 330,556', -0.2),
  ('bg4', 'dune', '310,328 562,326', '310,556 562,558', 0.2),
  ('bg5', 'pink', '~156,276 116,214 92,150 104,86', '~316,206 262,166 190,128 104,86', 0.3),
  ('bg6', 'azure', '~286,206 340,160 412,112 496,70', '~444,276 494,206 514,140 496,70', -0.3),
  ('body', 'peach', '~126,352 146,268 212,214 300,198 388,214 454,268 474,352', '~126,352 146,440 212,498 300,516 388,498 454,440 474,352', 0.2),
  ('lens1', 'azure', *_diamond(184, 420, 50, 62), 0.1),
  ('light', 'pink', *_diamond(284, 420, 50, 62), 0.1),
  ('lens2', 'white', *_diamond(384, 420, 50, 62), 0.1),
  ('glint1', 'white', '234,420 196,466 226,506', '234,420 284,482 262,512', 0.1),
  ('glint2', 'azure', '334,420 284,482 304,514', '334,420 384,482 360,506', 0.1),
  ('outline', 'ink', 18, '~300,194 210,210 142,266 122,352 142,442 210,502 300,520 390,502 458,442 478,352 458,266 388,210z', 0.4),
  ('arm1', 'ink', 14, '136,288 208,300', 0),
  ('arm2', 'ink', 14, '464,288 392,300', 0),
  ('bridge', 'ink', 13, '~284,304 300,296 316,304', 0),
  ('lid1', 'ink', 34, '200,306 290,308', 0),
  ('lid2', 'ink', 34, '310,308 400,306', 0),
  ('mouth', 'ink', 12, '~268,356 300,366 334,350', 0.6),
  ('shine', 'white', 9, '224,314 242,298', 0.3),
  ('mark1', 'yellow', *_disc(104, 84, 17, 17), 0),
  ('mark2', 'yellow', *_disc(496, 68, 17, 17), 0),
)

# Cubism: the same glasses from the front and from the side.
FACETS = (
  ('bg1', 'stone', '38,46 60,560', '260,42 160,560', 0.2),
  ('bg3', 'stone', '562,60 420,330 440,558', '562,300 562,430 560,558', -0.3),
  ('bg2', 'ochre', '232,44 330,170 250,300', '562,46 480,200 420,330', 0.3),
  ('bg4', 'umber', '56,560 130,430 250,360', '440,560 400,470 330,420', 0.3),
  ('bg5', 'slate', '110,120 86,260 130,440', '310,84 230,240 250,400', 0.35),
  ('bg6', 'ochre', '330,420 420,330 520,300', '410,556 480,470 544,410', -0.3),
  ('body', 'peach', '~150,330 170,230 250,170 340,152', '~150,330 190,400 280,440 340,152', 0.35),
  ('light', 'sand', '334,152 460,198 490,300', '250,300 330,400 490,300', 0.3),
  ('glint2', 'slate', '270,300 250,420 300,482', '334,360 350,430 300,482', 0.4),
  ('lens1', 'ink', '200,250 296,226', '~200,250 214,300 246,314 280,290 296,226', 0.2),
  ('lens2', 'ink', '350,214 372,320', '~350,214 410,226 424,262 408,304 372,320', 0.2),
  ('glint1', 'white', 11, '222,290 256,252', 0),
  ('lid1', 'ink', 13, '186,256 306,222', 0.2),
  ('lid2', 'ink', 13, '344,204 378,334', 0.2),
  ('bridge', 'ink', 12, '296,226 330,180 350,214', 0.2),
  ('arm1', 'ink', 12, '200,250 104,300', 0.6),
  ('arm2', 'ink', 12, '372,320 476,360', 0.6),
  ('mouth', 'ink', 13, '~252,384 290,398 334,378', 0.5),
  ('outline', 'ink', 14, '146,336 160,240 240,170 340,148 464,194 494,300 424,402 300,490 196,420', 0.4),
  ('shine', 'white', 10, '~176,312 190,252 236,208', 0.5),
  ('mark1', 'rust', 11, '436,238 456,254', 0),
  ('mark2', 'rust', 11, '204,366 226,380', 0),
)

# Not his Guernica: the oak of the town, which came through the bombing, two houses
# that didn't, and something that grows.
OAK = (
  ('bg1', 'dusk', '38,46 40,470', '320,42 180,470', 0.25),
  ('bg3', 'dusk', '290,44 420,470', '562,44 560,470', -0.25),
  ('bg2', 'grey', '250,44 120,470', '360,44 480,470', 0.05),
  ('bg5', 'grey', '38,448 562,452', '44,558 556,558', 0.3),
  ('bg4', 'light', '44,456 52,250', '150,456 132,300', 0.25),
  ('bg6', 'light', '452,456 470,300', '560,456 552,220', -0.25),
  ('body', 'ink', '~252,478 276,420 278,330 260,250', '~356,478 330,420 326,330 348,250', 0.25),
  ('lens1', 'white', '~150,226 176,150 240,104 300,120', '~150,226 190,280 260,284 300,120', 0.25),
  ('light', 'light', '~250,116 330,76 414,110 462,190', '~250,116 290,200 380,240 462,190', 0.25),
  ('lens2', 'white', '~300,226 360,180 430,184 466,236', '~300,226 350,290 420,296 466,236', -0.25),
  ('glint1', 'grey', '~196,250 230,200 290,186 350,214', '~196,250 240,306 310,304 350,214', 0.25),
  ('outline', 'ink', 14, '~236,300 176,284 142,226 172,146 240,98 330,68 420,102 470,182 474,240 428,298 366,300', 0.3),
  ('arm1', 'ink', 15, '296,330 214,226', 0.8),
  ('arm2', 'ink', 15, '312,330 398,214', 0.8),
  ('bridge', 'ink', 14, '303,320 306,140', 0.8),
  ('lid1', 'ink', 13, '46,456 50,248 78,282 96,246 118,300 134,286 150,456', 0.2),
  ('lid2', 'ink', 13, '450,456 468,300 494,316 512,250 530,268 552,212 560,456', 0.2),
  ('glint2', 'ink', *_box(82, 340, 108, 392), 0),
  ('mouth', 'ink', 13, '38,456 562,456', 0.1),
  ('shine', 'white', 8, '~404,546 400,520 406,494', 0.2),
  ('mark1', 'white', '~404,518 384,508 368,514', '~404,518 392,526 368,514', 0),
  ('mark2', 'white', '~405,500 416,476 436,470', '~405,500 426,498 436,470', 0),
)

DOVE = (
  ('bg1', 'sky', '38,46 40,330', '240,42 236,330', 0.1),
  ('bg2', 'mist', '220,44 220,330', '400,46 400,330', 0.1),
  ('bg3', 'sky', '384,46 384,330', '562,44 560,330', -0.1),
  ('bg4', 'mist', '38,310 40,558', '230,310 236,556', 0.1),
  ('bg5', 'sky', '216,310 220,560', '400,310 404,556', 0.1),
  ('bg6', 'mist', '386,310 390,556', '560,310 556,558', 0.1),
  ('body', 'white', '~108,286 150,240 262,234 350,280 420,322 530,320', '~108,286 140,380 230,430 340,424 430,378 530,350', 0.15),
  ('glint2', 'white', '430,326 558,266 536,330 558,396', '430,372 500,376 536,384 558,396', 0.2),
  ('glint1', 'light', '~270,290 320,250 400,190 470,140', '~270,290 350,320 440,250 470,140', 0.2),
  ('light', 'white', '~250,284 268,200 328,112 424,68', '~250,284 340,306 424,220 424,68', 0.25),
  ('lens1', 'white', *_disc(156, 266, 56, 48), 0.1),
  ('lens2', 'ink', *_disc(142, 256, 10, 10), 0),
  ('outline', 'ink', 14, '~104,284 98,250 128,220 172,216 214,236 262,234', 0.4),
  ('lid1', 'ink', 13, '~250,290 262,210 320,120 424,64 430,150 400,230 330,300', 0.6),
  ('lid2', 'ink', 12, '~340,300 420,260 476,136', 0.6),
  ('bridge', 'ink', 13, '~108,300 134,380 220,432 330,424 430,374 558,400 540,330 562,262 440,322', 0.5),
  ('arm1', 'ink', 10, '~290,250 340,210 380,150', 0.6),
  ('arm2', 'ink', 10, '~310,280 370,240 410,180', 0.6),
  ('mouth', 'hill', 9, '~102,278 78,310 44,332', 0.4),
  ('shine', 'hill', '~76,308 52,304 44,280', '~76,308 74,286 44,280', 0),
  ('mark1', 'rust', 12, '222,428 216,472 190,482', 0.3),
  ('mark2', 'rust', 12, '262,430 264,476 238,488', 0.3),
)

# A court where Málaga was. The sun stays where it is and is the ball.
BALL = (
  ('bg1', 'mist', '38,46 310,44', '38,196 310,200', -0.1),
  ('bg2', 'mist', '290,46 562,50', '290,200 562,196', -0.1),
  ('bg3', 'hill', '38,184 562,188', '38,262 562,258', 0.2),
  ('light', 'yellow', *_disc(424, 150, 74, 73), 0.1),
  ('shine', 'white', 11, '~366,108 404,136 414,176 398,216', 0.1),
  ('bg4', 'lime', '38,250 562,248', '38,318 562,314', 0.1),
  ('bg5', 'blue', '38,304 562,300', '38,440 562,440', 0.15),
  ('bg6', 'blue', '38,424 562,424', '42,558 560,554', 0.15),
  ('glint1', 'white', '38,336 562,330', '38,350 562,344', 0),
  ('glint2', 'white', '452,338 556,556', '470,338 562,528', 0),
  ('body', 'orange', '~92,432 104,372 150,334 214,326 276,342 312,388 314,436', '~92,432 112,490 164,514 228,514 280,490 314,436', 0.3),
  ('outline', 'ink', 15, '~212,322 148,330 100,370 88,432 108,494 162,518 230,518 284,494 318,436 316,386 278,338z', 0.4),
  ('lens1', 'ink', '118,398 190,392', '~118,398 126,430 152,440 180,428 190,392', 0),
  ('lens2', 'ink', '208,390 280,384', '~208,390 218,422 246,430 272,416 280,384', 0),
  ('bridge', 'ink', 12, '94,400 200,390 312,382', 0),
  ('mouth', 'ink', 12, '~176,466 208,474 240,456', 0.5),
  ('mark1', 'rust', 9, '~244,352 254,357 264,349', 0),
  ('mark2', 'rust', 9, '~136,474 146,481 158,477', 0),
  ('arm1', 'ink', 17, '308,424 372,352', 0),
  ('arm2', 'ink', 13, '~372,352 366,300 392,262 436,262 446,300 424,342z', 0),
  ('lid1', 'ink', 5, '384,284 430,334', 0),
  ('lid2', 'ink', 5, '436,280 382,330', 0),
)

# The potato in three strokes: the glasses are one line.
FEW = (
  ('outline', 'ink', 17, OURS[11][3], 0.4),
  ('bridge', 'ink', 15, '~100,236 168,248 176,304 226,332 276,306 288,256 302,246 316,254 326,306 374,334 422,306 432,250 500,238', 0.3),
  ('mouth', 'ink', 14, '~253,384 278,395 305,397 331,388 352,370'),
)
# fmt: on

STROKES = len(OURS)
COLOURS = len({stroke[1] for stroke in OURS})

GREYS = {'orange': 'grey', 'peach': 'light', 'rust': 'dusk'}


def _grey(stroke):
  """The same stroke on a stone: a print has no colours."""
  paint = 'white' if stroke[0].startswith('bg') else GREYS.get(stroke[1], stroke[1])
  return (stroke[0], paint, *stroke[2:])


def _with_rest(strokes):
  """The strokes a picture does without wait at the bottom of the canvas, in a row."""
  used = {stroke[0] for stroke in strokes}
  rest = [stroke for stroke in OURS if stroke[0] not in used]
  step = min(48, 510 / max(1, len(rest) - 1))
  left = 300 - step * (len(rest) - 1) / 2
  dabs = tuple(
    (name, paint, 13, '%d,571 %d,589' % (left + i * step - 5, left + i * step + 5), 0)
    for i, (name, paint, *_) in enumerate(rest)
  )
  return (*strokes, *dabs)


def _box_of_paints():
  """Before anybody paints anything: every stroke next to the others, wide ones first."""
  dabs = []
  for i, (name, paint, size, *_) in enumerate(
    sorted(OURS, key=lambda one: isinstance(one[2], int))
  ):
    x, y = 95 + i % 6 * 82, 112 + i // 6 * 125
    if isinstance(size, int):
      line = '~%d,%d %d,%d %d,%d' % (x - 12, y - 44, x + 4, y, x - 6, y + 44)
      dabs.append((name, paint, size, line))
    else:
      dabs.append((name, paint, *_box(x - 30, y - 46, x + 30, y + 46), 0.1))
  return tuple(dabs)


STONE = tuple(_grey(stroke) for stroke in OURS)
HALF = ('light', 'mark1', 'outline', 'arm1', 'arm2', 'bridge', 'lens1', 'lens2', 'lid1', 'lid2')

PICTURES = {
  'box': _box_of_paints(),
  'ours': OURS,
  'his': HIS,
  'malaga': MALAGA,
  'blue': BLUE,
  'rose': ROSE,
  'facets': FACETS,
  'oak': OAK,
  'stone': STONE,
  'fewer': _with_rest(tuple(stroke for stroke in STONE if stroke[0] in (*HALF, 'mouth'))),
  'few': _with_rest(FEW),
  'dove': DOVE,
  'ball': BALL,
}

# A stop of his life: the paint of those years, and the pictures that its canvas shows,
# one after the other.
Step = collections.namedtuple('Step', 'year paint heading text pictures')
STORY = (
  Step(
    '1881',
    'yellow',
    'Μάλαγα',
    'Γεννήθηκε εκεί, 25 Οκτωβρίου. Η πρώτη του λέξη, έλεγε η μαμά του, ήταν «πιζ», από το lápiz, το μολύβι. Οι βάρκες της Μάλαγας έχουν ένα μάτι σε κάθε πλευρά της πλώρης. Αυτός αργότερα θα έβαζε και τα δύο από τη μία.',
    ('malaga',),
  ),
  Step(
    '1901',
    'azure',
    'Μόνο μπλε',
    'Έχασε έναν φίλο του, τον Casagemas, και για τρία χρόνια ζωγράφιζε σχεδόν μόνο με μπλε. Το πινέλο ήταν το ίδιο.',
    ('blue',),
  ),
  Step(
    '1904',
    'pink',
    'Και μετά ροζ',
    'Στο Παρίσι άρχισε να ζωγραφίζει τον κόσμο του τσίρκου, ακροβάτες και αρλεκίνους, και τα χρώματα ζεστάθηκαν.',
    ('rose',),
  ),
  Step(
    '1907',
    'ochre',
    'Από παντού μαζί',
    'Με τον Braque έφτιαξαν τον κυβισμό: το ίδιο πράγμα από μπροστά, από το πλάι και από πίσω, σε μία εικόνα. Η πατάτα δεν παραξενεύτηκε. Έχει ούτως ή άλλως μάτια παντού.',
    ('facets',),
  ),
  Step(
    '1937',
    'light',
    'Χωρίς χρώμα',
    'Βομβάρδισαν την Guernica, και άφησε όλα τα χρώματα στην άκρη. Μαύρο, άσπρο και γκρι, σε έναν πίνακα σχεδόν όσο το φάρδος του γηπέδου στα μονά. Η βελανιδιά της πόλης έμεινε όρθια.',
    ('oak',),
  ),
  Step(
    '1945',
    'grey',
    'Έντεκα ταύροι',
    'Τύπωσε τον ίδιο ταύρο έντεκα φορές, και σιγά σιγά του έβγαζε ό,τι περίσσευε. Ο τελευταίος είναι λίγες γραμμές, και είναι ακόμα ταύρος. Στη δική μας πατάτα φτάνουν τρεις πινελιές.',
    ('stone', 'fewer', 'few'),
  ),
  Step(
    '1949',
    'sky',
    'Paloma',
    'Ένα περιστέρι του έγινε το σύμβολο της ειρήνης. Την ίδια άνοιξη απέκτησε κόρη και την είπε Paloma, περιστέρι. Στη Μάλαγα τα ζωγράφιζε ο μπαμπάς του, και τα πόδια, λένε, τα άφηνε στον μικρό.',
    ('dove',),
  ),
)

# The end of the story: back to Málaga, and then the sun is a ball.
YELLOW = Step(
  '',
  'yellow',
  'Μια κίτρινη βούλα',
  'Κάποιοι ζωγράφοι κάνουν τον ήλιο μια κίτρινη βούλα. Άλλοι, με την τέχνη και το μυαλό τους, κάνουν μια κίτρινη βούλα ήλιο.',
  ('malaga', 'ball'),
)

# His whole name, as a signature on a canvas of 600 by 600 that keeps running out of
# room: it starts at the bottom right, where a signature goes, and turns with the canvas
# at every corner. (word, x, y, turned), measured with Mansalva at NAME_SIZE.
NAME_SIZE = 62
NAME = (
  ('Pablo', 410, 578, 0),
  ('Diego', 570, 520, -90),
  ('José', 570, 346, -90),
  ('Francisco', 520, 22, 180),
  ('de', 241, 22, 180),
  ('Paula', 22, 80, 90),
  ('Juan', 22, 250, 90),
  ('Nepomuceno', 80, 520, 0),
  ('María', 520, 462, -90),
  ('de', 520, 274, -90),
  ('los', 520, 192, -90),
  ('Remedios', 462, 80, 180),
  ('Cipriano', 80, 138, 90),
  ('de', 80, 377, 90),
  ('la', 138, 462, 0),
  ('Santísima', 462, 404, -90),
  ('Trinidad', 404, 138, 180),
  ('Ruiz', 138, 196, 90),
  ('y', 138, 334, 90),
  ('Picasso', 202, 320, 0),
)
# How much of the painting is left from this word on.
ROOM = {'Pablo': 0.8, 'Nepomuceno': 0.58, 'la': 0.36, 'Picasso': 0}

# (icon, heading, text), as in legends.Legend.lessons.
FACTS = (
  (
    'house-door-fill',
    'Μπογιά για τοίχους',
    'Τα ίδια χρώματα με όλους, στην κυριολεξία: έβαζε και Ripolin, την κοινή μπογιά των σπιτιών. Το επιβεβαίωσαν με ακτίνες Χ το 2013.',
  ),
  (
    'lightbulb-fill',
    'Και χωρίς πινέλο',
    'Το 1949 ζωγράφισε στον αέρα με έναν φακό, στο σκοτάδι, και ο Gjon Mili τον φωτογράφισε για το Life.',
  ),
  (
    'trophy-fill',
    'Και ο Rafa στη Μάλαγα',
    'Εκεί που ξεκίνησε ο Pablo, σταμάτησε ο Rafa: το τελευταίο ματς της καριέρας του ήταν στη Μάλαγα, στο Davis Cup του 2024.',
  ),
  (
    'geo-alt-fill',
    'Ένας για την Ελλάδα',
    'Το 1949 μας χάρισε έναν πίνακα για την Αντίσταση. Τον έκλεψαν από την Εθνική Πινακοθήκη το 2012 και βρέθηκε το 2021 σε μια ρεματιά στην Κερατέα.',
  ),
  (
    'incognito',
    'Ύποπτος για τη Mona Lisa',
    'Όταν την έκλεψαν από το Λούβρο, το 1911, η αστυνομία ανέκρινε κι αυτόν. Δεν την είχε.',
  ),
  (
    'chat-quote-fill',
    'Το είπε και δεν το είπε',
    'Για τους υπολογιστές, το 1964: «Μα είναι άχρηστοι. Μόνο απαντήσεις δίνουν.» Αυτό το είπε. Το «οι μεγάλοι κλέβουν» κανείς δεν βρήκε πού το είπε.',
  ),
)

NUMBERS = (
  (len(NAME), 'λέξεις το όνομά του'),
  (13500, 'πίνακες και σχέδια, πάνω κάτω'),
  (75, 'χρόνια με το πινέλο'),
  (35, 'μέρες για την Guernica'),
)

LESSONS = (
  (
    'brush-fill',
    'Δεν φταίει το πινέλο',
    'Ούτε η ρακέτα. Τα ίδια έχουν όλοι, μετράει τι κάνεις με αυτά.',
  ),
  (
    'mortarboard-fill',
    'Πρώτα οι κανόνες',
    'Στα 13 έβγαλε σε μία εβδομάδα τις εξετάσεις που οι άλλοι ήθελαν έναν μήνα. Μετά έσπασε ό,τι είχε μάθει.',
  ),
  (
    'scissors',
    'Βγάλε ό,τι περισσεύει',
    'Όπως με τον ταύρο. Μια καλή μπαλιά είναι καλύτερη από τρεις εντυπωσιακές.',
  ),
  (
    'arrow-repeat',
    'Μη μένεις στο ίδιο',
    'Μπλε, ροζ, κύβοι, γκρι. Μόλις τον μάθαιναν, άλλαζε παιχνίδι.',
  ),
)

# Where his own are.
MUSEUMS = (
  ('Museo Picasso Málaga', 'https://www.museopicassomalaga.org/'),
  ('Museu Picasso Barcelona', 'https://museupicassobcn.cat/'),
  ('Museo Reina Sofía', 'https://www.museoreinasofia.es/'),
)


@functools.cache
def for_page():
  """What site/picasso.ts needs, as JSON."""
  return {'paints': PAINTS, 'pictures': PICTURES}
