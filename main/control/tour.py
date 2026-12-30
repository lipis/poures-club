"""The tour of the clubs: /tour/, full-screen story slides (tour.py)."""

from datetime import datetime
from datetime import timedelta

import flask

import auth
import bulldogs
import chess_club
import clubs as club_keys
import config
import garmin_club
import i18n
import invites
import match_cache
import meetings
import og_scenes
import poker_store
import races
import rating
import slam_store
import teams
import tour
import util

from main import app
from .club_home import ranking_url
from .history import chess_members
from .history import founder_members
from .history import garmin_members
from .history import open_clubs
from .history import viewer
from .og import og_page_url
from . import watch as watch_pages

# The opponent in the made-up examples, and their Elo.
RIVAL_ELO = 1540
# Whose photo opens their hidden page (legends.py).
RIVAL_PAGES = {
  'Nadal': 'rafa',
  'Federer': 'roger',
  'Djokovic': 'nole',
  'Magnus': 'magnus',
  'Gus': 'gus',
  'Kipchoge': 'kipchoge',
}
# How Magnus Carlsen beat Sergey Karjakin for the 2016 world title: 50.Qh6+
# and Black, the reader here, resigned. Then the squares of that move, and the
# pieces each side had taken.
MAGNUS = {
  'fen': '2R5/4bppk/1p1p3Q/5R1P/4P3/5P2/r4q1P/7K b - - 6 50',
  'moved': ('f4', 'h6'),
  'white_took': ['bP', 'bP', 'bP', 'bP', 'bN', 'bN', 'bB', 'bR'],
  'black_took': ['wP', 'wP', 'wP', 'wP', 'wN', 'wN', 'wB', 'wB'],
}


# The records that the slides of the watches' clubs show, the made-up ones too.
RECORDS = {
  club_keys.MARATHON: ('5k', '10k', 'half', 'marathon'),
  club_keys.CYCLING: ('40k', 'climb', 'farthest'),
  club_keys.TRAILS: ('climb', 'top', 'run', 'hike'),
}


# Your team in the example: (name, flag, teams.ROLE, teams.SPORTS), and what whoever
# hasn't signed yet is up to, one of teams.TALKS.
STAFF = [
  ('Nadal', 'es', 'main', club_keys.TENNIS, ''),
  ('Gus', 'dk', 'agent', club_keys.TENNIS, ''),
  ('Kipchoge', 'ke', 'pacemaker', club_keys.MARATHON, 'Ζήτησε και πατάτες.'),
]


def own_records(user_db, club):
  """Their real records with their place in the club, as if they were in it.
  Empty when there are none, or none that is public: the slide keeps its example."""
  if not user_db:
    return []
  members = {db.key: db for db in garmin_members(club)} | {user_db.key: user_db}
  linked, data = watch_pages.linked(members.values())
  linked = [(whose, db.key) for whose, db in linked]
  boards = watch_pages.ranks_of(club).rankings(club, linked, data)
  return garmin_club.places(boards, user_db.key, RECORDS[club])


def show_tour_card(user_db):
  """The homepage offers the tour until the member starts it or says no."""
  return bool(user_db and user_db.key and not user_db.tour_seen and not user_db.tour_hidden)


app.jinja_env.globals['show_tour_card'] = show_tour_card


