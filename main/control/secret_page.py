"""The addresses of the personal pages (secret_pages.py), who gets in, the tap that opens
or closes one, and the form that gives it another address. In the code they are under
/@<key>/; here that becomes their words in every url_for(), and their words become that
in every request."""

import functools

import flask
import flask_wtf
from google.appengine.ext import ndb

import auth
import config
import eggs
import model
import my_runs
import secret_pages
import slam_store
import util

from main import app
from .history import viewer

INNER = '/@'
LONGEST = 40  # letters of an address


@functools.lru_cache(maxsize=4)
def words_with(secret):
  return secret_pages.all_words(secret)


def words_of(key):
  """The words in the address of a page: what an admin gave it, or the two it starts
  with. A picture that has the address on it needs them in its version."""
  page_db = model.SecretPage.get_by_id(key)
  return page_db and page_db.words or words_with(config.SECRET_KEY)[key]


@functools.cache
def site_words():
  """What the addresses of the rest of the site start with."""
  return {rule.rule.split('/')[1] for rule in app.url_map.iter_rules()}


def page_title(key):
  """What the tab of the browser says: 'Sleepy potato'."""
  return words_of(key).replace('-', ' ').capitalize()


def page_at(path):
  """(key, the rest of the path) of a path like /sleepy-potato/..., or (None, '')."""
  first, slash, rest = path.lstrip('/').partition('/')
  # Without its last slash the address is sent to the one that has it, as always. The
  # rest of the site doesn't have to ask the datastore.
  if slash and '-' in first and first not in site_words():
    ndb.get_multi([ndb.Key(model.SecretPage, key) for key in secret_pages.PAGES])  # in one go
    for key in secret_pages.PAGES:
      if words_of(key) == first.lower():
        return key, rest.lstrip('/')
  return None, ''


real_adapter = app.create_url_adapter
real_url_for = app.url_for


def create_url_adapter(request):
  adapter = real_adapter(request)
  if request is not None:
    key, rest = page_at(request.path)
    if key:
      adapter.path_info = '%s%s/%s' % (INNER, key, rest)
  return adapter


def url_for(endpoint, **values):
  url = real_url_for(endpoint, **values)
  before, inner, rest = url.partition(INNER)
  key, slash, rest = rest.partition('/')
  # In the path, not in the ?next= of another page.
  if inner and key in secret_pages.PAGES and '?' not in before:
    return '%s/%s%s%s' % (before, words_of(key), slash, rest)
  return url


app.create_url_adapter = create_url_adapter
app.url_for = url_for
app.jinja_env.globals['url_for'] = url_for


def key_of(endpoint):
  """The key of the page that an endpoint is a part of, or None."""
  rule = next(app.url_map.iter_rules(endpoint), None) if endpoint else None
  key = rule.rule[len(INNER) :].partition('/')[0] if rule and rule.rule.startswith(INNER) else None
  return key if key in secret_pages.PAGES else None


def is_open(key):
  page_db = model.SecretPage.get_by_id(key)
  return bool(page_db and page_db.open)


# The parts of a page that some more people see, also while it is closed: {endpoint:
# whether they do, of who is looking and what is in the address}. See control/band.py.
ALSO = {}


def may_open(endpoint, user_db, **args):
  """Whether user_db gets into a page: always, if it isn't one of the secret ones."""
  key = key_of(endpoint)
  if not key or is_open(key) or secret_pages.always_sees(key, user_db):
    return True
  return endpoint in ALSO and bool(ALSO[endpoint](user_db, **args))


@app.before_request
def only_who_may():
  if flask.request.path.startswith(INNER):
    flask.abort(404)
  # The rest of the site doesn't have to ask who is looking.
  endpoint = flask.request.endpoint
  if key_of(endpoint) and not may_open(endpoint, viewer(), **flask.request.view_args):
    flask.abort(404)


@app.after_request
def never_shared_copies(response):
  """No cache on the way keeps a page or its pictures: they would outlive its closing."""
  if key_of(flask.request.endpoint):
    response.cache_control.public = None
    response.cache_control.private = True
  return response


