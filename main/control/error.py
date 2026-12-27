import logging
import re

import flask
import werkzeug

from api import helpers
import config

from main import app


# What the page says: a title and a line under it (Greek, English in i18n).
ERRORS = {
  400: ('Διπλό λάθος', 'Κάτι στράβωσε με αυτό που έστειλες. Γύρνα πίσω και δοκίμασε ξανά.'),
  401: ('Θέλει σύνδεση', 'Συνδέσου και δοκίμασε ξανά.'),
  403: ('Εκτός γηπέδου', 'Αυτή η σελίδα δεν είναι ανοιχτή για σένα.'),
  404: ('Άουτ!', 'Αυτή η σελίδα δεν υπάρχει, ή άλλαξε διεύθυνση.'),
  418: ('Είμαι τσαγιέρα', 'Ζήτησες καφέ από τσαγιέρα. Ούτε φρέντο, ούτε φραπέ. Μόνο τσάι.'),
  500: ('Κόπηκε η χορδή', 'Το λάθος είναι δικό μας. Δοκίμασε ξανά σε λίγο.'),
}
# What the robots say they are that fetch a link for a chat. An error may get no picture
# there, so for them our teapot is a page like any other.
CHATS = re.compile('WhatsApp|facebookexternalhit|Twitterbot|TelegramBot|Viber|Discordbot|Slackbot')


@app.errorhandler(400)  # Bad Request
@app.errorhandler(401)  # Unauthorized
@app.errorhandler(403)  # Forbidden
@app.errorhandler(404)  # Not Found
@app.errorhandler(405)  # Method Not Allowed
@app.errorhandler(409)  # Conflict
@app.errorhandler(410)  # Gone
@app.errorhandler(418)  # I'm a Teapot
@app.errorhandler(422)  # Unprocessable Entity
@app.errorhandler(500)  # Internal Server Error
def error_handler(e):
  code = getattr(e, 'code', 500)
  error_name = getattr(e, 'name', 'Internal Server Error')
  who = flask.request.headers.get('User-Agent', '')
  logging.error(
    'http.%d %s %s (%s) ua=%r',
    code,
    flask.request.method,
    flask.request.url,
    error_name,
    who[:80],
  )
  if code not in (404, 418):
    logging.exception(e)

  if flask.request.path.startswith('/api/'):
    return helpers.handle_error(e)

  return flask.render_template(
    'error.html',
    title=ERRORS.get(code, ERRORS[500] if code >= 500 else ERRORS[400])[0],
    html_class='error-page',
    og_image=flask.url_for('og_teapot') if code == 418 else None,
    code=code,
    texts=ERRORS.get(code, ERRORS[500] if code >= 500 else ERRORS[400]),
  ), 200 if code == 418 and CHATS.search(who) else code


@app.route('/coffee/')
@app.route('/418/')
def teapot():
  """The one error we love (RFC 2324): a teapot doesn't brew coffee. No page
  links here."""
  flask.abort(418)


@app.route('/teapot/')
def teapot_moved():
  return flask.redirect(flask.url_for('teapot'), code=301)


if config.PRODUCTION:

  @app.errorhandler(Exception)
  def production_error_handler(e):
    if isinstance(e, werkzeug.exceptions.HTTPException) and e.code in (301, 302):
      return e
    return error_handler(e)
