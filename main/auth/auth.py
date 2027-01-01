from datetime import datetime

import flask
import flask_login
import functools
from urllib.parse import urlsplit

from authlib.integrations.flask_client import OAuth, OAuthError
from google.appengine.ext import ndb

import academy_calls
import config
import contracts
import diplomas
import family
import fans
import greek_spelling
import i18n
import model
import task
import teams
import util

from main import app

_signals = flask.signals.Namespace()


###############################################################################
# Flask Login
###############################################################################
login_manager = flask_login.LoginManager()


# Visitors get id 0 and no user_db, so code can check current_user without
# first asking if anyone is signed in.
class AnonymousUser(flask_login.AnonymousUserMixin):
  id = 0
  admin = False
  name = 'Anonymous'
  user_db = None

  def key(self):
    return None

  def has_permission(self, permission):
    return False


login_manager.anonymous_user = AnonymousUser


# Wraps the datastore User for flask-login; the session keeps its urlsafe key.
class FlaskUser(AnonymousUser):
  def __init__(self, user_db):
    self.user_db = user_db
    self.id = user_db.key.id()
    self.name = user_db.name
    self.admin = user_db.admin

  def key(self):
    return self.user_db.key.urlsafe().decode()

  def get_id(self):
    return self.user_db.key.urlsafe().decode()

  @property
  def is_authenticated(self):
    return True

  @property
  def is_active(self):
    return self.user_db.active and not self.user_db.outsider

  @property
  def is_anonymous(self):
    return False

  def has_permission(self, permission):
    return self.user_db.has_permission(permission)


@login_manager.user_loader
def load_user(key):
  user_db = ndb.Key(urlsafe=key).get()
  # Deactivated while signed in, or from outside by now (teams.py): signed out from the
  # next page on.
  if user_db and user_db.active and not user_db.outsider:
    return FlaskUser(user_db)
  return None


login_manager.init_app(app)


def current_user_id():
  return flask_login.current_user.id


def current_user_key():
  return flask_login.current_user.user_db.key if flask_login.current_user.user_db else None


def current_user_db():
  return flask_login.current_user.user_db


def is_logged_in():
  return flask_login.current_user.id != 0


def account_db():
  """Whoever is signed in, from the teams too: only for what is about their own account,
  like their photo, their language and the bell."""
  return current_user_db() or current_outsider_db()


def account_id():
  user_db = account_db()
  return user_db.key.id() if user_db else 0


###############################################################################
# Decorators
###############################################################################
def login_required(f):
  decorator_order_guard(f, 'auth.login_required')

  @functools.wraps(f)
  def decorated_function(*args, **kwargs):
    if is_logged_in():
      return f(*args, **kwargs)
    if flask.request.path.startswith('/api/'):
      return flask.abort(401)
    return ask_who()

  return decorated_function


def account_required(f):
  """login_required, and for the teams too: only for what account_db() is for."""
  decorator_order_guard(f, 'auth.account_required')

  @functools.wraps(f)
  def decorated_function(*args, **kwargs):
    if account_db():
      return f(*args, **kwargs)
    return flask.redirect(flask.url_for('signin', next=flask.request.url))

  decorated_function.takes_outsiders = True  # see outsiders_only_watch()
  return decorated_function


def crew_required(f):
  """One of us (User.in_crew). For whoever is still in the lobby the page isn't there."""
  decorator_order_guard(f, 'auth.crew_required')

  @functools.wraps(f)
  def decorated_function(*args, **kwargs):
    if not is_logged_in():
      return flask.redirect(flask.url_for('signin', next=flask.request.url))
    if not current_user_db().in_crew:
      flask.abort(404)
    return f(*args, **kwargs)

  return decorated_function


def admin_required(f):
  decorator_order_guard(f, 'auth.admin_required')

  @functools.wraps(f)
  def decorated_function(*args, **kwargs):
    if is_logged_in() and current_user_db().admin:
      return f(*args, **kwargs)
    if not is_logged_in() and flask.request.path.startswith('/api/'):
      return flask.abort(401)
    if not is_logged_in():
      return flask.redirect(flask.url_for('signin', next=flask.request.url))
    return flask.abort(403)

  return decorated_function


