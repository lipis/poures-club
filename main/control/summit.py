"""The summits of the Poures: /summits/ and one page for each. They are
personal, so there is one rule (Lipis, 2026-12-25): whoever has been to one is
in all of them, and nobody else knows they exist. The admins are in too, since
Admin > Summits is where they are written.

One can be `apart` (Lipis, 2026-12-27): the same page, but not called a summit,
only for who was there and the admins. It isn't in the list, on the map or on
History, only in the account menu of who was there, and being in it doesn't
open the summits."""

import functools

import flask
import flask_wtf
from google.appengine.ext import ndb
from unidecode import unidecode
import wtforms

import auth
import avatars
import i18n
from i18n import gettext as _
import model
import og_cards
import photo
import slam_store
import summit_shirt_store
import summits
import util

from main import app
from .google_photos import Place
from .og import brand
from .og import drawn
from .og import face
from .og import jpg

MOST_PHOTOS = 60  # of one summit, or of each time it was held
SIZES = ('full', 'thumb')


def been_to(user_db):
  return model.Summit.query(model.Summit.user_keys == user_db.key).fetch()


def has_been(user_db):
  """Is in a summit, not only in one apart. The first time an admin puts them in it; from then on they
  see them all and say themselves where else they were (Lipis, 2026-12-25)."""
  return any(not db.apart for db in been_to(user_db))


def can_read(user_db):
  """Whoever has been to at least one sees them all and looks after the photos
  of all. A founder who has been to none doesn't."""
  return bool(user_db and user_db.active and (user_db.admin or has_been(user_db)))


def can_open(user_db, summit_db):
  """This one: like all the others, or, apart, only who was there."""
  if not summit_db or not summit_db.apart:
    return can_read(user_db)
  return bool(user_db and user_db.active and (user_db.admin or user_db.key in summit_db.user_keys))


def account_summits(user_db):
  """What the account menu links to: all the summits, and those apart."""
  if not user_db or not user_db.active:
    return {'all': False, 'apart': []}
  been_dbs = been_to(user_db)
  return {
    'all': user_db.admin or any(not db.apart for db in been_dbs),
    'apart': sorted((db for db in been_dbs if db.apart), key=summits.sort_key),
  }


def readers_only(f):
  """Anyone signed out goes to sign in, whatever the address, and for a member
  who can't see the summits every address here is a page that doesn't exist."""

  @functools.wraps(f)
  def decorated_function(*args, **kwargs):
    ref = kwargs.get('ref')
    summit_db = model.Summit.get_by_id(ref) if ref else None
    if not can_open(auth.current_user_db(), summit_db):
      flask.abort(404)
    return f(*args, **kwargs)

  return auth.login_required(decorated_function)


def all_summits(apart=False):
  """Oldest first. Those apart only when asked for, since not everyone who sees
  the summits may know of them."""
  summit_dbs = [db for db in model.Summit.query().fetch() if apart or not db.apart]
  return sorted(summit_dbs, key=summits.sort_key)


def photos_of(summit_db):
  photo_dbs = model.SummitPhoto.query(model.SummitPhoto.summit == summit_db.key.id()).fetch()
  return sorted(photo_dbs, key=lambda db: db.created)


def people(user_dbs):
  """Whoever was there and still has an account; an account that was merged
  into another one is hidden behind a '_'."""
  return [db for db in user_dbs if db and not (db.username or '').startswith('_')]


def span(first, last):
  """'22–25 April 2027', or '29 April – 2 May 2027'."""
  if first == last:
    return i18n.format_date(last)
  if first.month == last.month:
    return '%d–%s' % (first.day, i18n.format_date(last))
  return '%s – %s' % (i18n.format_date(first, 'day'), i18n.format_date(last))


def show(summit_db, user_dbs=None, numbers=None):
  """A summit as the pages show it. numbers: summits.numbers(), for its poster."""
  by_key = user_dbs or {}
  return {
    'db': summit_db,
    'id': summit_db.key.id(),
    'number': (numbers or {}).get(summit_db.key.id()),
    'name': summit_db.name,
    'place': summit_db.place or '',
    'when': summits.when(summit_db, _),
    'people': people([by_key.get(key) for key in summit_db.user_keys]),
    'tagline': summit_db.tagline or '',
    'days': summits.days(summit_db.days),
  }


def users_of(summit_dbs):
  keys = list({key for db in summit_dbs for key in db.user_keys})
  return dict(zip(keys, ndb.get_multi(keys)))


