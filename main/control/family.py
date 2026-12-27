"""The family: /family/ (family.py). For everybody else none of these addresses
exists, the admins too: signed out they lead to the sign-in, whatever they are,
and signed in they are not found."""

from datetime import datetime
from datetime import timedelta
import functools

import flask
import flask_wtf
from google.appengine.ext import ndb
import wtforms

import auth
import avatars
import family
import family_clock
import kin
from i18n import gettext as _
import model
import og_cards
import panta_rhei
import photo
import slam_store
import summits
import util

from main import app
from main import once
from .google_photos import Place
from .og import brand
from .og import drawn
from .og import jpg


###############################################################################
# Who is looking
###############################################################################
def family_guest():
  """Whoever is signed in and only in the family, or None."""
  signed_in = flask.session.get(auth.FAMILY)
  if not signed_in or auth.is_logged_in():
    return None
  person_id, auth_id = signed_in
  person_db = model.FamilyPerson.get_by_id(person_id)
  # Taken out, or given another email since then: not in any more.
  if not person_db or person_db.gone or person_db.auth_id != auth_id:
    return None
  return family.Person(person_db)


def family_person():
  """Who the one looking is in the family, or None."""

  def find():
    if auth.is_logged_in():
      return family.of_member(family.everyone(), auth.current_user_db())
    return family_guest()

  return once('family_person', auth.current_user_id(), find)


def looked_after():
  """Whether the one looking is too young to change anything on the site."""
  person = family_person()
  return bool(person) and family.looked_after(person, slam_store.today())


app.jinja_env.globals.update(
  family_guest=family_guest, family_person=family_person, looked_after=looked_after
)

READS = {'GET', 'HEAD', 'OPTIONS'}
# What the site writes down by itself while they look around: nothing of theirs.
NOTES = {
  'club_tour_answer',
  'egg_found',
  'my_year_answer',
  'photo_tapped',
  'pwa_install_state',
}


@app.before_request
def only_looking():
  """Nothing on the site takes anything from those who are looked after, and the
  pages that are there to change something are closed to them. What leads to them
  is hidden too (family.css)."""
  rule = flask.request.url_rule
  # Most of the site doesn't have to ask who is looking.
  if not rule or rule.methods <= READS or rule.endpoint in NOTES or not looked_after():
    return None
  if flask.request.method not in READS:
    flask.abort(403)
  keeper = next(person for person in family.everyone() if person.is_keeper)
  flask.flash(_('Αυτό το κάνει για σένα ο {name}.', name=keeper.nickname), category='info')
  return back()


def family_only(f):
  @functools.wraps(f)
  def decorated_function(*args, **kwargs):
    if not family_person():
      if auth.is_logged_in():
        flask.abort(404)
      return flask.redirect(flask.url_for('signin', next=flask.url_for('family')))
    return f(*args, **kwargs)

  return decorated_function


def keeper_only(f):
  """Only one picks who is in it."""

  @functools.wraps(f)
  def decorated_function(*args, **kwargs):
    if not family_person().is_keeper:
      flask.abort(404)
    return f(*args, **kwargs)

  return family_only(decorated_function)


###############################################################################
# The forms
###############################################################################
def relations():
  return [('', '–')] + [(one.key, _(one.name)) for one in kin.RELATIONS]


def through(label, description=''):
  return wtforms.SelectField(
    label,
    [wtforms.validators.Optional()],
    coerce=lambda value: int(value) if value and value != 'None' else None,
    description=description,
  )


def kept_as(asked):
  return 'parent' if asked in ('child', 'nibling') else 'spouse'


