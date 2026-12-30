"""The page of a DJ (dj.py). A hidden page: only the list in the admin and their own profile
(own_pages.py) lead to it. Its address is a secret, and who gets in is in
control/secret_page.py.

There is no file to add. Whoever has the switch of the page has a desk at the end of it too,
where a link, a night, a photo, the name on the booth and what is on the paper go on at once.
A link, a night or a photo that they take off is still there on the desk for an hour, with the
one tap that puts it back."""

from datetime import datetime
import hashlib
import uuid

import flask
from google.appengine.ext import ndb

import dj
import dj_sets
import flags
import gigs
import model
import og_cards
import photo
import secret_pages
import slam_store

from i18n import gettext as _

from main import app
from .google_photos import Place
from .history import viewer
from .og import drawn
from .og import jpg
from .road import hidden
from .secret_page import TapForm
from .tennis import nation

KEY = 'dj'  # of the page, and of the model.RunLog with all of it
PICTURE = 'dj-%s'  # the model.RunPicture of each photo


def is_at_the_desk(user_db):
  """Whoever puts things on the page: the one it is about, and the one who made it."""
  return bool(user_db) and secret_pages.has_switch(KEY, user_db)


def tonight():
  return dj.tonight(slam_store.to_local(datetime.utcnow()).replace(tzinfo=None))


###############################################################################
# What is saved
###############################################################################
def saved():
  log_db = model.RunLog.get_by_id(KEY)
  return dj.EMPTY | (log_db.data if log_db else {})


@ndb.transactional()
def _change(how, *args):
  log_db = model.RunLog.get_by_id(KEY) or model.RunLog(id=KEY, data={})
  before = dj.EMPTY | log_db.data
  log_db.data = dj.swept(how(before, *args), tonight(), datetime.utcnow())
  log_db.put()
  kept = {one['id'] for one in log_db.data['photos']}
  return [one['id'] for one in before['photos'] if one['id'] not in kept]


def change(how, *args):
  """how(what there is, *args) gives what takes its place. A photo that nobody can put back
  any more goes for good."""
  gone = _change(how, *args)
  ndb.delete_multi([ndb.Key(model.RunPicture, PICTURE % id) for id in gone])


def booth(data):
  """The name on the booth: the one they picked for it, or the one they have here."""
  user_db = None if data['name'] else secret_pages.person_of(KEY)
  return data['name'] or (user_db.nickname if user_db else 'DJ')


def on_stage():
  """The name they go by, for whatever leads to the page and says whose it is."""
  return booth(saved())


###############################################################################
# The page
###############################################################################
def dj_share():
  """The picture of a link to the page. What is on it is at the end of its address, for a chat
  goes by that."""
  data = saved()
  version = hashlib.sha256(repr((booth(data), data['flag'])).encode()).hexdigest()[:8]
  return flask.url_for('og_dj', v=version)


@app.route('/@dj/link.jpg')
def og_dj():
  data = saved()
  return jpg(drawn(og_cards.dj_card, booth(data), data['flag']), 86400, private=True)


def page(wrong=(), typed=None):
  """wrong: (which form of the desk, why). typed: what they had written in it."""
  data = saved()
  name = booth(data)
  nights = dj.coming(data['nights'], tonight())
  photos = dj.there(data['photos'])
  at_the_desk = is_at_the_desk(viewer())
  return hidden(
    flask.render_template(
      'dj.html',
      html_class='dj-page',
      title=name,
      description=_('Δεν μιλάει. Βάζει μουσική.'),
      og_image=dj_share(),
      og_image_alt=name,
      name=name,
      flag=data['flag'],
      sets=dj.there(data['sets']),
      nights=nights,
      photos=[flask.url_for('dj_photo', id=one['id']) for one in photos],
      bio=[dj.taped(line) for line in data['bio']],
      answers=[_(one) for one in dj.ANSWERS],
      sites=dj_sets.SITES,
      player=dj_sets.player,
      day_of=gigs.day_of,
      dj=dj,
      form=TapForm() if at_the_desk else None,
      saved=data,
      room=dj.PHOTOS - len(photos),
      today=tonight().isoformat(),
      flags=[
        (flags.OURS, '%s %s' % (flags.emoji(flags.OURS), nation(flags.OURS))),
        *flags.choices(),
      ],
      wrong=dict([wrong]) if wrong else {},
      typed=typed or {},
    )
  )


