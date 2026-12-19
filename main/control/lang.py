# coding: utf-8

from urllib.parse import urlparse

import flask

import auth
import i18n

from main import app


@app.route('/lang/<code>/')
def set_language(code):
  """Remember the language in a cookie and go back to the same page."""
  if code not in i18n.LANGUAGES:
    flask.abort(404)
  next_url = flask.request.args.get('next') or flask.request.referrer or ''
  # Only ever redirect back into this site.
  parsed = urlparse(next_url)
  if parsed.netloc and parsed.netloc != flask.request.host:
    next_url = ''
  target = (parsed.path or '/') if next_url else flask.url_for('welcome')
  if next_url and parsed.query:
    target += '?' + parsed.query
  response = flask.redirect(target)
  # Emails go out in the language they last picked.
  user_db = auth.current_user_db()
  if user_db and user_db.key and user_db.lang != code:
    user_db.lang = code
    user_db.put()
  response.set_cookie(
    i18n.COOKIE, code, max_age=365 * 24 * 3600, samesite='Lax',
    secure=flask.request.is_secure)
  return response
