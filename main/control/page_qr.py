"""The QR code of a page, for the admins to share it face to face.

Holding Share in the phones' bottom bar (site/share-page.ts) fills the screen
with the code of the page they are on (bit/page_qr.html). The screen wears the
look of the page's club, the worlds of panta-rhei.css, and the potato in the
middle dresses for it: a visor for poker, a crown for chess. On a member's page
it is the look of their first club. A page of no one club keeps the potato as
it is on the logo.
"""

import io

import flask
import segno

import auth
import clubs
import config
from main import app
from .secret_page import key_of

# The pages that are a club's by the first word of their address. The ones
# under /clubs/ have the club's own key as the second.
CLUB_OF = {
  '42195': clubs.MARATHON,
  'big3': clubs.TENNIS,
  'challenges': clubs.TENNIS,
  'crossover': clubs.CHESS,
  'fedal': clubs.TENNIS,
  'gus': clubs.POKER,
  'h2h': clubs.TENNIS,
  'kasparov': clubs.CHESS,
  'magnus': clubs.CHESS,
  'match': clubs.TENNIS,
  'nole': clubs.TENNIS,
  'poker': clubs.POKER,
  'progress': clubs.TENNIS,
  'race': clubs.TENNIS,
  'rafa': clubs.TENNIS,
  'records': clubs.TENNIS,
  'roger': clubs.TENNIS,
  'rules': clubs.TENNIS,
  'slam': clubs.TENNIS,
  'slams': clubs.TENNIS,
}
# And the personal ones (secret_pages.py) by their key.
CLUB_OF_SECRET = dict.fromkeys(('road', 'duo', 'rafters'), clubs.MARATHON)
ICONS = {key: icon for key, icon, _name in clubs.CLUBS}
LONGEST = 500  # letters of an address: a longer one is too fine to scan


def page_club(member=None):
  """The key of the club this page is about, or ''. member: whose page it is."""
  if flask.request.endpoint == 'player_profile':
    return next(iter(member.club_tags_keys()), '') if member else ''
  if flask.request.endpoint == 'h2h':
    return clubs.TENNIS
  if key := key_of(flask.request.endpoint):
    return CLUB_OF_SECRET.get(key, '')
  first, second = (flask.request.path.strip('/').split('/') + [''])[:2]
  if first in ('clubs', 'club'):
    return second if second in clubs.KEYS else ''
  if (first, second) == ('rules', 'poker'):
    return clubs.POKER
  return CLUB_OF.get(first, '')


app.jinja_env.globals.update(page_club=page_club, page_club_icon=ICONS.get)


@app.route('/admin/page-qr.svg')
@auth.admin_required
def page_qr():
  """The code of one of our own pages (?page=/clubs/poker/), never of another
  site. No margin and only the dark squares: the screen adds the colours. A
  third of it can be missing (error='h'), so the potato fits in the middle."""
  page = flask.request.args.get('page', '')
  if not page.startswith('/') or len(page) > LONGEST:
    flask.abort(404)
  root = config.CANONICAL_ROOT if config.PRODUCTION else flask.request.url_root.rstrip('/')
  out = io.BytesIO()
  segno.make(root + page, error='h', micro=False).save(
    out, kind='svg', border=0, xmldecl=False, omitsize=True
  )
  response = flask.make_response(out.getvalue())
  response.headers['Content-Type'] = 'image/svg+xml'
  response.headers['Cache-Control'] = 'private, max-age=86400'
  return response