def cron_required(f):
  decorator_order_guard(f, 'auth.cron_required')

  @functools.wraps(f)
  def decorated_function(*args, **kwargs):
    # App Engine strips this header from outside requests: only real cron has it.
    if 'X-Appengine-Cron' in flask.request.headers:
      return f(*args, **kwargs)
    if is_logged_in() and current_user_db().admin:
      return f(*args, **kwargs)
    if not is_logged_in():
      return flask.redirect(flask.url_for('signin', next=flask.request.url))
    return flask.abort(403)

  return decorated_function


# Each @permission_required announces its permission, so the admin user form
# can list them all without a hard-coded list (control/user.py).
permission_registered = _signals.signal('permission-registered')


def permission_required(permission=None, methods=None):
  def permission_decorator(f):
    decorator_order_guard(f, 'auth.permission_required')

    # default to decorated function name as permission
    perm = permission or f.__name__
    meths = [m.upper() for m in methods] if methods else None

    permission_registered.send(f, permission=perm)

    @functools.wraps(f)
    def decorated_function(*args, **kwargs):
      if meths and flask.request.method.upper() not in meths:
        return f(*args, **kwargs)
      if is_logged_in() and current_user_db().has_permission(perm):
        return f(*args, **kwargs)
      if not is_logged_in():
        if flask.request.path.startswith('/api/'):
          return flask.abort(401)
        return flask.redirect(flask.url_for('signin', next=flask.request.url))
      return flask.abort(403)

    return decorated_function

  return permission_decorator


def player_required(f):
  """Players only: members of the Tennis club (the ranking), or an admin."""
  decorator_order_guard(f, 'auth.player_required')

  @functools.wraps(f)
  def decorated_function(*args, **kwargs):
    user_db = current_user_db() if is_logged_in() else None
    if user_db and (user_db.admin or user_db.is_player):
      return f(*args, **kwargs)
    if not user_db:
      if flask.request.path.startswith('/api/'):
        return flask.abort(401)
      return flask.redirect(flask.url_for('signin', next=flask.request.url))
    return flask.abort(403)

  return decorated_function


###############################################################################
# Sign in stuff
###############################################################################
def ask_who():
  """Who is it? They come back here after it, or to where they were when they tapped something
  that is only saved. A contract asks at its own address, because that is what a chat reads."""
  is_page = flask.request.method in ('GET', 'HEAD')
  if is_page and contracts.is_one(flask.request.path) and not current_outsider_db():
    return contract_page(flask.request.url)
  here = flask.request.url if is_page else flask.request.referrer
  return flask.redirect(flask.url_for('signin', next=here))


@app.route('/signin/')
def signin():
  outsider_db = current_outsider_db()
  if outsider_db:  # what brought them here is for the members
    flask.flash(i18n.gettext('Αυτό είναι για τα μέλη. Οι ομάδες μόνο κοιτάνε.'), category='info')
    return flask.redirect(teams.BOX)
  next_url = util.get_next_url()
  if contracts.is_one(urlsplit(next_url).path):
    return contract_page(next_url)
  return signin_page(next_url)


def signin_page(next_url, **graph):
  """graph: what a chat shows of a link that asks who it is (bit/graph.html). picture: what goes
  on top of the page as well."""
  return flask.render_template(
    'auth/auth.html',
    title='Είσοδος',
    html_class='auth',
    next_url=next_url,
    **urls_for_oauth(next_url),
    **graph,
  )


def contract_page(next_url):
  """The same for whoever has come to read a contract, whichever it is (contracts.py)."""
  page = flask.render_template(
    'auth/contract.html',
    title='Συμβόλαιο',
    html_class='auth',
    next_url=next_url,
    **urls_for_oauth(next_url),
    **contracts.graph(),
  )
  response = flask.make_response(page)
  response.headers['Cache-Control'] = 'private, no-store'
  response.headers['X-Robots-Tag'] = 'noindex, nofollow'
  return response


###############################################################################
# Sign out stuff
###############################################################################
@app.route('/signout/')
def signout():
  flask_login.logout_user()
  leave_family()
  leave_outsider()
  flask.session.pop('google_contacts', None)  # control/google_contacts.py
  flask.session.pop('family_house', None)  # control/family.py
  return flask.redirect(util.param('next') or flask.url_for('welcome'))


###############################################################################
# Helpers
###############################################################################
def url_for_signin(service_name, next_url):
  return flask.url_for('signin_%s' % service_name, next=next_url, remember='true')


