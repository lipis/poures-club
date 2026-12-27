"""New members out of an admin's own Google Contacts, and what is missing from the ones
we have (google_contacts.py). Step by step:

1. The button (macro/google_contacts.html) is on the page of a new member, and on that
   of a member with something missing. It asks Google for the permission, never at
   sign-in. The answer comes to the address sign-in has (auth/google.py).
2. The page lists their contacts and says next to each one what would come in. They
   tick as many as they want, or just one for the member they came from (`to`).
3. Only those are asked for again, and saved. Nobody hears about it.

A contact who is a member already never changes what is there, it only fills in what
is missing. The rest of the contacts are for the admin's eyes: nothing about them is
kept, and the permission is in their own cookie, for an hour at most.

control/family_contacts.py asks for the same permission, for a page of its own.
"""

import logging
import time

from authlib.common.security import generate_token
from authlib.integrations.flask_client import OAuthError
import flask
import flask_wtf
from google.appengine.ext import ndb

import auth
from auth.google import google_config
import config
import google_contacts
import greek
import member_views
import model
import task
import util

from main import app

ALLOWED = 'google_contacts'
ASKED = 'google_contacts_state'
MOST = 200  # members at once

google_contacts_app = auth.create_oauth_app(
  dict(google_config, client_kwargs={'scope': google_contacts.SCOPE}), 'google_contacts'
)


class ContactsForm(flask_wtf.FlaskForm):
  """Only for the CSRF token."""


app.jinja_env.globals.update(
  google_contacts_form=ContactsForm, missing_from=google_contacts.missing_from
)


def allowed():
  """The token of this admin while it lasts, or None. Whoever had the browser before
  is forgotten."""
  now = flask.session.get(ALLOWED)
  if now and (now['user'] != auth.current_user_id() or now['until'] < time.time()):
    flask.session.pop(ALLOWED)
    return None
  return now and now['token']


def where():
  """What the page was opened for, for its address: a member to fill in, a club's
  players the new ones will be, or nothing."""
  to, view = util.param('to', int), util.param('view')
  if to:
    if not model.User.get_by_id(to):
      flask.abort(404)
    return {'to': to}
  return {'view': view} if member_views.player_view(view) else {}


def contacts_now():
  """(the contacts of whoever is looking, whether nobody has turned them on at Google
  yet). None without the permission, and when Google doesn't open them: then it wants to
  be asked again."""
  token = allowed()
  if not token:
    return None, False
  try:
    return google_contacts.everybody(token), False
  except google_contacts.GoogleContactsOff:
    return None, True
  except google_contacts.GoogleContactsError:
    logging.exception('google contacts')
    flask.session.pop(ALLOWED, None)
    return None, False


def ask_google(asked, here):
  """Off to Google, for the page whose name this is among the PERMISSIONS of
  auth/google.py. None when Google can't be reached."""
  other = flask.request.form.get('other')
  state = generate_token()
  flask.session[asked] = {'state': state, 'where': here}
  try:
    return google_contacts_app.authorize_redirect(
      flask.url_for('google_authorized', _external=True),
      state=state,
      # The contacts are in another account than the one Google would pick.
      **({'prompt': 'select_account'} if other else {}),
    )
  except Exception:  # Google can't be reached
    logging.exception('google contacts')
    return None


def google_said(asked):
  """Back from there: (what the page was opened for, whether they said yes)."""
  question = flask.session.pop(asked, None)
  if not question or question['state'] != flask.request.args.get('state'):
    flask.abort(404)
  try:
    token = google_contacts_app.authorize_access_token()
    flask.session[ALLOWED] = {
      'user': auth.current_user_id(),
      'token': token['access_token'],
      'until': int(time.time()) + min(int(token.get('expires_in') or 3600), 3600) - 60,
    }
  except OAuthError, KeyError:
    logging.exception('google contacts')
    return question['where'], False
  return question['where'], True


@app.route('/admin/user/contacts/ask/', methods=['POST'])
@auth.admin_required
def user_contacts_ask():
  if not config.CONFIG_DB.has_google:
    flask.abort(404)
  if not ContactsForm().validate_on_submit():
    flask.abort(400)
  here = where()
  if allowed() and not flask.request.form.get('other'):
    return flask.redirect(flask.url_for('user_contacts', **here))
  return ask_google(ASKED, here) or sorry(here)


def sorry(here):
  flask.flash('Google didn’t open your contacts. Try again.', category='danger')
  return flask.redirect(flask.url_for('user_contacts', **here))


@app.route('/admin/user/contacts/back/')
@auth.admin_required
def user_contacts_back():
  here, said_yes = google_said(ASKED)
  return flask.redirect(flask.url_for('user_contacts', **here)) if said_yes else sorry(here)


