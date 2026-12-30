"""The colour of the screen in a few places, from the pictures: is the page green to its edges?"""

import glob
import sys

from PIL import Image

for path in sorted(glob.glob(sys.argv[1] + '/*.png')):
  picture = Image.open(path).convert('RGB')
  w, h = picture.size
  spots = [picture.getpixel((int(w * 0.03), int(h * y))) for y in (0.01, 0.06, 0.08, 0.5, 0.87, 0.9, 0.95, 0.995)]
  print('COLOUR %-28s %s' % (path.split('/')[-1], ' '.join('#%02x%02x%02x' % spot for spot in spots)))
