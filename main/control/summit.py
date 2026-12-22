"""The summits of the Poures: /summits/ and one page for each (summits.py says
what shows to whom). Founders and admins write them, whoever has been to one
adds new ones, and the photos belong to whoever was there."""

import re

import flask
import flask_wtf
from google.appengine.ext import ndb
from unidecode import unidecode
import wtforms

import auth
import config
import i18n
from i18n import gettext as _
import model
import photo
import summits
import util

from main import app
from .history import viewer

MOST_PHOTOS = 60  # of one summit
SIZES = ('full', 'thumb')


def is_editor(user_db):
  """Founders and admins write every summit (Lipis, 2026-12-22)."""
  return bool(user_db and user_db.active and (user_db.admin or user_db.founder))


def can_edit(user_db, summit_db):
  """And whoever added a summit writes that one."""
  return is_editor(user_db) or bool(
    user_db and user_db.active and summit_db.user_key == user_db.key
  )


def has_been(user_db):
  """Is in a summit already. Only an admin puts a member in one (Lipis,
  2026-12-22): there is nothing about it on the profile."""
  return bool(model.Summit.query(model.Summit.user_keys == user_db.key).get(keys_only=True))


def can_create(user_db):
  """Whoever has been to a summit adds new ones."""
  return is_editor(user_db) or bool(user_db and user_db.active and has_been(user_db))


def can_add_photos(user_db, summit_db):
  """Only who was there adds and removes its photos (Lipis, 2026-12-22), and
  the admins."""
  return bool(user_db and user_db.active and (user_db.admin or user_db.key in summit_db.user_keys))


def can_read(user_db):
  """Who was there, the month, the story and the photos: signed-in members."""
  return bool(user_db and user_db.active)


def all_summits():
  return sorted(model.Summit.query().fetch(), key=summits.sort_key)


def photos_of(summit_db):
  photo_dbs = model.SummitPhoto.query(model.SummitPhoto.summit == summit_db.key.id()).fetch()
  return sorted(photo_dbs, key=lambda db: db.created)


def people(user_dbs):
  """Whoever was there and still has an account; an account that was merged
  into another one is hidden behind a '_'."""
  return [db for db in user_dbs if db and not (db.username or '').startswith('_')]


def show(summit_db, member, user_dbs=None):
  """A summit as the pages show it. What visitors don't see isn't in it."""
  row = {
    'db': summit_db,
    'id': summit_db.key.id(),
    'name': _(summit_db.name),
    'place': _(summit_db.place) if summit_db.place else '',
    'when': summits.when(summit_db, _) if member else summits.years(summit_db, _),
    'before': summit_db.year < config.FOUNDED_YEAR,
    'people': [],
    'guests': [],
    'story': '',
  }
  if member:
    by_key = user_dbs or {}
    row['people'] = people([by_key.get(key) for key in summit_db.user_keys])
    row['guests'] = summit_db.guests
    row['story'] = summit_db.story or ''
  return row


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


def editor_or_403(summit_db):
  user_db = auth.current_user_db()
  if not can_edit(user_db, summit_db):
    flask.abort(403)
  return user_db


@app.route('/summits/')
def summit_list():
  me = viewer()
  member = can_read(me)
  summit_dbs = all_summits()
  users = users_of(summit_dbs) if member else {}
  rows = [show(db, member, users) for db in summit_dbs]
  return flask.render_template(
    'summits.html',
    html_class='summits-page',
    title='Summits',
    share_title=i18n.gettext('Τα summit των Πουρέδων | {brand}', brand=config.BRAND_NAME),
    description=i18n.gettext(
      'Τα summit των Πουρέδων στον χάρτη: πού έχει πάει η παρέα, ένα ένα από την αρχή.'
    ),
    rows=rows,
    chart=summits.chart(summit_dbs, [row['name'] for row in rows]),
    founded=config.FOUNDED_YEAR,
    member=member,
    can_create=can_create(me),
  )


