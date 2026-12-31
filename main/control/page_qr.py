"""The QR code of a page, to share it face to face. There are two of them.

For the admins, holding Share in the phones' bottom bar (site/share-page.ts) fills the
screen with the code of the page they are on (bit/page_qr.html). The screen wears the look
of the page's club, the worlds of panta-rhei.css, and the potato in the middle dresses for
it: a visor for poker, a crown for chess. On a member's page it is the look of their first
club. The channel, and a page that is about none of us, has a look, a potato and a word of
its own (LOOKS). A page of no one club keeps the potato as it is on the logo.

A page made for a member (own_pages.py) has a card of its own instead, with a scene drawn
only for that page (macro/qr_card.html), and nobody finds it but the member: from the
button on the page, or by holding Share if they are an admin. Everybody else who may share
the page, whoever made it too, has the plain code. While the page is private, the code is
a link with a seal (secret_pages.py), so whoever scans it gets in. Another address takes
back every card, like the links. The year of a member has one at its end (my_year.html).

The athletes of the Academy have one scene for all of their pages (athlete_pages.py). A new page
of a member needs its scene there and card() at the end of its template; a new one about none of
us its line in LOOKS. Tests say which one is missing."""

import io

import flask
import segno

import athlete_pages
import auth
import clubs
import legends
import own_pages
import qr_code
import util
from main import app
from .history import viewer
from .secret_page import bar
from .secret_page import here
from .secret_page import is_private_page
from .secret_page import key_of
from .secret_page import link_of

# The pages that are a club's by the first word of their address. The ones
# under /clubs/ have the club's own key as the second.
CLUB_OF = {
  '42195': clubs.MARATHON,
  'chips': clubs.POKER,
  'h2h': clubs.TENNIS,
  'live': clubs.TENNIS,
  'match': clubs.TENNIS,
  'poker': clubs.POKER,
  'progress': clubs.TENNIS,
  'race': clubs.TENNIS,
  'records': clubs.TENNIS,
  'rules': clubs.TENNIS,
  'slam': clubs.TENNIS,
  'slams': clubs.TENNIS,
}
# And the personal ones (secret_pages.py) by their key.
CLUB_OF_SECRET = dict.fromkeys(('road', 'duo', 'rafters'), clubs.MARATHON)
ICONS = {key: icon for key, icon, _name in clubs.CLUBS}
TEAPOT = ('teapot', 'cup-hot-fill', '418')
# The channel, the Academy and the pages about none of us, by the first word of their address
# too: {it: (the look in page-qr.css and macro/potato.html, an icon of Bootstrap Icons, what
# is next to it)}.
LOOKS = {
  'tv': ('tv', 'broadcast', 'ON AIR'),
  'academy': ('academy', 'stopwatch', 'Warm up!'),
  **{key: (key, '', one.shout) for key, one in legends.ALL.items()},
  'fedal': ('fedal', '', '%d-%d' % legends.FEDAL_SCORE),
  'big3': ('big3', 'trophy-fill', '%d Grand Slam' % sum(legends.SLAM_TITLES.values())),
  'crossover': ('crossover', '', '♔ × ♚'),
  'picasso': ('picasso', 'palette-fill', '¡Olé!'),
  'day-lewis': ('film', 'film', 'Cut!'),
  '418': TEAPOT,
  'coffee': TEAPOT,
  'potato': ('eggs', 'egg-fill', 'Shh…'),
  'privacy': ('privacy', 'incognito', ''),
  'summits': ('summits', 'flag-fill', 'The Boys'),
}
VOTE = ('vote', 'check2-square', '')
LONGEST = 500  # letters of an address: a longer one is too fine to scan


def first_words(path=None):
  return ((path or flask.request.path).strip('/').split('/') + [''])[:2]


def page_club(member=None):
  """The key of the club this page is about, or ''. member: whose page it is."""
  if flask.request.endpoint == 'player_profile':
    return next(iter(member.public_club_keys), '') if member else ''
  if flask.request.endpoint == 'h2h':
    return clubs.TENNIS
  if key := key_of(here()):
    return athlete_pages.club_of(key) or CLUB_OF_SECRET.get(key, '')
  return club_at()


def club_at(path=None):
  """The key of the club that an address of the site belongs to by its first words, or ''."""
  first, second = first_words(path)
  if first in ('clubs', 'club'):
    return second if second in clubs.KEYS else ''
  if (first, second) == ('rules', 'poker'):
    return clubs.POKER
  return CLUB_OF.get(first, '')


def page_look():
  """What LOOKS says of this page, or None."""
  first, second = first_words()
  return VOTE if (first, second) == ('summits', 'vote') else LOOKS.get(first)


app.jinja_env.globals.update(page_club=page_club, page_club_icon=ICONS.get, page_look=page_look)


@app.route('/admin/page-qr.svg')
@auth.admin_required
def page_qr():
  """The code of one of our own pages (?page=/clubs/poker/), never of another
  site. No margin and only the dark squares: the screen adds the colours. A
  third of it can be missing (error='h'), so the potato fits in the middle."""
  page = flask.request.args.get('page', '')
  if not page.startswith('/') or len(page) > LONGEST:
    flask.abort(404)
  out = io.BytesIO()
  segno.make(util.site_root() + page, error='h', micro=False).save(
    out, kind='svg', border=0, xmldecl=False, omitsize=True
  )
  response = flask.make_response(out.getvalue())
  response.headers['Content-Type'] = 'image/svg+xml'
  response.headers['Cache-Control'] = 'private, max-age=86400'
  return response


###############################################################################
# The card of a page made for a member
###############################################################################
HOLE = 0.27  # of a side: the middle of a card's code, for the potato


def has_card():
  """Whether whoever is looking is who this page was made for. One that is on nobody's
  profile, about somebody without an account, is for whoever has its switch."""
  me, page = viewer(), bar()
  if not me or not me.active:
    return False
  return here() in own_pages.pages_of(me) or bool(page and page['alone'] and page['switch'])


def card_code(link=''):
  """The code on the card of this page, or None for whoever it isn't for. link: what it
  opens, from a page that says itself whose it is (my_year.html). words: the address under
  the code, '' while that leads nowhere for the others."""
  if not link:
    if not has_card():
      return None
    endpoint = here()
    link = link_of(endpoint) if key_of(endpoint) else util.site_root() + flask.url_for(endpoint)
  size, squares = qr_code.squares_of(link, 'h', HOLE)
  words = '' if is_private_page() else link.partition('//')[2].rstrip('/')
  return {'size': size, 'squares': squares, 'words': words}


app.jinja_env.globals.update(has_card=has_card, card_code=card_code)
