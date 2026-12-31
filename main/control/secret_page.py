"""The addresses of the personal pages (secret_pages.py), who gets in, the switch that
makes one public, the link that an admin sends, and the forms that give a page another
address and say whose it is. In the code they are under /@<key>/; here that becomes their
words in every url_for(), and their words become that in every request.

The link to a private page has a seal behind the words. Whoever comes with one gets it in
all the addresses of the page too, its pictures and what a chat reads of it, so nobody has
to be remembered. It opens what the admin had in front of them and what is under it in the
code, only to look at. Whoever may be there anyway is sent to the address without it.

A page that somebody is picked for (athlete_pages.py) has its key in its address too, and one
endpoint for all of them. So everywhere here, and for whoever asks, the key stands behind it, as
in 'athlete_page@athlete-7': url_for() takes that as well."""

import functools
import hmac
from datetime import datetime
from datetime import timedelta

import flask
import flask_wtf
from google.appengine.ext import ndb
from werkzeug.exceptions import MethodNotAllowed
from werkzeug.routing import BaseConverter

import auth
import config
import eggs
import model
import my_runs
from once import once
import own_pages
import secret_pages
import slam_store
import util

from main import app
from .history import viewer

INNER = '/@'
AT = '@'  # between an endpoint and the key of the page that it is asked for
GIVEN = '<given:key>'  # the key in the addresses of those pages, as it is in the code
LONGEST = 40  # letters of an address
NEW_FOR = timedelta(days=7)


class GivenKey(BaseConverter):
  """The key of a page that somebody is picked for."""

  regex = secret_pages.ANY_ATHLETE


class PageKey(BaseConverter):
  """Any of them."""

  regex = '|'.join([*secret_pages.PAGES, secret_pages.ANY_ATHLETE])


app.url_map.converters.update(given=GivenKey, page=PageKey)


@functools.lru_cache(maxsize=4)
def words_with(secret):
  return secret_pages.all_words(secret)


def words_of(key, page_db=None):
  """The words in the address of a page: what an admin gave it, or the two it starts
  with. A picture that has the address on it needs them in its version."""
  page_db = page_db or model.SecretPage.get_by_id(key)
  return page_db and page_db.words or words_with(config.SECRET_KEY)[key]


@functools.cache
def site_words():
  """What the addresses of the rest of the site start with."""
  return {rule.rule.split('/')[1] for rule in app.url_map.iter_rules()}


def page_title(key):
  """What the tab of the browser says: 'Sleepy potato'."""
  return words_of(key).replace('-', ' ').capitalize()


def key_in(address):
  """The key of the page that an address in the code is a part of, or None."""
  key = address[len(INNER) :].partition('/')[0] if address.startswith(INNER) else None
  return key if secret_pages.is_page(key) else None


# The parts of a page that some more people see, also while it is private: {how their
# addresses start in the code: whether somebody does}. See control/band.py.
ALSO = {}


def sealed_words(part):
  """What the address of a link starts with that opens a part of a page, or all of it:
  /@road/ is all of that one."""
  return secret_pages.sealed(config.SECRET_KEY, part, words_of(key_in(part)))


def page_at(path):
  """(key, the part that its seal opens or '', the rest of the path) of a path like
  /sleepy-potato/..., or (None, '', '')."""
  first, slash, rest = path.lstrip('/').partition('/')
  first, rest = first.lower(), rest.lstrip('/')
  # Without its last slash the address is sent to the one that has it, as always. The
  # rest of the site doesn't have to ask the datastore.
  if slash and '-' in first and first not in site_words():
    pages = dict.fromkeys(secret_pages.PAGES) | secret_pages.saved()
    for key, page_db in pages.items():
      words = page_db and page_db.words or words_with(config.SECRET_KEY)[key]
      whole = '%s%s/' % (INNER, key)
      if first == words:
        return key, '', rest
      if first.startswith(words + '-'):
        for part in (whole, *(part for part in ALSO if part.startswith(whole))):
          if hmac.compare_digest(first.encode(), sealed_words(part).encode()):
            return key, part, rest
  return None, '', ''