class TapForm(flask_wtf.FlaskForm):
  """Only for the CSRF token. It outlasts a page left open for days: Share sends the
  link either way, so the page has to open too."""

  class Meta:
    csrf_time_limit = 7 * 24 * 60 * 60  # seconds


def bar():
  """What the bar on top of the page needs (macro/secret.html), or None for whoever
  only has the address."""
  key = key_of(flask.request.endpoint)
  me = viewer()
  if not key or not secret_pages.always_sees(key, me):
    return None
  return {
    'key': key,
    'open': is_open(key),
    'mine': secret_pages.may_share(key, me),
    'alone': not secret_pages.PAGES[key],  # it is about somebody without an account
    'form': TapForm(),
  }


def is_closed_page():
  """Whether this is a page whose address leads nowhere for the others."""
  key = key_of(flask.request.endpoint)
  return bool(key) and not is_open(key)


app.jinja_env.globals['secret_bar'] = bar
app.jinja_env.globals['secret_closed'] = is_closed_page


@app.route('/profile/page/<any(%s):key>/' % ', '.join(secret_pages.PAGES), methods=['POST'])
@auth.login_required
def secret_page_save(key):
  """Opens the page or closes it. Only whoever it is about, see may_share()."""
  if not secret_pages.may_share(key, auth.current_user_db()):
    flask.abort(404)
  if not TapForm().validate_on_submit():
    flask.abort(400)
  save(key, open=flask.request.form.get('open') == '1')
  return '', 204


@ndb.transactional
def save(key, **values):
  page_db = model.SecretPage.get_by_id(key) or model.SecretPage(id=key)
  page_db.populate(**values)
  page_db.put()


@app.route('/admin/hidden/<any(%s):key>/' % ', '.join(secret_pages.PAGES), methods=['POST'])
@auth.admin_required
def secret_page_move(key):
  """Gives the page another address, however it was typed: 'Sleepy Potato' will do. The
  old one leads nowhere from then on."""
  if not may_open(endpoint_of(key), auth.current_user_db()):
    flask.abort(404)
  if not TapForm().validate_on_submit():
    flask.abort(400)
  words = util.to_username(flask.request.form.get('words', '')).replace('.', '-')
  others = [other for other in secret_pages.PAGES if other != key]
  taken = {words_of(other) for other in others}
  taken.update(words_with(config.SECRET_KEY)[other] for other in others)
  if '-' not in words or len(words) > LONGEST:
    flask.flash(
      'An address takes two words or more, so that nobody guesses it, and up to %d letters.'
      % LONGEST,
      category='danger',
    )
  elif words in taken or words in site_words():
    flask.flash('/%s/ is another page.' % words, category='danger')
  elif words != words_of(key):
    save(key, words=words)
    flask.flash('The page is at /%s/ now.' % words, category='success')
  return flask.redirect(flask.url_for('admin_hidden'))


###############################################################################
# The easter egg: three taps on the photo of a member
###############################################################################
def egg_pages():
  """{key: the username} of the pages an egg opens right now: the open ones, and
  /42195/, which always is."""
  pages = {eggs.RUNS: my_runs.OWNER}
  pages.update((key, name) for key, name in secret_pages.PAGES.items() if is_open(key))
  return pages


@app.route('/profile/photo/<username>/', methods=['POST'])
def photo_tapped(username):
  """Where three taps on the photo of a member lead: {} for nowhere. The page of the
  member doesn't say it, so that nobody reads it there."""
  me = viewer()
  if not eggs.is_on(me):
    flask.abort(404)
  key = next((key for key, name in egg_pages().items() if name == username.lower()), None)
  owner_db = model.User.get_by('username', username) if key else None
  if not owner_db or not owner_db.active:
    return flask.jsonify({})
  if me and me.key != owner_db.key:
    eggs.found_page(me.key, key, slam_store.today())
  return flask.jsonify({'url': flask.url_for(endpoint_of(key))})


def endpoint_of(key):
  if key == eggs.RUNS:
    return 'my_runs_page'
  rule = '%s%s/' % (INNER, key)
  return next(
    one.endpoint for one in app.url_map.iter_rules() if one.rule == rule and 'GET' in one.methods
  )