@app.route('/@dj/')
def dj_page():
  return page()


@app.route('/@dj/lights-<id>.png')
def dj_photo(id):
  if not any(one['id'] == id for one in dj.there(saved()['photos'])):
    flask.abort(404)
  picture_db = model.RunPicture.get_by_id(PICTURE % id)
  if not picture_db:
    flask.abort(404)
  response = hidden(flask.Response(picture_db.data, mimetype='image/png'))
  # Every photo has its own address.
  response.headers['Cache-Control'] = 'private, max-age=31536000, immutable'
  return response


@app.route('/@dj/bio/<int:line>/')
def dj_under(line):
  """What is under the tape of a line. The page asks for it after a good drop."""
  bio = saved()['bio']
  under = dj.taped(bio[line])[1] if line < len(bio) else None
  if not under:
    flask.abort(404)
  return hidden(flask.Response(under, mimetype='text/plain'))


###############################################################################
# The desk
###############################################################################
def checked():
  """What somebody at the desk has sent."""
  if not is_at_the_desk(viewer()):
    flask.abort(404)
  if not TapForm().validate_on_submit():
    flask.abort(400)
  return flask.request.form


def back():
  return flask.redirect(flask.url_for('dj_page'))


@app.route('/@dj/name/', methods=['POST'])
def dj_name():
  change(dj.named, checked())
  return back()


@app.route('/@dj/bio/', methods=['POST'])
def dj_bio():
  change(dj.with_bio, checked().get('bio'))
  return back()


@app.route('/@dj/set/', methods=['POST'])
def dj_set():
  values = checked()
  try:
    change(dj.with_set, dj_sets.from_link(values.get('url')))
  except gigs.Wrong as wrong:
    return page(('set', _(str(wrong))), values)
  return back()


@app.route('/@dj/set/<id>/', methods=['POST'])
def dj_set_title(id):
  """A better title, from site/dj.ts."""
  change(dj.called, id, checked().get('title'))
  return '', 204


@app.route('/@dj/night/', methods=['POST'])
def dj_night():
  values = checked()
  try:
    change(dj.with_night, dj.night(values, tonight()))
  except gigs.Wrong as wrong:
    return page(('night', _(str(wrong))), values)
  return back()


@app.route('/@dj/<any(%s):what>/<id>/off/' % ', '.join(dj.ROWS), methods=['POST'])
def dj_off(what, id):
  checked()
  change(dj.taken_down, what, id, datetime.utcnow())
  return back()


@app.route('/@dj/<any(%s):what>/<id>/back/' % ', '.join(dj.ROWS), methods=['POST'])
def dj_back(what, id):
  checked()
  change(dj.put_back, what, id)
  return back()


class DjPhotos(Place, name='dj'):
  """The photos that the lamps light up with. There is one wall, so no ref."""

  def may_add(self):
    return not self.ref and is_at_the_desk(viewer())

  def room(self):
    return dj.PHOTOS - len(dj.there(saved()['photos']))

  def about(self):
    user_db = secret_pages.person_of(KEY)
    return [user_db.key.id()] if user_db else []

  def add(self, picked):
    """One that is there already isn't added twice, also when two of them have it."""
    known = dj.there(saved()['photos'])
    if any(one['google'] == picked.id for one in known):
      return
    dots, (width, height) = photo.dots(picked.jpeg(), dj.DOTS)
    # As it looks on the wall: most of theirs are of a dark room, where two are easily alike.
    look = photo.look(dots)
    if any(photo.alike(look, one['look']) for one in known):
      return
    if self.room() < 1:
      raise photo.PhotoError('no room')
    id = uuid.uuid4().hex
    # The picture first: one that is known can always be shown.
    model.RunPicture(id=PICTURE % id, version=id, data=dots).put()
    one = {'id': id, 'google': picked.id, 'look': look, 'width': width, 'height': height}
    change(dj.with_photo, one)
