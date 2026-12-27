"""The family: /family/ (family.py). For everybody else none of these addresses
exists, the admins too: signed out they lead to the sign-in, whatever they are,
and signed in they are not found."""

import functools

import flask
import flask_wtf
from google.appengine.ext import ndb
import wtforms

import auth
import family
from i18n import gettext as _
import model
import slam_store
import util

from main import app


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
  if auth.is_logged_in():
    return family.of_member(family.everyone(), auth.current_user_db())
  return family_guest()


app.jinja_env.globals.update(family_guest=family_guest, family_person=family_person)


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
  return [('', '–')] + [(one.key, _(one.name)) for one in family.RELATIONS]


class RelationForm(flask_wtf.FlaskForm):
  relation = wtforms.SelectField('Τι σου είναι', [wtforms.validators.DataRequired()])

  def __init__(self, *args, **kwargs):
    super().__init__(*args, **kwargs)
    self.relation.choices = relations()


class LinkForm(RelationForm):
  """Somebody who is a member of the club already."""

  user_id = wtforms.SelectField('Ποιος', [wtforms.validators.DataRequired()])
  # The other form on the page has one too: an id of its own.
  relation = wtforms.SelectField(
    'Τι σου είναι', [wtforms.validators.DataRequired()], id='link-relation'
  )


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

  def __init__(self, people, person_id=None, **kwargs):
    self.people, self.person_id = people, person_id
    super().__init__(**kwargs)

  def validate_nickname(self, field):
    username = family.username_of(field.data)
    if not username:
      raise wtforms.validators.ValidationError('Θέλει τουλάχιστον ένα γράμμα.')
    if family.taken(self.people, username, but=self.person_id):
      raise wtforms.validators.ValidationError('Υπάρχει ήδη στην οικογένεια.')

  def validate_email(self, field):
    if field.data and family.email_taken(self.people, field.data, but=self.person_id):
      raise wtforms.validators.ValidationError('Υπάρχει ήδη στην οικογένεια.')

  def validate_birthday(self, field):
    if field.data and not util.is_valid_birthday(field.data):
      raise wtforms.validators.ValidationError('Αυτή η ημερομηνία δεν γίνεται.')


def fill(person_db, form):
  person_db.nickname = form.nickname.data
  person_db.username = family.username_of(form.nickname.data)
  person_db.relation = form.relation.data
  person_db.birthday = form.birthday.data
  if (form.email.data or '') != person_db.email:
    # Another account from now on: the old one is out at once.
    person_db.email = form.email.data or ''
    person_db.auth_id = ''
    person_db.google_photo = ''
    person_db.came = None


def save_new(person_db):
  """The first one makes the family: from here on it has its keeper."""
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


###############################################################################
# The page
###############################################################################
def page(form=None, link=None):
  people = family.everyone()
  me = family_person()
  if me.is_keeper and not any(person.is_keeper for person in people):
    people.append(me)
  if me.is_keeper:
    form = form or PersonForm(people, formdata=None)
    link = link or LinkForm(formdata=None)
    link.user_id.choices = [('', '–')] + [
      (str(db.key.id()), db.nickname or db.name) for db in outsiders(people)
    ]
  response = flask.make_response(
    flask.render_template(
      'family.html',
      html_class='family-page',
      title='Η οικογένεια',
      rows=family.generations(people),
      me=me,
      today=slam_store.today(),
      form=form,
      link=link,
      address=flask.request.host + flask.url_for('family'),
    )
  )
  response.headers['Cache-Control'] = 'private, no-store'
  return response


@app.route('/family/', endpoint='family')
@family_only
def family_view():
  return page()


@app.route('/family/', methods=['POST'], endpoint='family_add')
@keeper_only
def family_add():
  form = PersonForm(family.everyone())
  if not form.validate_on_submit():
    return page(form=form)
  person_db = model.FamilyPerson(nickname='', username='')
  fill(person_db, form)
  save_new(person_db)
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
  save_new(person_db)
  flask.flash(_('Στην οικογένεια: {name}.', name=person_db.nickname), category='success')
  return back()


def get_person(person_id):
  """One of those the keeper added. The keeper has no number."""
  for person in family.everyone():
    if person.id == person_id:
      return person
  flask.abort(404)


@app.route('/family/<int:person_id>/', methods=['GET', 'POST'])
@keeper_only
def family_edit(person_id):
  person = get_person(person_id)
  if person.user_db:  # the rest is theirs, on their profile
    form = RelationForm(obj=person.db)
  else:
    form = PersonForm(family.everyone(), person_id, obj=person.db)
  if form.validate_on_submit():
    if person.user_db:
      person.db.relation = form.relation.data
    else:
      fill(person.db, form)
    person.db.put()
    flask.flash(_('Αποθηκεύτηκε: {name}.', name=person.nickname), category='success')
    return back()
  response = flask.make_response(
    flask.render_template(
      'family_edit.html',
      html_class='family-page',
      title='Η οικογένεια',
      person=person,
      form=form,
    )
  )
  response.headers['Cache-Control'] = 'private, no-store'
  return response


@app.route('/family/<int:person_id>/remove/', methods=['POST'])
@keeper_only
def family_remove(person_id):
  """Out at once, on all their devices. One tap brings them back, until
  somebody else is taken out: then nothing is kept of them."""
  if not flask_wtf.FlaskForm().validate_on_submit():
    flask.abort(400)
  person = get_person(person_id)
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
