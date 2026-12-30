"""The band of gigs.py on its own Instagram. Whoever runs its room (backstage.py) writes its name
there once. From then on the flyers on Poures TV have it on their strips, and each thing that the
band has on the channel has a story as well (band_story.py): the same words, in the language of
whoever shares it.

A story is only a picture, which they send by hand like the rest of the site's
(macro/story.html). The site never posts anything, and has no way into the account. Somebody who
has said no to Instagram for themselves (instagram.py) still has these: they are of the band."""

import collections
import zlib

import flask

import band_story
import greek
import i18n
from i18n import format_date
from i18n import gettext as _
import instagram
import model
import slam_store
import tracks
import util

from . import og
from .band import PICTURE
from .instagram import NOT_A_NAME
from .music import back
from .music import change
from .music import director_only

from main import app

# What is on one. id: of the thing that it is about. draw: its function in band_story.py. said:
# what that writes. picture: the name of the one on it, '' for none, and None where there can't
# be any. page: the address that goes with it, for the Link sticker of Instagram.
Drawing = collections.namedtuple('Drawing', 'id draw said picture page')
# url: of the picture. file: the name to save it under. title: what is on it. page: as above.
Story = collections.namedtuple('Story', 'url file title page')


###############################################################################
# What each of them says
###############################################################################
def drawing(spot, file):
  """The story of something that the band has on the channel, as it is there (tv_spots.Spot)."""
  show = spot.show
  if spot.kind == 'gig':
    stage, plan = show['stage'], not show['day']
    said = (
      stage.key,
      show['gig']['where'],
      _('Σε άλλο σύμπαν') if plan else _(stage.kind),
      '' if plan else when(show['day'], show['left']),
      _('Εκεί έγινε sold out. Εδώ δεν το έχουμε κλείσει ακόμα.') if plan else '',
    )
    page = '' if plan else show['gig']['url'] or flask.url_for('band_tour', _external=True)
    return Drawing('gig-' + show['gig']['id'], band_story.concert, said, None, page)
  if spot.kind == 'track':
    n, record = tracks.record_of(show['title'], file) or (None, None)
    said = show['title'], 'NOW PLAYING', _('Στην Poures TV'), show['bars']
    picture, page = ('cover%d' % n, record['url']) if record else ('', '')
    return Drawing('track-' + show['id'], band_story.song, said, picture, page)
  if spot.kind == 'flyer':
    one = show['flyer']
    said = one.kind, show['top'], show['head'], show['line'], show.get('note') or ''
    return Drawing('flyer-' + one.id, band_story.flyer, said, one.picture, spot.url)
  if spot.kind == 'halftime':
    said = show['sound']['title'], _('Ημίχρονο'), _('Στην Poures TV, σε κάθε live αγώνα')
    return Drawing('show', band_story.show, said, None, '')
  return Drawing('board', band_story.board, (show['text'], show['who']), None, '')


def when(day, left):
  """The day of a concert, also when it is tonight: a story is there until tomorrow."""
  words = format_date(day, 'weekday' if day.year == slam_store.today().year else 'full')
  near = {0: _('Απόψε'), 1: _('Αύριο')}.get(left)
  return '%s, %s' % (near, words) if near else words


###############################################################################
# The picture, and the way to it
###############################################################################
def stories_of(spots, file, name):
  """The Story of each thing that is on the channel, by the id of its drawing. There are none
  while nobody has written what the band is called on Instagram."""
  return {drawing(spot, file).id: story_of(spot, file, name) for spot in spots} if name else {}


def story_of(spot, file, name):
  one = drawing(spot, file)
  told = repr((name, i18n.get_lang(), one.said, one.picture and file['pictures'].get(one.picture)))
  version = '%08x' % zlib.crc32(told.encode())
  return Story(
    flask.url_for('backstage_story', id=one.id, v=version),
    '%s-%s.jpg' % (util.slugify(greek.latin(file['band'])), one.id.partition('-')[0]),
    spot.news,
    one.page or flask.url_for('tv_home', _external=True),
  )


def picture_of(spot, file, name):
  """The same, as a JPEG."""
  one, about = drawing(spot, file), {key: file[key] for key in ('band', 'lettering')}
  said = list(one.said)
  if one.picture is not None:
    picture_db = model.RunPicture.get_by_id(PICTURE % one.picture) if one.picture else None
    said.append(picture_db.data if picture_db else None)
  return og.drawn(one.draw, about | {'at': name}, *said)


@app.route('/tv/backstage/instagram/', methods=['POST'])
@director_only
def backstage_instagram():
  """The name of the band there, or nothing: then no story of it is left."""
  text = flask.request.form.get('name', '').strip()
  try:
    name = instagram.clean(text) if text else ''
  except ValueError:
    flask.flash(_(NOT_A_NAME), category='danger')
    return at_instagram()

  def write(room_db):
    room_db.instagram = name

  change(write)
  if not name:
    flask.flash(_('Έφυγε από παντού.'), category='success')
    return at_instagram()
  text = _('Έτοιμο, @{name}. Ό,τι έχεις στον αέρα έχει τώρα και Story.', name=name)
  flask.flash(text, category='success')
  return back()


def at_instagram():
  return flask.redirect(flask.url_for('backstage', _anchor='instagram'))


def known_name(file):
  """What the band is called there as far as its own page knows, or ''."""
  link = next((row['url'] for row in file['links'] if row['icon'] == 'instagram'), '')
  try:
    return instagram.clean(link)
  except ValueError:
    return ''
