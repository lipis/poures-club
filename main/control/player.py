# coding: utf-8

import copy
from datetime import date
import importlib

from google.appengine.ext import ndb
import flask
import flask_login
import flask_wtf
import wtforms

import achievements
import auth
import challenges
import cache
import clubs
import config
import i18n
import match_cache
import model
import task
import util
from i18n import gettext as _

from main import app


def display_name(user_db):
  """Name (nickname), or just the name when they're the same."""
  if not user_db.nickname or user_db.nickname.lower() == user_db.name.lower():
    return user_db.name
  return u'%s (%s)' % (user_db.name, user_db.nickname)


def club_names(user_db):
  """The member's clubs in History order, in the page language."""
  names = {key: name for key, _icon, name in clubs.CLUBS}
  return [_(names[key]) for key in clubs.clean(user_db.clubs, user_db.owns)]


def founder_line(user_db):
  if not user_db.founder:
    return u''
  return _(u'Ιδρυτής των Poures από το {year}.', year=config.CONFIG_DB.founded_year)


def player_description(user_db, match_dbs=None, tennis=True):
  text = _player_description(user_db, match_dbs, tennis)
  founder = founder_line(user_db)
  return u'%s %s' % (founder, text) if founder else text


def _player_description(user_db, match_dbs, tennis):
  brand = config.CONFIG_DB.brand_name
  if not tennis:
    names = club_names(user_db)
    if names:
      return _(u'{name}, μέλος των Πουρών στο {brand}. Club: {clubs}.', name=display_name(user_db), brand=brand, clubs=u', '.join(names))
    return _(u'{name}, μέλος των Πουρών στο {brand}.', name=display_name(user_db), brand=brand)
  if user_db.elo <= 0:
    return _(u'{name} στο {brand}, το τένις κλαμπ με βαθμολογία Elo.', name=display_name(user_db), brand=brand)
  text = _(u'{name} στο {brand}: #{rank} στην κατάταξη, Elo {elo}, σετ {won}-{lost}.',
           name=display_name(user_db), brand=brand, rank=user_db.rank,
           elo=i18n.format_number(user_db.elo), won=user_db.sets_won, lost=user_db.sets_lost)
  if user_db.streak >= 2:
    text += u' ' + _(u'Σερί {n} νικών.', n=user_db.streak)
  if match_dbs:
    text += u' ' + _(u'Τελευταίος αγώνας: {date}.', date=i18n.format_date(match_dbs[0].date))
  return text


def player_share_title(user_db):
  brand = config.CONFIG_DB.brand_name
  if user_db.elo <= 0:
    return u'%s | %s' % (user_db.name, brand)
  return _(u'{name} · #{rank} στο {brand}', name=user_db.name, rank=user_db.rank, brand=brand)


def share_version(*user_dbs):
  """Changes whenever a share image of these players would look different,
  so chat apps fetch the new picture instead of their cached one."""
  return '-'.join('%d.%d.%d.%d' % (round(u.elo), u.sets_won + u.sets_lost, u.streak, u.photo % 100000)
                  for u in user_dbs if u)


###############################################################################
# Achievements
###############################################################################
ACHIEVEMENT_TEXT = {
  # kind: (title, detail); {n} is the value, {year}/{place} for year ends.
  'year': (u'No. {place} του {year}', u'Τέλος χρονιάς'),
  'no1_now': (u'No. 1 τώρα', u'{n} μέρες στην κορυφή'),
  'former_no1': (u'Πρώην No. 1', u'{n} μέρες στην κορυφή'),
  'win_streak': (u'Ρεκόρ σερί νικών', u'{n} νίκες στη σειρά'),
  'peak_elo': (u'Ψηλότερο Elo όλων', u'{n} Elo'),
  'most_wins': (u'Οι περισσότερες νίκες', u'{n} νίκες'),
  'most_matches': (u'Οι περισσότεροι αγώνες', u'{n} αγώνες'),
  'best_day': (u'Η καλύτερη μέρα', u'+{n} Elo σε μία μέρα'),
  'upset': (u'Η μεγαλύτερη έκπληξη', u'Νίκη απέναντι σε {n} Elo πάνω'),
  'most_losses': (u'Οι περισσότερες ήττες', u'{n} ήττες'),
  'loss_streak': (u'Το μεγαλύτερο σερί ηττών', u'{n} ήττες στη σειρά'),
  'matches': (u'{n}+ αγώνες', u'Ορόσημο'),
  'wins': (u'{n}+ νίκες', u'Ορόσημο'),
  'named_poures': (u'Έδωσε το όνομα', u'Σκέφτηκε το «Πούρες»'),
}
KIND_ORDER = {'named_poures': -1, 'no1_now': 0, 'former_no1': 1}
TIER_ORDER = {'gold': 0, 'silver': 1, 'bronze': 2, 'record': 3, 'milestone': 4, 'fun': 5}