real_adapter = app.create_url_adapter
real_url_for = app.url_for


def create_url_adapter(request):
  adapter = real_adapter(request)
  if request is not None:
    key, request.sealed_part, rest = page_at(request.path)
    if key:
      adapter.path_info = '%s%s/%s' % (INNER, key, rest)
  return adapter


def sealed_part():
  """What the link opens that this request came with, '' without a seal."""
  return flask.request.sealed_part if flask.has_request_context() else ''


def url_for(endpoint, **values):
  endpoint, at, key = endpoint.partition(AT)
  url = real_url_for(endpoint, **values | {'key': key} if at else values)
  before, inner, rest = url.partition(INNER)
  key, slash, rest = rest.partition('/')
  # In the path, not in the ?next= of another page.
  if inner and secret_pages.is_page(key) and '?' not in before:
    part = sealed_part()
    words = sealed_words(part) if part and key_in(part) == key else words_of(key)
    return '%s/%s%s%s' % (before, words, slash, rest)
  return url


app.create_url_adapter = create_url_adapter
app.url_for = url_for
app.jinja_env.globals['url_for'] = url_for


def rule_of(endpoint):
  """The address of an endpoint as it is in the code, '' for none."""
  endpoint, _at, key = (endpoint or '').partition(AT)
  rule = next(app.url_map.iter_rules(endpoint), None) if endpoint else None
  return rule.rule.replace(GIVEN, key or GIVEN) if rule else ''


def here():
  """The endpoint of what was asked for, with the key behind it on a page that needs it."""
  endpoint = flask.request.endpoint
  if GIVEN in rule_of(endpoint):
    return endpoint + AT + flask.request.view_args['key']
  return endpoint


def key_of(endpoint):
  """The key of the page that an endpoint is a part of, or None."""
  return key_in(rule_of(endpoint))


def is_open(key):
  """Whether the page is public."""
  page_db = model.SecretPage.get_by_id(key)
  return bool(page_db and page_db.open and secret_pages.is_there(key, page_db))


def is_public(endpoint):
  """Whether an endpoint is a public page. What is under one is as open, but no profile
  leads there (the bus of control/band.py)."""
  key = key_of(endpoint)
  return bool(key) and endpoint == endpoint_of(key) and is_open(key)


def is_new(endpoint):
  """Whether its member made it public in the last week: then the bar on their profile says
  so (Lipis, 2026-12-27)."""
  page_db = model.SecretPage.get_by_id(key_of(endpoint)) if is_public(endpoint) else None
  return bool(page_db and page_db.opened and datetime.utcnow() - page_db.opened < NEW_FOR)


def may_see(address, user_db):
  """Whether user_db gets into what has this address in the code: always, if it isn't of
  one of the secret pages."""
  key = key_in(address)
  if not key or is_open(key) or secret_pages.always_sees(key, user_db):
    return True
  return any(address.startswith(part) and sees(user_db) for part, sees in ALSO.items())


def may_open(endpoint, user_db):
  return may_see(rule_of(endpoint), user_db)


def opens_here(endpoint):
  """The same for whoever is looking, also with the link that they came with."""
  address, part = rule_of(endpoint), sealed_part()
  return may_see(address, viewer()) or bool(part and address.startswith(part))


@app.before_request
def only_who_may():
  if flask.request.path.startswith(INNER):
    flask.abort(404)
  # A form sent to a page that takes none doesn't tell that the page is there, either.
  if isinstance(flask.request.routing_exception, MethodNotAllowed):
    key, _part, rest = page_at(flask.request.path)
    if key and not may_see('%s%s/%s' % (INNER, key, rest), viewer()):
      flask.abort(404)
  endpoint, part = here(), sealed_part()
  # The rest of the site doesn't have to ask who is looking.
  if not key_of(endpoint):
    return
  looks = flask.request.method in ('GET', 'HEAD')
  if part and looks and may_see(part, viewer()):
    rest = flask.request.full_path.lstrip('/').partition('/')[2].rstrip('?')
    return flask.redirect('/%s/%s' % (words_of(key_in(part)), rest))
  if not (opens_here(endpoint) if looks else may_open(endpoint, viewer())):
    flask.abort(404)


