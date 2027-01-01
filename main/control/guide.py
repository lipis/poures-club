"""The guide (guide.py) at /guide/, for everybody. Each reads the chapters that they can hear of.

/guide/<drawing>.excalidraw is a drawing of it as a file, for the link that opens it in Excalidraw.
Whoever asks for that is excalidraw.com, which has no account here, so it is only for the ones that
everybody sees, and the address says in which language."""

import collections
import urllib.parse

import flask

import academy_store
import bets
import clubs
import config
import fans
import guide
import i18n
import poker_store
import slips

from i18n import gettext as _

from main import app
from . import club_home
from .history import viewer

EXCALIDRAW = 'https://excalidraw.com/#url='

# alone: a page without the rest of the site around it, so it opens next to this one.
Way = collections.namedtuple('Way', 'said url alone', defaults=(False,))

# The drawings that anybody may take home: what everybody has on their page.
OPEN = frozenset(
  (
    *('map', 'who', 'join', 'fans', 'privacy', 'tennis', 'live', 'year', 'slam', 'chess', 'road'),
    *('rooms', 'teams', 'tv', 'pocket', 'support', 'bets-dinner', 'bets-chips'),
  )
)


def drawing_of(key, me):
  """Which drawing a chapter has for whoever is looking, by what they may see."""
  crew = bool(me and me.in_crew)
  if key in ('map', 'tv') and crew:
    return key + '-crew'
  if key == 'poker' and poker_store.is_member(me):
    return 'poker-in'
  if key == 'bets':
    kinds = [
      name for name, has in (('dinner', bets.can_see(me)), ('euros', slips.can_see(me))) if has
    ]
    return {2: 'bets', 1: 'bets-' + ''.join(kinds)}.get(len(kinds), 'bets-chips')
  return key


def is_heard(key, me):
  if key not in guide.CREW:
    return True
  return bool(me and me.in_crew) and (key != 'academy' or bool(academy_store.branch()))


def ways(key):
  """The Ways under a chapter: the pages that it is about."""

  def to(endpoint, said, alone=False):
    return Way(said, flask.url_for(endpoint), alone)

  def club(key):
    names = {one: name for one, _icon, name in clubs.CLUBS}
    return Way(_(names[key]), club_home.url_of(key))

  academy = [to('academy_home', 'Poures Academy')] if academy_store.branch() else []
  return {
    'map': lambda: [to('clubs', _('Όλα τα club')), to('club_tour', _('Ξενάγηση στα club'))],
    'join': lambda: [to('clubs', _('Διάλεξε club'))],
    'fans': lambda: [to('fan_club', _('Διάλεξε θύρα'))],
    'company': lambda: [
      to('organization', _('Ποιος είναι ποιος')),
      to('statutes', _('Καταστατικό')),
    ],
    'privacy': lambda: [to('privacy', _('Απόρρητο'))],
    'tennis': lambda: [Way(_('Βαθμολογία'), club_home.ranking_url()), to('rules', _('Κανόνες'))],
    'live': lambda: [to('tv_home', _('Τι παίζει τώρα'))],
    'year': lambda: [to('race', 'Race')],
    'slam': lambda: [to('slam_list', 'Slam')],
    'bets': lambda: [to('stoixismash', 'Stoixismash')],
    'chess': lambda: [club(clubs.CHESS), to('chess_tour', _('Το Tour'))],
    'road': lambda: [
      *map(club, (*clubs.GARMIN, clubs.SNOW)),
      to('athletes', _('Το κοπάδι')),
      *academy,
    ],
    'poker': lambda: [club(clubs.POKER)],
    'rooms': lambda: [
      club(key) for key in (clubs.BULLDOGS, clubs.STUDIO, clubs.AGENTS, clubs.WARCRAFT)
    ],
    'teams': lambda: [to('team_list', _('Οι ομάδες'))],
    'academy': lambda: academy,
    'tv': lambda: [
      to('tv_home', _('Άνοιξε την τηλεόραση')),
      to('big_page', _('Σε μεγάλη οθόνη'), alone=True),
      to('station_page', 'Poures Radio'),
    ],
    'pocket': lambda: [to('pwa_install_page', _('Εγκατάσταση εφαρμογής'))],
    'support': lambda: [to('support_home', 'Support')],
  }.get(key, list)()


def step_of(me):
  """Where whoever is looking stands, on the drawing of who is who."""
  if not me:
    return 'fan' if fans.sections_of(None, fans.find(None)) else 'visitor'
  for step, is_theirs in (
    ('admin', me.admin),
    ('founder', me.founder),
    ('captain', me.open_clubs),
    ('player', me.is_player),
    ('member', me.in_crew),
  ):
    if is_theirs:
      return step
  return 'new'


def excalidraw_url(name):
  """Opens a drawing in Excalidraw, in the language of whoever is looking."""
  root = config.CANONICAL_ROOT if config.PRODUCTION else flask.request.url_root.rstrip('/')
  file = flask.url_for('guide_drawing', name=name + '.wide', lang=i18n.get_lang())
  return EXCALIDRAW + urllib.parse.quote(root + file, safe='')


@app.route('/guide/')
def guide_page():
  me = viewer()
  parts, number = [], 0
  for name, chapters in guide.PARTS:
    part = []
    for chapter in chapters:
      if not is_heard(chapter.key, me):
        continue
      number += 1
      drawing = drawing_of(chapter.key, me)
      part.append(
        {
          'number': number,
          'chapter': chapter,
          'name': drawing,
          'art': {layout: guide.art('%s.%s' % (drawing, layout)) for layout in guide.LAYOUTS},
          'ways': ways(chapter.key),
          'open': excalidraw_url(drawing) if drawing in OPEN else None,
        }
      )
    parts.append((name, part))
  return flask.render_template(
    'guide.html',
    html_class='book-page',
    title='Οδηγός',
    description=i18n.gettext(
      'Πώς δουλεύει το {brand}: τα club, το Elo, τα Slam, οι live αγώνες και η Poures TV, ζωγραφισμένα στο χέρι.',
      brand=config.BRAND_NAME,
    ),
    og_image=flask.url_for('og_guide'),
    parts=parts,
    cover=guide.art(guide.COVER),
    step=step_of(me),
    me=me,
  )


@app.route('/whats-new/')
def whats_new():
  """The guide is where What's new was."""
  return flask.redirect(flask.url_for('guide_page'), 301)


@app.route('/guide/<name>.excalidraw')
def guide_drawing(name):
  if name.partition('.')[0] not in OPEN or name.partition('.')[2] not in guide.LAYOUTS:
    flask.abort(404)
  address = config.CANONICAL_ROOT if config.PRODUCTION else flask.request.url_root.rstrip('/')
  with i18n.speaking(flask.request.args.get('lang')):
    drawing = guide.written(name, _, address + flask.url_for('guide_page'))
  response = flask.jsonify(drawing)
  response.headers['Access-Control-Allow-Origin'] = '*'
  response.headers['Cache-Control'] = 'public, max-age=3600'
  return response
