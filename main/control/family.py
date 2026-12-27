"""The family: /family/ (family.py). For everybody else none of these addresses
exists, the admins too: signed out they lead to the sign-in, whatever they are,
and signed in they are not found. Only an invitation opens before that."""

from datetime import datetime
from datetime import timedelta
import functools
from urllib.parse import quote

import flask
import flask_wtf
from google.appengine.ext import ndb
import wtforms

import auth
import avatars
import clubs
import config
import family
import family_card
import family_clock
import family_tour
import family_years
import i18n
from i18n import gettext as _
import kin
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
  'family_tour_seen',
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
  keeper = family.keeper(family.everyone())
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
    description='Εκεί πάει η πρόσκληση.',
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
    if person.db.auth_id:
      self.email.description = (
        'Ο λογαριασμός Google με τον οποίο μπαίνει. Αν τον σβήσεις, θέλει νέα πρόσκληση.'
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
def private(template, html_class='', **values):
  """A page that nothing on the way keeps a copy of."""
  html_class = ('family-page ' + html_class).strip()
  response = flask.make_response(
    flask.render_template(template, html_class=html_class, panta_rhei=panta_rhei, **values)
  )
  response.headers['Cache-Control'] = 'private, no-store'
  return response


def named(people, username):
  return next((person for person in people if person.username == username), None)


def page(form=None, link=None):
  people, me = at_home()
  if me.is_keeper:
    form = form or PersonForm(people, formdata=None)
    link = link or LinkForm(formdata=None)
    link.user_id.choices = [('', '–')] + [
      (str(db.key.id()), db.nickname or db.name) for db in outsiders(people)
    ]
  now, today = datetime.utcnow(), slam_store.today()
  lives = family.lives(people, me, now)
  photo_dbs = model.FamilyPhoto.query().fetch()
  return private(
    'family.html',
    title='Η οικογένεια',
    og_image=flask.url_for('og_family'),
    floors=family_clock.floors(family.generations(people), lives),
    timeline=family_clock.timeline(people, lives),
    lives=lives,
    uncles=family.uncles(people, lives),
    seen={person.id: kin.seen_by(me, person, people) for person in people},
    keeper=family.keeper(people),
    years=family_years.history(photo_dbs, people, now),
    adds_photos=family.adds_photos(me, today),
    may_change={db.key.id() for db in photo_dbs if family.may_change(me, db, today)},
    faces=[person for person in people if person.picture],
    in_a_row=summits.in_a_row,
    tap=TapForm(),
    me=me,
    today=today,
    form=form,
    link=link,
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
  people, me = at_home()
  person = named(people, username)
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
    keeper=family.keeper(people),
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
    if 'adds_photos' in form:
      person.db.adds_photos = form.adds_photos.data
    person.db.put()
    flask.flash(_('Αποθηκεύτηκε: {name}.', name=person.nickname), category='success')
    return back()
  return private(
    'family_edit.html',
    title='Η οικογένεια',
    person=person,
    form=form,
  )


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
# The invitations (family.py): the keeper sends them, by hand
###############################################################################
def invitation_url(person):
  return flask.url_for('family_invitation', token=family.invitation(person.db), _external=True)


def ways(person, receivers):
  """The addresses that take somebody's invitation to these, with its link written
  in the message. The site sends no mail: that of the keeper opens, and on a
  computer Gmail, for whoever has it (site/family-letter.ts). Without an address the
  mail asks who it is for, and without a number WhatsApp does."""
  link = invitation_url(person)
  # In the language of whoever reads it, and not in that of the keeper.
  account = receivers[0].user_db
  with i18n.speaking(account.lang if account else i18n.DEFAULT):
    subject = quote('%s 💌' % _('{name}, έχεις πρόσκληση', name=person.called))
    # One paragraph: some phones make a mess of the lines of a mail.
    body = quote('%s %s' % (_('Είναι μόνο για σένα. Πάτα για να την ανοίξεις.'), link))
  to = ','.join(quote(one.email, safe='@') for one in receivers if one.email)
  mine = auth.current_user_db().email or ''
  gmail = 'https://mail.google.com/mail/u/%s/?tf=cm&to=%s&su=%s&body=%s'
  chat = next((one.chat_url for one in receivers if one.chat_url), 'https://wa.me/')
  return {
    'mail': 'mailto:%s?subject=%s&body=%s' % (to, subject, body),
    'gmail': gmail % (quote(mine, safe='@'), to, subject, body)
    if mine.endswith('@gmail.com')
    else '',
    'chat': '%s?text=%s' % (chat, quote('%s 💌 %s' % (person.nickname, link))),
  }


def letter_of(person, people):
  """What the letter in somebody's envelope is made of (macro/family.html)."""
  life = family.lives([person], person, datetime.utcnow()).get(person.id)
  toy = life and life.toy
  return {
    'person': person,
    'keeper': family.keeper(people),
    'toy': toy,
    'look': toy.look if toy else family_clock.LOOKS[person.relation.row],
    'in_a_row': summits.in_a_row,
  }


@ndb.transactional()
def keep_letter(person_db, line, sent):
  """What is written is kept while they write, so two of these can meet."""
  person_db = person_db.key.get(use_cache=False)
  person_db.line = line
  if sent:
    person_db.sent = datetime.utcnow()
  person_db.put()


@app.route('/family/<int:person_id>/letter/', methods=['GET', 'POST'])
@keeper_only
def family_letter(person_id):
  """Somebody's letter as they will read it, with room for the line of the keeper,
  who sends it from here and goes on to the next one."""
  people, today = family.everyone(), slam_store.today()
  person = get_person(people, person_id)
  if flask.request.method == 'POST':
    form = LetterForm()
    if not form.validate_on_submit():
      flask.abort(400)
    keep_letter(person.db, form.line.data, form.sent.data)
    return '', 204
  letters = family.letters(people, today)
  if not any(one.id == person.id for one in letters):
    return back()
  # The next one to send, after the last again from the top. The small ones wait.
  at = next(n for n, one in enumerate(letters) if one.id == person.id)
  left = [one for one in letters[at + 1 :] + letters[:at] if not one.db.sent]
  small = {one.id for one in letters if family.younger(one, family_clock.GROWN, today)}
  receivers = family.goes_to(person, people, today)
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
    **letter_of(person, people),
  )


def invited(token):
  """(everybody, whose invitation it is or None)."""
  people = family.everyone()
  person_db = family.invited([person.db for person in people], token)
  return people, next((person for person in people if person.db is person_db), None)


@app.route('/family/invitation/<token>/')
def family_invitation(token):
  """Somebody's envelope. It says their nickname and who it is from, and nothing
  about anybody else in the family: it opens before the sign-in."""
  people, person = invited(token)
  if not person:
    return back()
  me, today = family_person(), slam_store.today()
  # Somebody else's, and they are in the club with another account.
  if not me and auth.is_logged_in() and not family.unopened(person.db):
    flask.abort(404)
  small = family.younger(person, family_clock.GROWN, today)
  if me and me.id == person.id:
    if person.db.came:
      return back()
    opens = flask.url_for('family_tour')  # a member of the club, signed in already
  elif me and (me.is_keeper or small):
    # They open it with a child, or the keeper sees what goes out.
    opens = flask.url_for('family_tour_of', username=person.username)
  elif me and not family.younger(me, family_clock.GROWN, today):
    return back()
  else:
    opens = None  # a grown-up may open theirs where a child is signed in
  service = 'google' if config.CONFIG_DB.has_google else 'gae'
  return private(
    'family_invitation.html',
    'invitation-page',
    title='Πρόσκληση',
    share_title=_('{name}, έχεις πρόσκληση', name=person.called),
    description=_('Είναι μόνο για σένα. Πάτα για να την ανοίξεις.'),
    og_image=flask.url_for('family_invitation_card', token=token),
    helped=family.younger(person, family.ALONE, today),
    opens=opens,
    signin_url=flask.url_for('signin_%s' % service, next=flask.request.path, remember='true'),
    **letter_of(person, people),
  )


@app.route('/family/invitation/<token>/card.jpg')
def family_invitation_card(token):
  """The picture its link shows in a chat."""
  _people, person = invited(token)
  if not person:
    flask.abort(404)
  response = flask.make_response(family_card.draw(person.nickname))
  response.headers['Content-Type'] = 'image/jpeg'
  response.headers['Cache-Control'] = 'private, max-age=3600'
  return response


###############################################################################
# The tour (family_tour.py)
###############################################################################
POLAROIDS = 5


def tour_of(person, people, me):
  """Theirs, with everybody in the family as they see them."""
  now = datetime.utcnow()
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
    for year, photo_dbs in family_years.by_year(model.FamilyPhoto.query().fetch(), now)
    if year
  ]
  there = {
    'hello': True,
    'house': len(floors) > 1,
    'roles': len(roles) > 1,
    'clock': bool(life),
    'next': len(timeline) > 1,
    'called': bool(callers or mine),
    'toys': bool(toys),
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
      adds=not person.is_keeper and family.adds_photos(person, slam_store.today()),
    ),
    words={
      'name': person.called,
      'keeper': keeper.nickname,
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
    photos=photos,
    all_clubs=clubs.CLUBS,
    in_a_row=summits.in_a_row,
    today=slam_store.today(),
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


def is_here(look, taken, taken_hour):
  """Whether a photo of that day is a copy of this one: two of them may have it, and
  for Google the two are not the same."""
  when = model.FamilyPhoto.taken
  if taken:
    day = datetime(taken.year, taken.month, taken.day)
    photo_dbs = model.FamilyPhoto.query(when >= day, when < day + timedelta(days=1)).fetch()
  else:
    photo_dbs = model.FamilyPhoto.query(when == None).fetch()  # noqa: E711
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
    if model.FamilyPhoto.query(model.FamilyPhoto.google_id == picked.id).get(keys_only=True):
      return
    full, thumb, _size = photo.full_and_thumb(picked.jpeg())
    taken, taken_hour = picked.taken()
    if taken and not picked.says[0] and taken > datetime.now() - SCANNED:
      taken = None  # they write its year
    look = photo.look(thumb)
    if is_here(look, taken, taken_hour):
      return
    person = family_person()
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
  for photo_db in model.FamilyPhoto.query():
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
  image_db = image_key(photo_id, size).get() if size in SIZES and family_person() else None
  if not image_db:
    flask.abort(404)
  response = flask.make_response(image_db.data)
  response.headers['Content-Type'] = 'image/jpeg'
  # Never kept by a shared cache.
  response.headers['Cache-Control'] = 'private, max-age=86400'
  return response