def urls_for_oauth(next_url):
  return {
    'google_signin_url': url_for_signin('google', next_url),
    'gae_signin_url': url_for_signin('gae', next_url),
  }


class LazyOAuthApp:
  """Registers the OAuth client on first use.

  The client id and secret live in the datastore Config, which can only be
  read during a request on Python 3. Values given as callables are resolved
  then, and the client is rebuilt whenever the Config is reloaded."""

  def __init__(self, service_config, name):
    self._service_config = service_config
    self._name = name
    self._config_db = None
    self._client = None

  def _get_client(self):
    if self._client is None or self._config_db is not config.CONFIG_DB:
      resolved = dict(
        (key, value() if callable(value) else value) for key, value in self._service_config.items()
      )
      self._client = OAuth(app).register(self._name, overwrite=True, **resolved)
      self._config_db = config.CONFIG_DB
    return self._client

  def __getattr__(self, attr):
    return getattr(self._get_client(), attr)


def create_oauth_app(service_config, name):
  return LazyOAuthApp(service_config, name)


# A classic Flask trap: an auth decorator above @app.route never runs. Fail loudly.
def decorator_order_guard(f, decorator_name):
  if f in app.view_functions.values():
    raise SyntaxError(
      'Do not use %s above app.route decorators as it would not be checked. '
      'Instead move the line below the app.route lines.' % decorator_name
    )


def save_request_params():
  flask.session['auth-params'] = {
    'next': util.get_next_url(),
    'remember': util.param('remember'),
  }


def not_signed_in(message):
  """Back from Google without an account: to the page they came from when it has its own
  button, or else to the sign-in page. Where they were going stays with them: whoever came
  with an invitation and lost it here would sign up for the club instead."""
  next_url = flask.session.get('auth-params', {}).get('next') or ''
  path = urlsplit(next_url).path
  if is_logged_in() or flask.session.get(FAMILY) or current_outsider_db():
    # In already: they went back to Google's page after it, or tapped twice.
    return flask.redirect(util.is_trusted_url(next_url) or flask.url_for('welcome'))
  flask.flash(i18n.gettext(message), category='info')
  is_theirs = path == teams.BOX or contracts.is_one(path)
  if is_theirs or family.INVITATION.match(path) or answers_call():
    return flask.redirect(path)
  return flask.redirect(flask.url_for('signin', next=next_url or None))


def save_oauth1_request_token(token):
  flask.session['oauth_token'] = token


def fetch_oauth1_request_token():
  return flask.session['oauth_token']


def signin_oauth(oauth_app, scheme=None):
  try:
    flask.session.pop('oauth_token', None)
    save_request_params()
    redirect_uri = flask.url_for('%s_authorized' % oauth_app.name, _external=True, _scheme=scheme)
    return oauth_app.authorize_redirect(redirect_uri)
  except OAuthError:
    flask.flash(
      i18n.gettext('Η είσοδος δεν πέτυχε. Δοκίμασε ξανά.'),
      category='danger',
    )
    return flask.redirect(flask.url_for('signin', next=util.get_next_url()))


###############################################################################
# The family (family.py): they are not members, so flask-login never knows them
###############################################################################
FAMILY = 'family'  # flask.session[FAMILY]: [the id of their FamilyPerson, their Google account]
# flask.session[LETTER]: the invitation that a member has signed in from. It was open in front
# of them, so it doesn't close again (control/family.py).
LETTER = 'family_letter'


def leave_family():
  if flask.session.pop(FAMILY, None):
    flask.session.permanent = False