def player_achievements(user_db):
  no1 = model.User.query(model.User.rank == 1).get(keys_only=True)
  today = date.today()
  active_days = config.CONFIG_DB.days
  all_badges, all_stats = match_cache.cached(
    'achievements',
    lambda: achievements.achievements(
      match_cache.rows(), today.year, today=today,
      active_days=active_days, current_no1=no1),
    extra=(today, active_days, no1))
  badges = []
  mine = list(all_badges.get(user_db.key, []))
  if user_db.named_poures:
    # One of a kind, given by the admin: not worked out from the matches.
    mine.append({'kind': 'named_poures', 'icon': u'🥔', 'tier': 'gold'})
  for badge in mine:
    title, detail = ACHIEVEMENT_TEXT[badge['kind']]
    value = badge.get('value')
    n = i18n.format_number(value) if isinstance(value, (int, float)) else value
    badges.append(dict(
      badge,
      title=_(title, n=n, place=badge.get('place'), year=badge.get('year')),
      detail=_(detail, n=n),
    ))
  badges.sort(key=lambda b: (KIND_ORDER.get(b['kind'], 2), TIER_ORDER[b['tier']], -(b.get('year') or 0)))

  stats = all_stats.get(user_db.key)
  if stats and stats['opponents']:
    rival_key = max(stats['opponents'], key=stats['opponents'].get)
    rival_db = rival_key.get()
    stats = dict(stats, rival=rival_db, rival_matches=stats['opponents'][rival_key])
  return badges, stats


###############################################################################
# Profile View
###############################################################################
def founder_years(today):
  """Full years since Poures started (Admin > Config > Founding date)."""
  return config.CONFIG_DB.founded_years(today)


@app.route('/<username>/')
def player_profile(username):
  user_db = model.User.get_by('username', username)
  if not user_db:
    flask.abort(404)

  # Newest first; matches of the same day in the order they were logged, the
  # same order the achievements use, so streak headers and badges agree.
  match_dbs = match_cache.player_matches(user_db.key)

  if match_dbs and user_db.sets_won + user_db.sets_lost == 0:
    task.calculate_sets(user_db)

  # Members who don't play tennis (no Tennis club, not on the ranking, no
  # matches) get a page with their tags and clubs only, no tennis stats.
  tennis = bool(match_dbs) or user_db.plays_tennis
  days_seen = 0
  recent_players = []
  badges, my_stats = [], None
  ranked_count = 0
  streaks = {}
  challenge = None
  viewer_db = auth.current_user_db()
  if tennis:
    if user_db.seen:
      days_seen = (date.today() - user_db.seen).days

    # Recent Elo of this player next to the players ranked closest to them.
    # (control.progress is shadowed by its view function in the package.)
    progress_module = importlib.import_module('control.progress')
    recent_players = progress_module.nearest_players(
      progress_module.chart_players(), user_db)

    badges, my_stats = player_achievements(user_db)
    ranked_count = len([u for u in model.User.ranked() if u.rank > 0])
    streaks = streak_headers(user_db, match_dbs)
    if challenges.can_take_part(viewer_db) and challenges.can_take_part(user_db) and viewer_db.key != user_db.key:
      challenge = importlib.import_module('control.challenge').challenge_state(
        viewer_db, user_db, challenges.all_challenges())

  # Members only: the phone never reaches visitors, share cards or the API.
  whatsapp = ''
  if viewer_db and viewer_db.is_club_member() and viewer_db.key != user_db.key:
    whatsapp = user_db.whatsapp_url()

  return flask.render_template(
    'player/player.html',
    title=user_db.name,
    founder_years=founder_years(date.today()),
    html_class='player-view',
    description=player_description(user_db, match_dbs, tennis),
    tennis=tennis,
    share_title=player_share_title(user_db),
    og_type='profile',
    og_image=flask.url_for('og_player', username=username, v=share_version(user_db)),
    og_image_alt=_(u'Η κάρτα του {name}: θέση, Elo, σετ και τελευταίοι αγώνες.', name=user_db.nickname) if tennis else
    _(u'Η κάρτα του {name} και τα club του.', name=user_db.nickname),
    user_db=user_db,
    match_dbs=match_dbs,
    days_seen=days_seen,
    ranked_count=ranked_count,
    recent_players=recent_players,
    badges=badges,
    my_stats=my_stats,
    streaks=streaks,
    challenge=challenge,
    whatsapp=whatsapp,
    today=date.today().isoformat(),
  )


match_order = match_cache.match_order


STREAK_HEADER_MIN = 7  # "more than 6" wins or losses in a row get a header


def streak_headers(user_db, match_dbs):
  """{index of the first (latest) match of a run: run} for every run of
  STREAK_HEADER_MIN or more wins or losses in a row. match_dbs is newest first."""
  runs = {}
  start = 0
  while start < len(match_dbs):
    result = player_result(user_db, match_dbs[start])
    end = start
    while end + 1 < len(match_dbs) and player_result(user_db, match_dbs[end + 1]) == result:
      end += 1
    count = end - start + 1
    if result in ('win', 'loss') and count >= STREAK_HEADER_MIN:
      runs[start] = dict(
        result=result,
        count=count,
        elo=sum(player_elo_diff(user_db, m) for m in match_dbs[start:end + 1]),
        first=match_dbs[end].date,
        last=match_dbs[start].date,
      )
    start = end + 1
  return runs


def player_result(user_db, match_db):
  if user_db.key == match_db.player2_key:
    return match_db.player2_result
  return match_db.player1_result


def player_elo_diff(user_db, match_db):
  if user_db.key == match_db.player2_key:
    return match_db.elo2_diff or 0
  return match_db.elo1_diff or 0