@app.route('/tour/')
def club_tour():
  me = viewer()
  founder = bool(me and me.founder)
  # A first sign-in comes here on its way to `next` (auth.signin_user_db).
  first = bool(me and util.param('first', bool))
  key_of = {icon: key for key, icon, _ in club_keys.CLUBS}
  cards = open_clubs(me, tennis=ranking_url())
  links = {key_of[icon]: url for icon, _, _, url in cards if url}
  slides = tour.slides(links, founder=founder, new=first)
  rows = match_cache.rows()
  handles = chess_club.handles(chess_members())
  games = chess_club.load([handle.lower() for handle, _, _ in handles])
  gain, _ = rating.match_diff(config.START_ELO, RIVAL_ELO, 2, 0, config.K_FACTOR)
  # At the end they knock at the doors they like (invites.py).
  stands = invites.stands(me, datetime.utcnow()) if me else {}
  # Where a watch is of use: inside, and at the door too while a Garmin opens it.
  watch_at = ('in', 'waits') if club_keys.garmin_opens() else ('in',)
  return flask.render_template(
    'tour.html',
    html_class='tour-page',
    title='Ξενάγηση στα club',
    description=i18n.gettext(
      'Μια γρήγορη βόλτα στα club των Πουρέδων: τι παίζεται στο καθένα, σαν να είσαι μέλος.'
    ),
    og_image=og_page_url('clubs-page'),
    slides=slides,
    summit_map=tour.SUMMIT_MAP,
    week=[(slam_store.today() + timedelta(days=n), count) for n, count in enumerate(tour.WEEK)],
    short_day=bulldogs.short_day,
    # The stops that are no club: what they are called, and what goes before it.
    others={tour.TEAMS: ('Ομάδες', '📋'), tour.SUMMITS: ('Summits', '⛰️')},
    staff=[
      (name, flag, teams.ROLE[role], teams.SPORTS[sport], talks)
      for name, flag, role, sport, talks in STAFF
    ],
    close_url=(first and util.is_trusted_url(util.param('next'))) or flask.url_for('clubs'),
    stops=[club for club in club_keys.CLUBS if club[0] in links],
    links=links,
    scenes=og_scenes.LOOKS,
    me=me,
    you=(me.nickname or me.name) if me else i18n.gettext('Εσύ'),
    all_clubs=poker_store.known_clubs(me),
    club_of={club[0]: club for club in club_keys.CLUBS},
    founder=founder,
    founders=founder_members() if founder else [],
    mine=me.club_tags_keys() if me else [],
    stands=stands,
    watch_clubs=club_keys.GARMIN,
    watch_at=watch_at,
    watch_club=next((key for key in club_keys.GARMIN if me and stands[key].how in watch_at), ''),
    opens=lambda key: invites.opens(me, key),
    to_local=meetings.to_local,
    words={
      'name': (me.nickname or me.name) if me else '',
      'founded': config.FOUNDED_YEAR,
      'year': config.FOUNDED_YEAR,
      'years': config.founded_years(slam_store.today()),
      'tennis_year': rows[0][0].year if rows else 2021,
      'chess_games': i18n.format_number(games['games']),
      'chess_year': games['first'].year if games['first'] else 2012,
      'chess_start': i18n.format_number(chess_club.ELO_START),
    },
    start_elo=config.START_ELO,
    rival_elo=RIVAL_ELO,
    rival_pages=RIVAL_PAGES,
    gain=int(round(gain)),
    ls_mode=club_keys.LS_MODES[club_keys.ls_group(me, club_keys.AGENTS) if me else 'members'],
    ls_group=club_keys.ls_group(me, club_keys.AGENTS) if me else 'members',
    # From Black's side: the reader sits at the bottom.
    board=[row[::-1] for row in chess_club.board(MAGNUS['fen'])[::-1]],
    magnus=MAGNUS,
    own_records={club: own_records(me, club) for club in RECORDS},
    races=races.RACES,
    my_race=(me.wc3_race if me else None) or races.RACES[0],
  )


@app.route('/tour/<any(seen, no):answer>/', methods=['POST'])
@auth.login_required
def club_tour_answer(answer):
  """They started the tour (seen), or said no on the homepage: no more card."""
  user_db = auth.current_user_db()
  name = 'tour_seen' if answer == 'seen' else 'tour_hidden'
  if not getattr(user_db, name):
    setattr(user_db, name, slam_store.today())
    user_db.put()
  return flask.jsonify({'state': answer})