def family_sign_in(auth_id, email, verified, picture=''):
  """Before the club's own sign-in: the response for whoever is only in the
  family, None for everybody else."""
  path = urlsplit(flask.session.get('auth-params', {}).get('next') or '').path
  person_db, to = family.arrive(auth_id, email, verified, picture, path)
  if person_db:
    flask_login.logout_user()
    flask.session.pop('auth-params', None)
    flask.session[FAMILY] = [person_db.key.id(), auth_id]
    flask.session.permanent = True  # they stay in, like the members do
    return flask.redirect(to)
  if to:  # a member of the club: the sign-in goes on, and then there
    flask.session['auth-params'] = {**flask.session['auth-params'], 'next': to}
    return None
  opened = family.INVITATION.match(path)
  # Somebody from the family with another Google account than the one they came in
  # with must not become a member of the club, where everyone sees them.
  if path.startswith(family.HOME) and not (
    model.User.get_by('auth_ids', auth_id) or (verified and email and model.User.with_email(email))
  ):
    message, then = 'Αυτός ο λογαριασμός δεν μπορεί να μπει.', family.HOME
    asked = opened and family.invited(family.everywhere(), opened[1])
    if asked and asked.user_key:
      # It still opens, with the right one.
      message = 'Αυτή η πρόσκληση είναι για τον λογαριασμό σου στο club. Μπες με εκείνον.'
      then = path
    elif opened:
      message = 'Αυτή η πρόσκληση άνοιξε ήδη με άλλον λογαριασμό Google. Μπες με εκείνον.'
    flask.flash(i18n.gettext(message), category='danger')
    return flask.redirect(flask.url_for('signin', next=then))
  if opened:
    flask.session[LETTER] = opened[1]
  return None


###############################################################################
# The calls to run or to ride (academy_calls.py)
###############################################################################
CALLED = 'academy-call'  # flask.session[CALLED]: the one that they said yes to before Google


def answers_call():
  """The secret of the call that they are here to say yes to, None for everybody else."""
  secret = flask.session.get(CALLED)
  path = urlsplit(flask.session.get('auth-params', {}).get('next') or '').path
  if not secret or path != academy_calls.address(secret):
    return None
  return secret if academy_calls.by_secret(secret, datetime.utcnow()) else None


def come_in_with_call(secret, user_db):
  """They are signed in, and this is their yes. Returns the page of the call, which goes on
  from there."""
  # A new account: whatever else they were here is theirs in the club too.
  family.arrive(user_db.auth_ids[-1], user_db.email, user_db.verified, user_db.google_photo)
  now = datetime.utcnow()
  call_db = academy_calls.by_secret(secret, now)
  if call_db:  # somebody else may have been faster, and its page says so
    academy_calls.say_yes(call_db, user_db, now)
  return academy_calls.address(secret)


###############################################################################
# The teams (teams.py): whoever is in one from outside has an account, but flask-login
# never knows them either, so whatever is for the members is closed to them. A member who
# is in one signs in like all the others
###############################################################################
OUTSIDER = 'outsider'  # flask.session[OUTSIDER]: the id of their User
# flask.session[SIGNS], while Google asks who they are: the contract they agreed to, the
# flag they picked on it, if the member didn't know, and their language.
SIGNS = 'contract-signs'
# flask.session[JOINS], for as long: that they put themselves in the list (control/box.py), with
# their sport, what they do there, their flag and their language.
JOINS = 'box-joins'
# flask.session[SIGNER]: who Google said they are (signer_of), for as long as they read a
# contract, or think about the list. Only their signature makes them an account.
SIGNER = 'contract-signer'


def leave_outsider():
  flask.session.pop(SIGNER, None)
  if flask.session.pop(OUTSIDER, None):
    flask.session.permanent = False


def come_in_as_outsider(outsider_db):
  flask_login.logout_user()
  leave_outsider()
  flask.session[OUTSIDER] = outsider_db.key.id()
  flask.session.permanent = True  # they stay in, like the members do


def current_outsider_db():
  """Whoever is signed in from the teams, or None. They are out from the next page on
  when their account is closed, or a member's by now."""
  outsider_id = flask.session.get(OUTSIDER)
  if not outsider_id or is_logged_in():
    return None
  if 'outsider_db' not in flask.g:
    user_db = model.User.get_by_id(outsider_id)
    flask.g.outsider_db = user_db if user_db and user_db.active and user_db.outsider else None
  return flask.g.outsider_db


app.jinja_env.globals['current_outsider_db'] = current_outsider_db


@app.before_request
def outsiders_only_watch():
  """They change nothing but what is about themselves, not even what every visitor can,
  like a seat at a poker table with its link."""
  endpoint, path = flask.request.endpoint, flask.request.path
  if (
    flask.request.method in ('GET', 'HEAD', 'OPTIONS')
    or getattr(app.view_functions.get(endpoint), 'takes_outsiders', False)
    or path.startswith((teams.CONTRACTS, family.HOME))
    or not current_outsider_db()
  ):
    return None
  return signin()


def signer_of(auth_id, email, verified, name, picture=''):
  """Whoever Google says is there, as flask.session keeps it."""
  email = email.lower() if verified and email else ''
  return {'auth_id': auth_id, 'email': email, 'name': name, 'picture': picture}


