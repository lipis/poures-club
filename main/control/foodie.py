"""The page of the one who knows where to eat (foodie.py). A hidden page: only the list in
the admin and their own profile (own_pages.py) lead to it. Its address is a secret, who
gets in is in control/secret_page.py, and only the one who made it adds its file, with the
form at the bottom. Until then there is a table that waits to be laid."""

import base64
from datetime import date
import itertools
import json
import uuid

import flask
import flask_wtf
from google.appengine.ext import ndb

import band
import foodie
import i18n
import match_cache
import model
import og_cards
import slam_store

from i18n import gettext as _

from main import app
from .champ import picture_of
from .champ import TYPES
from .history import viewer
from .og import brand
from .og import drawn
from .og import jpg
from .road import hidden
from .secret_page import page_title

MOST_BYTES = 14 * 1024 * 1024  # of the file
FILE = 'foodie'  # the model.RunLog with everything but the pictures
PICTURE = 'foodie-%s.%s'  # the model.RunPicture of each picture, by its version and its kind
# Goes up with every change to what foodie.clean() makes of a file, but for a part that a
# file may be without. The page then waits for the file again, with the form there to add it.
EDITION = 1


class FoodieForm(flask_wtf.FlaskForm):
  """Only for the CSRF token: the file is read as it is."""


def foodie_or_404():
  foodie_db = model.User.get_by('username', foodie.FOODIE)
  if not foodie_db or not foodie_db.active:
    flask.abort(404)
  return foodie_db


###############################################################################
# The file
###############################################################################
def saved():
  """What was in the file, or None."""
  file_db = model.RunLog.get_by_id(FILE)
  return file_db.data if file_db and file_db.data['edition'] == EDITION else None


def pictures_in(data, kinds):
  """The pictures of a file, in base64: {name: (data, (width, height))}."""
  found = {}
  for name, kind in kinds.items():
    try:
      found[name] = picture_of(base64.b64decode(data['pictures'][name], validate=True), kind)
    except (LookupError, TypeError) as error:
      raise ValueError('No picture: %s' % name) from error
  return found


def picture_keys(pictures):
  return [ndb.Key(model.RunPicture, PICTURE % (one['version'], one['kind'])) for one in pictures]


def save(data, found, kinds):
  """A new file in the place of the old one. Its pictures go in first and the old ones
  leave last, so there is a whole page all along."""
  before = model.RunLog.get_by_id(FILE)
  pictures = {}
  for name, (raw, (width, height)) in found.items():
    one = {'version': uuid.uuid4().hex, 'kind': kinds[name], 'width': width, 'height': height}
    pictures[name] = one
    model.RunPicture(key=picture_keys([one])[0], version=one['version'], data=raw).put()
  model.RunLog(id=FILE, data=data | {'edition': EDITION, 'pictures': pictures}).put()
  if before:
    ndb.delete_multi(picture_keys(before.data['pictures'].values()))


def picture_url(file, name):
  """The address of a picture of the file, with what it is at its end: the tags of a
  shared link go by that."""
  one = file['pictures'][name]
  return flask.url_for('foodie_picture', version=one['version'], kind=one['kind'])


def foodie_share():
  """The picture of a link to the page: the one of its file, or og_foodie() without it."""
  file = saved()
  return picture_url(file, 'share') if file else flask.url_for('og_foodie')


###############################################################################
# The page
###############################################################################
def by_town(places, numbers):
  """[(town, the numbers of the places there)]"""
  town = lambda n: places[n]['where']
  return itertools.groupby(sorted(numbers, key=town), town)


def slip(place, file):
  """What script/site/foodie.ts puts on the slip of a place."""
  return {key: place[key] for key in ('name', 'stars', 'text', 'link', 'sure')} | {
    'where': ', '.join(part for part in (place['said'], place['where']) if part),
    'picture': picture_url(file, place['picture']) if place['picture'] else '',
  }


