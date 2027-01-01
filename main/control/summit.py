"""The summits of the Poures: /summits/ and one page for each. They are
personal: whoever is in them (summit_crew.py) sees them all, and nobody else
knows they exist. Whoever runs them writes them, and so do the admins.

One that is ahead of us (summits.is_ahead) has the same page, with who comes in
the place of who was there, and the plan. Its photos wait for its first day. While they vote
for its days (summit_days.py) that vote is there instead, and nobody is asked if they come.

One that goes on over the years is told year by year (summits.by_year). On top of it is the
photo of everybody from each year, side by side, and whoever was there gives those that are
missing: one button for all of them, because each finds its own year.

One can be `apart` (Lipis, 2026-12-27): the same page, but not called a summit,
only for who was there and the admins. It isn't in the list, on the map or on
History, only in the account menu of who was there, and being in it doesn't
open the summits. Whoever runs those doesn't hear of it."""

import functools
import re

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
import summit_cities
import summit_crew
import summit_shirt_store
import summits
import util

from main import app
from .google_photos import Place
from .og import brand
from .og import drawn
from .og import face
from .og import jpg

MOST_PHOTOS = 60  # of one summit, or of each time or each year of one that goes on
AT_ONCE = 200  # Google's permission is for an hour, and each takes a few seconds
SIZES = ('full', 'thumb')


can_read = summit_crew.may_read


def can_open(user_db, summit_db):
  """This one: like all the others, or, apart, only who was there. Until it is over that is also
  whoever said that they aren't coming, who may change their mind."""
  if not summit_db or not summit_db.apart:
    return can_read(user_db)
  if not user_db or not user_db.active:
    return False
  keys = list(summit_db.user_keys)
  if summits.is_ahead(summit_db, slam_store.today()):
    keys += summit_db.out_keys
  return user_db.admin or user_db.key in keys


def may_fix(user_db, summit_db):
  """Whether they write it: when it was, who was there, its big photo."""
  if summit_db and summit_db.apart:
    return bool(user_db and user_db.active and user_db.admin)
  return summit_crew.runs(user_db)


def account_summits(user_db):
  """What the account menu links to: all the summits, and those apart."""
  if not user_db or not user_db.active:
    return {'all': False, 'apart': []}
  been_dbs = summit_crew.been_to(user_db)
  return {
    'all': can_read(user_db, been_dbs),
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


def writers_only(f):
  """The same for whoever writes them (may_fix)."""

  @functools.wraps(f)
  def decorated_function(*args, **kwargs):
    ref = kwargs.get('ref')
    if not may_fix(auth.current_user_db(), model.Summit.get_by_id(ref) if ref else None):
      flask.abort(404)
    return f(*args, **kwargs)

  return auth.login_required(decorated_function)


def word_first(f):
  """Before a page of theirs everybody gives their word, once. One apart asks for none."""

  @functools.wraps(f)
  def decorated_function(*args, **kwargs):
    ref = kwargs.get('ref')
    summit_db = model.Summit.get_by_id(ref) if ref else None
    if not (summit_db and summit_db.apart) and not summit_crew.word_on(auth.current_user_db()):
      return flask.redirect(flask.url_for('summit_omerta', next=flask.request.path))
    return f(*args, **kwargs)

  return decorated_function


def all_summits(apart=False):
  """Oldest first. Those apart only when asked for, since not everyone who sees
  the summits may know of them."""
  summit_dbs = [db for db in model.Summit.query().fetch() if apart or not db.apart]
  return sorted(summit_dbs, key=summits.sort_key)


def split(summit_dbs):
  """(the ones that were, the ones ahead of us)."""
  today = slam_store.today()
  ahead = [db for db in summit_dbs if summits.is_ahead(db, today)]
  return [db for db in summit_dbs if db not in ahead], ahead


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


def when_of(summit_db):
  """'22–25 April 2027', or for an old one what somebody remembered of it."""
  if summit_db.starts:
    return span(summit_db.starts, summit_db.ends)
  return summits.when(summit_db, _)


def show(summit_db, user_dbs=None, numbers=None):
  """A summit as the pages show it. left: the days until it starts, None once it is over.
  numbers: summits.numbers(), for its poster."""
  by_key, today = user_dbs or {}, slam_store.today()
  ahead = summits.is_ahead(summit_db, today)
  return {
    'db': summit_db,
    'id': summit_db.key.id(),
    'number': (numbers or {}).get(summit_db.key.id()),
    'name': summit_db.name,
    'place': summit_db.place or '',
    'when': when_of(summit_db),
    'people': people([by_key.get(key) for key in summit_db.user_keys]),
    'out': people([by_key.get(key) for key in summit_db.out_keys]) if ahead else [],
    'tagline': summit_db.tagline or '',
    'days': summits.days(summit_db.days),
    'ahead': ahead,
    'open': summits.is_open(summit_db),
    'left': max(0, (summit_db.starts - today).days) if ahead and summit_db.starts else None,
  }


def users_of(summit_dbs):
  keys = list({key for db in summit_dbs for key in [*db.user_keys, *db.out_keys]})
  return dict(zip(keys, ndb.get_multi(keys)))


def get_summit(ref):
  summit_db = model.Summit.get_by_id(ref)
  if not summit_db:
    flask.abort(404)
  return summit_db


@app.route('/summits/')
@readers_only
@word_first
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
    ahead=[row for row in rows if row['ahead']],
    rows=[row for row in reversed(rows) if not row['ahead']],  # the latest first
    chart=summits.chart(summit_dbs, [row['name'] for row in rows]),
    me=auth.current_user_db(),
    form=SummitTapForm(),
  )