def account_of(signer):
  """(their account or None, whether they come from outside with it)."""
  user_db = model.User.get_by('auth_ids', signer['auth_id'])
  if not user_db and signer['email']:
    user_db = next(iter(model.User.with_email(signer['email'])), None)
  if not user_db:
    return None, True
  return user_db, user_db.active and (user_db.outsider or teams.looks_around(user_db))


def keep(user_db, signer):
  """What Google said about them, on their account. The caller saves."""
  if signer['auth_id'] not in user_db.auth_ids:
    user_db.auth_ids.append(signer['auth_id'])
  user_db.google_photo = signer['picture'] or user_db.google_photo
  user_db.take_google_email(signer['email'])


def sign_contract(ref, signer, flag, lang):
  """They agree to it, and are in: with an account of their own from now on, if they had
  none. Nothing happens when somebody else was faster."""
  contract_db = teams.by_ref(ref)
  user_db, is_outside = account_of(signer)
  if not contract_db or not is_outside:
    return
  is_new = not user_db or not user_db.outsider
  if is_new:
    # As the member calls them, until they say otherwise.
    name = contract_db.name or (user_db.name if user_db else signer['name'])
    user_db = teams.newcomer(user_db, name, contract_db.country or flag, lang)
  keep(user_db, signer)
  if not teams.say_yes(ref, user_db):  # which saves them
    return
  if is_new:
    task.new_outsider_notification(user_db)
  come_in_as_outsider(user_db)


def join_staff(signer, sport, role, flag, lang, user_db=None):
  """They put themselves in the list that everybody hires from, which is their signature for the
  Academy (diplomas.py), and are in. Whoever has an account in the lobby leaves it with that.
  signer: what Google says about them, None for whoever is signed in there already (user_db).
  Nothing happens to a member, and whoever is in the list and has signed only comes in."""
  if signer:
    user_db, is_outside = account_of(signer)
    if not is_outside:
      return
  is_new = not user_db or not user_db.outsider
  if is_new:
    name = user_db.name if user_db else signer['name']
    user_db = teams.walk_on(user_db, name, flag, lang, sport, role)
  if signer:
    keep(user_db, signer)
  user_db.put()
  if diplomas.needed() and diplomas.state(diplomas.of(user_db)) == diplomas.OPEN:
    teams.sign_paper(user_db, datetime.utcnow())
  if is_new:
    task.new_outsider_notification(user_db, alone=True)
  come_in_as_outsider(user_db)


def go_to_lobby(user_db):
  """They are off the list again (teams.walk_off), and in with the same account."""
  leave_outsider()
  flask_login.login_user(FlaskUser(user_db), remember=True)


def outsider_sign_in(auth_id, email, verified, name, picture=''):
  """The response for whoever is in a team from outside, for whoever has a contract to sign,
  and for whoever puts themselves in the list. None for everybody else, and for the members:
  what they agreed to counts, and they go on to it through their own door."""
  next_url = flask.session.get('auth-params', {}).get('next')
  path = urlsplit(next_url or '').path
  ref, flag, lang = flask.session.pop(SIGNS, None) or ('', '', '')
  joins = flask.session.pop(JOINS, None)
  signer = signer_of(auth_id, email, verified, name, picture)
  user_db, is_outside = account_of(signer)
  agreed = path == teams.address(ref) and teams.is_open(ref)
  if not is_outside:
    if agreed and user_db.active:
      teams.say_yes(ref, user_db)
    return None
  if agreed:
    sign_contract(ref, signer, flag, lang)
    return flask.redirect(path)
  if joins and path == teams.BOX:
    join_staff(signer, *joins)
    return flask.redirect(path)

  # The contract they came from, or one that waits for them.
  to = path if path.startswith(teams.CONTRACTS) else ''
  if not to:
    waiting = teams.waiting_for(signer['email'], user_db)
    to = next((teams.address(job.ref) for job in waiting), '')
  if user_db and user_db.outsider:
    keep(user_db, signer)
    user_db.put()
    come_in_as_outsider(user_db)
    if not to and path in ('', '/'):  # from nowhere in particular
      to = teams.BOX
    return flask.redirect(to or util.is_trusted_url(next_url))
  if not to and path == teams.BOX and not user_db:
    to = path  # they haven't said what they do yet
  if to:
    # Reading a contract doesn't make anybody a member either.
    flask.session[SIGNER] = signer
    return flask.redirect(to)
  return None


