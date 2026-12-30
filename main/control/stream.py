"""The pictures on a string: every member, and what they are called in the Google Photos of the one
who has the key to the room (streams.py, stream_store.py).

1. They all hang on a wall. A picture stays dark until somebody writes a name under it. The tick
   takes the one that they have in here, so for most of them it is one tap.
2. Behind each is a page of its own: the way to their album, what was picked from it, by year and
   as a film (site/summit-film.ts), and the name and the link of the album.
3. Google's own page to pick in can't be opened at an album, but its search finds one by its
   name. So wherever the site asks for a photo of somebody (Place.about), the name is next to the
   button, and what opens that page copies it as well (site/streams.ts).

For everybody else there is no such room, not even for the other admins, and nothing that is in
it shows anywhere else."""

import collections
from datetime import datetime
import functools
import secrets

import flask

import branch_talk
import branches
import model
import photo
import stream_store
import streams

from main import app
from .google_photos import Place
from .google_photos import place_of
from .history import viewer
from .secret_page import TapForm

# A member on the wall. name: what they are called there. face: the picture on their paper.
# count: how many photos there are behind it. up: whether it hangs with the others already.
Card = collections.namedtuple('Card', 'user called name url face count up')

# What was picked, for their page. when: the day in words, '' when nobody knows.
Year = collections.namedtuple('Year', 'year shots')
Shot = collections.namedtuple('Shot', 'full thumb when')


###############################################################################
# Who gets in
###############################################################################
@app.template_global('has_streams')
def is_in():
  """Whether whoever is looking has the key."""
  return branches.listens(viewer())


def key_only(view):
  @functools.wraps(view)
  def wrapper(*args, **kwargs):
    if not is_in():
      flask.abort(404)
    if flask.request.method == 'POST' and not TapForm().validate_on_submit():
      flask.abort(400)
    return view(*args, **kwargs)

  return wrapper


def member(user_id):
  """One of us, by an id that came with an address, or None."""
  return next((db for db in model.User.members() if str(db.key.id()) == str(user_id)), None)


def member_or_404(user_id):
  return member(user_id) or flask.abort(404)


###############################################################################
# The wall
###############################################################################
def card_of(user_db, stream_db):
  photos = stream_db.photos
  return Card(
    user_db,
    branch_talk.name_of(user_db),
    stream_db.name,
    streams.way_to(stream_db.name, stream_db.url),
    image_url(user_db, photos[0]['id'], 'thumb') if photos else user_db.avatar_url_size(512),
    len(photos),
    bool(stream_db.name or stream_db.url or photos),
  )


def cards():
  """Everybody by name, and after them the new users: they are in no club yet."""
  user_dbs = model.User.members()
  user_dbs.sort(key=lambda db: (db.in_lobby, branch_talk.name_of(db).lower()))
  stream_dbs = stream_store.of([db.key.id() for db in user_dbs])
  return [card_of(*both) for both in zip(user_dbs, stream_dbs)]


@app.route('/admin/streams/')
@key_only
def stream_wall():
  everybody = cards()
  return flask.render_template(
    'stream/wall.html',
    title='Google Photos',
    html_class='streams-page',
    up=[card for card in everybody if card.up],
    dark=[card for card in everybody if not card.up],
    longest=streams.LONGEST,
    tap=TapForm(),
  )


@app.route('/admin/streams/<user_id>/', methods=['POST'])
@key_only
def stream_call(user_id):
  """What they are called, from the wall or from their own page. That one has the link too."""
  user_db, form = member_or_404(user_id), flask.request.form
  [stream_db] = stream_store.of([user_db.key.id()])
  name, url = streams.read(form.get('name'))
  if 'url' in form:
    url = url or streams.read(form['url'])[1]
    if form['url'].strip() and not url:
      url = stream_db.url
      flask.flash('That isn’t the link of an album in Google Photos.', category='danger')
  else:
    name = name or stream_db.name or branch_talk.name_of(user_db)[: streams.LONGEST]
    url = url or stream_db.url
  stream_db = stream_store.call(user_db.key.id(), name, url)
  if 'card' in form:  # for the script of the wall, which puts it in its place
    return flask.render_template('stream/card.html', card=card_of(user_db, stream_db), is_new=True)
  return flask.redirect(flask.url_for('stream_page', user_id=user_id))


###############################################################################
# The page of each
###############################################################################
@app.route('/admin/streams/<user_id>/')
@key_only
def stream_page(user_id):
  user_db = member_or_404(user_id)
  [stream_db] = stream_store.of([user_db.key.id()])
  return flask.render_template(
    'stream/page.html',
    title=stream_db.name or branch_talk.name_of(user_db),
    html_class='streams-page',
    card=card_of(user_db, stream_db),
    link=stream_db.url,
    years=[
      Year(year, [shot_of(user_db, one) for one in photos])
      for year, photos in streams.by_year(stream_db.photos)
    ],
    most=streams.MOST,
    longest=streams.LONGEST,
    tap=TapForm(),
  )


class StreamPhotos(Place, name='stream'):
  """What was picked from the album of a member, for their page in here. ref is their id."""

  def __init__(self, ref):
    super().__init__(ref)
    self.user_db = member(ref) if is_in() else None

  def may_add(self):
    return bool(self.user_db)

  def about(self):
    return [self.user_db.key.id()] if self.user_db else []

  @property
  def photos(self):
    return stream_store.of(self.about())[0].photos

  def room(self):
    return streams.MOST - len(self.photos)

  def add(self, picked):
    """One that is there already isn't added twice."""
    photos = self.photos
    if streams.has(photos, picked.id):
      return
    if len(photos) >= streams.MOST:
      raise photo.PhotoError('no room')
    full, thumb, _size = photo.full_and_thumb(picked.jpeg())
    one = streams.as_one(secrets.token_hex(8), picked.id, picked.taken()[0], photo.look(thumb))
    if not streams.is_in(photos, one):
      stream_store.add(self.user_db.key.id(), one, (full, thumb))


def image_url(user_db, photo_id, size):
  return flask.url_for('stream_photo', user_id=user_db.key.id(), photo_id=photo_id, size=size)


def shot_of(user_db, one):
  full, thumb = (image_url(user_db, one['id'], size) for size in stream_store.SIZES)
  when = datetime.fromisoformat(one['at']).strftime('%-d %B %Y') if one['at'] else ''
  return Shot(full, thumb, when)


@app.route('/admin/streams/<user_id>/<photo_id>/<any(full, thumb):size>.jpg')
@key_only
def stream_photo(user_id, photo_id, size):
  image_db = stream_store.image_key(photo_id, size).get()
  if not image_db:
    flask.abort(404)
  response = flask.Response(image_db.data, mimetype='image/jpeg')
  # Never kept by a shared cache. Every photo has its own address.
  response.headers['Cache-Control'] = 'private, max-age=31536000, immutable'
  return response


@app.route('/admin/streams/<user_id>/<photo_id>/delete/', methods=['POST'])
@key_only
def stream_photo_delete(user_id, photo_id):
  user_db = member_or_404(user_id)
  if not stream_store.drop(user_db.key.id(), photo_id):
    flask.abort(404)
  return '', 204


###############################################################################
# Everywhere else
###############################################################################
@app.template_global()
def called_there(where):
  """What whoever a photo is about is called in the albums, for the button that asks for it
  (macro/google_photos.html). Nobody else gets any."""
  if not is_in():
    return []
  # The others first: they are the ones who are harder to find.
  me = viewer().key.id()
  user_ids = sorted(place_of(where).about(), key=lambda user_id: user_id == me)
  return [db.name for db in stream_store.of(user_ids) if db.name]
