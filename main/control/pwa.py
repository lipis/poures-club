"""Everything for installing Poures Club as an app (PWA).

The manifest, the service worker, the iPhone launch screens and the install
dialog's pictures are all served by the app, so a deploy is all it takes.
"""

import flask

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


def nothing_opens():
  """Whether this is no page for anything that opens by itself: in the house of a family, and
  over what somebody is writing to the support."""
  return flask.request.path.startswith((family.HOME, '/support/'))


def install_state():
  """Who sees the install prompts: signed-in members who haven't installed the
  app. show: the header chip and the menu item, always there until they install.
  auto: the homepage card and the phone popup, which stay away for
  APP_HIDE_DAYS after they close one, and where nothing_opens()."""
  if not auth.is_logged_in():
    return {'show': False, 'auto': False}
  user_db = auth.current_user_db()
  if not user_db or user_db.app_installed:
    return {'show': False, 'auto': False}
  hidden = user_db.app_hidden
  auto = not hidden or (slam_store.today() - hidden).days >= APP_HIDE_DAYS
  return {'show': True, 'auto': auto and not nothing_opens()}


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
  """In with one tap, and back to this page."""
  service = 'google' if config.CONFIG_DB.has_google else 'gae'
  return auth.url_for_signin(service, flask.request.path)


def app_rings():
  """Whether there are notifications of the club for whoever is looking."""
  return bool(push_bell_key()) and not looked_after()


def app_last():
  """The step that is left in the app of an iPhone (bit/app_last.html): 'signin', 'push' or ''."""
  if not iphone.maybe_app(flask.request.user_agent.string):
    return ''
  # Not over a page that asks for something itself.
  if flask.request.endpoint in ('signin', 'club_tour') or nothing_opens():
    return ''
  if app_rings():
    return 'push'
  return '' if auth.account_db() or family_guest() else 'signin'


def push_denied(in_app=False):
  """Where the notifications open again, for whoever has said no to them on this device.
  in_app: in the app of an iPhone or an iPad."""
  if in_app or iphone.browser_of(flask.request.user_agent.string):
    return _('Ανοίγουν όποτε θες από τις Ρυθμίσεις: Γνωστοποιήσεις › Poures.')
  return _('Είναι κλειστές για το site στις ρυθμίσεις του browser. Άνοιξέ τες από εκεί.')


app.jinja_env.globals.update(
  app_last=app_last, app_signin_url=app_signin_url, push_denied=push_denied
)


def brand():
  return config.BRAND_NAME


def png(data, max_age):
  response = flask.make_response(data)
  response.headers['Content-Type'] = 'image/png'
  response.headers['Cache-Control'] = 'public, max-age=%d' % max_age
  return response


@app.route('/manifest.json')
def pwa_manifest():
  picture = '/og/install/%%s.png?lang=%s&v=%s' % (i18n.get_lang(), config.CURRENT_VERSION_ID)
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
