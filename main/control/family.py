"""The family: /family/ (family.py). For everybody else none of these addresses
exists, the admins and the other families too: signed out they lead to the sign-in,
whatever they are, and signed in they are not found. Only an invitation opens before
that. The rooms of the small ones are in control/family_room.py, what rings on their phones
every morning is in control/family_morning.py, the box for their ideas is in
control/family_box.py, space is in control/family_space.py, the generations by name are in
control/family_cohorts.py, and the list of all the houses is in control/family_homes.py."""

from datetime import datetime
from datetime import timedelta
import functools
import itertools
from urllib.parse import quote

import flask
import flask_wtf
from google.appengine.ext import ndb
from markupsafe import Markup
import wtforms

import auth
import avatars
import clubs
import config
import family
import family_box
import family_card
import family_clock
import family_deep
import family_cohorts
import family_contacts
import family_crooked
import family_homes
import family_midnight
import family_missions
import family_notes
import family_patch
import family_phones
import family_room
import family_space
import family_tour
import family_years
import google_contacts
import i18n
from i18n import gettext as _
import kin
import model
import og_cards
import panta_rhei
import photo
import seasons
import slam_store
import summits
import util

from main import app
from main import once
from .contact_pick import Picker
from .contact_pick import Row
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


# flask.session[HOUSE]: the house that a member is in, when there is more than one for them:
# another family they are in too, or one they have a key to (family_homes.py).
HOUSE = 'family_house'


def family_person():
  """Who the one looking is in the family, or None. In a house of others, with a key, that is
  its keeper, and `guest` is who they are."""

  def find():
    if not auth.is_logged_in():
      return family_guest()
    home, people = flask.session.get(HOUSE), family.everywhere_of(auth.current_user_db())
    if home and people and not any(one.home == home for one in people):
      keeper = family_homes.keeper_of(home)
      guest = next((one for one in people if family_homes.has_key(one, keeper)), None)
      if guest:
        keeper.guest = guest
        return keeper
    return next((one for one in people if one.home == home), next(iter(people), None))

  return once('family_person', auth.current_user_id(), find)


def lives_in(home):
  """Who the one looking is in that house, or None. Its keeper is one of them before they have
  come in, too."""
  if auth.is_logged_in():
    people = family.everywhere_of(auth.current_user_db(), new=True)
  else:
    people = [one for one in [family_guest()] if one]
  return next((one for one in people if one.home == home), None)


def move_into(me):
  """From here on they are in that house of theirs. The first time its keeper has come in."""
  if family.is_new(me.db):
    keep(me.db, came=datetime.utcnow())
  flask.session[HOUSE] = me.home


def has_key(keeper):
  """Whether the one looking may go into the house of that keeper, who isn't them."""
  people = family.everywhere_of(auth.current_user_db()) if auth.is_logged_in() else []
  return any(family_homes.has_key(one, keeper) for one in people)


def other_houses(me):
  """The keepers of the houses that they can go to from this one: of the other families they
  are in, or back to their own."""
  if not auth.is_logged_in():
    return []
  homes = [one.home for one in family.everywhere_of(auth.current_user_db())]
  return [family_homes.keeper_of(home) for home in homes if home != me.home]


def looked_after():
  """Whether the one looking is too young to change anything on the site."""
  person = family_person()
  return bool(person) and family.looked_after(person, slam_store.today())


def own_page():
  """The address of their own page in the family, of whoever has one."""
  person = family_person()
  if not person or not person.birthday:
    return ''
  return flask.url_for('family_life', username=person.username)


def own_room():
  """The same, when it is a room to do up (family_room.py)."""
  person = family_person()
  return own_page() if person and family.has_room(person, slam_store.today()) else ''


app.jinja_env.globals.update(
  family_guest=family_guest,
  family_person=family_person,
  looked_after=looked_after,
  own_page=own_page,
  own_room=own_room,
)

READS = {'GET', 'HEAD', 'OPTIONS'}
# What the site writes down by itself while they look around: nothing of theirs.
NOTES = {
  'club_tour_answer',
  'egg_found',
  'family_tour_seen',
  'my_year_answer',
  'photo_tapped',
  'pwa_install_state',
}


def small_too(f):
  """For what is there to change something, and is theirs as well."""
  f.takes_small = True
  return f


@app.before_request
def only_looking():
  """Nothing on the site takes anything from those who are looked after, but in
  their room (small_too), and the pages that are there to change something are closed
  to them. What leads to them is hidden too (family.css)."""
  rule = flask.request.url_rule
  # Most of the site doesn't have to ask who is looking.
  if (
    not rule
    or rule.methods <= READS
    or rule.endpoint in NOTES
    or getattr(app.view_functions[rule.endpoint], 'takes_small', False)
    or not looked_after()
  ):
    return None
  if flask.request.method not in READS:
    flask.abort(403)
  person = family_person()
  # In place of a profile they have a room.
  if rule.endpoint == 'profile' and own_room():
    return flask.redirect(own_room())
  keeper = family.keeper(family.everyone(person.home))
  text = 'Αυτό το κάνει για σένα ο {name}.'
  if keeper.relation.sex == 'f':
    text = 'Αυτό το κάνει για σένα η {name}.'
  flask.flash(_(text, name=keeper.nickname), category='info')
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
  me = family_person()
  sex = me.relation.sex if me else None  # some in-laws have another name for a man, i18n.py
  return [('', '–')] + [(one.key, _(one.name, sex=sex)) for one in kin.RELATIONS]


