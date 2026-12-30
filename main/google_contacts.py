"""People out of somebody's own Google Contacts (Lipis, 2026-12-27): what Google knows
about them, who of them is a member already, and what that member is missing. One goes
in a form with control/contact_pick.py, and an admin brings in many at once with
control/google_contacts.py.

https://developers.google.com/people/api/rest/v1/people.connections/list

The People API is only read, with the token of whoever asks. It has to be on in the
Google project (GoogleContactsOff says when it isn't). Photos stay out: they come from
Google Photos, or with their own sign-in.
"""

from datetime import date
import re

import phonenumbers
import requests

import countries
import greek
import util

SCOPE = 'https://www.googleapis.com/auth/contacts.readonly'
API = 'https://people.googleapis.com/v1/'
FIELDS = (
  'names,nicknames,emailAddresses,phoneNumbers,birthdays,addresses,photos,memberships,metadata'
)
PAGE = 1000  # contacts in one answer, or labels: the most there is
PEOPLE = 50  # asked for by name in one address: Google takes 200, but it gets long
TIMEOUT = 20
LEAP = 2000  # stands in for a year nobody wrote down, and has a 29 February


class GoogleContactsError(Exception):
  pass


class GoogleContactsOff(GoogleContactsError):
  """Nobody has turned on the People API in the Google project yet."""


def _get(path, token, **params):
  try:
    response = requests.get(
      API + path,
      params=params,
      headers={'Authorization': 'Bearer ' + token},
      timeout=TIMEOUT,
    )
    if not response.ok:
      off = response.status_code == 403 and 'SERVICE_DISABLED' in response.text
      raise (GoogleContactsOff if off else GoogleContactsError)(
        '%s: %s' % (response.status_code, response.text[:300])
      )
    return response.json()
  except (requests.RequestException, ValueError) as error:
    raise GoogleContactsError(type(error).__name__) from error


def everybody(token):
  """All their contacts that have a name, by name."""
  people, page = [], None
  while True:
    params = {'pageSize': PAGE, **({'pageToken': page} if page else {})}
    answer = _get('people/me/connections', token, personFields=FIELDS, **params)
    people += answer.get('connections') or []
    page = answer.get('nextPageToken')
    if not page:
      break
  contacts = [Contact(person['resourceName'], person) for person in people]
  return sorted((c for c in contacts if c.name), key=lambda c: greek.latin(c.name))


def some(token, ids):
  """These ones, fresh from Google. Whoever is gone in the meantime is left out."""
  contacts = []
  for start in range(0, len(ids), PEOPLE):
    names = ids[start : start + PEOPLE]
    answer = _get('people:batchGet', token, personFields=FIELDS, resourceNames=names)
    for row in answer.get('responses') or []:
      # Their name at Google may have changed since we asked for the list.
      contacts.append(Contact(row.get('requestedResourceName'), row.get('person') or {}))
  return [c for c in contacts if c.id in ids and c.name]


def labels(token):
  """{id: name} of the labels they have put on their contacts (Contact.labels).

  https://developers.google.com/people/api/rest/v1/contactGroups/list"""
  answer = _get('contactGroups', token, groupFields='name', pageSize=PAGE)
  groups = answer.get('contactGroups') or []
  return {group['resourceName']: group.get('name') or '' for group in groups}


def missing_from(user_db):
  """What a member doesn't have that a contact might: ['phone', 'birthday']. Nobody
  from the teams is asked for anything."""
  if user_db.outsider:
    return []
  names = ['phone', 'birthday'] + ([] if user_db.email_locked else ['email'])
  return [name for name in names if not getattr(user_db, name)]


def _rows(person, field):
  """What they have of it, the main one first."""
  rows = person.get(field) or []
  return sorted(rows, key=lambda row: not (row.get('metadata') or {}).get('primary'))


class Contact:
  """One of them, as the club would have them."""

  def __init__(self, id, person):
    self.id = id  # people/c123
    name = next(iter(_rows(person, 'names')), {})
    self.name = ' '.join((name.get('displayName') or '').split())
    self.first_name = ' '.join((name.get('givenName') or self.name.split(' ')[0]).split())
    nickname = next(iter(_rows(person, 'nicknames')), {}).get('value') or ''
    self.nickname = ' '.join(nickname.split())
    groups = (row.get('contactGroupMembership') or {} for row in person.get('memberships') or [])
    self.labels = {group.get('contactGroupResourceName') for group in groups}
    sources = (person.get('metadata') or {}).get('sources') or []
    # The id of their own Google account, when the two know each other there.
    self.accounts = [s['id'] for s in sources if s.get('type') == 'PROFILE' and s.get('id')]
    self.emails = _emails(person)
    self.phones, self.phone = _phones(person)
    self.birthday, self.day = _birthday(person)
    self.countries = _countries(person, self.phone)
    known = (code for code in self.countries if code in countries.COUNTRIES)
    self.country = next(known, countries.DEFAULT)
    photos = (row for row in _rows(person, 'photos') if not row.get('default'))
    photo = next(photos, {}).get('url') or ''
    self.photo = photo if photo.startswith('https://') else ''

  @property
  def search(self):
    """What finds them, their name in either alphabet too."""
    names = '%s %s' % (self.name, self.nickname)
    return ' '.join([names, greek.latin(names), *self.emails, *self.phones])

  def born_in(self, year):
    """Their birthday with the year somebody typed for it, None if that can't be."""
    try:
      birthday = self.day and self.day.replace(year=int(year))
    except TypeError, ValueError:
      return None
    return birthday if birthday and util.is_valid_birthday(birthday) else None