class RelationForm(flask_wtf.FlaskForm):
  relation = wtforms.SelectField('Τι σου είναι', [wtforms.validators.DataRequired()])

  # Through whom they are family, a question for each of kin.ASKS. Only the one
  # of the relation shows (family.css). With it everyone sees them right.
  child_of = through('Γονιός', 'Αν είναι κάποιος από εδώ, εκτός από σένα.')
  nibling_of = through('Γονιός', 'Αν είναι κάποιος από εδώ, εκτός από σένα.')
  sister_husband_of = through('Με ποια είναι')
  brother_wife_of = through('Με ποιον είναι')

  def __init__(self, people, person=None, **kwargs):
    self.people, self.person = people, person
    super().__init__(obj=person and person.db, **kwargs)
    self.relation.choices = relations()
    for asked in kin.ASKS:
      # A couple is there once, as the one who was in the family first.
      one_of = [
        one
        for one in sorted(kin.can_be_through(asked, people), key=lambda one: one.nickname.lower())
        if not kin.married_to(one, people) and not (person and one.id == person.id)
      ]
      field = self.answer(asked)
      field.choices = [('', '–')] + [(one.id, one.nickname) for one in one_of]
      # Whose child is always worth asking, whose husband only with more sisters.
      field.shows = len(one_of) > (1 if kept_as(asked) == 'spouse' else 0)
      if person and not self.is_submitted() and kin.question(person.relation) == asked:
        known = kin.parent_of(person, people) or kin.married_to(person, people)
        field.data = known and known.id

  def answer(self, asked):
    return self[asked.replace('-', '_') + '_of']

  def asks(self):
    """[(the question, its field)], those there is something to ask."""
    return [(asked, self.answer(asked)) for asked in kin.ASKS if self.answer(asked).shows]

  def relate(self, person_db):
    relation = kin.BY_KEY[self.relation.data]
    asked = kin.question(relation)
    person_db.relation = relation.key
    person_db.parent = person_db.spouse = None
    if asked:
      setattr(person_db, kept_as(asked), self.answer(asked).data)


class LinkForm(flask_wtf.FlaskForm):
  """Somebody who is a member of the club already."""

  user_id = wtforms.SelectField('Ποιος', [wtforms.validators.DataRequired()])
  # The other form on the page has one too: an id of its own.
  relation = wtforms.SelectField(
    'Τι σου είναι', [wtforms.validators.DataRequired()], id='link-relation'
  )

  def __init__(self, **kwargs):
    super().__init__(**kwargs)
    self.relation.choices = relations()


class PersonForm(RelationForm):
  nickname = wtforms.StringField(
    'Παρατσούκλι',
    [wtforms.validators.DataRequired(), wtforms.validators.Length(max=30)],
    filters=[util.strip_filter],
    description='Γίνεται και το username.',
  )
  email = wtforms.StringField(
    'Email',
    [
      wtforms.validators.Optional(),
      wtforms.validators.Email(message='Αυτό δεν μοιάζει με email.'),
    ],
    filters=[util.email_filter],
    description='Του λογαριασμού Google με τον οποίο θα μπαίνει.',
  )
  birthday = wtforms.DateField('Γενέθλια', [wtforms.validators.Optional()])

  def validate_nickname(self, field):
    username = family.username_of(field.data)
    if not username:
      raise wtforms.validators.ValidationError('Θέλει τουλάχιστον ένα γράμμα.')
    if family.taken(self.people, username, but=self.person and self.person.id):
      raise wtforms.validators.ValidationError('Υπάρχει ήδη στην οικογένεια.')

  def validate_email(self, field):
    if field.data and family.email_taken(
      self.people, field.data, but=self.person and self.person.id
    ):
      raise wtforms.validators.ValidationError('Υπάρχει ήδη στην οικογένεια.')

  def validate_birthday(self, field):
    if field.data and not util.is_valid_birthday(field.data):
      raise wtforms.validators.ValidationError('Αυτή η ημερομηνία δεν γίνεται.')


class EditForm(PersonForm):
  """What somebody's own page or a small one's asks for, so not while adding them."""

  birth_time = wtforms.TimeField(
    'Ώρα γέννησης',
    [wtforms.validators.Optional()],
    description='Αλλιώς μετράμε από το μεσημέρι.',
  )
  phone = wtforms.StringField(
    'Κινητό (WhatsApp)',
    [
      wtforms.validators.Optional(),
      util.phone_validator('Αυτό δεν μοιάζει με τηλέφωνο.'),
    ],
    filters=[util.phone_filter],
    description='Τα ανίψια καλούν με ένα πάτημα.',
  )

  def __init__(self, people, person, **kwargs):
    super().__init__(people, person, **kwargs)
    lives = family.lives(people, person, datetime.utcnow())
    # Nobody has a button for the rest.
    if not any(person in uncles for uncles in family.uncles(people, lives).values()):
      del self.phone


