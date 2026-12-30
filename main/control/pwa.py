"""Everything for installing Poures Club as an app (PWA).

The manifest, the service worker, the iPhone launch screens and the install
dialog's pictures are all served by the app, so a deploy is all it takes.
"""

import flask

import app_key
import auth
import clubs as club_keys
import config
import family
import i18n
import iphone
import og_image
import slam_store
import util

from main import app
from .family import family_guest
from .family import looked_after
from .logo import logo_url
from .notify import push_bell_key

_ = i18n.gettext

APP_HIDE_DAYS = 7


def install_state():
  """Who sees the install prompts: signed-in members who haven't installed the
  app. show: the header chip and the menu item, always there until they install.
  auto: the homepage card and the phone popup, which stay away for
  APP_HIDE_DAYS after they close one."""
  if not auth.is_logged_in():
    return {'show': False, 'auto': False}
  user_db = auth.current_user_db()
  if not user_db or user_db.app_installed:
    return {'show': False, 'auto': False}
  hidden = user_db.app_hidden
  return {'show': True, 'auto': not hidden or (slam_store.today() - hidden).days >= APP_HIDE_DAYS}


app.jinja_env.globals['install_state'] = install_state


@app.route('/app/state/', methods=['POST'])
@auth.login_required
def pwa_install_state():
  """The page reports {"state": "hidden"} when the player closes the prompt and
  {"state": "installed"} once the app is installed or opened as an app."""
  data = flask.request.get_json(silent=True) or {}
  state = data.get('state')
  if state not in ('hidden', 'installed'):
    flask.abort(400)
  user_db = auth.current_user_db()
  if state == 'hidden':
    user_db.app_hidden = slam_store.today()
  elif not user_db.app_installed:
    user_db.app_installed = slam_store.today()
  user_db.put()
  return flask.jsonify({'state': state})


def app_signin_url():
  """In with one tap, back to this page, and in for good: nobody types a password on a phone
  twice."""
  service = 'google' if config.CONFIG_DB.has_google else 'gae'
  return flask.url_for('signin_' + service, next=flask.request.path, remember='true')


def app_rings():
  """Whether there are notifications of the club for whoever is looking."""
  return bool(push_bell_key()) and not looked_after()


def app_takes_login():
  """Whether the app that this page can put on an iPhone opens with them in it (app_key.py)."""
  return bool(auth.current_user_db()) and iphone.maybe_app(flask.request.user_agent.string)


def app_last():
  """The step that is left in the app of an iPhone (bit/app_last.html): 'signin', 'push' or ''."""
  if not iphone.maybe_app(flask.request.user_agent.string):
    return ''
  # Not over a page that asks for something itself.
  asks = flask.request.endpoint in ('signin', 'club_tour')
  if asks or flask.request.path.startswith(family.HOME):
    return ''
  if app_rings():
    return 'push'
  return '' if auth.account_db() or family_guest() else 'signin'


app.jinja_env.globals.update(
  app_last=app_last, app_signin_url=app_signin_url, app_takes_login=app_takes_login
)


@app.before_request
def app_opens_with_key():
  """The first time that the app of an iPhone opens, with the login that came along. A key
  that opens never stays in the address of a page: whoever shares that would give it away."""
  key = flask.request.args.get(app_key.PARAM)
  user_db = app_key.owner(key) if key and flask.request.endpoint == 'welcome' else None
  if not user_db:
    return None
  if not auth.account_db() and not family_guest() and auth.come_in(user_db):
    app_key.spend(user_db)
  return flask.redirect(flask.url_for('welcome', utm_source='app'))


def brand():
  return config.BRAND_NAME


def png(data, max_age):
  response = flask.make_response(data)
  response.headers['Content-Type'] = 'image/png'
  response.headers['Cache-Control'] = 'public, max-age=%d' % max_age
  return response