def get_summit(ref):
  summit_db = model.Summit.get_by_id(ref)
  if not summit_db:
    flask.abort(404)
  return summit_db


@app.route('/summits/')
@readers_only
def summit_list():
  summit_dbs = all_summits()
  users = users_of(summit_dbs)
  numbers = summits.numbers(summit_dbs)
  rows = [show(db, users, numbers) for db in summit_dbs]
  return flask.render_template(
    'summits.html',
    html_class='summits-page',
    title='Summits',
    og_image=flask.url_for('og_summits'),
    rows=rows[::-1],  # the latest first
    chart=summits.chart(summit_dbs, [row['name'] for row in rows]),
  )


@app.route('/summits/<ref>/')
@readers_only
def summit_view(ref):
  summit_db = get_summit(ref)
  me = auth.current_user_db()
  summit_dbs = [] if summit_db.apart else all_summits()
  ids = [db.key.id() for db in summit_dbs]
  at = ids.index(ref) if ref in ids else 0
  # Support Greece is held again and again: the others under the same name.
  other_dbs = [
    db for db in reversed(summit_dbs) if db.name == summit_db.name and db.key != summit_db.key
  ]
  users = users_of([summit_db] + other_dbs)
  numbers = summits.numbers(summit_dbs)
  row = show(summit_db, users, numbers)
  photo_dbs = photos_of(summit_db)
  story = summits.story(summit_db, photo_dbs, slam_store.today(), row['days'])
  return flask.render_template(
    'summit.html',
    html_class='summit-apart' if summit_db.apart else 'summits-page',
    title=row['name'],
    og_image=flask.url_for('og_summit', ref=ref),
    row=row,
    photos=photo_dbs,
    story=story,
    photos_in={one['held']['day']: len(one['photos']) for one in story if one.get('held')},
    many_years=summits.goes_on(summit_db),
    # On a phone, and where there is more room.
    rows_of=[summits.in_a_row(len(row['people']), most) for most in (3, 5)],
    others=[show(db, users, numbers) for db in other_dbs],
    before=show(summit_dbs[at - 1]) if at > 0 else None,
    after=show(summit_dbs[at + 1]) if at + 1 < len(summit_dbs) else None,
    can_cover=me.admin,
    me=me,
    was_there=me.key in summit_db.user_keys,
    absent=absent_from(summit_db, me) if me.admin else [],
    form=SummitTapForm(),
    has_room=room_for(summit_db) > 0,
  )


###############################################################################
# The picture of a link to them, which opens for whoever opens the page
###############################################################################
@app.route('/summits/link.jpg')
@readers_only
def og_summits():
  """The map with all of them."""
  summit_dbs = all_summits()
  card = drawn(
    og_cards.summits_card,
    'Summits',
    'The Boys',
    'Από την Αράχωβα, εκεί που έγινε το Poures Club, μέχρι σήμερα.',
    summits.chart(summit_dbs, [db.name for db in summit_dbs]),
    brand(),
  )
  return jpg(card, 3600, private=True)


@app.route('/summits/<ref>/link.jpg')
@readers_only
def og_summit(ref):
  """Its big photo, or the drawn peaks, and who was there."""
  summit_db = get_summit(ref)
  there = people(ndb.get_multi(summit_db.user_keys))
  photos = avatars.many(there)
  cover_db = image_key(summit_db.cover, 'full').get() if summit_db.cover else None
  in_greek = lambda text, **kwargs: text.format(**kwargs)
  card = drawn(
    og_cards.summit_card,
    summit_db.name,
    summits.when(summit_db, in_greek),
    summit_db.tagline or summit_db.place or '',
    cover_db.data if cover_db else None,
    summit_db.year,
    [(face(photos, db), db.nickname) for db in there],
    brand(),
  )
  return jpg(card, 3600, private=True)


###############################################################################
# Who was there, from the summit's own page (Lipis, 2026-12-25): whoever sees it
# puts themselves in it, and the admins anyone.
###############################################################################
def absent_from(summit_db, me):
  """Whom an admin can still add. Their own is the button everyone has."""
  there = set(summit_db.user_keys) | {me.key}
  return [db for db in member_choices(None) if db.key not in there]


@ndb.transactional()
def change_people(summit_key, add=(), remove=()):
  """Two may tap at the same moment. Returns who is new in it."""
  summit_db = summit_key.get()
  if not summit_db:
    return []
  new = [key for key in add if key not in summit_db.user_keys]
  user_keys = [key for key in summit_db.user_keys if key not in remove] + new
  if user_keys != summit_db.user_keys:
    summit_db.user_keys = user_keys
    summit_db.put()
  return new


