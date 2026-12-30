"""The hand against Gus Hansen as a story to pass around (/poker/<ref>/gus/): the slides of
the tour (site/tour.ts), from the table in Melbourne to the two moves, what the crew
shouted, the cards that come one by one and what came of it. It opens for whoever may see
the night, once the move is made, so for the club and for whoever was at its table, and it
has no place and no money in it, only chips.

Its link asks what they should do, and says who sat down only to whoever may see it. How
it went is on the page, and on the picture for an Instagram story."""

import re

import flask

import avatars
import gus_pictures
import i18n
from i18n import gettext as _
import poker_gus
import poker_store

from main import app
from . import gus_hand
from .my_runs import story_lang
from .og import brand
from .og import drawn
from .og import jpg
from .poker import closed_door
from .poker import get_night
from .poker import me_db
from .poker import player_view

PICTURE = 1  # goes up when the pictures change, so that chat apps fetch the new ones
FILE = 'gus-hansen.jpg'


def with_hand(ref):
  """The night, its hand and what a page shows of it: a 404 before the move, and for
  whoever may not see the night."""
  night_db = get_night(ref)
  gus = night_db.gus or {}
  if not gus.get('move') or not poker_store.can_view(me_db(), night_db):
    flask.abort(404)
  user_dbs = poker_store.user_dbs(night_db)
  views = {player['id']: player_view(player, user_dbs) for player in night_db.players}
  return night_db, poker_gus.BY_KEY[gus['hand']], gus_hand.whole(night_db, views)


def title_of(gus):
  return _('{name} απέναντι στον Gus Hansen', name=gus['player']['name'])


def about():
  return _(
    'Ένα αληθινό χέρι του 2007: τα ίδια φύλλα, οι ίδιες μάρκες, το ίδιο τραπέζι. Μόνο η'
    ' κίνηση είναι καινούρια.'
  )


def slides(gus):
  """[(what is on it, its title, its words)]."""
  # One thing, on one line: 'All in 128.000'.
  did = ' '.join(filter(None, (gus['did']['what'], gus['did']['chips']))).replace(' ', '\xa0')
  found = [
    ('cover', title_of(gus), about()),
    ('ask', _('Εσύ τι θα έκανες;'), gus['scene']),
  ]
  if any(gus['shouts'].values()):
    found.append(('shouts', _('Το τραπέζι φωνάζει'), ''))
  found += [
    (
      'move',
      '%s: %s' % (gus['player']['name'], did),
      _('Το σκέφτηκε {time}', time=gus['clock']),
    ),
    ('then', gus['title'], gus['told']),
    (
      'end',
      'Nice hand!' if gus['won'] else _('Την επόμενη φορά, Gus.'),
      _('Χωρίς λεφτά, μόνο μάρκες.'),
    ),
  ]
  return found


@app.route('/poker/<ref>/gus/')
def gus_story(ref):
  night_db, user_db = get_night(ref), me_db()
  if not poker_store.can_view(user_db, night_db):
    return closed_door(user_db, night_db)
  night_db, hand, gus = with_hand(ref)
  # The face, and in a demo the hand, may change.
  user_db = gus['player']['user_db']
  mark = '%d-%s-%d' % (
    PICTURE,
    re.sub(r'\D', '', night_db.gus['moved']),
    avatars.version(user_db) if user_db else 0,
  )

  def picture(endpoint, **kwargs):
    return flask.url_for(endpoint, ref=ref, lang=i18n.get_lang(), v=mark, **kwargs)

  return flask.render_template(
    'poker/gus_story.html',
    html_class='tour-page gus-story-page',
    title=title_of(gus),
    share_title=title_of(gus),
    description=about(),
    og_image=picture('gus_story_link'),
    night_db=night_db,
    gus=gus,
    asked={**gus, **gus_hand.before(hand)},
    slides=slides(gus),
    story={
      'url': picture('gus_story_picture'),
      'download': picture('gus_story_picture', download=1),
      'file': FILE,
    },
    page=flask.url_for('gus_story', ref=ref, _external=True),
  )


###############################################################################
# Its pictures
###############################################################################
def face_of(gus):
  user_db = gus['player']['user_db']
  return avatars.one(user_db) if user_db else None


def credit_of(gus):
  photo = gus['photo']
  return '%s: %s, %s' % (_('Φωτογραφία'), photo.author, photo.licence)


@app.route('/poker/<ref>/gus/link.jpg')
def gus_story_link(ref):
  """The picture of the link: the question, without the answer."""
  _night_db, hand, gus = with_hand(ref)
  story_lang()
  data = drawn(
    gus_pictures.link,
    gus['player']['name'],
    face_of(gus),
    title_of(gus),
    poker_gus.EVENT,
    hand.yours,
    hand.board[: hand.shown],
    (hand.stay[0], hand.go[0]),
    credit_of(gus),
    brand(),
  )
  return jpg(data, 86400, private=True)


@app.route('/poker/<ref>/gus/story.jpg')
def gus_story_picture(ref):
  """The picture of the story: how it went."""
  story_lang()
  _night_db, hand, gus = with_hand(ref)
  data = drawn(
    gus_pictures.story,
    gus['player']['name'],
    face_of(gus),
    {
      'title': gus['title'],
      'won': gus['won'],
      'event': poker_gus.EVENT,
      'move': (gus['did']['what'], gus['did']['chips']),
      'answer': (gus['reply']['what'], gus['reply']['chips']),
      'crowd': gus['crowd'],
    },
    hand.his,
    hand.yours,
    hand.board,
    credit_of(gus),
    re.sub(r'^www\.', '', flask.request.host),
  )
  response = jpg(data, 86400, private=True)
  if flask.request.args.get('download'):
    response.headers['Content-Disposition'] = 'attachment; filename="%s"' % FILE
  return response
