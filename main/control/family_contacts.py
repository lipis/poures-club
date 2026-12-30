"""The keeper of the family (family.py) brings in many at once, out of their own Google
Contacts (family_contacts.py). Step by step:

1. The button is on the page of the family. It asks Google for the permission, as for
   the members of the club (control/google_contacts.py): reading only, for an hour.
2. They tick as many as they want, those who look like family on top.
3. All of these wait at the door. One page asks what each one is, and whoever has an
   answer goes into the house. The rest are still there the next time.

A member of the club who is picked on the page of the family comes to the door too.
"""

from datetime import date
import logging

import flask
from google.appengine.ext import ndb
import wtforms

import config
import family
import family_contacts
import google_contacts
from i18n import gettext as _
import kin
import model

from main import app
from .family import PersonForm
from .family import TapForm
from .family import at_home
from .family import back
from .family import begin
from .family import family_person
from .family import keeper_only
from .family import kept_as
from .family import private
from .family import relations
from .google_contacts import MOST
from .google_contacts import ContactsForm
from .google_contacts import allowed
from .google_contacts import ask_google
from .google_contacts import contacts_now
from .google_contacts import google_said

ASKED = 'family_contacts_state'
NOT_FAMILY = 'no'  # an answer too


###############################################################################
# Out of the contacts
###############################################################################
def sorry():
  flask.flash(_('Οι επαφές σου δεν άνοιξαν. Δοκίμασε ξανά.'), category='danger')
  return flask.redirect(flask.url_for('family_contacts'))


@app.route('/family/contacts/ask/', methods=['POST'])
@keeper_only
def family_contacts_ask():
  if not config.CONFIG_DB.has_google:
    flask.abort(404)
  if not ContactsForm().validate_on_submit():
    flask.abort(400)
  if allowed() and not flask.request.form.get('other'):
    return flask.redirect(flask.url_for('family_contacts'))
  return ask_google(ASKED, {}) or sorry()


@app.route('/family/contacts/back/')
@keeper_only
def family_contacts_back():
  _here, said_yes = google_said(ASKED)
  return flask.redirect(flask.url_for('family_contacts')) if said_yes else sorry()


def known_ones():
  """Everybody in the house and at the door, to tell who of the contacts they are."""
  members = google_contacts.Members(model.User.query())
  people, me = at_home()
  everybody = people + family.waiting(me.home)
  return family_contacts.Family(everybody, members, is_first=me.home == family.KEEPER)


def labels_of_family():
  """Without them the page works as well."""
  try:
    return family_contacts.family_labels(google_contacts.labels(allowed()))
  except google_contacts.GoogleContactsError:
    logging.exception('google contacts')
    return set()


def groups_of(contacts, known):
  """[(title, [(contact, who they are in the family, the member they are, what would come
  in)], whether one tick is for all)], whoever the keeper is here for on top."""
  labels, me = labels_of_family() if contacts else set(), family_person()
  surname = (me.user_db.name if me.user_db else me.nickname).split(' ')[-1]
  likely, rest, more, here = [], [], [], []
  for contact in contacts:
    person = known.who(contact)
    user_db = None if person else known.member(contact)
    row = contact, person, user_db, known.news(contact, person)
    if person:
      (more if row[-1] else here).append(row)
    elif user_db and known.is_first and family_contacts.written_down(user_db):
      likely.append(row)
    else:
      ours = family_contacts.looks_like_family(contact, surname, labels)
      (likely if ours else rest).append(row)
  return [
    ('Μάλλον δικοί σου', likely, True),
    ('Οι υπόλοιποι', rest, False),
    ('Στην οικογένεια, κάτι τους λείπει', more, True),
    ('Στην οικογένεια', here, False),
  ]


@app.route('/family/contacts/', endpoint='family_contacts')
@keeper_only
def family_contacts_view():
  if not config.CONFIG_DB.has_google:
    flask.abort(404)
  asked, known = allowed(), known_ones()
  contacts, off = contacts_now()
  if asked and contacts is None and not off:
    flask.flash(_('Οι επαφές σου δεν άνοιξαν. Δοκίμασε ξανά.'), category='danger')
  return private(
    'family_contacts.html',
    title='Ποιοι είναι οικογένεια;',
    contacts=contacts,
    groups=groups_of(contacts or [], known),
    written_down=lambda user_db: known.is_first and family_contacts.written_down(user_db),
    off=off,
  )