class TapForm(flask_wtf.FlaskForm):
  """Only for the CSRF token. It outlasts a page left open for days."""

  class Meta:
    csrf_time_limit = 7 * 24 * 60 * 60  # seconds


def fill(person_db, form):
  form.relate(person_db)
  person_db.nickname = form.nickname.data
  person_db.username = family.username_of(form.nickname.data)
  person_db.birthday = form.birthday.data
  if 'birth_time' in form:
    person_db.birth_time = form.birth_time.data
  if 'phone' in form:
    person_db.phone = form.phone.data or ''
  if (form.email.data or '') != person_db.email:
    # Another account from now on: the old one is out at once.
    person_db.email = form.email.data or ''
    person_db.auth_id = ''
    person_db.google_photo = ''
    person_db.came = None


def save_new(people, person_db):
  """The first one makes the family: from here on it has its keeper."""
  family.settle(people)
  if not model.FamilyPerson.get_by_id(family.KEEPER):
    family.new_keeper(auth.current_user_db()).put()
  person_db.put()


def outsiders(people):
  """The members of the club who are not in it."""
  inside = {person.user_db.key for person in people if person.user_db}
  inside.add(auth.current_user_key())
  user_dbs = model.User.query(model.User.active == True).fetch()  # noqa: E712
  return sorted(
    (db for db in user_dbs if db.key not in inside), key=lambda db: (db.nickname or db.name).lower()
  )


def back():
  return flask.redirect(flask.url_for('family'))


def at_home():
  """(everybody, who of them is looking). Before anybody is added the keeper is in
  it alone."""
  people, me = family.everyone(), family_person()
  if not any(person.is_keeper for person in people):
    people.append(me)
  return people, next(person for person in people if person.id == me.id)


###############################################################################
# The page
###############################################################################
def private(template, **values):
  """A page that nothing on the way keeps a copy of."""
  response = flask.make_response(
    flask.render_template(template, html_class='family-page', panta_rhei=panta_rhei, **values)
  )
  response.headers['Cache-Control'] = 'private, no-store'
  return response


def page(form=None, link=None):
  people, me = at_home()
  if me.is_keeper:
    form = form or PersonForm(people, formdata=None)
    link = link or LinkForm(formdata=None)
    link.user_id.choices = [('', '–')] + [
      (str(db.key.id()), db.nickname or db.name) for db in outsiders(people)
    ]
  now = datetime.utcnow()
  lives = family.lives(people, me, now)
  return private(
    'family.html',
    title='Η οικογένεια',
    og_image=flask.url_for('og_family'),
    floors=family_clock.floors(family.generations(people), lives),
    timeline=family_clock.timeline(people, lives),
    lives=lives,
    uncles=family.uncles(people, lives),
    seen={person.id: kin.seen_by(me, person, people) for person in people},
    keeper=next(person for person in people if person.is_keeper),
    years=family.years(model.FamilyPhoto.query().fetch(), now),
    faces=[person for person in people if person.picture],
    in_a_row=summits.in_a_row,
    tap=TapForm(),
    me=me,
    today=slam_store.today(),
    form=form,
    link=link,
    address=flask.request.host + flask.url_for('family'),
  )


@app.route('/family/', endpoint='family')
@family_only
def family_view():
  return page()