@app.route('/summits/<ref>/')
@readers_only
@word_first
def summit_view(ref):
  summit_db = get_summit(ref)
  me = auth.current_user_db()
  summit_dbs = [] if summit_db.apart else all_summits()
  ids = [db.key.id() for db in summit_dbs]
  at = ids.index(ref) if ref in ids else 0
  # One can be held again and again: the others under the same name.
  other_dbs = [
    db for db in reversed(summit_dbs) if db.name == summit_db.name and db.key != summit_db.key
  ]
  users = users_of([summit_db] + other_dbs)
  numbers = summits.numbers(summit_dbs)
  row = show(summit_db, users, numbers)
  photo_dbs, today = photos_of(summit_db), slam_store.today()
  story = summits.story(summit_db, photo_dbs, today, row['days'])
  by_year = summits.by_year(summit_db)
  together = summits.together(summit_db, photo_dbs, today) if by_year else []
  if len({one['year'] for one in together} - {None}) < 2:
    together = []  # nothing to put side by side
  return flask.render_template(
    'summit.html',
    html_class='summit-apart' if summit_db.apart else 'summits-page',
    title=row['name'],
    og_image=flask.url_for('og_summit', ref=ref),
    row=row,
    photos=photo_dbs,
    story=story,
    photos_in={one['held']['day']: len(one['photos']) for one in story if one.get('held')},
    together=together,
    missing=summits.missing(summit_db, together, today) if together else [],
    spans=lambda years: i18n.listed(summits.spans(years)),
    years=summits.years_of(summit_db, today) if by_year else [],
    srcset=functools.partial(srcset, ref),
    # On a phone, and where there is more room.
    rows_of=[summits.in_a_row(len(row['people']), most) for most in (3, 5)],
    others=[show(db, users, numbers) for db in other_dbs],
    before=show(summit_dbs[at - 1]) if at > 0 else None,
    after=show(summit_dbs[at + 1]) if at + 1 < len(summit_dbs) else None,
    can_fix=may_fix(me, summit_db),
    me=me,
    was_there=me.key in summit_db.user_keys,
    absent=absent_from(summit_db, me) if may_fix(me, summit_db) else [],
    form=SummitTapForm(),
    out_names=util.names_of(row['out']),
    has_begun=summits.has_begun(summit_db, today),
    has_room=room_for(summit_db) > 0,
  )