@app.route('/family/contacts/add/', methods=['POST'])
@keeper_only
def family_contacts_add():
  if not ContactsForm().validate_on_submit():
    flask.abort(400)
  ids, token = list(dict.fromkeys(flask.request.form.getlist('id')))[:MOST], allowed()
  if not ids or not token:
    if ids:
      flask.flash(_('Πέρασε η ώρα. Άνοιξε ξανά τις επαφές σου.'), category='danger')
    return flask.redirect(flask.url_for('family_contacts'))
  try:
    contacts = google_contacts.some(token, ids)
  except google_contacts.GoogleContactsError:
    logging.exception('google contacts')
    return sorry()

  begin()
  known, home, came, filled = known_ones(), family_person().home, 0, []
  year = lambda contact: flask.request.form.get('year-' + contact.id)
  # The oldest first: they are asked first too, and whose child somebody is comes after.
  # An email that a parent and a child have is of the parent.
  age = lambda contact: contact.birthday or contact.born_in(year(contact)) or date.min
  for contact in sorted(contacts, key=age):
    person, user_db = known.who(contact), known.member(contact)
    taken = {one.username for one in known.people}
    if person:
      person_db = person.db
    elif user_db:
      person_db = family_contacts.from_member(user_db, home, taken)
    else:
      person_db = family_contacts.from_contact(contact, home, taken)
    news = known.news(contact, person, year(contact))
    went_in = [name for name, value in news.items() if value and not getattr(person_db, name)]
    for name in went_in:
      setattr(person_db, name, news[name])
    person_db.contact = contact.id
    person_db.put()
    if not person:
      known.people.append(family.Person(person_db))
      came += 1
    elif went_in:
      filled.append(person.nickname)
  if filled:
    flask.flash(_('Αποθηκεύτηκε: {name}.', name=', '.join(filled)), category='success')
  return flask.redirect(flask.url_for('family_door')) if came else back()


###############################################################################
# The door
###############################################################################
class DoorForm(PersonForm):
  """What one of those at the door is, and what we know of them. One form of the page
  for each, so the fields say whose they are."""

  relation = wtforms.SelectField('Τι σου είναι', [wtforms.validators.Optional()])

  class Meta:
    csrf = False  # the page has one for all of them

  def __init__(self, people, waiting, person):
    super().__init__(people, person, prefix='p%d-' % person.id)
    self.relation.choices = [
      ('', _('Τι σου είναι;')),
      *relations()[1:],
      (NOT_FAMILY, _('Δεν είναι οικογένεια')),
    ]
    # The parent of somebody can wait next to them, and is about to say so: the page
    # offers them once they do (site/family-door.ts), and has to know what the rest are.
    is_ = {one.id: one.relation.key for one in people}
    others = [(one.id, one.nickname) for one in waiting if one.id != person.id]
    for asked in kin.ASKS:
      field = self.answer(asked)
      nobody, *house = field.choices
      field.choices = [nobody, *((id, name, {'data-is': is_[id]}) for id, name in house), *others]
    del self.email
    del self.phone  # what they came in with
    if 'adds_photos' in self:
      del self.adds_photos
    # The rest of a member is theirs, on their own profile.
    if person.user_db:
      del self.nickname
      del self.birthday

  def questions(self):
    """[(whom it is for, through whom that can be, from how many of them on it is worth
    asking, the field)], for the page."""
    return [
      (
        [one.key for one in kin.RELATIONS if kin.question(one) == asked],
        through,
        2 if kept_as(asked) == 'spouse' else 1,
        self.answer(asked),
      )
      for asked, through in kin.ASKS.items()
    ]

  @property
  def is_posted(self):
    """Whether they were at the door when the page opened."""
    return self.relation.name in flask.request.form

  def relate(self, person_db):
    if self.relation.data:
      super().relate(person_db)


def called_apart(people, rows):
  """Nobody in the family is called like another one, those who come in now either."""
  renamed = {person.id for person, form in rows if form.nickname}
  names = [person.username for person in people if person.id not in renamed]
  fields = [form.nickname for _person, form in rows if form.nickname]
  names += [family.username_of(field.data) for field in fields]
  twice = [field for field in fields if names.count(family.username_of(field.data)) > 1]
  for field in twice:
    field.errors = ['Υπάρχει ήδη στην οικογένεια.']
  return not twice


@app.route('/family/door/', methods=['GET', 'POST'])
@keeper_only
def family_door():
  """All who wait, on one page: what each one is, and whoever has an answer goes in."""
  people, me = at_home()
  waiting, leaving = family_contacts.waiting(me)
  if not waiting:
    return back()
  rows = [(person, DoorForm(people, waiting, person)) for person in waiting]
  if flask.request.method == 'POST':
    if not TapForm().validate_on_submit():
      flask.abort(400)
    here = [(person, form) for person, form in rows if form.is_posted]
    # All of them, for each to say what is wrong.
    if all([form.validate() for _person, form in here]) and called_apart(people + waiting, here):
      return let_in(people, here, leaving)
  return private(
    'family_door.html',
    title='Τι σου είναι;',
    rows=rows,
    leaving=leaving,
    tap=TapForm(),
  )


def let_in(people, rows, leaving):
  family.settle(people)
  came, gone, left = [], [], []
  for person, form in rows:
    person_db, answer = person.db, form.relation.data
    if answer == NOT_FAMILY:
      gone.append(person_db.key)
      continue
    if form.nickname:
      person_db.nickname = form.nickname.data
      person_db.username = family.username_of(form.nickname.data)
      person_db.birthday = form.birthday.data
    form.relate(person_db)
    if answer:
      person_db.at_door = False
      came.append(person_db)
      if person.id in leaving:
        person_db.user_key = None
        left.append(leaving[person.id])
  ndb.put_multi([person.db for person, _form in rows if person.db.key not in gone])
  ndb.delete_multi(gone)
  for person_db in came:
    family.give_children(person_db, people)
  # They were on the list of the members only until they had a place of their own.
  if left:
    from api.v1.user import delete_user_dbs  # the API loads after the pages

    delete_user_dbs(left)
  if came:
    names = ', '.join(person_db.nickname for person_db in came)
    flask.flash(_('Στην οικογένεια: {name}.', name=names), category='success')
  return back()
