"""The page of a DJ with a radio (radio.py). A personal page: its own profile leads to it
(own_pages.py), its address is a secret, and who gets in is in control/secret_page.py.

Whoever has the switch of the page has a desk at the end of it (control/dj_desk.py), and what
they said out loud comes in a file (control/page_files.py)."""

from datetime import datetime
import hashlib
import random
import uuid

import flask

import avatars
import dj
import dj_sets
import gigs
import greek
import model
import og_cards
import og_image
import photo
import radio
import secret_pages

from i18n import gettext as _

from main import app
from . import page_files
from .dj_desk import Desk
from .dj_desk import tonight
from .google_photos import Place
from .history import viewer
from .og import drawn
from .og import jpg
from .og import png
from .road import hidden
from .secret_page import TapForm
from .secret_page import is_open

KEY = 'radio'
MOST_BYTES = 100 * 1000  # of a file
# What it does until there is a set.
BY_ITSELF = 'Παίζει από μόνο του, όλη μέρα. Μόνο τραγούδια άνω των εκατό ετών, με remix δικά μας.'
desk = Desk(KEY, radio.EMPTY)


def on_the_wall():
  """The name they go by, for whatever leads to the page and says whose it is."""
  return desk.name(desk.saved())


###############################################################################
# The picture in the speaker
###############################################################################
def speaker_of(data):
  """The address of the picture that the holes of the speaker are, '' without one. What is on
  it is in the address: another picture has another one."""
  put = dj.there(data['photos'])
  user_db = None if put else secret_pages.person_of(KEY)
  version = put[-1]['id'] if put else user_db and avatars.version(user_db)
  return flask.url_for('radio_speaker', version=version) if version else ''


def dots_of(data):
  """(PNG) A dot for each hole, or None: the last photo that they put there, or the one that
  they have on the site."""
  put = dj.there(data['photos'])
  if put:
    picture_db = desk.picture_key(put[-1]['id']).get()
    return picture_db and picture_db.data
  face = avatars.one(secret_pages.person_of(KEY))
  return face and photo.dots(face, radio.DOTS)[0]


@app.route('/@radio/speaker-<version>.png')
def radio_speaker(version):
  data = desk.saved()
  dots = dots_of(data)
  if not dots or not speaker_of(data).endswith('-%s.png' % version):
    flask.abort(404)
  return png(dots, 31536000, private=True)


###############################################################################
# The page
###############################################################################
def radio_share():
  """The picture of a link to the page. What is on it is at the end of its address, for a chat
  goes by that."""
  data = desk.saved()
  told = repr((desk.name(data), data['music'], speaker_of(data)))
  return flask.url_for('og_radio', v=hashlib.sha256(told.encode()).hexdigest()[:8])


@app.route('/@radio/link.jpg')
def og_radio():
  data = desk.saved()
  card = drawn(og_cards.radio_card, desk.name(data), data['music'], dots_of(data))
  return jpg(card, 86400, private=True)


def page(wrong=(), typed=None):
  """wrong: (which form of the desk, why). typed: what they had written in it."""
  data = desk.saved()
  name = desk.name(data)
  sets = dj.there(data['sets'])
  songs = radio.songs(sets)
  talk = [radio.asked(line) for line in data['talk']]
  # The radio talks for itself only while it plays by itself.
  is_radio = not talk and bool(songs)
  return hidden(
    flask.render_template(
      'radio.html',
      html_class='radio-page',
      title=name,
      description=_('Κάθε set, ένας σταθμός. Άνοιξε το ραδιόφωνο και ψάξε.')
      if sets
      else _(BY_ITSELF),
      by_itself=_(BY_ITSELF),
      og_image=radio_share(),
      og_image_alt=name,
      name=name,
      wide=og_image.wide(greek.capitals(name)),
      music=data['music'],
      labels=[('', one) for one in radio.few(data['music'])],
      sets=sets,
      songs=songs,
      wide_dial=radio.wide([one['at'] for one in sets] + [song.at for _name, song in songs]),
      first=sets[0]['at'] if sets else radio.SONGS['seikilos'].at,
      nights=dj.coming(data['nights'], tonight()),
      top=radio.countdown(data['top']),
      talk=[(_(question), _(answer)) for question, answer in radio.ANSWERS] if is_radio else talk,
      is_radio=is_radio,
      speaker=speaker_of(data),
      on_air=is_open(KEY),
      sites=dj_sets.SITES,
      player=dj_sets.player,
      day_of=gigs.day_of,
      radio=radio,
      dj=dj,
      form=TapForm() if desk.is_at(viewer()) else None,
      takes_file=secret_pages.picks_member(KEY, viewer()),
      saved=data,
      today=tonight().isoformat(),
      wrong=dict([wrong]) if wrong else {},
      typed=typed or {},
    )
  )


