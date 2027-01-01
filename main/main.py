from google.appengine.api import wrap_wsgi_app
import flask
import flask_wtf
import markupsafe

import assets
import captains
import clubs
import config
import former
import i18n
import og_image
import poker_club
import ready_made
import recency
import seasons
import util


app = flask.Flask(__name__)
app.config.from_object(config)

# gae-init's template style: a line starting with # is a statement (# if, # for),
# much easier on the eye than {% %} everywhere; ## starts a comment.
app.jinja_env.line_statement_prefix = '#'
app.jinja_env.line_comment_prefix = '##'
if config.PRODUCTION:
  app.jinja_env.bytecode_cache = ready_made.ReadyMade()
app.jinja_env.globals.update(
  check_form_fields=util.check_form_fields,
  _=i18n.gettext,
  plural=i18n.plural,
  counted=i18n.counted,
  get_lang=i18n.get_lang,
  languages=i18n.SWITCH,
  surface_name=i18n.surface_name,
  months_short=i18n.months_short,
  splash_devices=og_image.SPLASH_DEVICES,
  is_iterable=util.is_iterable,
  slugify=util.slugify,
  update_query_argument=util.update_query_argument,
  undo_form=flask_wtf.FlaskForm,  # only the CSRF token
)


def founder_title():
  return i18n.gettext('Ιδρυτής των Πουρέδων, εκεί από το {year}', year=config.FOUNDED_YEAR)


def founder_name(user_db, text):
  """A name on the club pages; a founder's stays plain but carries the
  founder title on hover. The mark itself is on the avatar (founder_avatar)."""
  text = '' if text is None else text
  if not getattr(user_db, 'founder', False):
    return markupsafe.escape(text)
  return markupsafe.Markup('<span class="founder-name" title="%s">%s</span>') % (
    founder_title(),
    text,
  )


def once(name, key, compute):
  """compute() once per page for the same key. The lists show the same few
  members again and again, and that adds up: a member read from ndb's own
  cache, or an address from url_for, costs as much as the rest of the row."""
  seen = flask.g.setdefault(name, {})
  try:
    return seen[key]
  except KeyError:
    seen[key] = value = compute()
    return value


def member(key):
  """former.member() for the templates."""
  return once('members', key, lambda: former.member(key))


def player_href(user_db):
  """` href="/username/"` for a link to a member's page, or nothing for a
  former (deleted) member, so `<a{{player_href(p)}}>` just isn't a link."""
  username = getattr(user_db, 'username', None)
  if not username:
    return ''
  return once(
    'player_hrefs',
    username,
    lambda: markupsafe.Markup(' href="%s"') % flask.url_for('player_profile', username=username),
  )


def founder_avatar(user_db, caller):
  """Wraps a founder's avatar so the founder mark sits inside it: a gold
  corner fading out on the diagonal from the top-left. Everyone else's
  avatar is left exactly as it is."""
  img = caller()
  if not getattr(user_db, 'founder', False):
    return img
  return markupsafe.Markup(
    '<span class="founder-avatar" title="%s">%s<span class="founder-badge"></span></span>'
  ) % (founder_title(), img)


def recency_meter(seen):
  """Four small bars after a name in the ranking: more lit, more recent
  their last match (recency.level). No date on show, only on hover."""
  import slam_store

  today = slam_store.today()
  bars = recency.level(seen, today)
  if not bars:
    return ''
  days = recency.days_since(seen, today)
  if days == 0:
    title = i18n.gettext('Τελευταίος αγώνας σήμερα')
  elif days == 1:
    title = i18n.gettext('Τελευταίος αγώνας χθες')
  else:
    title = i18n.gettext('Τελευταίος αγώνας πριν {days} μέρες', days=days)
  return markupsafe.Markup(
    '<span class="recency recency-%d" title="%s" aria-label="%s">%s</span>'
  ) % (bars, title, title, markupsafe.Markup('<i></i>' * recency.BARS))


def poker_christmas():
  """Do the trees and lights go on this page? (bit/christmas.html)"""
  import slam_store

  return seasons.poker_christmas(flask.request.endpoint, slam_store.today())


def christmas_now():
  """Are the decorations of Christmas up? Anywhere: poker_christmas() is for the poker pages."""
  import slam_store

  return seasons.christmas(slam_store.today())


def snow_now():
  """Is there snow in the air, over the houses and the mountains?"""
  import slam_store

  return seasons.holidays(slam_store.today())