def in_search(endpoint):
  """Whether search engines may read an endpoint: only a page that is public and on the
  profile of its member (Lipis, 2026-12-28), never its pictures on their own. One that is
  on nobody's profile stays with whoever has the address."""
  return is_public(endpoint) and bool(secret_pages.member_of(key_of(endpoint)))


def open_keys():
  """The keys of the pages that are public, with one question to the datastore."""
  pages = secret_pages.saved()
  return sorted(
    (key for key, page_db in pages.items() if page_db.open),
    # Those of the code as they are there, and then the rest.
    key=lambda key: ([*secret_pages.PAGES, key].index(key), key),
  )


@once
def public_pages():
  """[(whose, its endpoint)] of those pages: what any visitor finds on a profile."""
  names = {secret_pages.member_of(key) for key in open_keys()} - {None}
  user_dbs = [db for db in map(model.User.known, sorted(names)) if db]
  return [(db, page) for db in user_dbs for page in own_pages.on_profile(db, None, is_public)]


def search_urls():
  """The addresses of the same, for the sitemap."""
  return [flask.url_for(page) for _user_db, page in public_pages()]


@app.after_request
def only_while_public(response):
  """No cache on the way keeps a page or its pictures, and no search engine reads what is
  private: they would still have it once it is private again. The error of a page that
  isn't there for them is the same as any other, so that it gives nothing away."""
  endpoint = here()
  if key_of(endpoint) and response.status_code != 404:
    response.cache_control.public = None
    response.cache_control.private = True
    if in_search(endpoint):
      response.headers.pop('X-Robots-Tag', None)
    else:
      response.headers['X-Robots-Tag'] = 'noindex, nofollow'
  return response


class TapForm(flask_wtf.FlaskForm):
  """Only for the CSRF token. It outlasts a page left open for days."""

  class Meta:
    csrf_time_limit = 7 * 24 * 60 * 60  # seconds


def bar():
  """What the bar on top of the page needs (macro/secret.html), or None for whoever
  only has the address."""
  key = key_of(here())
  me = viewer()
  if not key or not secret_pages.always_sees(key, me):
    return None
  return {
    'key': key,
    'public': is_open(key),
    'switch': secret_pages.has_switch(key, me),
    'mine': secret_pages.is_about(key, me),
    'alone': not secret_pages.member_of(key),  # on nobody's profile
    'given': secret_pages.is_given(key),
    'form': TapForm(),
  }


def is_private_page():
  """Whether this is a private page, whose address leads nowhere for the others."""
  key = key_of(here())
  return bool(key) and not is_open(key)


def link_to(endpoint, user_db):
  """The link to a personal page that an admin sends to whoever they want."""
  if not key_of(endpoint) or not user_db or not user_db.admin or not may_open(endpoint, user_db):
    return ''
  return link_of(endpoint)


def link_of(endpoint):
  """The link that opens a personal page for whoever gets it: with a seal while it is
  private."""
  key, part = key_of(endpoint), rule_of(endpoint)
  words = words_of(key) if is_open(key) else sealed_words(part)
  return '%s/%s/%s' % (util.site_root(), words, part[len('%s%s/' % (INNER, key)) :])


app.jinja_env.globals['secret_bar'] = bar
app.jinja_env.globals['secret_private'] = is_private_page
app.jinja_env.globals['secret_link'] = lambda: link_to(here(), viewer())