@app.route('/family/link.jpg')
@family_only
def og_family():
  """The house with all of them in it. Nobody else gets it, as with the page."""
  people, _me = at_home()
  inside = avatars.many([one.user_db for one in people if one.user_db])
  outside = avatars.at([one.picture for one in people if not one.user_db and one.picture])
  face = lambda one: (
    inside.get(one.user_db.key.id()) if one.user_db else outside.get(one.picture),
    one.nickname,
  )
  floors = [
    (family_clock.LOOKS[row[0].relation.row], [face(one) for one in row])
    for row in family.generations(people)
  ]
  line = 'Μόνο όσοι είναι εδώ βλέπουν αυτή τη σελίδα.'
  response = jpg(
    drawn(og_cards.family_card, 'Η οικογένεια', line, floors, brand()), 0, private=True
  )
  response.headers['Cache-Control'] = 'private, no-store'
  return response


@app.route('/family/@<username>/')
@family_only
def family_life(username):
  """Somebody's whole life running, and what it has come to and is coming to."""
  now = datetime.utcnow()
  me = family_person()
  people = family.everyone()
  person = next((one for one in people if one.username == username), None)
  lives = family.lives([person], me, now) if person else {}
  life = person and lives.get(person.id)
  if not life:
    flask.abort(404)
  return private(
    'family_life.html',
    title=person.nickname,
    person=person,
    me=me,
    seen=kin.seen_by(me, person, people),
    keeper=next(one for one in people if one.is_keeper),
    life=life,
    look=life.toy.look if life.toy else family_clock.LOOKS[person.relation.row],
    clock=family_clock.clock([person], lives),
    uncles=family.uncles(people, lives).get(person.id, []),
    rows=panta_rhei.reading(life.start, now),
    coming=family_clock.picked(life.coming()),
    passed=family_clock.picked(life.passed()),
  )


@app.route('/family/', methods=['POST'], endpoint='family_add')
@keeper_only
def family_add():
  people = family.everyone()
  form = PersonForm(people)
  if not form.validate_on_submit():
    return page(form=form)
  person_db = model.FamilyPerson(nickname='', username='')
  fill(person_db, form)
  save_new(people, person_db)
  flask.flash(_('Στην οικογένεια: {name}.', name=person_db.nickname), category='success')
  return back()


@app.route('/family/link/', methods=['POST'])
@keeper_only
def family_link():
  people = family.everyone()
  form = LinkForm()
  user_dbs = {str(db.key.id()): db for db in outsiders(people)}
  form.user_id.choices = [(user_id, '') for user_id in user_dbs]
  if not form.validate_on_submit():
    return page(link=form)
  user_db = user_dbs[form.user_id.data]
  # Added by their email before: it is the same person.
  known = next((p.db for p in people if p.db.email and p.db.email == user_db.email), None)
  person_db = known or model.FamilyPerson()
  person_db.nickname = user_db.nickname or user_db.name
  person_db.username = user_db.username
  person_db.relation = form.relation.data
  person_db.user_key = user_db.key
  # For the day they are not in the club any more.
  person_db.email = user_db.email if user_db.email_locked else ''
  save_new(people, person_db)
  flask.flash(_('Στην οικογένεια: {name}.', name=person_db.nickname), category='success')
  return back()


def get_person(people, person_id):
  """One of those the keeper added. The keeper has no number."""
  for person in people:
    if person.id == person_id:
      return person
  flask.abort(404)


@app.route('/family/<int:person_id>/', methods=['GET', 'POST'])
@keeper_only
def family_edit(person_id):
  people = family.everyone()
  person = get_person(people, person_id)
  # The rest of a member is theirs, on their own profile.
  form = (RelationForm if person.user_db else EditForm)(people, person)
  if form.validate_on_submit():
    family.settle(people)
    if person.user_db:
      form.relate(person.db)
    else:
      fill(person.db, form)
    person.db.put()
    flask.flash(_('Αποθηκεύτηκε: {name}.', name=person.nickname), category='success')
    return back()
  return private('family_edit.html', title='Η οικογένεια', person=person, form=form)


