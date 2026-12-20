"""Everything for installing Poures Club as an app (PWA).

The manifest, the service worker, the iPhone launch screens and the install
dialog's screenshot are all served by the app, so a deploy is all it takes.
"""

from datetime import date

import flask

import auth
import clubs
import config
import i18n
import model
import og_image

from main import app
from .logo import logo_url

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
  return {'show': True, 'auto': not hidden or (date.today() - hidden).days >= APP_HIDE_DAYS}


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
    user_db.app_hidden = date.today()
  elif not user_db.app_installed:
    user_db.app_installed = date.today()
  user_db.put()
  return flask.jsonify({'state': state})


def brand():
  return config.CONFIG_DB.brand_name


def png(data, max_age):
  response = flask.make_response(data)
  response.headers['Content-Type'] = 'image/png'
  response.headers['Cache-Control'] = 'public, max-age=%d' % max_age
  return response


# App store categories for the main activity (Admin > Config).
MIND_GAMES = ('chess', 'poker', 'warcraft3')


def categories():
  main = clubs.main()
  if main in MIND_GAMES:
    return ['games', 'sports']
  if main == clubs.AGENTS:
    return ['productivity']
  return ['sports']


@app.route('/manifest.json')
def pwa_manifest():
  version = config.CURRENT_VERSION_ID
  icon = logo_url('icon', 192)
  manifest = {
    'id': '/',
    'name': brand(),
    'short_name': 'Poures',
    'description': _('Βαθμολογία Elo, αγώνες και κανόνες του Poures Club.'),
    'lang': i18n.get_lang(),
    'start_url': '/?utm_source=app',
    'scope': '/',
    'display': 'standalone',
    'display_override': ['standalone', 'minimal-ui'],
    'orientation': 'portrait',
    'background_color': '#f1f3f5',
    'theme_color': '#ffffff',
    'categories': categories(),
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
        'url': '/?utm_source=app-shortcut',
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
        'src': '/og/screenshot/ranking.png?v=%s' % version,
        'sizes': '1080x1920',
        'type': 'image/png',
        'form_factor': 'narrow',
        'label': _('Βαθμολογία'),
      },
      {
        'src': '/og/home.png?v=%s' % version,
        'sizes': '1200x630',
        'type': 'image/png',
        'form_factor': 'wide',
        'label': brand(),
      },
    ],
  }
  response = flask.jsonify(manifest)
  response.headers['Content-Type'] = 'application/manifest+json'
  response.headers['Cache-Control'] = 'public, max-age=3600'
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


@app.route('/og/screenshot/ranking.png')
def pwa_screenshot():
  player_dbs = model.User.by_rank(20)
  rows = [
    (p.rank, p.nickname or p.name, i18n.format_number(p.elo))
    for p in player_dbs
    if p.elo > 0 and p.active
  ]
  return png(og_image.ranking_screenshot(rows, brand=brand(), heading='Βαθμολογία'), 3600)


@app.route('/app/')
def pwa_install_page():
  return flask.render_template(
    'app.html',
    title=_('Εφαρμογή'),
    html_class='app-page',
    description=_(
      'Βάλε το {brand} στην οθόνη του κινητού σου: iPhone, Android και υπολογιστής.', brand=brand()
    ),
  )