def tapped_people(me):
  """The members a tap is about. Only an admin speaks for the others."""
  if not SummitTapForm().validate_on_submit():
    flask.abort(400)
  user_ids = set(flask.request.values.getlist('user_id', type=int))
  if not me.admin and user_ids - {me.key.id()}:
    flask.abort(403)
  return [ndb.Key(model.User, user_id) for user_id in user_ids]


@app.route('/summits/<ref>/people/', methods=['POST'])
@readers_only
def summit_people_add(ref):
  summit_db = get_summit(ref)
  me = auth.current_user_db()
  keys = tapped_people(me)
  user_dbs = [db for db in people(ndb.get_multi(keys)) if db.active]
  new = change_people(summit_db.key, add=[db.key for db in user_dbs])
  if new:
    names = util.names_of(db for db in user_dbs if db.key in new)
    if new == [me.key]:
      text = _('Μπήκες κι εσύ.') if summit_db.apart else _('Μπήκες κι εσύ στο summit.')
    elif summit_db.apart:
      text = _('Μέσα: {names}.', names=names)
    else:
      text = _('Μέσα στο summit: {names}.', names=names)
    util.flash_undo(
      text,
      _('Αναίρεση'),
      flask.url_for('summit_people_undo', ref=ref, user_id=[key.id() for key in new]),
    )
  return flask.redirect(flask.url_for('summit_view', ref=ref))


@app.route('/summits/<ref>/people/undo/', methods=['POST'])
@readers_only
def summit_people_undo(ref):
  summit_db = get_summit(ref)
  change_people(summit_db.key, remove=tapped_people(auth.current_user_db()))
  return flask.redirect(flask.url_for('summit_view', ref=ref))


###############################################################################
# Admin > Summits: the only place where one is made or edited (Lipis, 2026-12-23)
###############################################################################
def whole(low, high):
  return wtforms.validators.NumberRange(min=low, max=high)


class SummitTapForm(flask_wtf.FlaskForm):
  """Only for the CSRF token of the buttons that have no fields of their own. It
  outlasts a page left open on a phone: the usual hour doesn't."""

  class Meta:
    csrf_time_limit = 7 * 24 * 60 * 60  # seconds


def day_lines(text):
  return [line.strip() for line in (text or '').splitlines() if line.strip()]


class SummitForm(flask_wtf.FlaskForm):
  name = wtforms.StringField(
    'Name',
    [wtforms.validators.DataRequired(), wtforms.validators.Length(max=60)],
    filters=[util.strip_filter],
  )
  place = wtforms.StringField(
    'Place',
    [wtforms.validators.Optional(), wtforms.validators.Length(max=100)],
    filters=[util.strip_filter],
  )
  country = wtforms.SelectField('Country', [wtforms.validators.Optional()], choices=[])
  lat = wtforms.FloatField('Latitude', [wtforms.validators.Optional(), whole(-85, 85)])
  lon = wtforms.FloatField('Longitude', [wtforms.validators.Optional(), whole(-180, 180)])
  year = wtforms.IntegerField('Year', [wtforms.validators.InputRequired(), whole(1980, 2100)])
  period = wtforms.SelectField('Month or season', [wtforms.validators.Optional()], choices=[])
  year_end = wtforms.IntegerField('Until', [wtforms.validators.Optional(), whole(1980, 2100)])
  ongoing = wtforms.BooleanField('Still going on')
  apart = wtforms.BooleanField('Not a summit: only who was there sees it')
  user_keys = wtforms.SelectMultipleField(
    'Who was there', choices=[], coerce=int, validate_choice=False
  )
  tagline = wtforms.StringField(
    'Tagline',
    [wtforms.validators.Optional(), wtforms.validators.Length(max=80)],
    filters=[util.strip_filter],
  )

  days = wtforms.TextAreaField('Days', [wtforms.validators.Optional()])

  def validate_days(self, field):
    try:
      summits.days(day_lines(field.data))
    except ValueError as error:
      raise wtforms.validators.ValidationError('Not a date and a name: %s' % error) from None

  def validate_lat(self, field):
    if self.lon.data is None:
      raise wtforms.validators.ValidationError('Fill in both, or neither.')

  def validate_lon(self, field):
    if self.lat.data is None:
      raise wtforms.validators.ValidationError('Fill in both, or neither.')

  def validate_year_end(self, field):
    if field.data and self.year.data and field.data < self.year.data:
      raise wtforms.validators.ValidationError('It ends before it starts.')


