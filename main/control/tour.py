"""The tour of the clubs: /tour/, full-screen story slides (tour.py)."""

from datetime import date

import flask

import auth
import challenges
import chess_club
import clubs as club_keys
import config
import i18n
import match_cache
import og_scenes
import races
import rating
import tour
import util

from main import app
from .history import chess_members
from .history import founder_members
from .history import open_clubs
from .history import viewer
from .welcome import poker_elo

# The opponent in the made-up examples, and their Elo.
RIVAL_ELO = 1540
# How Magnus Carlsen beat Sergey Karjakin for the 2016 world title: 50.Qh6+
# and Black, the reader here, resigned. Then the squares of that move, and the
# pieces each side had taken.
MAGNUS = {
  'fen': '2R5/4bppk/1p1p3Q/5R1P/4P3/5P2/r4q1P/7K b - - 6 50',
  'moved': ('f4', 'h6'),
  'white_took': ['bP', 'bP', 'bP', 'bP', 'bN', 'bN', 'bB', 'bR'],
  'black_took': ['wP', 'wP', 'wP', 'wP', 'wN', 'wN', 'wB', 'wB'],
}

# Where Rafael Nadal leads everybody, or at least the other two of the big
# three: number, unit, what it is. From rolandgarros.com's "numbers and
# figures" of his career, which ended in November 2024.
RAFA = [
  (14, '', 'φορές πρωταθλητής στο Roland Garros'),
  (81, '', 'νίκες στη σειρά στο χώμα'),
  (90.5, '%', 'νίκες στο χώμα'),
  (912, '', 'εβδομάδες στη σειρά στο top 10'),
  (2, '', 'ολυμπιακά χρυσά'),
]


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
  cards = open_clubs(me, tennis=flask.url_for('welcome'))
  links = {key_of[icon]: url for icon, _, _, url in cards if url}
  slides = tour.slides(links, founder=founder, new=first)
  rows = match_cache.rows()
  handles = chess_club.handles(chess_members())
  games = chess_club.load([handle.lower() for handle, _, _ in handles])
  gain, _ = rating.match_diff(config.START_ELO, RIVAL_ELO, 2, 0, config.K_FACTOR)
  return flask.render_template(
    'tour.html',
    html_class='tour-page',
    title='Ξενάγηση στα club',
    description=i18n.gettext(
      'Μια γρήγορη βόλτα στα club των Poures: τι παίζεται στο καθένα, σαν να είσαι μέλος.'
    ),
    og_image=flask.url_for('og_page', name='clubs-page'),
    slides=slides,
    close_url=(first and util.is_trusted_url(util.param('next'))) or flask.url_for('clubs'),
    stops=[club for club in club_keys.CLUBS if club[0] in links],
    links=links,
    scenes=og_scenes.LOOKS,
    me=me,
    you=(me.nickname or me.name) if me else i18n.gettext('Εσύ'),
    all_clubs=club_keys.CLUBS,
    club_of={club[0]: club for club in club_keys.CLUBS},
    challenge_reasons=challenges.REASONS[:3],
    founder=founder,
    founders=founder_members() if founder else [],
    mine=me.club_tags_keys() if me else [],
    words={
      'name': (me.nickname or me.name) if me else '',
      'founded': config.FOUNDED_YEAR,
      'year': config.FOUNDED_YEAR,
      'years': config.founded_years(date.today()),
      'tennis_year': rows[0][0].year if rows else 2021,
      'chess_games': i18n.format_number(games['games']),
      'chess_year': games['first'].year if games['first'] else 2012,
      'chess_start': i18n.format_number(chess_club.ELO_START),
    },
    start_elo=config.START_ELO,
    rival_elo=RIVAL_ELO,
    gain=int(round(gain)),
    ls_mode=club_keys.LS_MODES[club_keys.ls_group(me, club_keys.AGENTS) if me else 'members'],
    ls_group=club_keys.ls_group(me, club_keys.AGENTS) if me else 'members',
    # From Black's side: the reader sits at the bottom.
    board=[row[::-1] for row in chess_club.board(MAGNUS['fen'])[::-1]],
    magnus=MAGNUS,
    rafa=RAFA,
    races=races.RACES,
    my_race=(me.wc3_race if me else None) or races.RACES[0],
    **poker_elo(),
  )


@app.route('/tour/<any(seen, no):answer>/', methods=['POST'])
@auth.login_required
def club_tour_answer(answer):
  """They started the tour (seen), or said no on the homepage: no more card."""
  user_db = auth.current_user_db()
  name = 'tour_seen' if answer == 'seen' else 'tour_hidden'
  if not getattr(user_db, name):
    setattr(user_db, name, date.today())
    user_db.put()
  return flask.jsonify({'state': answer})
