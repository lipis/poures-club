# coding: utf-8
"""The club's own logo (Admin > Config) on every icon: the header and footer,
the favicon, the installed app's icons and launch screens, the emails and the
share images. With no upload everything keeps the Poures logo."""

from google.appengine.ext import ndb
import flask
import flask_wtf
import wtforms

import auth
import club_logo
import config
import model
import og_image

from main import app

# Long cache: every URL carries the logo's version.
MAX_AGE = 365 * 86400

# The Poures files in static/img, used while no logo is uploaded.
STATIC = {
  ('logo', 'svg'): '/p/img/logo.svg',
  ('logo', 32): '/p/img/logo-192.png',
  ('logo', 64): '/p/img/logo-192.png',
  ('logo', 192): '/p/img/logo-192.png',
  ('logo', 512): '/p/img/logo-512.png',
  ('icon', 180): '/p/img/apple-touch-icon.png',
  ('icon', 192): '/p/img/icon-192.png',
  ('icon', 512): '/p/img/icon-512.png',
}

_cache = {}


def logo_version():
  return (config.CONFIG_DB.logo_version or '') if config.CONFIG_DB_LOADED else ''


def logo_png():
  """The uploaded logo's PNG, or None for the Poures logo. Kept per instance by version."""
  version = logo_version()
  if not version:
    return None
  if version not in _cache:
    png = model.ClubLogo.get_png()
    if not png:
      return None
    _cache.clear()
    _cache[version] = png
  return _cache[version]


def source():
  png = logo_png()
  return (logo_version(), png) if png else None


og_image.logo_source = source


def logo_url(kind='logo', size='svg'):
  """URL of the club's logo ('logo') or app icon ('icon') at a size. 'svg'
  means the sharpest one for the page: the Poures SVG, or the 192px PNG of
  an uploaded logo."""
  version = logo_version()
  if not version:
    # Static files are cached long: the deploy version makes phones fetch a new one.
    url = STATIC.get((kind, size)) or STATIC[(kind, 192 if kind == 'icon' else 512)]
    return '%s?%s' % (url, config.CURRENT_VERSION_ID)
  if size == 'svg':
    size = 192
  if size not in club_logo.SIZES.get(kind, ()):
    size = club_logo.SIZES[kind][-1]
  return '/logo/%s-%d.png?v=%s' % (kind, size, version)


app.jinja_env.globals['logo_url'] = logo_url


def image(data, content_type, max_age=MAX_AGE):
  response = flask.make_response(data)
  response.headers['Content-Type'] = content_type
  response.headers['Cache-Control'] = 'public, max-age=%d' % max_age
  return response


@app.route('/logo/<kind>-<int:size>.png')
def club_logo_image(kind, size):
  if size not in club_logo.SIZES.get(kind, ()):
    flask.abort(404)
  png = logo_png()
  if not png:
    # No logo (any more): send them to the Poures one.
    return flask.redirect(logo_url(kind, size))
  draw = club_logo.icon if kind == 'icon' else club_logo.logo
  return image(draw(png, size), 'image/png')


@app.route('/favicon.ico')
def club_favicon():
  png = logo_png() or club_logo.default_png()
  return image(club_logo.favicon(png), 'image/x-icon', 7 * 86400)


class LogoForm(flask_wtf.FlaskForm):
  logo = wtforms.FileField()
  remove = wtforms.StringField()


app.jinja_env.globals['logo_form'] = LogoForm


@app.route('/admin/config/logo/', methods=['POST'])
@auth.admin_required
def admin_config_logo():
  """Upload (file 'logo') or remove (remove=1) the club's logo."""
  form = LogoForm()
  if not form.validate_on_submit():
    flask.abort(400)
  config_db = model.Config.get_master_db()
  if form.remove.data:
    ndb.Key(model.ClubLogo, model.ClubLogo.ID).delete()
    config_db.logo_version = ''
    flask.flash('The logo is back to the Poures one.', category='success')
  else:
    upload = flask.request.files.get('logo')
    try:
      png = club_logo.square_png(upload.read() if upload else b'')
    except club_logo.LogoError as error:
      flask.flash('That logo didn\'t work (%s). Use a PNG, JPEG or WebP, square if you can.' % error, category='danger')
      return flask.redirect(flask.url_for('admin_config') + '#logo')
    model.ClubLogo(id=model.ClubLogo.ID, data=png).put()
    config_db.logo_version = club_logo.version(png)
    flask.flash('New logo saved. Installed apps pick it up the next time they update.', category='success')
  config_db.put()
  config.load_config_db(config_db)
  app.config.update(CONFIG_DB=config_db)
  _cache.clear()
  return flask.redirect(flask.url_for('admin_config') + '#logo')