###############################################################################
# The picture of a link to them, which opens for whoever opens the page
###############################################################################
@app.route('/summits/link.jpg')
@readers_only
def og_summits():
  """The map with where they have been."""
  summit_dbs, _ahead = split(all_summits())
  card = drawn(
    og_cards.summits_card,
    'Summits',
    'The Boys',
    'Από εκεί που έγινε το Poures Club, μέχρι σήμερα.',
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
# puts themselves in it, and whoever runs them anyone. And who comes to the next.
###############################################################################
def may_be_in(summit_db, user_dbs):
  """Whoever was put out may have been to an old one. To come to one that is ahead of us they
  have to be let in again first (summit_camp.py). One apart has nothing to do with that."""
  if summit_db.apart or not summits.is_ahead(summit_db, slam_store.today()):
    return user_dbs
  return [db for db in user_dbs if db.summits != summit_crew.OUT]


def absent_from(summit_db, me):
  """Who can still be added. Their own is the button everyone has."""
  there = set(summit_db.user_keys) | {me.key}
  return [db for db in may_be_in(summit_db, member_choices(None)) if db.key not in there]


@ndb.transactional()
def change_people(summit_key, add=(), remove=(), out=()):
  """Two may tap at the same moment. Returns who is new in it. out: not this time."""
  summit_db = summit_key.get()
  if not summit_db:
    return []
  new = [key for key in add if key not in summit_db.user_keys]
  user_keys = [key for key in summit_db.user_keys if key not in (*remove, *out)] + new
  out_keys = [key for key in summit_db.out_keys if key not in (*add, *remove, *out)] + list(out)
  if (user_keys, out_keys) != (summit_db.user_keys, summit_db.out_keys):
    summit_db.user_keys, summit_db.out_keys = user_keys, out_keys
    summit_db.put()
  return new


def tapped_people(me, summit_db):
  """The members a tap is about. Only whoever writes it speaks for the others."""
  if not SummitTapForm().validate_on_submit():
    flask.abort(400)
  user_ids = set(flask.request.values.getlist('user_id', type=int))
  if user_ids - {me.key.id()} and not may_fix(me, summit_db):
    flask.abort(403)
  return [ndb.Key(model.User, user_id) for user_id in user_ids]


@app.route('/summits/<ref>/coming/', methods=['POST'])
@readers_only
def summit_coming(ref):
  """Whether they come, for as long as it is ahead of us. Whoever writes it says so for
  somebody who told them (user_id). A no doesn't put anybody out."""
  summit_db, me = get_summit(ref), auth.current_user_db()
  keys = tapped_people(me, summit_db) or [me.key]
  user_dbs = [db for db in ndb.get_multi(keys) if db and can_open(db, summit_db)]
  comes = bool(flask.request.form.get('yes'))
  if summits.is_ahead(summit_db, slam_store.today()) and not summits.is_open(summit_db):
    for user_db in user_dbs:
      if not comes and not summit_db.apart and not user_db.summits:
        user_db.summits = summit_crew.IN
        user_db.put()
    change_people(summit_db.key, **{'add' if comes else 'out': [db.key for db in user_dbs]})
  return flask.redirect(util.get_next_url() or flask.url_for('summit_view', ref=ref))


@app.route('/summits/<ref>/people/', methods=['POST'])
@readers_only
def summit_people_add(ref):
  summit_db = get_summit(ref)
  me = auth.current_user_db()
  keys = tapped_people(me, summit_db)
  user_dbs = [db for db in people(ndb.get_multi(keys)) if db.active]
  user_dbs = may_be_in(summit_db, user_dbs)
  outside = [] if summit_db.apart else [db for db in user_dbs if not can_read(db)]
  new = change_people(summit_db.key, add=[db.key for db in user_dbs])
  summit_crew.welcome(outside)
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
  change_people(summit_db.key, remove=tapped_people(auth.current_user_db(), summit_db))
  return flask.redirect(flask.url_for('summit_view', ref=ref))


###############################################################################
# Writing one: whoever runs them, and the admins
###############################################################################
# As Google Maps gives it, by itself or in the address of a map.
SPOT = re.compile(r'(-?\d{1,2}\.\d+)[,\s]+(-?\d{1,3}\.\d+)')


class SummitTapForm(flask_wtf.FlaskForm):
  """Only for the CSRF token of the buttons that have no fields of their own. It
  outlasts a page left open on a phone: the usual hour doesn't."""

  class Meta:
    csrf_time_limit = 7 * 24 * 60 * 60  # seconds


def day_lines(text):
  return [line.strip() for line in (text or '').splitlines() if line.strip()]


def spot_of(text):
  """(45.6495, 13.7768), or None."""
  found = SPOT.search(text or '')
  lat, lon = map(float, found.groups()) if found else (99, 0)
  return (lat, lon) if abs(lat) <= 85 and abs(lon) <= 180 else None


class SummitForm(flask_wtf.FlaskForm):
  """Its name, its days and who was there. The rest is for the old ones, of which nobody
  remembers the days, and for the places that we don't know (summit_cities.py)."""

  name = wtforms.StringField(
    'Όνομα',
    [wtforms.validators.DataRequired('Γράψε το πρώτα.'), wtforms.validators.Length(max=60)],
    filters=[util.strip_filter],
  )
  starts = wtforms.DateField('Πρώτη μέρα', [wtforms.validators.Optional()])
  ends = wtforms.DateField('Τελευταία μέρα', [wtforms.validators.Optional()])
  month = wtforms.SelectField(
    'Ή ψηφίζουμε για τις μέρες', [wtforms.validators.Optional()], choices=[]
  )
  tagline = wtforms.StringField(
    'Σε μια γραμμή',
    [wtforms.validators.Optional(), wtforms.validators.Length(max=80)],
    filters=[util.strip_filter],
  )
  user_keys = wtforms.SelectMultipleField(
    'Ποιοι ήταν εκεί', choices=[], coerce=int, validate_choice=False
  )
  place = wtforms.StringField(
    'Μέρος',
    [wtforms.validators.Optional(), wtforms.validators.Length(max=100)],
    filters=[util.strip_filter],
  )
  country = wtforms.SelectField('Χώρα', [wtforms.validators.Optional()], choices=[])
  spot = wtforms.StringField(
    'Το σημείο στον χάρτη',
    [wtforms.validators.Optional()],
    description='Στο Google Maps κράτα πατημένο το σημείο και αντίγραψε ό,τι βγάλει.',
  )
  year = wtforms.IntegerField('Χρονιά', [wtforms.validators.Optional()])
  period = wtforms.SelectField('Μήνας ή εποχή', [wtforms.validators.Optional()], choices=[])
  year_end = wtforms.IntegerField('Ως ποια χρονιά', [wtforms.validators.Optional()])
  ongoing = wtforms.BooleanField('Γίνεται ακόμα')
  days = wtforms.TextAreaField(
    'Κάθε φορά που έγινε',
    [wtforms.validators.Optional()],
    description='Μία γραμμή για την καθεμία: ημερομηνία, χώρα αν θέλεις, και όνομα.',
  )
  apart = wtforms.BooleanField('Δεν είναι summit: το βλέπουν μόνο όσοι ήταν εκεί')

  def validate_ends(self, field):
    if not self.starts.data:
      raise wtforms.validators.ValidationError('Λείπει η πρώτη μέρα.')
    if field.data < self.starts.data:
      raise wtforms.validators.ValidationError('Τελειώνει πριν αρχίσει.')

  def validate_spot(self, field):
    if not spot_of(field.data):
      raise wtforms.validators.ValidationError('Το θέλω έτσι: 45.6495, 13.7768')

  def validate_year(self, field):
    if not 1980 <= field.data <= 2100:
      raise wtforms.validators.ValidationError('Αυτή η χρονιά δεν γίνεται.')

  def validate_year_end(self, field):
    if self.year.data and not self.year.data <= field.data <= 2100:
      raise wtforms.validators.ValidationError('Τελειώνει πριν αρχίσει.')

  def validate_days(self, field):
    try:
      summits.days(day_lines(field.data))
    except ValueError as error:
      raise wtforms.validators.ValidationError(
        _('Δεν βγάζω μέρα και όνομα: {line}', line=error)
      ) from None

  def validate(self, extra_validators=None):
    fine = super().validate(extra_validators)
    if self.month.data and self.starts.data:
      self.month.errors = ['Ή τις μέρες ή τον μήνα.']
      return False
    when = self.year.data or self.starts.data or self.month.data
    if not when and not self.year.errors:
      self.year.errors = ['Γράψε έστω τη χρονιά.']
      return False
    return fine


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
  """The address of a new summit: trieste-2027, then trieste-2027-2."""
  slug = '%s-%d' % (util.slugify(unidecode(name)) or 'summit', year)
  found, n = slug, 2
  while model.Summit.get_by_id(found):
    found, n = '%s-%d' % (slug, n), n + 1
  return found


# What the form and the summit call the same.
SAME = 'name', 'starts', 'ends', 'tagline', 'place', 'year_end', 'ongoing'


def form_data(summit_db):
  data = {field: getattr(summit_db, field) for field in SAME}
  data |= {field: getattr(summit_db, field) for field in ('country', 'year', 'period', 'apart')}
  data['spot'] = '%s, %s' % (summit_db.lat, summit_db.lon) if summit_db.lat is not None else ''
  data['days'] = '\n'.join(summit_db.days)
  data['month'] = summits.month_of(summit_db)
  data['user_keys'] = [key.id() for key in summit_db.user_keys]
  return data


def on_days(summit_db, starts, ends=None):
  """Without the last one, until the Sunday of that week."""
  summit_db.starts = starts
  summit_db.ends = ends or summit_cities.long_weekend(starts)[1]
  summit_db.year, summit_db.period = starts.year, str(starts.month)


def in_city(summit_db, city):
  """Its place on the map, for whatever nobody has filled in."""
  summit_db.country = summit_db.country or city.country
  if summit_db.lat is None:
    summit_db.lat, summit_db.lon = city.lat, city.lon


def months_to_vote(summit_db):
  """[('2030-02', 'Φεβρουάριος 2030')] of the next twelve that have a weekend left, and the one
  that they are voting for."""
  today = slam_store.today()
  ahead = [divmod(today.year * 12 + today.month - 1 + more, 12) for more in range(12)]
  months = ['%d-%02d' % (year, month + 1) for year, month in ahead]
  months = [month for month in months if summit_cities.weekends_in(month, today)]
  now = summits.month_of(summit_db) if summit_db else ''
  if now and now not in months:
    months.insert(0, now)
  return [(key, '%s %s' % (_(summits.MONTHS[int(key[5:]) - 1]), key[:4])) for key in months]


def put_to_vote(summit_db, month):
  """The weekends of this month, or none with ''. Saving the form again changes nothing."""
  if month == summits.month_of(summit_db):
    return
  if month:
    summits.to_vote(summit_db, summit_cities.weekends_in(month, slam_store.today()))
  elif not summit_db.starts:
    summit_db.weekends, summit_db.could = [], []


def write(summit_db, form, user_dbs):
  """Puts in it what the form says. user_dbs: whoever could be ticked."""
  month = form.month.data or ''
  put_to_vote(summit_db, month)
  for field in SAME:
    setattr(summit_db, field, form[field].data)
  if not month:
    summit_db.year = form.year.data or summit_db.year
    summit_db.period = form.period.data or ''
  if form.starts.data:
    on_days(summit_db, form.starts.data, form.ends.data)
  summit_db.days = day_lines(form.days.data)
  summit_db.country = form.country.data or ''
  summit_db.lat, summit_db.lon = spot_of(form.spot.data) or (None, None)
  city = summit_cities.named(summit_db.name)
  if city:
    in_city(summit_db, city)
  if form.apart:
    summit_db.apart = form.apart.data
  picked = [db for db in user_dbs if db.key.id() in form.user_keys.data]
  summit_db.user_keys = [db.key for db in may_be_in(summit_db, picked)]
  summit_db.out_keys = [key for key in summit_db.out_keys if key not in summit_db.user_keys]
  outside = [] if summit_db.apart else [db for db in picked if not can_read(db)]
  summit_db.put()
  summit_shirt_store.settle(summit_db)
  summit_crew.welcome(outside)


def summit_form(summit_db=None):
  me = auth.current_user_db()
  form = SummitForm(data=form_data(summit_db) if summit_db else None)
  if not me.admin:  # whoever runs them doesn't hear of those apart
    del form.apart
  user_dbs = member_choices(summit_db)
  form.country.choices = [('', '–')] + summits.COUNTRIES
  form.period.choices = [('', '–')] + [(key, _(name)) for key, name in summits.PERIODS]
  form.month.choices = [('', '–')] + months_to_vote(summit_db)
  form.user_keys.choices = [(db.key.id(), db.nickname or db.name) for db in user_dbs]
  if form.validate_on_submit():
    if not summit_db:
      year = form.starts.data.year if form.starts.data else form.year.data
      year = int(form.month.data[:4]) if form.month.data else year
      summit_db = model.Summit(id=new_id(form.name.data, year), user_key=me.key)
    write(summit_db, form, user_dbs)
    return flask.redirect(flask.url_for('summit_view', ref=summit_db.key.id()))
  return flask.render_template(
    'summit_form.html',
    html_class='summits-page',
    title=summit_db.name if summit_db else 'Summits',
    form=form,
    tap=SummitTapForm(),
    summit_db=summit_db,
    user_dbs=user_dbs,
    cities=summit_cities.CITIES,
    can_delete=bool(summit_db) and may_delete(me, summit_db),
  )


@app.route('/summits/new/', methods=['GET', 'POST'])
@writers_only
@word_first
def summit_new():
  return summit_form()


@app.route('/summits/<ref>/edit/', methods=['GET', 'POST'])
@writers_only
@word_first
def summit_edit(ref):
  return summit_form(get_summit(ref))


def may_delete(user_db, summit_db):
  """One with photos is for the admins: they go with it, for good."""
  return user_db.admin or (may_fix(user_db, summit_db) and not photos_of(summit_db))


@app.route('/summits/<ref>/delete/', methods=['POST'])
@writers_only
def summit_delete(ref):
  summit_db = get_summit(ref)
  if not SummitTapForm().validate_on_submit():
    flask.abort(400)
  if not may_delete(auth.current_user_db(), summit_db):
    flask.abort(403)
  for photo_db in photos_of(summit_db):
    drop_photo(photo_db)
  summit_shirt_store.drop(summit_db)
  summit_db.key.delete()
  flask.flash(_('{name}: διαγράφηκε.', name=summit_db.name), category='success')
  return flask.redirect(flask.url_for('summit_camp'))


@app.route('/admin/summits/')
@auth.admin_required
def admin_summit_list():
  """All of them, those apart too: nobody else has them in one list."""
  summit_dbs = all_summits(apart=True)
  return flask.render_template(
    'admin/admin_summits.html',
    html_class='admin-summits',
    title='Summits',
    back_url_for='admin',
    rows=[show(db, users_of([db])) for db in reversed(summit_dbs)],
    owner=summit_crew.holder(),
    seen_by=len(summit_crew.everybody([db for db in summit_dbs if not db.apart])),
  )


###############################################################################
# Photos
###############################################################################
def image_key(photo_id, size):
  return ndb.Key(model.SummitImage, '%d-%s' % (photo_id, size))


def drop_photo(photo_db):
  ndb.delete_multi([image_key(photo_db.key.id(), size) for size in SIZES] + [photo_db.key])


def save_photo(summit_db, images, **about):
  """images: what photo.full_and_thumb makes of it."""
  full, thumb, (width, height) = images
  photo_id = model.SummitPhoto.allocate_ids(size=1)[0]
  # The images first: a photo that is listed can always be shown.
  ndb.put_multi(
    [
      model.SummitImage(key=image_key(photo_id, 'full'), data=full),
      model.SummitImage(key=image_key(photo_id, 'thumb'), data=thumb),
    ]
  )
  photo_db = model.SummitPhoto(
    id=photo_id,
    summit=summit_db.key.id(),
    user_key=auth.current_user_key(),
    width=width,
    height=height,
    **about,
  )
  photo_db.put()
  return photo_db


def look_of(photo_db):
  if not photo_db.look:
    photo_db.look = photo.look(image_key(photo_db.key.id(), 'thumb').get().data)
    photo_db.put()
  return photo_db.look


def srcset(ref, photo_db):
  """Both sizes of it, for the browser to pick by how wide they are."""
  width, height = photo_db.width or photo.FULL, photo_db.height or photo.FULL
  narrow = round(width * min(1, photo.THUMB / max(width, height)))
  url = functools.partial(flask.url_for, 'summit_photo', ref=ref, photo_id=photo_db.key.id())
  return '%s %dw, %s %dw' % (url(size='thumb'), narrow, url(size='full'), width)


def room_for(summit_db):
  """How many more photos fit."""
  times = len(summit_db.days) or len(summits.years_of(summit_db, slam_store.today()))
  return MOST_PHOTOS * times - len(photos_of(summit_db))


class SummitPhotos(Place, name='summit'):
  def __init__(self, ref):
    super().__init__(ref)
    self.summit_db = model.Summit.get_by_id(ref) if ref else None

  def may_add(self):
    if not self.summit_db or not summits.has_begun(self.summit_db, slam_store.today()):
      return False
    return can_open(auth.current_user_db(), self.summit_db)

  def room(self):
    return min(AT_ONCE, room_for(self.summit_db))

  def keep(self, picked):
    """Its photo. One that is here already isn't added twice, whether it is from another tap,
    another day or somebody else who has it too."""
    photo_dbs = photos_of(self.summit_db)
    for photo_db in photo_dbs:
      if photo_db.google_id == picked.id:
        return photo_db
    if self.room() < 1:
      raise photo.PhotoError('no room')
    images = photo.full_and_thumb(picked.jpeg())
    look = photo.look(images[1])
    taken, taken_hour = picked.taken(self.summit_db.lon)
    photo_db = photo.copy_among(photo_dbs, look, taken, taken_hour, look_of)
    if not photo_db:
      about = {'taken': taken, 'taken_hour': taken_hour, 'look': look, 'google_id': picked.id}
      return save_photo(self.summit_db, images, **about)
    # The one of whoever took it knows when, and the one that came out of a chat doesn't.
    if taken_hour and not photo_db.taken_hour:
      date_again(self.summit_db, photo_db, taken=taken, taken_hour=True, year=None)
    return photo_db

  def add(self, picked):
    self.keep(picked)


class SummitCover(SummitPhotos, name='cover'):
  """The big one on top. Only whoever writes it picks it, as with the star on a photo."""

  def may_add(self):
    return super().may_add() and may_fix(auth.current_user_db(), self.summit_db)

  def room(self):
    return 1

  def add(self, picked):
    self.summit_db.cover = self.keep(picked).key.id()
    self.summit_db.put()


###############################################################################
# The photo of everybody from each year, side by side (summits.together)
###############################################################################
@ndb.transactional()
def choose(summit_key, photo_id, on=True, first=True):
  """Makes it the one of its year, or takes that back. Without `first` it is only the next one:
  that of its year stays. Two may tap at the same moment."""
  summit_db = summit_key.get()
  groups = [one for one in summit_db.groups if one != photo_id]
  if on:
    groups.insert(len(groups) if first else 0, photo_id)
  if groups != summit_db.groups:
    summit_db.groups = groups
    summit_db.put()


def year_with(summit_db, photo_db):
  """What there is of the year that it is of, or None when nobody knows that."""
  photo_dbs = [photo_db] + [db for db in photos_of(summit_db) if db.key != photo_db.key]
  years = summits.together(summit_db, photo_dbs, slam_store.today())
  return next((one for one in years if one['year'] and photo_db in one['photos']), None)


def put_in_row(summit_db, photo_db, first=False):
  """One that came to be of everybody. '' or, when its year has another one already, that it is
  only among the photos of that year. first: it takes the place of the other."""
  its = year_with(summit_db, photo_db)
  is_taken = bool(its) and its['chosen'] and its['photo'].key != photo_db.key and not first
  choose(summit_db.key, photo_db.key.id(), first=not is_taken)
  if not is_taken:
    return ''
  return _('Το {year} έχει ήδη ομαδική. Αυτή μπήκε στις φωτογραφίες του.', year=its['year'])


def date_again(summit_db, photo_db, first=False, **about):
  """Somebody knows when it was. (what put_in_row says, if one of everybody comes to another year
  with that, whether it was the one of its year until now)."""
  its = year_with(summit_db, photo_db)
  photo_db.populate(**about)
  photo_db.put()
  was_first = bool(its) and its['photo'].key == photo_db.key
  now, photo_id = year_with(summit_db, photo_db), photo_db.key.id()
  is_same = bool(its and now) and its['year'] == now['year']
  if is_same or photo_id not in summit_db.groups:
    return '', was_first
  summit_db.groups.remove(photo_id)  # there it is a new one
  return put_in_row(summit_db, photo_db, first), was_first


class SummitGroups(SummitPhotos, name='group'):
  """Those of everybody, from as many years as they have, all at once."""

  def may_add(self):
    return super().may_add() and summits.by_year(self.summit_db)

  def room(self):
    return len(summits.years_of(self.summit_db, slam_store.today()))

  def add(self, picked):
    text = put_in_row(self.summit_db, self.keep(picked))
    # The others that they picked may be of the same year.
    if text and ('years', text) not in flask.session.get('_flashes', []):
      flask.flash(text, category='years')


@app.route('/summits/<ref>/photos/<int:photo_id>/group/', methods=['POST'])
@readers_only
def summit_photo_group(ref, photo_id):
  """Makes one that is here already the one of its year. With `undo`, not any more."""
  summit_db, photo_db = get_summit(ref), get_photo(ref, photo_id)
  if not SummitTapForm().validate_on_submit():
    flask.abort(400)
  undo, its = bool(flask.request.args.get('undo')), year_with(summit_db, photo_db)
  choose(summit_db.key, photo_id, on=not undo)
  if its and not undo:
    text = _('Αυτή είναι η ομαδική του {year}.', year=its['year'])
    url = flask.url_for('summit_photo_group', ref=ref, photo_id=photo_id, undo=1)
    util.flash_undo(text, _('Αναίρεση'), url, category='years')
  return flask.redirect(flask.url_for('summit_view', ref=ref))


@app.route('/summits/<ref>/photos/<int:photo_id>/year/', methods=['POST'])
@readers_only
def summit_photo_year(ref, photo_id):
  """The year of one that doesn't say it, from whoever knows. Empty, nobody does. at: the part
  of the page that asked, which also says what came of it."""
  summit_db, photo_db = get_summit(ref), get_photo(ref, photo_id)
  year, today = flask.request.values.get('year', type=int), slam_store.today()
  years = summits.years_of(summit_db, today) if summits.by_year(summit_db) else []
  is_known = summits.by_camera(summit_db, photo_db, today)
  if not SummitTapForm().validate_on_submit() or is_known or year not in [None, *years]:
    flask.abort(400)
  before, first = photo_db.year, 'first' in flask.request.args
  text, was_first = date_again(summit_db, photo_db, first, year=year)
  if year:
    at = 'photos' if flask.request.values.get('at') == 'photos' else 'years'
    back = {'year': before or '', 'at': at, **({'first': 1} if was_first else {})}
    url = flask.url_for('summit_photo_year', ref=ref, photo_id=photo_id, **back)
    text = text or _('Μπήκε στο {year}.', year=year)
    util.flash_undo(text, _('Αναίρεση'), url, category=at)
  return flask.redirect(flask.url_for('summit_view', ref=ref))


def get_photo(ref, photo_id):
  photo_db = model.SummitPhoto.get_by_id(photo_id)
  if not photo_db or photo_db.summit != ref:
    flask.abort(404)
  return photo_db


@app.route('/summits/<ref>/photos/<int:photo_id>/cover/', methods=['POST'])
@writers_only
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
  choose(summit_db.key, photo_id, on=False)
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