@app.route('/summits/<ref>/')
def summit_view(ref):
  summit_db = get_summit(ref)
  me = viewer()
  member = can_read(me)
  row = show(summit_db, member, users_of([summit_db]) if member else {})
  summit_dbs = all_summits()
  ids = [db.key.id() for db in summit_dbs]
  at = ids.index(ref) if ref in ids else 0
  return flask.render_template(
    'summit.html',
    html_class='summits-page',
    title=row['name'],
    share_title='%s, %s | %s' % (row['name'], summits.years(summit_db, _), config.BRAND_NAME),
    description=i18n.gettext(
      'Το summit των Πουρέδων: {name}, {when}.',
      name=row['name'],
      when=summits.years(summit_db, _),
    ),
    row=row,
    photos=photos_of(summit_db) if member else [],
    # Support Greece is held again and again: the others under the same name.
    others=[
      show(db, member) for db in summit_dbs if db.name == summit_db.name and db.key != summit_db.key
    ],
    before=show(summit_dbs[at - 1], member) if at > 0 else None,
    after=show(summit_dbs[at + 1], member) if at + 1 < len(summit_dbs) else None,
    member=member,
    can_edit=can_edit(me, summit_db),
    can_add=can_add_photos(me, summit_db),
    form=SummitTapForm(),
    most_photos=MOST_PHOTOS,
  )


###############################################################################
# Adding and changing one
###############################################################################
def whole(low, high):
  return wtforms.validators.NumberRange(min=low, max=high)


class SummitTapForm(flask_wtf.FlaskForm):
  """Only for the CSRF token of the photo buttons and of deleting."""


class SummitForm(flask_wtf.FlaskForm):
  name = wtforms.StringField(
    'Όνομα',
    [wtforms.validators.DataRequired(), wtforms.validators.Length(max=60)],
    filters=[util.strip_filter],
  )
  place = wtforms.StringField(
    'Τοποθεσία',
    [wtforms.validators.Optional(), wtforms.validators.Length(max=100)],
    filters=[util.strip_filter],
  )
  country = wtforms.SelectField('Χώρα', [wtforms.validators.Optional()], choices=[])
  lat = wtforms.FloatField('Latitude', [wtforms.validators.Optional(), whole(-85, 85)])
  lon = wtforms.FloatField('Longitude', [wtforms.validators.Optional(), whole(-180, 180)])
  year = wtforms.IntegerField('Χρονιά', [wtforms.validators.InputRequired(), whole(1980, 2100)])
  period = wtforms.SelectField('Μήνας ή εποχή', [wtforms.validators.Optional()], choices=[])
  year_end = wtforms.IntegerField('Μέχρι', [wtforms.validators.Optional(), whole(1980, 2100)])
  ongoing = wtforms.BooleanField('Συνεχίζεται ακόμα')
  user_keys = wtforms.SelectMultipleField(
    'Ποιοι ήταν εκεί', choices=[], coerce=int, validate_choice=False
  )
  guests = wtforms.StringField(
    'Και όσοι δεν έχουν λογαριασμό',
    [wtforms.validators.Optional(), wtforms.validators.Length(max=400)],
    filters=[util.strip_filter],
  )
  story = wtforms.TextAreaField(
    'Η ιστορία',
    [wtforms.validators.Optional(), wtforms.validators.Length(max=20000)],
    filters=[util.strip_filter],
  )

  def validate_lat(self, field):
    if self.lon.data is None:
      raise wtforms.validators.ValidationError(_('Βάλε και τα δύο, ή κανένα.'))

  def validate_lon(self, field):
    if self.lat.data is None:
      raise wtforms.validators.ValidationError(_('Βάλε και τα δύο, ή κανένα.'))

  def validate_year_end(self, field):
    if field.data and self.year.data and field.data < self.year.data:
      raise wtforms.validators.ValidationError(_('Τελειώνει πριν αρχίσει.'))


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


def names(text):
  """'Νίκος, Mike' as a list, each name once."""
  found = [re.sub(r'\s+', ' ', name).strip() for name in re.split(r'[,\n]', text or '')]
  return list(dict.fromkeys(name for name in found if name))


TEXTS = ('name', 'place', 'country', 'lat', 'lon', 'year', 'period', 'year_end', 'ongoing', 'story')


def form_data(summit_db):
  data = {field: getattr(summit_db, field) for field in TEXTS}
  data['user_keys'] = [key.id() for key in summit_db.user_keys]
  data['guests'] = ', '.join(summit_db.guests)
  return data