def through(label, description=''):
  return wtforms.SelectField(
    label,
    [wtforms.validators.Optional()],
    coerce=lambda value: int(value) if value and value != 'None' else None,
    description=description,
  )


def kept_as(asked):
  return 'parent' if asked in ('child', 'nibling') else 'spouse'


def kept_in(asked):
  """The field of the forms that asks it."""
  return asked.replace('-', '_') + '_of'


class RelationForm(flask_wtf.FlaskForm):
  relation = wtforms.SelectField('Τι σου είναι', [wtforms.validators.DataRequired()])

  # Through whom they are family, a question for each of kin.ASKS. Only the one
  # of the relation shows (family.css). With it everyone sees them right.
  child_of = through('Γονιός', 'Αν είναι κάποιος από εδώ, εκτός από σένα.')
  nibling_of = through('Γονιός', 'Αν είναι κάποιος από εδώ, εκτός από σένα.')
  sister_husband_of = through('Με ποια είναι')
  brother_wife_of = through('Με ποιον είναι')

  adds_photos = wtforms.BooleanField(
    'Μπορεί να βάζει φωτογραφίες',
    description='Από το Google Photos. Αλλάζει και σβήνει μόνο όσες έβαλε.',
  )

  def __init__(self, people, person=None, **kwargs):
    self.people, self.person = people, person
    super().__init__(obj=person and person.db, **kwargs)
    # Not while adding them, and never for whoever changes nothing.
    if not person or family.looked_after(person, slam_store.today()):
      del self.adds_photos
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
      # Nobody has to say that the keeper's children are of whoever they are married to.
      if asked == 'child' and len(one_of) == 1 and not person and not self.is_submitted():
        field.data = one_of[0].id

  def answer(self, asked):
    return self[kept_in(asked)]

  def asks(self):
    """[(the question, its field)], those there is something to ask."""
    if not self.relation:
      return []
    return [(asked, self.answer(asked)) for asked in kin.ASKS if self.answer(asked).shows]

  def relate(self, person_db):
    if not self.relation:
      return
    relation = kin.BY_KEY[self.relation.data]
    asked = kin.question(relation)
    person_db.relation = relation.key
    person_db.parent = person_db.spouse = None
    if asked:
      setattr(person_db, kept_as(asked), self.answer(asked).data)


class LinkForm(flask_wtf.FlaskForm):
  """Somebody who is a member of the club already."""

  user_id = wtforms.SelectField('Ποιος', [wtforms.validators.DataRequired()])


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
    description='Ο λογαριασμός Google με τον οποίο θα μπει.',
  )
  birthday = wtforms.DateField('Γενέθλια', [wtforms.validators.Optional()])
  phone = wtforms.StringField(
    'Κινητό (WhatsApp)',
    [
      wtforms.validators.Optional(),
      util.phone_validator('Αυτό δεν μοιάζει με τηλέφωνο.'),
    ],
    filters=[util.phone_filter],
    description='Εκεί ανοίγει η πρόσκληση στο WhatsApp.',
  )

  # Nobody is asked for these here. They show once they come out of the contacts.
  @property
  def hides_email(self):
    return not (self.email.data or self.email.errors)

  @property
  def hides_phone(self):
    return not (self.phone.data or self.phone.errors)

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


class BirthdayForm(flask_wtf.FlaskForm):
  """Of whoever has none on their profile, for this house only. It changes nothing there."""

  birthday = wtforms.DateField('Γενέθλια', [wtforms.validators.Optional()])
  validate_birthday = PersonForm.validate_birthday


class MemberForm(RelationForm, BirthdayForm):
  """A member of the club, who has the rest on their profile."""

  def __init__(self, people, person, **kwargs):
    super().__init__(people, person, **kwargs)
    if person.keeps_birthday:
      del self.birthday


class EditForm(PersonForm):
  """What somebody's own page or a small one's asks for, so not while adding them. A
  parent has all of it, but for what the keeper says: who is who in the family."""

  birth_time = wtforms.TimeField(
    'Ώρα γέννησης',
    [wtforms.validators.Optional()],
    description='Αλλιώς μετράμε από το μεσημέρι.',
  )

  def __init__(self, people, person, me, **kwargs):
    super().__init__(people, person, **kwargs)
    if not me.is_keeper:
      for name in ('relation', 'adds_photos', *(kept_in(asked) for asked in kin.ASKS)):
        delattr(self, name)
    lives = family.lives(people, person, datetime.utcnow())
    # Nobody has a button for the rest. Out of the contacts they may have one too.
    self.is_called = any(person in uncles for uncles in family.uncles(people, lives).values())
    if self.is_called:
      self.phone.description = 'Τα ανίψια καλούν με ένα πάτημα.'
    elif not person.db.phone and not me.is_keeper:
      del self.phone
    if person.db.auth_id:
      self.email.description = (
        'Ο λογαριασμός Google με τον οποίο μπαίνει. Αν τον σβήσεις, θέλει νέα πρόσκληση.'
      )

  @property
  def hides_phone(self):
    return not self.is_called and super().hides_phone


