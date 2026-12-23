"""The summits of the Poures: /summits/ and one page for each. They are
personal (Lipis, 2026-12-23), so only whoever has been to one, the founders
and the admins see any of it. Admin > Summits is where they are written, and
the photos belong to whoever was there."""

import functools

import flask
import flask_wtf
from google.appengine.ext import ndb
from unidecode import unidecode
import wtforms

import auth
import i18n
from i18n import gettext as _
import model
import photo
import summits
import util

from main import app

MOST_PHOTOS = 60  # of one summit
SIZES = ('full', 'thumb')


def has_been(user_db):
  """Is in a summit. Only an admin puts a member in one (Lipis, 2026-12-22):
  there is nothing about it on the profile."""
  return bool(model.Summit.query(model.Summit.user_keys == user_db.key).get(keys_only=True))


def can_read(user_db):
  """Whoever has been to at least one sees them all, and so do the founders
  and the admins."""
  return bool(
    user_db and user_db.active and (user_db.admin or user_db.founder or has_been(user_db))
  )


def can_add_photos(user_db, summit_db):
  """Only who was there adds and removes its photos (Lipis, 2026-12-22), and
  the admins."""
  return bool(user_db and user_db.active and (user_db.admin or user_db.key in summit_db.user_keys))


def readers_only(f):
  """Anyone signed out goes to sign in, whatever the address, and for a member
  who can't see the summits every address here is a page that doesn't exist."""

  @functools.wraps(f)
  def decorated_function(*args, **kwargs):
    if not can_read(auth.current_user_db()):
      flask.abort(404)
    return f(*args, **kwargs)

  return auth.login_required(decorated_function)


def all_summits():
  return sorted(model.Summit.query().fetch(), key=summits.sort_key)


def photos_of(summit_db):
  photo_dbs = model.SummitPhoto.query(model.SummitPhoto.summit == summit_db.key.id()).fetch()
  return sorted(photo_dbs, key=lambda db: db.created)


def people(user_dbs):
  """Whoever was there and still has an account; an account that was merged
  into another one is hidden behind a '_'."""
  return [db for db in user_dbs if db and not (db.username or '').startswith('_')]


def show(summit_db, user_dbs=None):
  """A summit as the pages show it."""
  by_key = user_dbs or {}
  return {
    'db': summit_db,
    'id': summit_db.key.id(),
    'name': summit_db.name,
    'place': summit_db.place or '',
    'when': summits.when(summit_db, _),
    'people': people([by_key.get(key) for key in summit_db.user_keys]),
    'tagline': summit_db.tagline or '',
  }


def users_of(summit_dbs):
  keys = list({key for db in summit_dbs for key in db.user_keys})
  return dict(zip(keys, ndb.get_multi(keys)))


def get_summit(ref):
  summit_db = model.Summit.get_by_id(ref)
  if not summit_db:
    flask.abort(404)
  return summit_db


def there_or_403(summit_db):
  user_db = auth.current_user_db()
  if not can_add_photos(user_db, summit_db):
    flask.abort(403)
  return user_db


@app.route('/summits/')
@readers_only
def summit_list():
  summit_dbs = all_summits()
  users = users_of(summit_dbs)
  rows = [show(db, users) for db in summit_dbs]
  return flask.render_template(
    'summits.html',
    html_class='summits-page',
    title='Summits',
    rows=rows[::-1],  # the latest first
    chart=summits.chart(summit_dbs, [row['name'] for row in rows]),
  )


@app.route('/summits/<ref>/')
@readers_only
def summit_view(ref):
  summit_db = get_summit(ref)
  me = auth.current_user_db()
  summit_dbs = all_summits()
  ids = [db.key.id() for db in summit_dbs]
  at = ids.index(ref) if ref in ids else 0
  # Support Greece is held again and again: the others under the same name.
  other_dbs = [
    db for db in reversed(summit_dbs) if db.name == summit_db.name and db.key != summit_db.key
  ]
  users = users_of([summit_db] + other_dbs)
  row = show(summit_db, users)
  return flask.render_template(
    'summit.html',
    html_class='summits-page',
    title=row['name'],
    row=row,
    photos=photos_of(summit_db),
    others=[show(db, users) for db in other_dbs],
    before=show(summit_dbs[at - 1]) if at > 0 else None,
    after=show(summit_dbs[at + 1]) if at + 1 < len(summit_dbs) else None,
    can_cover=me.admin,
    can_add=can_add_photos(me, summit_db),
    form=SummitTapForm(),
    most_photos=MOST_PHOTOS,
  )


###############################################################################
# Admin > Summits: the only place where they are written (Lipis, 2026-12-23)
###############################################################################
def whole(low, high):
  return wtforms.validators.NumberRange(min=low, max=high)