def groups_of(contacts, members, to_db):
  """[(title, [(contact, the member they are or None, what would come in)], whether one
  tick is for all)], the ones to look at first on top."""
  if to_db:
    likely, rest = [], []
    called = greek.sounds('%s %s' % (to_db.name, to_db.nickname))
    for contact in contacts:
      user_db = members.who(contact)
      if user_db and user_db.key != to_db.key:
        continue  # somebody else we know
      is_likely = user_db or any(len(w) > 2 for w in called & greek.sounds(contact.name))
      row = contact, user_db, members.news(contact, to_db)
      (likely if is_likely else rest).append(row)
    # The one we are sure about, then who has something for them.
    likely.sort(key=lambda row: (not row[1], not row[2]))
    return [('Looks like them', likely, False), ('Everybody else', rest, False)]
  missing, new, full = [], [], []
  nobody = model.User()
  for contact in contacts:
    user_db = members.who(contact)
    news = members.news(contact, user_db or nobody)
    if not user_db:
      new.append((contact, None, news))
    else:
      (missing if news and user_db.active else full).append((contact, user_db, news))
  return [
    ('Members with something missing', missing, True),
    ('Not members yet', new, False),
    ('Members, nothing missing', full, False),
  ]


@app.route('/admin/user/contacts/')
@auth.admin_required
def user_contacts():
  if not config.CONFIG_DB.has_google:
    flask.abort(404)
  here = where()
  to_db = model.User.get_by_id(here['to']) if 'to' in here else None
  if to_db and not google_contacts.missing_from(to_db):
    return flask.redirect(flask.url_for('user_update', user_id=to_db.key.id()))
  asked = allowed()
  contacts, off = contacts_now()
  if asked and contacts is None and not off:
    flask.flash('Google didn’t open your contacts. Try again.', category='danger')
  members = google_contacts.Members(model.User.query())
  response = flask.make_response(
    flask.render_template(
      'user/user_contacts.html',
      html_class='user-contacts',
      title='From Google Contacts',
      here=here,
      to_db=to_db,
      player_view=member_views.player_view(here.get('view')),
      contacts=contacts,
      groups=groups_of(contacts or [], members, to_db),
      off=off,
    )
  )
  response.headers['Cache-Control'] = 'private, no-store'
  return response


@ndb.transactional
def fill_in(user_key, news):
  """Puts in what is still missing. (the member, what went in)"""
  user_db = user_key.get()
  went_in = [name for name in google_contacts.missing_from(user_db) if news.get(name)]
  for name in went_in:
    setattr(user_db, name, news[name])
  if 'email' in went_in:
    user_db.verified = True  # the admin's word, until they sign in with Google
  if went_in:
    user_db.put()
  return user_db, went_in


def come_in(contact, members, news, club_keys):
  """A new member, like the ones an admin types in."""
  nickname = members.nickname_for(contact)
  user_db = model.User(
    name=contact.name,
    nickname=nickname,
    username=model.User.free_username(greek.latin(nickname)),
    country=contact.country,
    clubs=club_keys,
    elo=float(config.START_ELO),
    verified=bool(news.get('email')),
    **{name: value for name, value in news.items() if value},
  )
  user_db.put()
  members.add(user_db)
  return user_db


@app.route('/admin/user/contacts/add/', methods=['POST'])
@auth.admin_required
def user_contacts_add():
  if not ContactsForm().validate_on_submit():
    flask.abort(400)
  here, token = where(), allowed()
  ids = list(dict.fromkeys(flask.request.form.getlist('id')))[:MOST]
  if not ids or not token:
    if ids:
      flask.flash('That was over an hour ago. Ask Google again.', category='danger')
    return flask.redirect(flask.url_for('user_contacts', **here))
  try:
    contacts = google_contacts.some(token, ids[:1] if 'to' in here else ids)
  except google_contacts.GoogleContactsError:
    logging.exception('google contacts')
    return sorry(here)

  player_view = member_views.player_view(here.get('view'))
  club_keys = [player_view['club']] if player_view else []
  members = google_contacts.Members(model.User.query())
  nobody = model.User()
  added, filled, no_year = [], {}, []
  for contact in contacts:
    user_db = model.User.get_by_id(here['to']) if 'to' in here else members.who(contact)
    news = members.news(contact, user_db or nobody)
    if 'birthday' in news and not news['birthday']:
      news['birthday'] = contact.born_in(flask.request.form.get('year-' + contact.id))
      if not news['birthday']:
        no_year.append(contact.name)
    if user_db:
      user_db, went_in = fill_in(user_db.key, news)
      if went_in:
        filled.setdefault(user_db.key, (user_db, []))[1].extend(went_in)
    else:
      added.append(come_in(contact, members, news, club_keys))
  if added and club_keys:
    task.task_calculate_rank()

  if added:
    flask.flash(
      '%s %s now.' % (util.names_of(added), 'is a member' if len(added) == 1 else 'are members'),
      category='success',
    )
  if filled:
    flask.flash(
      'Filled in: %s.'
      % ', '.join('%s (%s)' % (util.names_of([db]), ', '.join(w)) for db, w in filled.values()),
      category='success',
    )
  if no_year:
    flask.flash('No birthday for %s: the year is missing.' % ', '.join(no_year))
  if not (added or filled or no_year):
    flask.flash('Nothing was missing.')

  # One person: to their page, where the rest of it is. More: to the list.
  touched = [db.key for db in added] + list(filled)
  if 'to' in here or len(touched) == 1:
    user_id = here.get('to') or touched[0].id()
    return flask.redirect(flask.url_for('user_update', user_id=user_id))
  if player_view:
    return flask.redirect(flask.url_for('user_list', view=here['view']))
  return flask.redirect(flask.url_for('user_list', order='-modified'))