@app.route('/manifest.json')
def pwa_manifest():
  """app=1: for whoever is in, on an iPhone. Theirs has a key in it (app_key.py)."""
  own = bool(util.param('app'))
  user_db = auth.current_user_db() if own else None
  key = {app_key.PARAM: app_key.make(user_db)} if user_db else {}
  picture = '/og/install/%%s.png?lang=%s&v=%s' % (i18n.get_lang(), config.CURRENT_VERSION_ID)
  icon = logo_url('icon', 192)
  manifest = {
    'id': '/',
    'name': brand(),
    'short_name': 'Poures',
    'description': _('Βαθμολογία Elo, αγώνες και κανόνες του Poures Club.'),
    'lang': i18n.get_lang(),
    'start_url': flask.url_for('welcome', utm_source='app', **key),
    'scope': '/',
    'display': 'standalone',
    'display_override': ['standalone', 'minimal-ui'],
    'orientation': 'portrait',
    'background_color': '#f1f3f5',
    'theme_color': '#ffffff',
    'categories': ['sports'],
    'prefer_related_applications': False,
    'launch_handler': {'client_mode': 'navigate-existing'},
    'icons': [
      {'src': logo_url('logo', 192), 'sizes': '192x192', 'type': 'image/png', 'purpose': 'any'},
      {'src': logo_url('logo', 512), 'sizes': '512x512', 'type': 'image/png', 'purpose': 'any'},
      {
        'src': logo_url('icon', 192),
        'sizes': '192x192',
        'type': 'image/png',
        'purpose': 'maskable',
      },
      {
        'src': logo_url('icon', 512),
        'sizes': '512x512',
        'type': 'image/png',
        'purpose': 'maskable',
      },
      {'src': logo_url(), 'sizes': 'any', 'type': 'image/svg+xml', 'purpose': 'any'},
    ],
    'shortcuts': [
      {
        'name': _('Νέος αγώνας'),
        'short_name': _('Αγώνας'),
        'url': '/submit/?utm_source=app-shortcut',
        'icons': [{'src': icon, 'sizes': '192x192', 'type': 'image/png'}],
      },
      {
        'name': _('Βαθμολογία'),
        # On to the homepage for those who have the ranking there.
        'url': '/clubs/tennis/?utm_source=app-shortcut',
        'icons': [{'src': icon, 'sizes': '192x192', 'type': 'image/png'}],
      },
      {
        'name': _('Εξέλιξη'),
        'url': '/progress/?utm_source=app-shortcut',
        'icons': [{'src': icon, 'sizes': '192x192', 'type': 'image/png'}],
      },
      {
        'name': _('Κανόνες'),
        'url': '/rules/?utm_source=app-shortcut',
        'icons': [{'src': icon, 'sizes': '192x192', 'type': 'image/png'}],
      },
    ],
    'screenshots': [
      {
        'src': picture % 'narrow',
        'sizes': '1080x1920',
        'type': 'image/png',
        'form_factor': 'narrow',
        'label': brand(),
      },
      {
        'src': picture % 'wide',
        'sizes': '1200x630',
        'type': 'image/png',
        'form_factor': 'wide',
        'label': brand(),
      },
    ],
  }
  response = flask.jsonify(manifest)
  response.headers['Content-Type'] = 'application/manifest+json'
  response.headers['Cache-Control'] = 'private, no-store' if own else 'public, max-age=3600'
  return response


@app.route('/sw.js')
def pwa_service_worker():
  response = flask.make_response(
    flask.render_template(
      'sw.js', version=config.CURRENT_VERSION_ID, logo_png=logo_url('icon', 192)
    )
  )
  response.headers['Content-Type'] = 'text/javascript; charset=utf-8'
  response.headers['Cache-Control'] = 'no-cache'
  response.headers['Service-Worker-Allowed'] = '/'
  return response


@app.route('/og/splash/<int:width>x<int:height>.png')
def pwa_splash(width, height):
  if (width, height) not in og_image.SPLASH_SIZES:
    flask.abort(404)
  return png(og_image.splash(width, height, brand=brand()), 7 * 86400)


@app.route('/og/install/<any(narrow, wide):shape>.png')
def pwa_install_picture(shape):
  """What the install dialog shows: all of Poures, tennis first, not just the
  ranking (Lipis, 2026-12-22). narrow is for phones, wide for computers. The
  language is in the address, so no cache mixes the two."""
  lang = flask.request.args.get('lang')
  if lang in i18n.LANGUAGES:
    flask.g.lang = lang
  year = config.FOUNDED_YEAR
  kicker = _('Από το {year}', year=year)
  shown = [club for club in club_keys.CLUBS if club[0] in club_keys.in_public(club_keys.KEYS)]
  if shape == 'narrow':
    clubs = [(icon, _(name)) for _key, icon, name in shown]
    return png(og_image.club_screenshot(clubs, brand=brand(), kicker=kicker), 86400)
  return png(
    og_image.render(
      brand(),
      kicker=kicker,
      subtitle=_('Τένις με Elo και ό,τι άλλο παίζουμε μαζί από το {year}.', year=year),
      icons=[icon for _key, icon, _name in shown],
      brand=brand(),
    ),
    86400,
  )


@app.route('/app/')
def pwa_install_page():
  """step=screen: the way to the Home Screen of an iPhone, for whoever doesn't sign in."""
  agent, accepted = flask.request.user_agent.string, flask.request.accept_languages
  if app_takes_login() and flask.request.headers.get('HX-Request'):
    # A full load, because the key is in the manifest and that stays when a page is swapped
    # in: from a tab that has been open for days it wouldn't open any more.
    address = flask.url_for('pwa_install_page', **flask.request.args)
    return '', 204, {'HX-Redirect': address, 'Vary': 'HX-Request'}
  signed_in = auth.account_db() or family_guest()
  return flask.render_template(
    'app.html',
    title=_('Εφαρμογή'),
    html_class='app-page',
    guide=iphone.guide(agent, accepted.values()),
    signed_in=bool(signed_in),
    rings=not signed_in or app_rings(),
    no_signin=util.param('step') == 'screen',
    description=_(
      'Βάλε το {brand} στην οθόνη του κινητού σου: iPhone, Android και υπολογιστής.', brand=brand()
    ),
  )