def season_now():
  """The season outside the houses of the poker places (macro/poker_home.html)."""
  import slam_store

  return seasons.season(slam_store.today())


def year_now():
  """The year in Greece, for the footer."""
  import slam_store

  return slam_store.today().year


def club_elos(user_db):
  """{club key: Elo} of a member, for the club tags (bit/user_tags.html)."""
  import club_elo

  return club_elo.of(user_db)


def closed_clubs():
  """The clubs of which whoever is looking only knows the door (bit/user_tags.html)."""
  import poker_store

  return poker_store.closed_clubs(auth.current_user_db())


def unheard_clubs():
  """The clubs that nobody tells whoever is looking about."""
  import poker_store

  return poker_store.unheard_clubs(auth.current_user_db())


app.jinja_env.globals['asset'] = assets.asset
app.jinja_env.globals['captain_title'] = captains.title
app.jinja_env.globals['captain_words'] = captains.words
app.jinja_env.globals['christmas_now'] = christmas_now
app.jinja_env.globals['closed_clubs'] = closed_clubs
app.jinja_env.globals['club_elos'] = club_elos
app.jinja_env.globals['founder_name'] = founder_name
app.jinja_env.globals['member'] = member
app.jinja_env.globals['player_href'] = player_href
app.jinja_env.globals['poker_christmas'] = poker_christmas
app.jinja_env.globals['poker_pub'] = poker_club.PUB
app.jinja_env.globals['poker_owner'] = '%s “%s” %s' % poker_club.OWNER
app.jinja_env.globals['recency_meter'] = recency_meter
app.jinja_env.globals['season_now'] = season_now
app.jinja_env.globals['snow_now'] = snow_now
app.jinja_env.globals['unheard_clubs'] = unheard_clubs
app.jinja_env.globals['year_now'] = year_now
app.jinja_env.globals['founder_avatar'] = founder_avatar
app.jinja_env.globals['founder_title'] = founder_title
app.jinja_env.filters['capitals'] = og_image._caps
app.jinja_env.filters['date_text'] = i18n.as_filter(i18n.format_date)
app.jinja_env.filters['num'] = i18n.as_filter(i18n.format_number)
app.jinja_env.filters['euros'] = i18n.as_filter(i18n.format_euros)
app.jinja_env.filters['phone'] = util.phone_filter

# Imported after app exists: each of these does `from main import app` to
# register its routes. Flask's circular import, the gae-init way (no blueprints).
import auth
import control
import model
import task

from api import helpers

# gae-init's REST API: flask-restful under /api/v1, JSON with cursors for paging.
api_v1 = helpers.Api(app, prefix='/api/v1')

import api.v1


def load_config_db():
  """Load the datastore Config on the first request.

  The App Engine APIs need a request, so this can't run at import time like
  it did on Python 2."""
  if config.CONFIG_DB_LOADED:
    return
  config.load_config_db()
  import migrate

  migrate.tennis_from_player(config.CONFIG_DB)
  migrate.phones(config.CONFIG_DB)
  migrate.band_page(config.CONFIG_DB)
  migrate.one_username(config.CONFIG_DB)
  migrate.said_yes(config.CONFIG_DB)
  migrate.chess_flags(config.CONFIG_DB)
  migrate.rule_ideas(config.CONFIG_DB)
  migrate.support_job(config.CONFIG_DB)
  app.config.update(
    CONFIG_DB=config.CONFIG_DB,
    SECRET_KEY=config.SECRET_KEY,
  )
  app.secret_key = config.SECRET_KEY


# Wraps the whole WSGI stack, so /old/ (its own Flask app) gets the Config too.
class ConfigMiddleware:
  def __init__(self, wsgi_app):
    self.wsgi_app = wsgi_app

  def __call__(self, environ, start_response):
    load_config_db()
    return self.wsgi_app(environ, start_response)


if config.DEVELOPMENT and not config.TESTING:
  from werkzeug import debug

  try:
    app.wsgi_app = debug.DebuggedApplication(
      app.wsgi_app,
      evalex=True,
      pin_security=False,
    )
  except TypeError:
    app.wsgi_app = debug.DebuggedApplication(app.wsgi_app, evalex=True)
  app.testing = False


import old

app.wsgi_app = ConfigMiddleware(old.PathDispatch(app.wsgi_app))
if not config.LOCAL_STUBS:
  # On App Engine: bundled services (ndb, deferred, users, ...).
  app.wsgi_app = wrap_wsgi_app(app.wsgi_app, use_deferred=True)