class SummitTapForm(flask_wtf.FlaskForm):
  """Only for the CSRF token of the photo buttons and of deleting."""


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
  user_keys = wtforms.SelectMultipleField(
    'Who was there', choices=[], coerce=int, validate_choice=False
  )
  tagline = wtforms.StringField(
    'Tagline',
    [wtforms.validators.Optional(), wtforms.validators.Length(max=80)],
    filters=[util.strip_filter],
  )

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
  user_dbs = {db.key: db for db in model.User.query() if db.active}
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
  'tagline',
)


def form_data(summit_db):
  data = {field: getattr(summit_db, field) for field in TEXTS}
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
    summit_db.country = form.country.data or ''
    summit_db.period = form.period.data or ''
    known = {db.key for db in user_dbs}
    picked = [ndb.Key(model.User, user_id) for user_id in form.user_keys.data]
    summit_db.user_keys = [key for key in picked if key in known]
    summit_db.put()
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
  summit_dbs = all_summits()
  user_dbs = {db.key: db for db in member_choices(None)}
  been = {key for db in summit_dbs for key in db.user_keys}
  return flask.render_template(
    'admin/admin_summits.html',
    html_class='admin-summits',
    title='Summits',
    back_url_for='admin',
    rows=[show(db, users_of([db])) for db in reversed(summit_dbs)],
    # Who a missing tick leaves out: the admin sees it here and not from them.
    out_dbs=[db for db in user_dbs.values() if not (db.admin or db.founder or db.key in been)],
    seen_by=sum(1 for db in user_dbs.values() if db.admin or db.founder or db.key in been),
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


@app.route('/summits/<ref>/photos/', methods=['POST'])
@readers_only
def summit_photo_add(ref):
  """One or more photos. site/summits.ts sends them one by one, made smaller
  on the phone; without it the form sends the files as they are."""
  summit_db = get_summit(ref)
  me = there_or_403(summit_db)
  if not SummitTapForm().validate_on_submit():
    flask.abort(400)
  added, failed = 0, 0
  room = MOST_PHOTOS - len(photos_of(summit_db))
  for upload in flask.request.files.getlist('photos'):
    if not upload.filename:
      continue
    if added >= room:
      failed += 1
      continue
    try:
      full, thumb, (width, height) = photo.full_and_thumb(upload.read())
    except photo.PhotoError:
      failed += 1
      continue
    photo_id = model.SummitPhoto.allocate_ids(size=1)[0]
    # The images first: a photo that is listed can always be shown.
    ndb.put_multi(
      [
        model.SummitImage(key=image_key(photo_id, 'full'), data=full),
        model.SummitImage(key=image_key(photo_id, 'thumb'), data=thumb),
      ]
    )
    model.SummitPhoto(id=photo_id, summit=ref, user_key=me.key, width=width, height=height).put()
    added += 1
  if flask.request.headers.get('X-Photo-Upload'):
    return flask.jsonify(added=added, failed=failed)
  if failed:
    flask.flash(_('Κάποιες φωτογραφίες δεν μπήκαν. Δοκίμασε JPG ή PNG.'), category='danger')
  return flask.redirect(flask.url_for('summit_view', ref=ref) + '#photos')


def get_photo(ref, photo_id):
  photo_db = model.SummitPhoto.get_by_id(photo_id)
  if not photo_db or photo_db.summit != ref:
    flask.abort(404)
  return photo_db


@app.route('/summits/<ref>/photos/<int:photo_id>/cover/', methods=['POST'])
@auth.admin_required
def summit_photo_cover(ref, photo_id):
  """Makes a photo the cover, or takes it back."""
  summit_db = get_summit(ref)
  get_photo(ref, photo_id)
  if not SummitTapForm().validate_on_submit():
    flask.abort(400)
  if flask.request.form.get('cover'):
    summit_db.cover = photo_id
    flask.flash(_('Αυτό είναι τώρα το εξώφυλλο.'), category='success')
  elif summit_db.cover == photo_id:
    summit_db.cover = None
    flask.flash(_('Το summit δεν έχει πια εξώφυλλο.'), category='success')
  summit_db.put()
  return flask.redirect(flask.url_for('summit_view', ref=ref) + '#photos')


@app.route('/summits/<ref>/photos/<int:photo_id>/delete/', methods=['POST'])
@readers_only
def summit_photo_delete(ref, photo_id):
  summit_db = get_summit(ref)
  there_or_403(summit_db)
  photo_db = get_photo(ref, photo_id)
  if not SummitTapForm().validate_on_submit():
    flask.abort(400)
  if summit_db.cover == photo_id:
    summit_db.cover = None
    summit_db.put()
  drop_photo(photo_db)
  flask.flash(_('Η φωτογραφία διαγράφηκε.'), category='success')
  return flask.redirect(flask.url_for('summit_view', ref=ref) + '#photos')


@app.route('/summits/<ref>/photos/<int:photo_id>/<size>.jpg')
def summit_photo(ref, photo_id, size):
  me = auth.current_user_db() if auth.is_logged_in() else None
  if size not in SIZES or not can_read(me):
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