def member_choices(summit_db):
  """Every active member, founders first, and whoever is on it already."""
  user_dbs = {db.key: db for db in model.User.members()}
  if summit_db:
    for db in people(ndb.get_multi(summit_db.user_keys)):
      user_dbs.setdefault(db.key, db)
  return sorted(
    people(user_dbs.values()), key=lambda db: (not db.founder, (db.nickname or db.name).lower())
  )


def new_id(name, year):
  """The address of a new summit: lisbon-2027, then lisbon-2027-2."""
  slug = '%s-%d' % (util.slugify(unidecode(name)) or 'summit', year)
  found, n = slug, 2
  while model.Summit.get_by_id(found):
    found, n = '%s-%d' % (slug, n), n + 1
  return found


TEXTS = (
  'name',
  'place',
  'country',
  'lat',
  'lon',
  'year',
  'period',
  'year_end',
  'ongoing',
  'apart',
  'tagline',
)


def form_data(summit_db):
  data = {field: getattr(summit_db, field) for field in TEXTS}
  data['days'] = '\n'.join(summit_db.days)
  data['user_keys'] = [key.id() for key in summit_db.user_keys]
  return data


def summit_form(summit_db=None):
  form = SummitForm(data=form_data(summit_db) if summit_db else None)
  user_dbs = member_choices(summit_db)
  form.country.choices = [('', '–')] + summits.COUNTRIES
  form.period.choices = [('', '–')] + [(key, i18n.EN[name]) for key, name in summits.PERIODS]
  form.user_keys.choices = [(db.key.id(), db.nickname or db.name) for db in user_dbs]
  if form.validate_on_submit():
    if not summit_db:
      summit_db = model.Summit(
        id=new_id(form.name.data, form.year.data), user_key=auth.current_user_key()
      )
    for field in TEXTS:
      setattr(summit_db, field, form[field].data)
    summit_db.days = day_lines(form.days.data)
    summit_db.country = form.country.data or ''
    summit_db.period = form.period.data or ''
    known = {db.key for db in user_dbs}
    picked = [ndb.Key(model.User, user_id) for user_id in form.user_keys.data]
    summit_db.user_keys = [key for key in picked if key in known]
    summit_db.put()
    summit_shirt_store.settle(summit_db)
    flask.flash('%s is saved.' % summit_db.name, category='success')
    return flask.redirect(flask.url_for('admin_summit_list'))
  return flask.render_template(
    'admin/admin_summit.html',
    html_class='admin-summit',
    title=summit_db.name if summit_db else 'New summit',
    back_url_for='admin_summit_list',
    form=form,
    tap=SummitTapForm(),
    summit_db=summit_db,
    user_dbs=user_dbs,
  )


@app.route('/admin/summits/')
@auth.admin_required
def admin_summit_list():
  summit_dbs = all_summits(apart=True)
  user_dbs = {db.key: db for db in member_choices(None)}
  been = {key for db in summit_dbs if not db.apart for key in db.user_keys}
  return flask.render_template(
    'admin/admin_summits.html',
    html_class='admin-summits',
    title='Summits',
    back_url_for='admin',
    rows=[show(db, users_of([db])) for db in reversed(summit_dbs)],
    # Who a missing tick leaves out: the admin sees it here and not from them.
    out_dbs=[db for db in user_dbs.values() if not (db.admin or db.key in been)],
    seen_by=sum(1 for db in user_dbs.values() if db.admin or db.key in been),
  )


@app.route('/admin/summits/new/', methods=['GET', 'POST'])
@auth.admin_required
def admin_summit_new():
  return summit_form()


@app.route('/admin/summits/<ref>/', methods=['GET', 'POST'])
@auth.admin_required
def admin_summit_update(ref):
  return summit_form(get_summit(ref))


@app.route('/admin/summits/<ref>/delete/', methods=['POST'])
@auth.admin_required
def admin_summit_delete(ref):
  summit_db = get_summit(ref)
  if not SummitTapForm().validate_on_submit():
    flask.abort(400)
  for photo_db in photos_of(summit_db):
    drop_photo(photo_db)
  summit_shirt_store.forget(ref)
  summit_db.key.delete()
  flask.flash('%s is deleted.' % summit_db.name, category='success')
  return flask.redirect(flask.url_for('admin_summit_list'))


###############################################################################
# Photos
###############################################################################
def image_key(photo_id, size):
  return ndb.Key(model.SummitImage, '%d-%s' % (photo_id, size))