class ContactPicker(Picker, name='family'):
  """One of them, for the form of whoever comes in or is in already. As many as they
  want at once are in control/family_contacts.py."""

  def __init__(self):
    members = google_contacts.Members(model.User.query())
    people, me = at_home()
    everybody, is_first = people + family.waiting(me.home), me.home == family.KEEPER
    self.known = family_contacts.Family(everybody, members, is_first=is_first)
    self.taken = {person.username for person in self.known.people}

  @staticmethod
  def may_pick():
    person = family_person()
    return bool(person and person.is_keeper and auth.is_logged_in())

  def row(self, contact):
    person = self.known.who(contact)
    if person:
      news = self.known.news(contact, person)
      if not news or person.db.at_door:
        return Row({}, person.nickname, person.id)
      url = flask.url_for('family_edit', person_id=person.id)
      return Row(news, person.nickname, person.id, url)
    user_db = self.known.member(contact)
    if user_db:  # they come in as the member they are, from the list under the form
      return Row({}, '@' + user_db.nickname)
    return Row(
      {
        'nickname': family_contacts.nickname_for(contact, self.taken),
        'relation': family_contacts.saved_as(contact.name)[0],
        **self.known.news(contact),
      }
    )


class LetterForm(flask_wtf.FlaskForm):
  """What the keeper writes in somebody's letter, and whether it goes."""

  line = wtforms.StringField(
    'Η γραμμή σου',
    [wtforms.validators.Length(max=140)],
    filters=[lambda text: ' '.join((text or '').split())],
  )
  sent = wtforms.BooleanField()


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
    # Another account from now on: the old one is out at once, and the invitation it
    # came in from opens nothing any more.
    if person_db.auth_id:
      person_db.invitation = (person_db.invitation or 0) + 1
      person_db.sent = None
    person_db.email = form.email.data or ''
    person_db.auth_id = ''
    person_db.user_key = None  # they were in the club once
    person_db.google_photo = ''
    person_db.came = None


def begin():
  """The first one makes the family: from here on it has its keeper."""
  me = family_person()
  if not model.FamilyPerson.get_by_id(me.id):
    me.db.put()


def outsiders(people):
  """The members of the club who are not in it."""
  inside = {person.db.user_key for person in people}
  inside.add(auth.current_user_key())
  user_dbs = [db for db in model.User.members() if db.key not in inside]
  return sorted(user_dbs, key=lambda db: (db.nickname or db.name).lower())


def back():
  return flask.redirect(flask.url_for('family'))


def at_home():
  """(everybody in the family of whoever is looking, which one of them that is). Before
  anybody is added the keeper is in it alone."""
  me = family_person()
  people = family.everyone(me.home)
  if not any(person.is_keeper for person in people):
    people.append(me)
  here = next(person for person in people if person.id == me.id)
  here.guest = me.guest
  return people, here


###############################################################################
# The page
###############################################################################
def private(template, html_class='', home=None, **values):
  """A page that nothing on the way keeps a copy of. With more than one house for them, it
  says on top in which they are (bit/house_bar.html). home: whose look it has, when that is
  not the house they are in (family_homes.LOOKS)."""
  me = family_person()
  if home is None:
    home = me.home if me else ''
  look = family_homes.look_of(home)
  response = flask.make_response(
    flask.render_template(
      template,
      html_class=' '.join(filter(None, ('family-page', look.class_name, html_class))),
      house_look=look,
      crooked=family_crooked if look.key == 'crooked' else None,
      panta_rhei=panta_rhei,
      cohorts=family_cohorts,
      in_house=family_homes.keeper_of(me.home) if me else None,
      other_houses=other_houses(me) if me else [],
      **values,
    )
  )
  response.headers['Cache-Control'] = 'private, no-store'
  return response


def named(people, username):
  return next((person for person in people if person.username == username), None)


def cards_of(me, people, today):
  """The ids of those whose card whoever is looking writes."""
  return {person.id for person in people if family.runs(me, person, people, today)}


FRESH = 3  # days that a new drawing, or an idea, is on top of the page for


# {a relation: what is next to it}, those that fill most of a new house.
PICKS = (
  ('daughter', '👧'),
  ('son', '👦'),
  ('husband', '👨'),
  ('wife', '👩'),
  ('mother', '👵'),
  ('father', '👴'),
  ('mother-in-law', '🧓'),
  ('father-in-law', '👨‍🦳'),
  ('sister', '👱‍♀️'),
  ('brother', '👱‍♂️'),
)