def summit_form(me, summit_db=None):
  form = SummitForm(data=form_data(summit_db) if summit_db else None)
  # Who was there is for the admins to say; nobody else gets the list.
  user_dbs = member_choices(summit_db) if me.admin else []
  form.country.choices = [('', '–')] + summits.COUNTRIES
  form.period.choices = [('', '–')] + [(key, _(name)) for key, name in summits.PERIODS]
  form.user_keys.choices = [(db.key.id(), db.nickname or db.name) for db in user_dbs]
  if form.validate_on_submit():
    new = summit_db is None
    if new:
      summit_db = model.Summit(id=new_id(form.name.data, form.year.data), user_key=me.key)
    for field in TEXTS:
      setattr(summit_db, field, form[field].data)
    summit_db.country = form.country.data or ''
    summit_db.period = form.period.data or ''
    if me.admin:
      known = {db.key for db in user_dbs}
      picked = [ndb.Key(model.User, user_id) for user_id in form.user_keys.data]
      summit_db.user_keys = [key for key in picked if key in known]
    elif new and has_been(me):
      summit_db.user_keys = [me.key]
    summit_db.guests = names(form.guests.data)
    summit_db.put()
    flask.flash(_('Το summit μπήκε.') if new else _('Το summit άλλαξε.'), category='success')
    return flask.redirect(flask.url_for('summit_view', ref=summit_db.key.id()))
  return flask.render_template(
    'summit_form.html',
    html_class='summits-page',
    title=_('Αλλαγές στο summit') if summit_db else _('Νέο summit'),
    form=form,
    tap=SummitTapForm(),
    summit_db=summit_db,
    user_dbs=user_dbs,
    pick=me.admin,
    back=flask.url_for('summit_view', ref=summit_db.key.id())
    if summit_db
    else flask.url_for('summit_list'),
  )


@app.route('/summits/new/', methods=['GET', 'POST'])
@auth.login_required
def summit_new():
  user_db = auth.current_user_db()
  if not can_create(user_db):
    flask.abort(403)
  return summit_form(user_db)


@app.route('/summits/<ref>/edit/', methods=['GET', 'POST'])
@auth.login_required
def summit_edit(ref):
  summit_db = get_summit(ref)
  return summit_form(editor_or_403(summit_db), summit_db)


@app.route('/summits/<ref>/delete/', methods=['POST'])
@auth.login_required
def summit_delete(ref):
  summit_db = get_summit(ref)
  editor_or_403(summit_db)
  if not SummitTapForm().validate_on_submit():
    flask.abort(400)
  for photo_db in photos_of(summit_db):
    drop_photo(photo_db)
  summit_db.key.delete()
  flask.flash(_('Το summit διαγράφηκε.'), category='success')
  return flask.redirect(flask.url_for('summit_list'))


###############################################################################
# Photos
###############################################################################
def image_key(photo_id, size):
  return ndb.Key(model.SummitImage, '%d-%s' % (photo_id, size))


def drop_photo(photo_db):
  ndb.delete_multi([image_key(photo_db.key.id(), size) for size in SIZES] + [photo_db.key])


@app.route('/summits/<ref>/photos/', methods=['POST'])
@auth.login_required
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
@auth.login_required
def summit_photo_cover(ref, photo_id):
  """Makes a photo the cover, for everyone to see, or takes it back."""
  summit_db = get_summit(ref)
  editor_or_403(summit_db)
  get_photo(ref, photo_id)
  if not SummitTapForm().validate_on_submit():
    flask.abort(400)
  if flask.request.form.get('cover'):
    summit_db.cover = photo_id
    flask.flash(_('Αυτό είναι τώρα το εξώφυλλο και το βλέπουν όλοι.'), category='success')
  elif summit_db.cover == photo_id:
    summit_db.cover = None
    flask.flash(_('Το summit δεν έχει πια εξώφυλλο.'), category='success')
  summit_db.put()
  return flask.redirect(flask.url_for('summit_view', ref=ref) + '#photos')


@app.route('/summits/<ref>/photos/<int:photo_id>/delete/', methods=['POST'])
@auth.login_required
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
  """The cover is for everyone, any other photo for signed-in members."""
  if size not in SIZES:
    flask.abort(404)
  summit_db = get_summit(ref)
  public = summit_db.cover == photo_id
  if not public and not can_read(viewer()):
    flask.abort(404)
  get_photo(ref, photo_id)
  image_db = image_key(photo_id, size).get()
  if not image_db:
    flask.abort(404)
  response = flask.make_response(image_db.data)
  response.headers['Content-Type'] = 'image/jpeg'
  # Never kept by a shared cache: a cover can stop being one, and then only
  # members may get it.
  response.headers['Cache-Control'] = 'private, max-age=%d' % (3600 if public else 86400)
  return response