def drop_photo(photo_db):
  ndb.delete_multi([image_key(photo_db.key.id(), size) for size in SIZES] + [photo_db.key])


def save_photo(summit_db, raw, taken, google_id=None):
  """Raises photo.PhotoError. `taken` is what photo.taken says."""
  full, thumb, (width, height) = photo.full_and_thumb(raw)
  photo_id = model.SummitPhoto.allocate_ids(size=1)[0]
  # The images first: a photo that is listed can always be shown.
  ndb.put_multi(
    [
      model.SummitImage(key=image_key(photo_id, 'full'), data=full),
      model.SummitImage(key=image_key(photo_id, 'thumb'), data=thumb),
    ]
  )
  model.SummitPhoto(
    id=photo_id,
    summit=summit_db.key.id(),
    user_key=auth.current_user_key(),
    width=width,
    height=height,
    taken=taken[0],
    taken_hour=taken[1],
    google_id=google_id,
  ).put()
  return photo_id


def room_for(summit_db):
  """How many more photos fit."""
  return MOST_PHOTOS * max(1, len(summit_db.days)) - len(photos_of(summit_db))


class SummitPhotos(Place, name='summit'):
  def __init__(self, ref):
    super().__init__(ref)
    self.summit_db = model.Summit.get_by_id(ref) if ref else None

  def may_add(self):
    return bool(self.summit_db) and can_open(auth.current_user_db(), self.summit_db)

  def room(self):
    return room_for(self.summit_db)

  def keep(self, picked):
    """The id of its photo. One that is here already, from another tap or another
    day, isn't added twice."""
    for photo_db in photos_of(self.summit_db):
      if photo_db.google_id == picked.id:
        return photo_db.key.id()
    if self.room() < 1:
      raise photo.PhotoError('no room')
    return save_photo(
      self.summit_db, picked.jpeg(), picked.taken(self.summit_db.lon), google_id=picked.id
    )

  def add(self, picked):
    self.keep(picked)


class SummitCover(SummitPhotos, name='cover'):
  """The big one on top. Only the admins pick it, as with the star on a photo."""

  def may_add(self):
    return auth.current_user_db().admin and super().may_add()

  def room(self):
    return 1

  def add(self, picked):
    self.summit_db.cover = self.keep(picked)
    self.summit_db.put()


def get_photo(ref, photo_id):
  photo_db = model.SummitPhoto.get_by_id(photo_id)
  if not photo_db or photo_db.summit != ref:
    flask.abort(404)
  return photo_db


@app.route('/summits/<ref>/photos/<int:photo_id>/cover/', methods=['POST'])
@auth.admin_required
def summit_photo_cover(ref, photo_id):
  """Makes a photo the cover, or takes it back. site/summit-film.ts asks for
  this and for the next one, with the photo open."""
  summit_db = get_summit(ref)
  get_photo(ref, photo_id)
  if not SummitTapForm().validate_on_submit():
    flask.abort(400)
  if flask.request.form.get('cover'):
    summit_db.cover = photo_id
  elif summit_db.cover == photo_id:
    summit_db.cover = None
  summit_db.put()
  return '', 204


@app.route('/summits/<ref>/photos/<int:photo_id>/delete/', methods=['POST'])
@readers_only
def summit_photo_delete(ref, photo_id):
  summit_db = get_summit(ref)
  photo_db = get_photo(ref, photo_id)
  if not SummitTapForm().validate_on_submit():
    flask.abort(400)
  if summit_db.cover == photo_id:
    summit_db.cover = None
    summit_db.put()
  drop_photo(photo_db)
  return '', 204


@app.route('/summits/<ref>/photos/<int:photo_id>/<size>.jpg')
def summit_photo(ref, photo_id, size):
  me = auth.current_user_db() if auth.is_logged_in() else None
  if size not in SIZES or not can_open(me, model.Summit.get_by_id(ref)):
    flask.abort(404)
  get_photo(ref, photo_id)
  image_db = image_key(photo_id, size).get()
  if not image_db:
    flask.abort(404)
  response = flask.make_response(image_db.data)
  response.headers['Content-Type'] = 'image/jpeg'
  # Never kept by a shared cache.
  response.headers['Cache-Control'] = 'private, max-age=86400'
  return response


# The account menu links to them for whoever can open them.
app.jinja_env.globals['account_summits'] = account_summits
# For the other pages with a link to all of them.
app.jinja_env.globals['sees_summits'] = can_read