def _emails(person):
  """The one they most likely sign in with first: Google says it's theirs, or gave it."""

  def order(row):
    theirs = (row.get('metadata') or {}).get('verified')
    return not theirs, not re.search(r'@(gmail|googlemail)\.com$', row['value'].strip(), re.I)

  rows = [row for row in _rows(person, 'emailAddresses') if row.get('value')]
  emails = [row['value'].strip().lower() for row in sorted(rows, key=order)]
  return [e for e in dict.fromkeys(emails) if re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', e)]


def _phones(person):
  """(all their numbers, the one for WhatsApp or ''). Not a landline."""
  numbers = {}  # the number: whether they call it a mobile
  for row in _rows(person, 'phoneNumbers'):
    number = util.phone_filter(row.get('canonicalForm') or row.get('value') or '')
    if util.is_valid_phone(number):
      is_mobile = 'mobile' in (row.get('type') or '').lower()
      numbers[number] = is_mobile or numbers.get(number, False)
  landline = phonenumbers.PhoneNumberType.FIXED_LINE
  mobiles = [n for n in numbers if phonenumbers.number_type(phonenumbers.parse(n)) != landline]
  return list(numbers), max(mobiles, key=numbers.get, default='')


def _birthday(person):
  """(the date, None), or (None, the day in LEAP) for one with no year. Google leaves
  the year out, an iPhone writes 1604."""
  day = None
  for row in _rows(person, 'birthdays'):
    when = row.get('date') or {}
    try:
      day = day or date(LEAP, when.get('month') or 0, when.get('day') or 0)
      birthday = date(when.get('year') or 0, when['month'], when['day'])
    except ValueError:
      continue
    if util.is_valid_birthday(birthday):
      return birthday, None
  return None, day


def _countries(person, phone):
  """Where they live, by their addresses and then by their number: ['gr']."""
  codes = [row.get('countryCode') for row in _rows(person, 'addresses')]
  if phone:
    codes.append(phonenumbers.region_code_for_number(phonenumbers.parse(phone)))
  return [code.lower() for code in codes if code]


class Members:
  """The members we have, to tell which contact is one of them."""

  def __init__(self, user_dbs):
    self._by_key = {}  # a Google account, an email or a phone: whose it is
    self._by_name = {}  # the words of a full name: who has it
    self._called = set()  # the words of what each one is called
    self.taken = set()  # for User.free_name()
    for user_db in sorted(user_dbs, key=lambda user_db: not user_db.active):
      self.add(user_db)

  def add(self, user_db):
    self.taken |= user_db.known_names
    if not user_db.active and user_db.username.startswith('_'):
      return  # merged into another member
    for key in [*user_db.auth_ids, user_db.email, user_db.phone]:
      if key:
        self._by_key.setdefault(key, user_db)
    for words in {greek.sounds(user_db.name), greek.sounds(user_db.nickname)}:
      if len(words) > 1:
        self._by_name.setdefault(words, []).append(user_db)
    self._called.add(greek.sounds(user_db.nickname))

  def who(self, contact):
    """The member a contact is, or None: by Google account, email or phone, else the
    only one with the same first and last name."""
    accounts = [kind + id for id in contact.accounts for kind in ('google_', 'federated_')]
    for key in [*accounts, *contact.emails, *contact.phones]:
      if key in self._by_key:
        return self._by_key[key]
    return self.called(contact)

  def called(self, contact):
    """The same, only by the name: for whoever doesn't see the emails and the phones of
    the members."""
    found = self._by_name.get(greek.sounds(contact.name)) or []
    return found[0] if len(found) == 1 else None

  def free_emails(self, contact):
    """Those of their emails that no member has."""
    return [email for email in contact.emails if email not in self._by_key]

  def nickname_for(self, contact):
    """What to call them: their nickname or first name, unless somebody else here is
    called that."""
    for name in (contact.nickname, contact.first_name):
      if name and greek.sounds(name) not in self._called:
        return name
    return contact.name

  def news(self, contact, user_db):
    """What the contact has and the member doesn't: {'phone': …, 'birthday': …,
    'email': …}. A birthday with no year is None."""
    knows = {}
    if contact.phone:
      knows['phone'] = contact.phone
    if contact.birthday or contact.day:
      knows['birthday'] = contact.birthday
    if emails := self.free_emails(contact):
      knows['email'] = emails[0]
    return {name: knows[name] for name in missing_from(user_db) if name in knows}
