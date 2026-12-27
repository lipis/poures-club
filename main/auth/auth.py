from datetime import datetime

import flask
import flask_login
import functools
from urllib.parse import urlsplit

from authlib.integrations.flask_client import OAuth, OAuthError
from google.appengine.ext import ndb

import config
import family
import i18n
import model
import task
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
    return self.user_db.active

  @property
  def is_anonymous(self):
    return False

  def has_permission(self, permission):
    return self.user_db.has_permission(permission)


@login_manager.user_loader
def load_user(key):
  user_db = ndb.Key(urlsafe=key).get()
  # Deactivated while signed in: signed out from the next page on.
  if user_db and user_db.active:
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
    return flask.redirect(flask.url_for('signin', next=flask.request.url))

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
@app.route('/signin/')
def signin():
  next_url = util.get_next_url()
  return flask.render_template(
    'auth/auth.html',
    title='Είσοδος',
    html_class='auth',
    next_url=next_url,
    **urls_for_oauth(next_url),
  )


###############################################################################
# Sign out stuff
###############################################################################
@app.route('/signout/')
def signout():
  flask_login.logout_user()
  leave_family()
  return flask.redirect(util.param('next') or flask.url_for('welcome'))


###############################################################################
# Helpers
###############################################################################
def url_for_signin(service_name, next_url):
  return flask.url_for('signin_%s' % service_name, next=next_url)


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
  # Somebody from the family with another Google account than the one they came in
  # with must not become a member of the club, where everyone sees them.
  if path.startswith(family.HOME) and not (
    model.User.get_by('auth_ids', auth_id) or (verified and email and model.User.with_email(email))
  ):
    message = 'Αυτός ο λογαριασμός δεν μπορεί να μπει.'
    if family.INVITATION.match(path):
      message = 'Αυτή η πρόσκληση άνοιξε ήδη με άλλον λογαριασμό Google. Μπες με εκείνον.'
    flask.flash(i18n.gettext(message), category='danger')
    return flask.redirect(flask.url_for('signin', next=family.HOME))
  return None


###############################################################################
# User related stuff
###############################################################################
def create_user_db(auth_id, name, username, email='', verified=False, **props):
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

  if isinstance(username, bytes):
    username = username.decode('utf-8')
  username = util.to_username(username.split('@')[0]) or 'player'
  if username.isdigit():
    # /<number>/ is a match page, so page addresses need a letter.
    username = 'player.' + username
  new_username = username
  n = 1
  while not model.User.is_username_available(new_username):
    new_username = '%s%d' % (username, n)
    n += 1

  # New sign-ups are plain users, not players: the admin or the Tennis owner
  # adds them to Tennis (the ranking) later. They still start from the club's initial Elo.
  props.setdefault('permissions', [])
  # Everyone who joins starts as a Prospect (Lipis): the admin lifts it.
  props.setdefault('prospect', 'tennis' not in props.get('clubs', []))
  props.setdefault('elo', float(config.START_ELO))
  user_db = model.User(
    name=name,
    nickname=name,
    email=email,
    username=new_username,
    auth_ids=[auth_id] if auth_id else [],
    verified=verified,
    **props,
  )
  user_db.put()
  task.new_user_notification(user_db)
  # signin_user_db shows a brand-new member the tour, then their own page.
  flask.session['new-user'] = True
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
  flask.session.pop('auth-params', None)
  is_new = flask.session.pop('new-user', False)
  is_first = flask.session.pop('first-sign-in', False)
  if flask_login.login_user(flask_user_db, remember=auth_params['remember']):
    leave_family()
    # Picked before they signed in: theirs from now on, unless they have one.
    if not user_db.picked_lang and i18n.cookie_lang():
      user_db.pick_lang(i18n.cookie_lang())
    user_db.put_async()
    task.sign_in_notification(user_db)
    if is_new:
      next_url = flask.url_for('player_profile', username=user_db.username)
    else:
      next_url = util.get_next_url(auth_params['next'])
    # The first time in opens the tour of the clubs; closing it goes on.
    # Members the admin added have an account before their first time.
    if is_new or is_first:
      return flask.redirect(flask.url_for('club_tour', first=1, next=next_url))
    return flask.redirect(next_url)
  flask.flash(i18n.gettext('Αυτός ο λογαριασμός δεν μπορεί να μπει.'), category='danger')
  return flask.redirect(flask.url_for('signin'))
