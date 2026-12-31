"""The tennis profile of a player (tennis_profile.py), like the ATP does it.

1. The page of everybody who plays is about their tennis (player/tennis.html, sent here by
   control/player.py): the flag and the name, this year and all of them, the last matches,
   whoever they meet the most, and who sits in their box. Whatever else they do in the club
   is one part of it, at the end.
2. Whoever looks sees what they can do there. A player sees how it goes between the two.
   Whoever could work for them sees an empty seat as one to ask for, with the diploma of the
   Academy (diplomas.py). The notebook of the coach is for the player and whoever sits in the
   box (sees_notebook).
3. /profile/tennis/ changes that and nothing else: the player's own, or for an admin
   anybody's (?of=<username>). Every tap is saved at once, and the top of the page is the
   top of their profile, so it changes while they look. Under it is their box, the same
   one as in /teams/ (control/team.py, box_of).

Photo, name and the clubs stay where they are, on /profile/."""

import collections
import importlib

import flask
from google.appengine.ext import ndb

import auth
import bets
import clubs
import flags
import former
import i18n
from i18n import gettext as _
import match_cache
import model
import rating
import slam_store
import teams
import tennis_profile
import util

from main import app
from .player import played_matches
from .player import player_achievements
from .player import result_rows
from .player import row_groups
from .player import streak_headers
from .team import TeamTapForm
from .team import applicants
from .team import box_of
from .team import on_court
from .team import own_url
from .team import paper_first
from .team import seats_of
from .team import staff
from .team import tapped_or_400
from .team import team
from .team import works_for

LAST = 10  # matches, before a tap shows them all
MET = 8  # rivals
# What the lines of the table are called (tennis_profile.win_loss).
LINES = {
  'all': 'Όλοι οι αγώνες',
  'late': 'Κρίθηκαν στο τελευταίο σετ',
  'underdog': 'Με πιο ψηλό Elo απέναντι',
  'lefty': 'Με αριστερόχειρες',
}

Versus = collections.namedtuple('Versus', 'me rival chance gain')


###############################################################################
# The page
###############################################################################
def page_of(user_db, viewer_db):
  """What player/tennis.html needs besides what the page of every member has."""
  # The seats of the box open on the tennis profile.
  flask.g.box_at = 'tennis'
  today = slam_store.today()
  is_me = bool(viewer_db) and viewer_db.key == user_db.key
  played = played_matches(user_db)
  player_dbs = model.User.players()
  ranked = sorted((db for db in player_dbs if db.place), key=lambda db: db.rank)
  met = tennis_profile.rivals(played)
  show_all = bool(flask.request.args.get('all'))
  streaks = {}
  if show_all:
    streaks = match_cache.cached(
      'streak_headers:%s' % user_db.key.id(),
      lambda: streak_headers(user_db, match_cache.player_matches(user_db.key)),
    )
  badges, my_stats = player_achievements(user_db)

  # Recent Elo of this player next to the players ranked closest to them.
  # (control.progress is shadowed by its view function in the package.)
  progress = importlib.import_module('control.progress')
  recent_players = progress.nearest_players(progress.chart_players(player_dbs), user_db)

  jobs = teams.of_member(user_db)
  can_ask, work = works_for(user_db, jobs)
  tennis = [job for job in jobs if job.sport == clubs.TENNIS]
  hero = hero_of(user_db)
  # What they have asked for is for them alone to see.
  asked = [work] if work and work.db.applied and work.is_open else []
  is_editor = is_me or bool(viewer_db and viewer_db.admin)
  return {
    'is_me': is_me,
    'hero': hero,
    'ranked_count': len(ranked),
    'around': around(ranked, user_db),
    'court_url': on_court().get(user_db.key.id()),
    'edit_url': edit_url(user_db) if is_editor else None,
    'bet': bet_with(user_db, viewer_db),
    'bet_max': bets.MAX_OFFERS,
    'versus': versus(user_db, viewer_db, met),
    'row_groups': row_groups(result_rows(user_db, viewer_db, None if show_all else LAST), streaks),
    'more_matches': 0 if show_all else max(len(played) - LAST, 0),
    'recent_players': recent_players,
    'lines': lines_of(played, today, player_dbs),
    'rivals': list(zip(met[:MET], former.members(one.key for one in met[:MET]))),
    'facts': facts_of(hero, played, tennis),
    'notes': notes_of(user_db, played, today, ranked) if sees_notebook(user_db, tennis) else None,
    'badges': badges,
    'my_stats': my_stats,
    'team': team(user_db, jobs, but=clubs.TENNIS),
    'seats': seats_of(tennis + asked, clubs.TENNIS),
    'seat_url': (lambda role: own_url(user_db, seat='tennis-' + role)) if is_editor else None,
    # Six empty seats say nothing to whoever can't do anything about them.
    'has_box': bool(tennis or is_editor or can_ask or work),
    'can_ask': can_ask,
    'first': None if work else paper_first(user_db),
    'work': work,
    'applicants': applicants(user_db),
    'tap': TeamTapForm(),
  }