def picks_for(keeper):
  """PICKS without the one of the two that they don't have."""
  other = 'wife' if keeper.relation.sex == 'f' else 'husband'
  return [(key, icon) for key, icon in PICKS if key != other]


ADDED = 'family_added'  # in flask.session: whom the keeper has just put in
MOVES_IN = 7  # days that whoever has a new house is busy putting people in it


def page(form=None, link=None):
  people, me = at_home()
  waiting = family_contacts.waiting(me)[0] if me.is_keeper else []
  added = flask.session.pop(ADDED, None)
  if me.is_keeper:
    form = form or PersonForm(people, formdata=None)
    link = link or LinkForm(formdata=None)
    link.user_id.choices = [('', '–')] + [
      (str(db.key.id()), db.nickname or db.name) for db in outsiders(people + waiting)
    ]
  from .family_stage import bill  # all of it is made of what is in here

  now, today = datetime.utcnow(), slam_store.today()
  lives = family.lives(people, me, now)
  photo_dbs = model.FamilyPhoto.of(me.home)
  day_dbs = [db for db in model.FamilyDay.of(me.home) if not db.gone]
  generations = family.generations(people)
  fridge = family.fridge(people, today)
  santa = family_space.santa(now)
  keeper, keepers = family.keeper(people), family_homes.everyone()
  # Whoever is alone in a new house has people to put in it first.
  eve = family_midnight.eve(now) if len(people) > 1 else None
  cast = [*itertools.chain(*generations)]
  kids = [one for one in cast if family.has_room(one, today)]
  box = family_notes.box(me, people, now)
  ideas = family_notes.ideas(me, cast, now, has_box=bool(box))
  years = family_years.history(photo_dbs, people, now, day_dbs)
  bell = family_phones.bell(me, people, now)
  asks = bool(bell or (ideas and ideas.bell))
  mission = family_missions.mission(me, cast, now, bell=not asks)
  has_new = bool(ideas and ideas.last) and (today - ideas.day).days < FRESH
  return private(
    'family.html',
    'santa-page' if santa else '',
    title='Η οικογένεια',
    og_image=flask.url_for('og_family'),
    floors=family_clock.floors(generations, lives),
    timeline=family_clock.timeline(people, lives),
    lives=lives,
    uncles=family.uncles(people, lives),
    seen={person.id: kin.seen_by(me, person, people) for person in people},
    keeper=keeper,
    keys=family_homes.keys(keeper, keepers),
    heads=family_homes.heads(me, keepers) if me.is_keeper and not me.guest else [],
    keeps_the_list=family_homes.keeps_the_list(me.guest or me),
    moves_in=me.is_keeper and bool(me.db.came) and (now - me.db.came).days < MOVES_IN,
    added=next((person for person in people if person.id == added), None),
    birthday_form=BirthdayForm(formdata=None) if me.is_keeper and not me.birthday else None,
    picks=picks_for(me) if me.is_keeper and me.home != family.KEEPER else (),
    relation_name=lambda key: kin.BY_KEY[key].name,
    years=years,
    family_years=family_years,
    deep=family_deep,
    oldest=min((one.year for one in years if one.year), default=None),
    my_age=family_clock.age_on(me.birthday, today) if me.birthday else None,
    adds_photos=family.adds_photos(me, today),
    may_change={db.key.id() for db in photo_dbs if family.may_change(me, db, today)},
    cast=cast,
    new_year=seasons.new_year(today),
    santa=santa,
    eve=eve,
    bill=bill(me, people) if eve else None,
    kids=kids,
    # Who has a card to make for the new year, and whether it is in its envelope.
    missions=[
      (one, family_room.for_year(one.db.card) == eve.year)
      for one in kids
      if eve and family.is_theirs(me, one, people, today)
    ],
    bell=bell,
    mission=mission,
    mornings=family_phones.mornings(cast, photo_dbs, now) if me.is_keeper else None,
    box=box,
    ideas=ideas,
    wrote=family_notes.whose(ideas.last) if has_new else [],
    family_box=family_box,
    # Around the house: until Santa has come, and for as long as the small ones are after them.
    rockets=family_space.BY_KEY
    if santa or (mission and mission.patch == family_patch.SPACE)
    else {},
    in_a_row=summits.in_a_row,
    tap=TapForm(),
    me=me,
    look=family_clock.LOOKS[me.relation.row],
    rings=family.rings(me, me, people, today) and not me.guest,
    runs=cards_of(me, people, today),
    fridge=fridge,
    fresh=[one for one in fridge if one.person.id != me.id and (today - one.since).days < FRESH],
    blank=[one for one in kids if not one.drawing and family.is_theirs(me, one, people, today)],
    now=panta_rhei.to_local(now),
    today=today,
    form=form,
    link=link,
    waiting=waiting,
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
  members = {one.id: one.user_db for one in people if one.user_db}
  selfies = [ndb.Key(model.FamilyFace, one.id) for one in people if one.db.face]
  rest = {
    one.id: one.picture
    for one in people
    if one.picture and one.id not in members and not one.db.face
  }
  inside, outside = avatars.many([*members.values()]), avatars.at([*rest.values()])
  pictures = {
    **{db.key.id(): db.data for db in ndb.get_multi(selfies) if db},
    **{who: outside.get(url) for who, url in rest.items()},
    **{who: inside.get(user_db.key.id()) for who, user_db in members.items()},
  }
  face = lambda one: (pictures.get(one.id), one.nickname)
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


@app.route('/family/', methods=['POST'], endpoint='family_add')
@keeper_only
def family_add():
  people, me = at_home()
  form = PersonForm(people)
  if not form.validate_on_submit():
    return page(form=form)
  person_db = model.FamilyPerson(home=me.home, nickname='', username='')
  fill(person_db, form)
  family.settle(people)
  begin()
  person_db.put()
  family.give_children(person_db, people)
  # The page says so next to the form, where they are, for the next one.
  flask.session[ADDED] = person_db.key.id()
  return back()


@app.route('/family/birthday/', methods=['POST'])
@keeper_only
def family_birthday():
  """Of the keeper, who has no card to write on."""
  form = BirthdayForm()
  me = family_person()
  if form.validate_on_submit() and form.birthday.data and not me.keeps_birthday:
    begin()
    keep(me.db, birthday=form.birthday.data)
  elif form.birthday.errors:
    flask.flash(_('Αυτή η ημερομηνία δεν γίνεται.'), category='danger')
  return back()


@app.route('/family/link/', methods=['POST'])
@keeper_only
def family_link():
  """A member of the club. What they are is asked at the door
  (control/family_contacts.py), as of whoever comes out of the contacts."""
  people, me = at_home()
  people += family.waiting(me.home)
  form = LinkForm()
  user_dbs = {str(db.key.id()): db for db in outsiders(people)}
  form.user_id.choices = [(user_id, '') for user_id in user_dbs]
  if not form.validate_on_submit():
    return page(link=form)
  user_db = user_dbs[form.user_id.data]
  # Added by their email before: it is the same person.
  known = next((p.db for p in people if p.db.email and p.db.email == user_db.email), None)
  if known:
    known.user_key = user_db.key
    known.put()
    flask.flash(_('Στην οικογένεια: {name}.', name=user_db.nickname), category='success')
    return back()
  begin()
  taken = {person.username for person in people}
  family_contacts.from_member(user_db, me.home, taken).put()
  return flask.redirect(flask.url_for('family_door'))


def whose_card(person_id):
  """(everybody, who is looking, one of those the keeper added), when whoever is looking
  writes the card of that one (family.runs)."""
  people, me = at_home()
  person = next((one for one in people if one.id == person_id), None)
  if not person or not family.runs(me, person, people, slam_store.today()):
    flask.abort(404)
  return people, me, person


@app.route('/family/<int:person_id>/', methods=['GET', 'POST'])
@family_only
def family_edit(person_id):
  people, me, person = whose_card(person_id)
  # The rest of a member is theirs, on their own profile. For a parent that is all.
  if person.user_db and not me.is_keeper:
    flask.abort(404)
  form = MemberForm(people, person) if person.user_db else EditForm(people, person, me)
  was = person.db.relation
  if form.validate_on_submit():
    family.settle(people)
    if person.user_db:
      form.relate(person.db)
      if 'birthday' in form:
        person.db.birthday = form.birthday.data
    else:
      fill(person.db, form)
    if 'adds_photos' in form:
      person.db.adds_photos = form.adds_photos.data
    person.db.put()
    if person.db.relation != was:
      family.give_children(person.db, people)
    flask.flash(_('Αποθηκεύτηκε: {name}.', name=person.nickname), category='success')
    return back()
  return private(
    'family_edit.html',
    title='Η οικογένεια',
    person=person,
    missing=family_contacts.missing_from(person),
    form=form,
    me=me,
  )


@app.route('/family/<int:person_id>/remove/', methods=['POST'])
@keeper_only
def family_remove(person_id):
  """Out at once, on all their devices. One tap brings them back, until
  somebody else is taken out: then nothing is kept of them."""
  if not flask_wtf.FlaskForm().validate_on_submit():
    flask.abort(400)
  _people, me, person = whose_card(person_id)
  for person_db in model.FamilyPerson.of(me.home):
    if person_db.gone:
      theirs = [
        key
        for kind in (model.FamilyDrawing, model.FamilyNote, model.FamilyStitch)
        for key in kind.query(kind.person == person_db.key.id()).fetch(keys_only=True)
      ]
      phones = model.FamilyDevice.query(model.FamilyDevice.person == person_db.key)
      face = ndb.Key(model.FamilyFace, person_db.key.id())
      ndb.delete_multi([*theirs, *phones.fetch(keys_only=True), face, person_db.key])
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
  if person_db and person_db.gone and person_db.home == family_person().home:
    person_db.gone = False
    person_db.put()
  return back()


###############################################################################
# The invitations (family.py): the keeper sends them, by hand, and the parents those of
# their own kids
###############################################################################
def invitation_url(person):
  return flask.url_for('family_invitation', token=family.invitation(person.db), _external=True)


def ways(person, receivers):
  """How somebody's invitation goes to these: in WhatsApp, which asks for the chat when none
  of them has a number, or as a link for anywhere else (site/family-letter.ts). Never in a
  mail (Lipis, 2026-12-30)."""
  link, text = invitation_url(person), '%s 💌' % person.nickname
  chat = next((one.chat_url for one in receivers if one.chat_url), 'https://wa.me/')
  return {
    'link': link,
    'text': text,
    'chat': '%s?text=%s' % (chat, quote('%s %s' % (text, link))),
  }


def letter_of(person, people, sender=None):
  """What the letter in somebody's envelope is made of (macro/family.html). It is from
  whoever writes it now, or has sent it."""
  life = family.life_of(person)
  toy = life and life.toy
  wrote = (one for one in people if one.id == person.db.sender)
  opener = None
  if person.is_keeper:  # a house of their own
    sender, opener = sender or family_homes.sender_of(person), family_homes.opener()
  return {
    'person': person,
    'sender': sender or next(wrote, None) or family.keeper(people),
    'opener': opener,  # who else has a key to it
    'toy': toy,
    'look': toy.look if toy else family_clock.LOOKS[person.relation.row],
    'in_a_row': summits.in_a_row,
  }


@ndb.transactional()
def keep(person_db, **values):
  """What saves itself while they are at it, so two of these can meet."""
  person_db = person_db.key.get(use_cache=False)
  person_db.populate(**values)
  person_db.put()


@app.route('/family/<int:person_id>/letter/', methods=['GET', 'POST'])
@family_only
def family_letter(person_id):
  """Somebody's letter as they will read it, with room for a line of whoever sends it from
  here, and goes on to the next one."""
  people, me, person = whose_card(person_id)
  today = slam_store.today()
  if flask.request.method == 'POST':
    # It is from the keeper, whoever else has a key.
    if me.guest:
      flask.abort(404)
    form = LetterForm()
    if not form.validate_on_submit():
      flask.abort(400)
    values = {'line': form.line.data, 'sender': None if me.is_keeper else me.id}
    if form.sent.data:
      values['sent'] = datetime.utcnow()
    keep(person.db, **values)
    return '', 204
  runs = cards_of(me, people, today)
  letters = [one for one in family.letters(people, today) if one.id in runs]
  if not any(one.id == person.id for one in letters):
    return back()
  # The next one to send, after the last again from the top. The small ones wait.
  at = next(n for n, one in enumerate(letters) if one.id == person.id)
  left = [one for one in letters[at + 1 :] + letters[:at] if not one.db.sent]
  small = {one.id for one in letters if family.younger(one, family_clock.GROWN, today)}
  receivers = family.goes_to(person, me, people, today)
  return private(
    'family_letter.html',
    'letter-page',
    title='Πρόσκληση',
    letters=letters,
    small=small,
    next_one=min(left, key=lambda one: one.id in small, default=None),
    receivers=receivers,
    ways=ways(person, receivers),
    invitation_url=invitation_url(person),
    form=LetterForm(obj=person.db),
    me=me,
    **letter_of(person, people, me),
  )


def invited(token):
  """(everybody in their family, whose invitation it is). Of one that opens nothing it is
  nobody's."""
  person_db = family.invited(family.everywhere(), token)
  people = family.everyone(person_db.home) if person_db else []
  return people, next((one for one in people if one.db.key == person_db.key), None)


@app.route('/family/invitation/<token>/')
def family_invitation(token):
  """Somebody's envelope. It says their nickname and who it is from, and nothing
  about anybody else in the family: it opens before the sign-in."""
  people, person = invited(token)
  if not person:
    return back()
  me, today = lives_in(person.home), slam_store.today()
  # Signed in from this very letter: on inside, as those who are only in the family.
  if flask.session.pop(auth.LETTER, None) == token and me and me.id == person.id:
    move_into(me)
    return back() if me.is_keeper else flask.redirect(flask.url_for('family_tour'))
  here = family_person()
  if not me and here and here.home == person.home:
    me = here  # with a key, as its keeper
  with_key = person.is_keeper and has_key(person)
  # Somebody else's, and they are in the club with another account.
  if not me and not with_key and auth.is_logged_in() and not family.unopened(person.db):
    flask.abort(404)
  small = family.younger(person, family_clock.GROWN, today)
  if person.is_keeper:
    if here and here.id == person.id and not here.guest and person.db.came:
      return back()
    opens = None  # the door of a new house is another one: moves_in
  elif me and me.id == person.id:
    if person.db.came:
      return back()
    opens = flask.url_for('family_tour')  # a member of the club, signed in already
  elif me and (me.is_keeper or small):
    # They open it with a child, or the keeper sees what goes out.
    opens = flask.url_for('family_tour_of', username=person.username)
    if family.rings(me, person, people, today) and not person.db.face:
      opens = family.BELL % (person.username, 'tour')
  elif me and not family.younger(me, family_clock.GROWN, today):
    return back()
  else:
    opens = None  # a grown-up may open theirs where a child is signed in
  service = 'google' if config.CONFIG_DB.has_google else 'gae'
  # What its link says in a chat is in the language of whoever it is for.
  account = person.user_db
  with i18n.speaking(account.lang if account else i18n.DEFAULT):
    share_title = _('{name}, έχεις πρόσκληση', name=person.called)
    description = _('Είναι μόνο για σένα. Πάτα για να την ανοίξεις.')
  return private(
    'family_invitation.html',
    'invitation-page',
    home=person.home,
    title='Πρόσκληση',
    share_title=share_title,
    description=description,
    og_image=flask.url_for('family_invitation_card', token=token),
    helped=family.younger(person, family.ALONE, today),
    opens=opens,
    # The house is theirs, or whoever has a key to it sees what goes out.
    moves_in=person.home if person.is_keeper and (me or with_key) else '',
    signin_url=flask.url_for('signin_%s' % service, next=flask.request.path, remember='true'),
    **letter_of(person, people),
  )


@app.route('/family/invitation/<token>/card.jpg')
def family_invitation_card(token):
  """The picture its link shows in a chat."""
  _people, person = invited(token)
  if not person:
    flask.abort(404)
  look = family_homes.look_of(person.home)
  response = flask.make_response(family_card.draw(person.nickname, look.key))
  response.headers['Content-Type'] = 'image/jpeg'
  response.headers['Cache-Control'] = 'private, max-age=3600'
  return response


###############################################################################
# The tour (family_tour.py)
###############################################################################
POLAROIDS = 5


def tour_of(person, people, me):
  """Theirs, with everybody in the family as they see them."""
  now, today = datetime.utcnow(), slam_store.today()
  # Of the hours and the days of the others only what whoever is looking may see.
  lives = family.lives(people, me, now)
  life = lives.get(person.id)
  uncles = family.uncles(people, lives)
  callers = [one for one in people if person in uncles.get(one.id, []) and person.call_url]
  mine = [one for one in uncles.get(person.id, []) if one.call_url]
  roles = {}
  for one in people:
    name = kin.seen_by(one, person, people)
    if name:
      roles.setdefault(name, []).append(one)
  timeline = [row for _year, rows in family_clock.timeline(people, lives) for row in rows]
  floors = family_clock.floors(family.generations(people), lives)
  toys = [one for floor in floors for one in floor.small]
  photos = [
    (year, photo_dbs[0])
    for year, photo_dbs in family_years.by_year(model.FamilyPhoto.of(me.home), now)
    if year
  ]
  there = {
    # With a selfie they have been at the bell, and it has let them in (family_bell.py).
    'hello': not person.db.face,
    'house': len(floors) > 1,
    'roles': len(roles) > 1,
    'clock': bool(life),
    'next': len(timeline) > 1,
    'called': bool(callers or mine),
    'toys': bool(toys),
    'room': bool(toys),
    'photos': len(photos) > 1,
    # Whoever is in a club knows.
    'else': not (person.user_db and person.user_db.clubs),
    'end': True,
  }
  keeper = family.keeper(people)
  # A few of them, from the oldest to the latest.
  step = max(len(photos) / POLAROIDS, 1)
  photos = [photos[int(n * step)] for n in range(min(len(photos), POLAROIDS))][::-1]
  return private(
    'family_tour.html',
    'tour-page',
    title='Ξενάγηση στο σπίτι',
    og_image=flask.url_for('og_family'),
    slides=family_tour.slides(
      {art for art, is_there in there.items() if is_there},
      small=bool(life and life.toy),
      adds=not person.is_keeper and family.adds_photos(person, today),
      parent=not person.is_keeper
      and any(family.runs(person, one.person, people, today) for one in toys),
    ),
    words={
      'name': person.called,
      # Of the club next door, whoever's house this is.
      'keeper': (family_homes.opener() or keeper).nickname,
      'founded': config.FOUNDED_YEAR,
    },
    person=person,
    me=me,
    keeper=keeper,
    people=people,
    others=[one for one in people if one.id != person.id],
    floors=floors,
    lives=lives,
    look=life.toy.look if life and life.toy else family_clock.LOOKS[person.relation.row],
    life=life,
    clock=family_clock.clock([person], lives),
    roles=list(roles.items()),
    timeline=timeline[:4],
    callers=callers,
    uncles=mine,
    toys=toys,
    all_toys=family_clock.TOYS,
    fridge=family.fridge(people, today),
    sample=Markup(family_room.svg(family_room.SAMPLE, plays=True)),
    crayons=family_room.CRAYONS,
    photos=photos,
    all_clubs=clubs.CLUBS,
    in_a_row=summits.in_a_row,
    today=today,
    # Seen once it is theirs and they have started it.
    seen_url=flask.url_for('family_tour_seen') if person.id == me.id else '',
  )


@app.route('/family/tour/', endpoint='family_tour')
@family_only
def family_tour_view():
  people, me = at_home()
  return tour_of(me, people, me)


@app.route('/family/@<username>/tour/')
@family_only
def family_tour_of(username):
  """That of a small one, for whoever is next to them, and everybody's for the
  keeper, who sends them there."""
  people, me = at_home()
  person = named(people, username)
  if not person or not (
    me.is_keeper or family.younger(person, family_clock.GROWN, slam_store.today())
  ):
    flask.abort(404)
  return tour_of(person, people, me)


@app.route('/family/tour/seen/', methods=['POST'])
@family_only
def family_tour_seen():
  """A member of the club was signed in before they came here, so this is how they
  come in. Everybody else has when they signed in."""
  person_db = family_person().db
  if not person_db.came and not family_person().is_keeper:
    person_db.came = datetime.utcnow()
    person_db.put()
  return '', 204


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


def is_here(home, look, taken, taken_hour):
  """Whether a photo of that day is a copy of this one: two of them may have it, and
  for Google the two are not the same."""
  when = model.FamilyPhoto.taken
  if taken:
    day = datetime(taken.year, taken.month, taken.day)
    photo_dbs = model.FamilyPhoto.of(home, when >= day, when < day + timedelta(days=1))
  else:
    photo_dbs = model.FamilyPhoto.of(home, when == None)  # noqa: E711
  for photo_db in photo_dbs:
    # Two that say the second they were taken are one only if it is the same.
    if taken_hour and photo_db.taken_hour and photo_db.taken != taken:
      continue
    # The first ones came in without it.
    its_look = photo_db.look or photo.look(image_key(photo_db.key.id(), 'thumb').get().data)
    if photo.alike(look, its_look):
      return True
  return False


class FamilyPhotos(Place, name='family'):
  guests = True

  def may_add(self):
    person = family_person()
    return bool(person) and family.adds_photos(person, slam_store.today())

  def room(self):
    return AT_ONCE

  def add(self, picked):
    """One that is here already isn't added twice."""
    person = family_person()
    if model.FamilyPhoto.of(person.home, model.FamilyPhoto.google_id == picked.id):
      return
    full, thumb, _size = photo.full_and_thumb(picked.jpeg())
    taken, taken_hour = picked.taken()
    if taken and not picked.says[0] and taken > datetime.now() - SCANNED:
      taken = None  # they write its year
    look = photo.look(thumb)
    if is_here(person.home, look, taken, taken_hour):
      return
    photo_id = model.FamilyPhoto.allocate_ids(size=1)[0]
    # The images first: a photo that is listed can always be shown.
    ndb.put_multi(
      [
        model.FamilyImage(key=image_key(photo_id, 'full'), data=full),
        model.FamilyImage(key=image_key(photo_id, 'thumb'), data=thumb),
      ]
    )
    model.FamilyPhoto(
      id=photo_id,
      home=person.home,
      taken=taken,
      taken_hour=taken_hour,
      google_id=picked.id,
      by=None if person.is_keeper else person.id,
      look=look,
    ).put()


@app.route('/family/photos/years/', methods=['POST'])
@family_only
def family_photo_years():
  """The years they wrote, all in one go: old prints don't say, and a scan says the
  day it was scanned."""
  me, today = family_person(), slam_store.today()
  if not family.adds_photos(me, today):
    flask.abort(404)
  if not TapForm().validate_on_submit():
    flask.abort(400)
  changed = []
  for photo_db in model.FamilyPhoto.of(me.home):
    year = flask.request.form.get('year-%d' % photo_db.key.id(), type=int)
    if not year or not FIRST_YEAR <= year <= today.year:
      continue
    if not family.may_change(me, photo_db, today):
      continue
    if not photo_db.taken or photo_db.taken.year != year:
      photo_db.taken, photo_db.taken_hour = datetime(year, 1, 1), False
      photo_db.year_only = True
      changed.append(photo_db)
  ndb.put_multi(changed)
  return flask.redirect(flask.url_for('family') + '#photos')


@app.route('/family/photos/<int:photo_id>/delete/', methods=['POST'])
@family_only
def family_photo_delete(photo_id):
  photo_db = model.FamilyPhoto.get_by_id(photo_id)
  if not photo_db or not family.may_change(family_person(), photo_db, slam_store.today()):
    flask.abort(404)
  if not TapForm().validate_on_submit():
    flask.abort(400)
  ndb.delete_multi([image_key(photo_id, size) for size in SIZES] + [photo_db.key])
  return '', 204


@app.route('/family/photos/<int:photo_id>/<size>.jpg')
def family_photo(photo_id, size):
  me = family_person()
  photo_db = model.FamilyPhoto.get_by_id(photo_id) if me and size in SIZES else None
  if not photo_db or photo_db.home != me.home:
    flask.abort(404)
  image_db = image_key(photo_id, size).get()
  if not image_db:
    flask.abort(404)
  response = flask.make_response(image_db.data)
  response.headers['Content-Type'] = 'image/jpeg'
  # Never kept by a shared cache.
  response.headers['Cache-Control'] = 'private, max-age=86400'
  return response