@app.route('/family/<int:person_id>/remove/', methods=['POST'])
@keeper_only
def family_remove(person_id):
  """Out at once, on all their devices. One tap brings them back, until
  somebody else is taken out: then nothing is kept of them."""
  if not flask_wtf.FlaskForm().validate_on_submit():
    flask.abort(400)
  person = get_person(family.everyone(), person_id)
  ndb.delete_multi([db.key for db in model.FamilyPerson.query() if db.gone])
  person.db.gone = True
  person.db.put()
  util.flash_undo(
    _('Εκτός οικογένειας: {name}.', name=person.nickname),
    _('Αναίρεση'),
    flask.url_for('family_undo', person_id=person_id),
  )
  return back()


@app.route('/family/<int:person_id>/undo/', methods=['POST'])
@keeper_only
def family_undo(person_id):
  if not flask_wtf.FlaskForm().validate_on_submit():
    flask.abort(400)
  person_db = model.FamilyPerson.get_by_id(person_id)
  if person_db and person_db.gone:
    person_db.gone = False
    person_db.put()
  return back()


###############################################################################
# The photos: one stream, year by year
###############################################################################
SIZES = ('full', 'thumb')
FIRST_YEAR = 1850
AT_ONCE = 200  # Google's permission is for an hour, and each takes a few seconds
# What doesn't say when it was taken and is this new in Google Photos is an old print
# that was scanned the other day.
SCANNED = timedelta(days=30)


def image_key(photo_id, size):
  return ndb.Key(model.FamilyImage, '%d-%s' % (photo_id, size))


class FamilyPhotos(Place, name='family'):
  def may_add(self):
    person = family_person()
    return bool(person and person.is_keeper)

  def room(self):
    return AT_ONCE

  def add(self, picked):
    """One that is here already isn't added twice."""
    if model.FamilyPhoto.query(model.FamilyPhoto.google_id == picked.id).get(keys_only=True):
      return
    full, thumb, _size = photo.full_and_thumb(picked.jpeg())
    taken, taken_hour = picked.taken()
    if taken and not picked.says[0] and taken > datetime.now() - SCANNED:
      taken = None  # the keeper writes its year
    photo_id = model.FamilyPhoto.allocate_ids(size=1)[0]
    # The images first: a photo that is listed can always be shown.
    ndb.put_multi(
      [
        model.FamilyImage(key=image_key(photo_id, 'full'), data=full),
        model.FamilyImage(key=image_key(photo_id, 'thumb'), data=thumb),
      ]
    )
    model.FamilyPhoto(id=photo_id, taken=taken, taken_hour=taken_hour, google_id=picked.id).put()


@app.route('/family/photos/years/', methods=['POST'])
@keeper_only
def family_photo_years():
  """The years the keeper wrote, all in one go: old prints don't say, and a
  scan says the day it was scanned."""
  if not TapForm().validate_on_submit():
    flask.abort(400)
  changed = []
  for photo_db in model.FamilyPhoto.query():
    year = flask.request.form.get('year-%d' % photo_db.key.id(), type=int)
    if not year or not FIRST_YEAR <= year <= slam_store.today().year:
      continue
    if not photo_db.taken or photo_db.taken.year != year:
      photo_db.taken, photo_db.taken_hour = datetime(year, 1, 1), False
      photo_db.year_only = True
      changed.append(photo_db)
  ndb.put_multi(changed)
  return flask.redirect(flask.url_for('family') + '#photos')


@app.route('/family/photos/<int:photo_id>/delete/', methods=['POST'])
@keeper_only
def family_photo_delete(photo_id):
  photo_db = model.FamilyPhoto.get_by_id(photo_id)
  if not photo_db:
    flask.abort(404)
  if not TapForm().validate_on_submit():
    flask.abort(400)
  ndb.delete_multi([image_key(photo_id, size) for size in SIZES] + [photo_db.key])
  return '', 204


@app.route('/family/photos/<int:photo_id>/<size>.jpg')
def family_photo(photo_id, size):
  image_db = image_key(photo_id, size).get() if size in SIZES and family_person() else None
  if not image_db:
    flask.abort(404)
  response = flask.make_response(image_db.data)
  response.headers['Content-Type'] = 'image/jpeg'
  # Never kept by a shared cache.
  response.headers['Cache-Control'] = 'private, max-age=86400'
  return response