def edit_url(user_db, **more):
  of = None if user_db.key == auth.current_user_key() else user_db.username
  return flask.url_for('tennis_edit', of=of, **more)


@app.template_global('tennis_hero')
def hero_of(user_db):
  """What they say of themselves, for the top of the profile and of the page that changes it
  (macro/tennis.html), and for a head-to-head."""
  flag = teams.flag_of(user_db)
  return {
    'flag': flag,
    'nation': nation(flag),
    'hand': tennis_profile.pick_of('hand', user_db.tennis_hand),
    'backhand': tennis_profile.pick_of('backhand', user_db.tennis_backhand),
    'shot': tennis_profile.pick_of('shot', user_db.tennis_shot),
    'camp': tennis_profile.pick_of('camp', user_db.tennis_camp),
  }


def nation(flag):
  """Its name. That of the club is a word like any other (i18n.py)."""
  name = flags.name_of(flag)
  return _(name) if flag == flags.OURS else name


def around(ranked, user_db):
  """(whoever is right above them in the ranking, whoever is right below), or None."""
  keys = [db.key for db in ranked]
  if user_db.key not in keys:
    return None, None
  at = keys.index(user_db.key)
  return ranked[at - 1] if at else None, ranked[at + 1] if at + 1 < len(ranked) else None


def bet_with(user_db, viewer_db):
  """The bet of the two, or whether the button next to the name can offer one: 'can', 'max',
  or None for whoever can't bet with them."""
  is_other = bool(viewer_db) and viewer_db.key != user_db.key
  if not is_other or not bets.can_take_part(viewer_db) or not user_db.is_player:
    return None
  everything = bets.everything()
  shown = bets.busy(everything, viewer_db).get(user_db.key)
  return shown or bets.problem(viewer_db, user_db, everything) or 'can'


def versus(user_db, viewer_db, met):
  """How it goes between whoever looks and this player, from the side of whoever looks: the
  Rival, None before they have met, the chance of a set for them and the Elo that it's
  worth. None when one of the two doesn't play."""
  if not viewer_db or viewer_db.key == user_db.key or not viewer_db.plays_tennis:
    return None
  if viewer_db.elo <= 0 or user_db.elo <= 0:
    return None
  rival = next((one for one in met if one.key == viewer_db.key), None)
  if rival:
    won, drawn, lost = rival.tally
    rival = rival._replace(tally=tennis_profile.Tally(lost, drawn, won), sets=rival.sets[::-1])
  chance = rating.probability(user_db.elo, viewer_db.elo)
  gain, _loss = util.elo_diff(viewer_db.elo, user_db.elo, 1)
  return Versus(viewer_db, rival, chance, gain)


def lines_of(played, today, player_dbs):
  """[(what it is about, the surface or None, a tennis_profile.Line)]."""
  lefties = {db.key for db in player_dbs if db.tennis_hand == 'left'}
  found = tennis_profile.win_loss(played, today.year, lefties)
  return [
    (
      _(LINES[one.key]) if one.key in LINES else i18n.surface_name(one.key),
      None if one.key in LINES else one.key,
      one,
    )
    for one in found
  ]