@app.route('/@radio/')
def radio_page():
  return page()


###############################################################################
# The desk
###############################################################################
def back():
  return flask.redirect(flask.url_for('radio_page'))


@app.route('/@radio/name/', methods=['POST'])
def radio_name():
  desk.change(radio.named, desk.checked())
  return back()


@app.route('/@radio/top/', methods=['POST'])
def radio_top():
  desk.change(radio.with_top, desk.checked().get('top'))
  return back()


@app.route('/@radio/talk/', methods=['POST'])
def radio_talk():
  desk.change(radio.with_talk, desk.checked().get('talk'))
  return back()


@app.route('/@radio/set/', methods=['POST'])
def radio_set():
  values = desk.checked()
  try:
    desk.change(radio.with_set, dj_sets.from_link(values.get('url')), random.random())
  except gigs.Wrong as wrong:
    return page(('set', _(str(wrong))), values)
  return back()


@app.route('/@radio/set/<id>/', methods=['POST'])
def radio_set_title(id):
  """A better title, from site/dj.ts."""
  desk.change(dj.called, id, desk.checked().get('title'))
  return '', 204


@app.route('/@radio/night/', methods=['POST'])
def radio_night():
  values = desk.checked()
  try:
    desk.change(dj.with_night, dj.night(values, tonight()))
  except gigs.Wrong as wrong:
    return page(('night', _(str(wrong))), values)
  return back()


@app.route('/@radio/<any(%s):what>/<id>/off/' % ', '.join(dj.ROWS), methods=['POST'])
def radio_off(what, id):
  desk.checked()
  desk.change(dj.taken_down, what, id, datetime.utcnow())
  return back()


@app.route('/@radio/<any(%s):what>/<id>/back/' % ', '.join(dj.ROWS), methods=['POST'])
def radio_back(what, id):
  desk.checked()
  desk.change(dj.put_back, what, id)
  return back()


class RadioPhotos(Place, name='radio'):
  """The photo that the speaker is. A new one takes the place of the last, and there is one
  speaker, so no ref."""

  def may_add(self):
    return not self.ref and desk.is_at(viewer())

  def about(self):
    user_db = secret_pages.person_of(KEY)
    return [user_db.key.id()] if user_db else []

  def add(self, picked):
    dots, (width, height) = photo.dots(photo.square_jpeg(picked.jpeg()), radio.DOTS)
    id = uuid.uuid4().hex
    # The picture first: one that is known can always be shown.
    model.RunPicture(key=desk.picture_key(id), version=id, data=dots).put()
    desk.change(radio.with_photo, {'id': id, 'width': width, 'height': height}, datetime.utcnow())


###############################################################################
# In a file
###############################################################################
@page_files.takes(KEY, desk.is_at, MOST_BYTES, 'This is not a file of a radio.', adds=True)
def put_radio(file):
  """Whoever has the whole name that a file says gets the page with it, unless it is
  somebody's already."""
  name = radio.name_in(file)
  sets = [dj_sets.from_link(link) for link in file.get('sets', [])]
  desk.change(radio.with_file, file, sets, tonight(), random.random())
  secret_pages.give(KEY, name)
  return 'The radio is on.'


@app.route('/@radio/', methods=['POST'])
def radio_save():
  """The one that came with the form in the studio."""
  desk.checked()
  page_files.from_form(KEY)
  return back()