@app.route('/profile/page/<page:key>/', methods=['POST'])
@auth.login_required
def secret_page_save(key):
  """The switch of the page: public or private."""
  if not secret_pages.has_switch(key, auth.current_user_db()):
    flask.abort(404)
  if not TapForm().validate_on_submit():
    flask.abort(400)
  public = flask.request.form.get('open') == '1'
  if public != is_open(key):  # a tap in a tab from before doesn't make it new again
    save(key, open=public, opened=datetime.utcnow() if public else None)
  return flask.redirect(flask.url_for(endpoint_of(key)))


@ndb.transactional
def save(key, **values):
  page_db = model.SecretPage.get_by_id(key) or model.SecretPage(id=key)
  page_db.populate(**values)
  page_db.put()


def taken_words(but=None):
  """Those that are in some address, or that one of the pages started with. but: the key of the
  page that they may be of."""
  others = [key for key in secret_pages.keys() if key != but]
  return {words_of(key) for key in others} | {
    words for key, words in words_with(config.SECRET_KEY).items() if key != but
  }


@app.route('/admin/hidden/<page:key>/', methods=['POST'])
@auth.admin_required
def secret_page_move(key):
  """Gives the page another address, however it was typed: 'Sleepy Potato' will do. The
  old one leads nowhere from then on."""
  if key not in secret_pages.keys() or not may_open(endpoint_of(key), auth.current_user_db()):
    flask.abort(404)
  if not TapForm().validate_on_submit():
    flask.abort(400)
  words, taken = util.to_username(flask.request.form.get('words', '')), taken_words(but=key)
  words = words.replace('.', '-')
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


@app.route('/admin/hidden/<page:key>/member/', methods=['POST'])
@auth.admin_required
def secret_page_give(key):
  """Puts the page on the profile of a member, whom only the one who made it picks, and
  takes them there to see it. With nobody picked it is on no profile."""
  if not secret_pages.picks_member(key, auth.current_user_db()):
    flask.abort(404)
  if not TapForm().validate_on_submit():
    flask.abort(400)
  picked = flask.request.form.get('member', '')
  user_db = next((db for db in model.User.members() if str(db.key.id()) == picked), None)
  if picked and not user_db:
    flask.abort(400)
  save(key, user_key=user_db.key if user_db else None)
  if not user_db:
    flask.flash('The page is on nobody’s profile now.', category='success')
    return flask.redirect(flask.url_for('admin_hidden'))
  seen = ', and everyone sees it' if is_open(key) else ''
  flask.flash('Here it is, on the profile of %s%s.' % (user_db.nickname, seen), category='success')
  return flask.redirect(flask.url_for('player_profile', username=user_db.username))


###############################################################################
# The easter egg: three taps on the photo of a member
###############################################################################
def egg_pages():
  """{key: whose it is, as User.known_as} of the pages an egg opens right now: the public
  ones, and /42195/, which has no switch."""
  pages = {eggs.RUNS: my_runs.OWNER}
  pages.update((key, secret_pages.member_of(key)) for key in open_keys())
  return pages


@app.route('/profile/photo/<username>/', methods=['POST'])
def photo_tapped(username):
  """Where three taps on the photo of a member lead: {} for nowhere. The page of the
  member doesn't say it, so that nobody reads it there."""
  me = viewer()
  if not eggs.is_on(me):
    flask.abort(404)
  owner_db = model.User.get_by('username', username.lower())
  if not owner_db or not owner_db.active:
    return flask.jsonify({})
  key = next((key for key, name in egg_pages().items() if name == owner_db.known_as), None)
  if not key:
    return flask.jsonify({})
  if me and me.key != owner_db.key:
    eggs.found_page(me.key, key, slam_store.today())
  return flask.jsonify({'url': flask.url_for(endpoint_of(key))})


def endpoint_of(key):
  if key == eggs.RUNS:
    return 'my_runs_page'
  is_given = secret_pages.is_given(key)
  rule = '%s%s/' % (INNER, GIVEN if is_given else key)
  endpoint = next(
    one.endpoint for one in app.url_map.iter_rules() if one.rule == rule and 'GET' in one.methods
  )
  return endpoint + AT + key if is_given else endpoint