def facts_of(hero, played, jobs):
  """[(what, the answer, a link or None)], as next to the photo on the ATP's pages: whatever
  the top of the page hasn't said already, and there is an answer to."""
  coach = next((job for job in jobs if job.is_on and job.is_coach), None)
  surface = tennis_profile.best_surface(played)
  since = next((one.date.year for one in reversed(played) if one.date), None)
  coach_url = None
  if coach:
    coach_url = flask.url_for('player_profile', username=coach.worker.username)
  won, lost = sum(one.won for one in played), sum(one.lost for one in played)
  sets = '%d–%d · %d%%' % (won, lost, round(100 * won / (won + lost))) if won + lost else None
  found = [
    ('Καλύτερο χτύπημα', _(hero['shot'].name) if hero['shot'] else None, None),
    ('Προπονητής', coach.worker.nickname if coach else None, coach_url),
    ('Καλύτερη επιφάνεια', i18n.surface_name(surface) if surface else None, None),
    ('Σετ', sets, None),
    ('Επαγγελματίας από', since, None),
  ]
  return [(_(what), answer, url) for what, answer, url in found if answer]


###############################################################################
# The notebook
###############################################################################
def sees_notebook(user_db, jobs):
  """The player, whoever sits in their box and the admins. jobs: the box."""
  me = auth.account_db()
  if not me:
    return False
  is_in = any(job.is_on and job.worker.key == me.key for job in jobs)
  return is_in or me.key == user_db.key or me.admin


def notes_of(user_db, played, today, ranked):
  """[(icon, text, advice)] in the language of the page. ranked: whoever has a place."""
  chances = {
    db.key: rating.probability(db.elo, user_db.elo) for db in ranked if db.key != user_db.key
  }
  names = {db.key: db.nickname for db in ranked}
  found = []
  for note in tennis_profile.notes(played, today, chances):
    values = dict(note.values, name=names.get(note.rival))
    for key in ('best', 'worst'):
      if key in values:
        values[key] = i18n.surface_name(values[key])
    found.append((note.icon, _(note.text, **values), _(note.advice)))
  return found


###############################################################################
# Changing it
###############################################################################
def whose():
  """Whose tennis profile it is to change: their own, or anybody's for an admin."""
  user_db, username = auth.current_user_db(), flask.request.args.get('of')
  if username and user_db.admin:
    user_db = model.User.get_by('username', username)
  if not user_db or user_db.outsider:
    flask.abort(404)
  return user_db


@app.route('/profile/tennis/')
@auth.login_required
def tennis_edit():
  user_db = whose()
  if not user_db.plays_tennis:
    return flask.redirect(flask.url_for('profile'))
  flask.g.box_at = 'tennis'
  is_me = user_db.key == auth.current_user_key()
  everything = teams.everything()
  # The list is only there for an empty seat.
  groups = staff(everything) if flask.request.args.get('seat') else []
  people = [person for _title, some in groups for person in some]
  jobs = [job for job in everything if job.user]
  return flask.render_template(
    'player/tennis_edit.html',
    title='Το τενιστικό σου προφίλ' if is_me else user_db.name,
    html_class='tennis-edit-page',
    user_db=user_db,
    is_me=is_me,
    hero=hero_of(user_db),
    first=[(key, nation(key)) for key in tennis_profile.FIRST],
    world=[(flags.OURS, nation(flags.OURS)), *flags.WORLD],
    picks=[
      ('hand', 'Χέρι', tennis_profile.HANDS),
      ('backhand', 'Μπακχάντ', tennis_profile.BACKHANDS),
      ('shot', 'Καλύτερο χτύπημα', tennis_profile.SHOTS),
      ('camp', 'Πού ετοιμάζεσαι;', tennis_profile.CAMPS),
    ],
    **box_of(user_db, jobs, people, only=clubs.TENNIS),
  )


@app.route('/profile/tennis/save/', methods=['POST'])
@auth.login_required
def tennis_save():
  """One tap: the flag, or one of tennis_profile.PICKS. With a page to go back to (?next=)
  it is a plain form there (bit/get_ready.html), and otherwise tennis-profile.ts."""
  tapped_or_400()
  user_db, form = whose(), flask.request.form
  name = form.get('name')
  if name != 'flag' and name not in tennis_profile.PICKS:
    flask.abort(400)
  value = tennis_profile.clean(name, form.get('value') or '')
  if not value or not user_db.plays_tennis:
    flask.abort(400)
  save(user_db.key, 'tennis_' + name, value)
  if flask.request.args.get('next'):
    return flask.redirect(util.get_next_url())
  return flask.jsonify(saved=True)


@ndb.transactional()
def save(user_key, field, value):
  user_db = user_key.get(use_cache=False)
  setattr(user_db, field, value)
  user_db.put()