def page_data(foodie_db, file):
  """What the page works out of its file."""
  today = slam_store.today()
  places, lang = file['places'], i18n.get_lang()
  played = [match_db.date for match_db in match_cache.player_matches(foodie_db.key)]
  maps, (sheets, beyond) = file['maps'], foodie.stains(places, file['maps'])
  notes, towns = foodie.notes(places, file['home']), file.get('towns', {})
  places = [
    place
    | {
      'number': number,
      'link': foodie.link_to(place),
      'where': band.told(towns.get(place['where']) or {'en': place['where']}, lang),
      'said': band.told(file['whats'][place['what']], lang),
      'note': notes.get(number),
      'km': round(foodie.km(place['spot'], file['home'])),
    }
    for number, place in enumerate(places)
  ]

  def name_of(stain, sheet):
    many, town = len(stain['places']), foodie.town_of(stain, places, sheet['edges'])
    if 'map' in stain:
      town = band.told(maps[stain['map']]['name'], lang)
    if town:
      return '%s ×%d' % (town, many)
    name = places[stain['places'][0]]['name']
    return '%s +%d' % (name, many - 1) if many > 1 else name

  cook, tonight = file.get('cook'), foodie.near(places, file['home'])
  told = {*tonight, *(plate['place'] for plate in file['plates'])}  # by the bell and the plates
  return {
    'places': places,
    'cook': cook
    and cook | {key: band.told(cook[key], lang) for key in ('title', 'more', 'enough')},
    'slips': {number: slip(places[number], file) for number in told},
    'top': [photo | {'day': date.fromisoformat(photo['day'])} for photo in file['top']],
    'tonight': tonight,
    'board': foodie.board(places, file['home'], today),
    'read': foodie.most_read(places),
    'views': sum(place.get('views', 0) for place in places),
    'menu': foodie.menu(places),
    'never': foodie.never(places),
    'fives': foodie.fives(places),
    'sure': sum(place['sure'] for place in places),
    'maps': [
      sheet
      | {'said': band.told(sheet['name'], lang), 'ratio': (tall := foodie.ratio(sheet['edges']))}
      | {'stains': foodie.with_names(stains, [name_of(stain, sheet) for stain in stains], tall)}
      for sheet, stains in zip(maps, sheets)
    ],
    # By town, the ones with the most first.
    'beyond': sorted(
      ((town, list(numbers)) for town, numbers in by_town(places, beyond)),
      key=lambda row: -len(row[1]),
    ),
    'receipts': foodie.receipts(places, file['top'], file['since'], today, played),
    'level': foodie.level(file['points'], file['since'], file['at']),
    'last_match': max(played, default=None),
    'days_off': (today - max(played)).days if played else 0,
    'paid': 0,  # for all that. Not in the template: Jinja writes a number there only once.
    'at': date.fromisoformat(file['at']),
  }


@app.route('/@foodie/')
def foodie_page():
  foodie_db, me = foodie_or_404(), viewer()
  file = saved()
  words = band.told(file['words'], i18n.get_lang()) if file else None
  return hidden(
    flask.render_template(
      'foodie.html',
      html_class='foodie-page',
      title=page_title('foodie'),
      share_title=words['title'] if file else foodie_db.name,
      description=words['story'] if file else _('Το τραπέζι στρώνεται.'),
      og_image=foodie_share(),
      og_image_alt=foodie_db.name,
      foodie=foodie,
      foodie_db=foodie_db,
      picture_url=picture_url,
      page=page_data(foodie_db, file) if file else None,
      file=file,
      words=words,
      today=slam_store.today(),
      form=FoodieForm() if foodie.can_add(me) else None,
    )
  )


@app.route('/@foodie/link.jpg')
def og_foodie():
  """The picture of a link to the page, until it has the one of its file."""
  foodie_db = foodie_or_404()
  line = 'Το τραπέζι στρώνεται.'
  card = drawn(og_cards.foodie_card, foodie_db.nickname, line, brand())
  return jpg(card, 3600, private=True)


@app.route('/@foodie/<version>.<any(%s):kind>' % ', '.join(TYPES))
def foodie_picture(version, kind):
  picture_db = model.RunPicture.get_by_id(PICTURE % (version, kind))
  if not picture_db:
    flask.abort(404)
  response = hidden(flask.Response(picture_db.data, mimetype=TYPES[kind]))
  # Every picture has its own address, and a drawing is only ever a picture.
  response.headers['Cache-Control'] = 'private, max-age=31536000, immutable'
  response.headers['Content-Security-Policy'] = "default-src 'none'; style-src 'unsafe-inline'"
  return response


@app.route('/@foodie/', methods=['POST'])
def foodie_save():
  foodie_or_404()
  if not foodie.can_add(viewer()):
    flask.abort(404)
  if not FoodieForm().validate_on_submit():
    flask.abort(400)
  upload = flask.request.files.get('foodie')
  raw = upload.read(MOST_BYTES + 1) if upload else b''
  try:
    if len(raw) > MOST_BYTES:
      raise ValueError('Too big')
    file = json.loads(raw)
    data = foodie.clean(file)
    kinds = foodie.pictures(data)
    found = pictures_in(file, kinds)
  except ValueError:
    flask.flash('This is not a file of a foodie.', category='danger')
  else:
    save(data, found, kinds)
    flask.flash('The table is laid.', category='success')
  return flask.redirect(flask.url_for('foodie_page'))