def guest_sign_in(auth_id, email, verified, name, picture=''):
  """Before the club's own sign-in: the response for whoever isn't a member of it, None
  for everybody else. Whoever is in a team and in the family comes in as both."""
  path = urlsplit(flask.session.get('auth-params', {}).get('next') or '').path
  if answers_call():  # it is the club that they said yes to, whatever else they are here
    user_db, _is_outside = account_of(signer_of(auth_id, email, verified, name, picture))
    if not user_db:
      return None
    if not user_db.outsider:
      return family_sign_in(auth_id, email, verified, picture)
  outsider = outsider_sign_in(auth_id, email, verified, name, picture)
  home = family_sign_in(auth_id, email, verified, picture)
  if not outsider or (home and path.startswith(family.HOME)):
    return home
  flask.session.pop('auth-params', None)
  return outsider


###############################################################################
# User related stuff
###############################################################################
def create_user_db(auth_id, name, email='', verified=False, given_name='', **props):
  email = email.lower() if email else ''
  # A member already has this email (the admin added them): the sign-in joins
  # them, no duplicate, and from now on their email is locked.
  if verified and email:
    user_dbs = model.User.with_email(email)
    if len(user_dbs) == 1:
      user_db = user_dbs[0]
      if not user_db.auth_ids and not user_db.tour_seen and not user_db.tour_hidden:
        flask.session['first-sign-in'] = True
      connected = not user_db.auth_ids
      if connected:
        user_db.connected = datetime.utcnow()
      user_db.auth_ids.append(auth_id)
      user_db.verified = True
      user_db.put()
      if connected:  # another Google account later is a sign-in like any other
        task.new_user_notification(user_db, connected=True)
      return user_db

  # New sign-ups are in the lobby (User.in_lobby), not players: they ask for a club, and its
  # captain lets them in (invites.py). They still start from the club's initial Elo.
  props.setdefault('permissions', [])
  props.setdefault('elo', float(config.START_ELO))
  user_db = model.User(
    name=name,
    email=email,
    auth_ids=[auth_id] if auth_id else [],
    verified=verified,
    **props,
  )
  # Their first name, until they pick something else. Never out of the email, which nobody sees.
  first = greek_spelling.first_name(name, given_name)
  user_db.rename(model.User.name_for_new(name, first))
  user_db.put()
  task.new_user_notification(user_db)
  flask.session['first-sign-in'] = True
  return user_db


# toplevel waits for put_async() to finish before the request ends.
@ndb.toplevel
def signin_user_db(user_db):
  if not user_db:
    return flask.redirect(flask.url_for('signin'))
  flask_user_db = FlaskUser(user_db)
  auth_params = flask.session.get(
    'auth-params',
    {
      'next': flask.url_for('welcome'),
      'remember': False,
    },
  )
  secret = answers_call()
  flask.session.pop(CALLED, None)
  flask.session.pop('auth-params', None)
  is_first = flask.session.pop('first-sign-in', False)
  if flask_login.login_user(flask_user_db, remember=auth_params['remember']):
    leave_family()
    leave_outsider()
    # Picked before they signed in: theirs from now on, unless they have one.
    if not user_db.picked_lang and i18n.cookie_lang():
      user_db.pick_lang(i18n.cookie_lang())
    fans.keep(user_db)
    saved = user_db.put_async()
    task.sign_in_notification(user_db)
    if secret:
      saved.get_result()  # before they are put in the club
      return flask.redirect(come_in_with_call(secret, user_db))
    next_url = util.get_next_url(auth_params['next'])
    # The first time in opens the tour of the clubs; closing it goes on. Not for whoever is on
    # the way to the family, where the one of the house is, or to the app (iphone.py): it
    # waits on the homepage then.
    path = urlsplit(next_url).path
    elsewhere = path.startswith(family.HOME) or path == flask.url_for('pwa_install_page')
    if is_first and not elsewhere:
      return flask.redirect(flask.url_for('club_tour', first=1, next=next_url))
    return flask.redirect(next_url)
  flask.flash(i18n.gettext('Αυτός ο λογαριασμός δεν μπορεί να μπει.'), category='danger')
  return flask.redirect(flask.url_for('signin'))
