import collections
import importlib
import zlib

import flask

import achievements
import auth
import avatars
import bets
import club_elo
import clubs
import config
import former
import i18n
import match_cache
import model
import own_pages
import poker_stats
import poker_store
import slam_store
import task
from i18n import gettext as _

from main import app
from .bet import busy_with


def display_name(user_db):
  """Name (nickname), or just the name when they're the same."""
  if not user_db.nickname or user_db.nickname.lower() == user_db.name.lower():
    return user_db.name
  return '%s (%s)' % (user_db.name, user_db.nickname)


def club_names(user_db):
  """The member's clubs in History order, in the page language."""
  names = {key: name for key, _icon, name in clubs.CLUBS}
  return [_(names[key]) for key in clubs.clean(user_db.clubs, user_db.owns)]


def founder_line(user_db):
  if not user_db.founder:
    return ''
  return _('Ιδρυτής των Πουρέδων από το {year}.', year=config.FOUNDED_YEAR)


def player_description(user_db, match_dbs=None, tennis=True):
  text = _player_description(user_db, match_dbs, tennis)
  # A tennis player's page is about their tennis, not the club's story.
  founder = '' if tennis else founder_line(user_db)
  return '%s %s' % (founder, text) if founder else text


def _player_description(user_db, match_dbs, tennis):
  brand = config.BRAND_NAME
  if not tennis:
    names = club_names(user_db)
    if names:
      return _(
        '{name}, μέλος των Πουρέδων στο {brand}. Club: {clubs}.',
        name=display_name(user_db),
        brand=brand,
        clubs=', '.join(names),
      )
    return _('{name}, μέλος των Πουρέδων στο {brand}.', name=display_name(user_db), brand=brand)
  if user_db.elo <= 0:
    return _(
      '{name} στο {brand}, το τένις club με βαθμολογία Elo.',
      name=display_name(user_db),
      brand=brand,
    )
  text = _(
    '{name} στο {brand}: #{rank} στην κατάταξη, Elo {elo}, σετ {won}-{lost}.'
    if user_db.place
    else '{name} στο {brand}: Elo {elo}, σετ {won}-{lost}.',
    name=display_name(user_db),
    brand=brand,
    rank=user_db.place,
    elo=i18n.format_number(user_db.elo),
    won=user_db.sets_won,
    lost=user_db.sets_lost,
  )
  if user_db.streak >= 2:
    text += ' ' + _('Σερί {n} νικών.', n=user_db.streak)
  if match_dbs:
    text += ' ' + _('Τελευταίος αγώνας: {date}.', date=i18n.format_date(match_dbs[0].date))
  return text


def player_share_title(user_db):
  brand = config.BRAND_NAME
  if not user_db.place:
    return '%s | %s' % (user_db.name, brand)
  return _('{name} · #{rank} στο {brand}', name=user_db.name, rank=user_db.place, brand=brand)


def share_version(*user_dbs):
  """Changes whenever a share image of these players would look different,
  so chat apps fetch the new picture instead of their cached one."""
  return '-'.join(
    '%d.%d.%d.%d.%d'
    % (round(u.elo), u.place or 0, u.sets_won + u.sets_lost, u.streak, avatars.version(u))
    for u in user_dbs
    if u
  )


def clubs_version(user_db):
  """Changes when the member's card would change its look or its icons: the
  clubs they are in, or their Warcraft III race."""
  text = '%s:%s' % (','.join(clubs.clean(user_db.clubs, user_db.owns)), user_db.race or '')
  return '%x' % (zlib.crc32(text.encode('utf-8')) & 0xFFFF)


###############################################################################
# Achievements
###############################################################################
ACHIEVEMENT_TEXT = {
  # kind: (title, detail); {n} is the value, {year}/{place} for year ends.
  'year': ('No. {place} του {year}', 'Τέλος χρονιάς'),
  'no1_now': ('No. 1 τώρα', '{n} μέρες στην κορυφή'),
  'former_no1': ('Πρώην No. 1', '{n} μέρες στην κορυφή'),
  'win_streak': ('Ρεκόρ σερί νικών', '{n} νίκες στη σειρά'),
  'peak_elo': ('Ψηλότερο Elo όλων', '{n} Elo'),
  'most_wins': ('Οι περισσότερες νίκες', '{n} νίκες'),
  'most_matches': ('Οι περισσότεροι αγώνες', '{n} αγώνες'),
  'best_day': ('Η καλύτερη μέρα', '+{n} Elo σε μία μέρα'),
  'upset': ('Η μεγαλύτερη έκπληξη', 'Νίκη απέναντι σε {n} Elo πάνω'),
  'most_losses': ('Οι περισσότερες ήττες', '{n} ήττες'),
  'loss_streak': ('Το μεγαλύτερο σερί ηττών', '{n} ήττες στη σειρά'),
  'matches': ('{n}+ αγώνες', 'Ορόσημο'),
  'wins': ('{n}+ νίκες', 'Ορόσημο'),
}
KIND_ORDER = {'no1_now': 0, 'former_no1': 1}
TIER_ORDER = {'gold': 0, 'silver': 1, 'bronze': 2, 'record': 3, 'milestone': 4, 'fun': 5}


def player_achievements(user_db):
  no1 = model.User.query(model.User.rank == 1).get(keys_only=True)
  today = slam_store.today()
  active_days = config.ACTIVE_DAYS
  all_badges, all_stats = match_cache.cached(
    'achievements',
    lambda: achievements.achievements(
      match_cache.rows(), today.year, today=today, active_days=active_days, current_no1=no1
    ),
    extra=(today, active_days, no1),
  )
  badges = []
  for badge in all_badges.get(user_db.key, []):
    title, detail = ACHIEVEMENT_TEXT[badge['kind']]
    value = badge.get('value')
    n = i18n.format_number(value) if isinstance(value, (int, float)) else value
    badges.append(
      dict(
        badge,
        title=_(title, n=n, place=badge.get('place'), year=badge.get('year')),
        detail=_(detail, n=n),
      )
    )
  badges.sort(
    key=lambda b: (KIND_ORDER.get(b['kind'], 2), TIER_ORDER[b['tier']], -(b.get('year') or 0))
  )

  stats = all_stats.get(user_db.key)
  if stats and stats['opponents']:
    rival_key = max(stats['opponents'], key=stats['opponents'].get)
    rival_db = rival_key.get()
    stats = dict(stats, rival=rival_db, rival_matches=stats['opponents'][rival_key])
  return badges, stats


def poker_badges(user_db, viewer_db):
  """The bubble, after the tennis. Where the money stopped on a night is
  for whoever sees the poker money, so the badge is too."""
  if not poker_store.is_member(viewer_db):
    return []
  count = poker_stats.bubbles(poker_store.played(), user_db.key.id())
  if not count:
    return []
  return [
    {
      'kind': 'bubble_out',
      'icon': '🫧',
      'value': count,
      'tier': 'fun',
      'title': 'Bubble' if count == 1 else 'Bubble × %d' % count,
      'detail': _('Μία θέση έξω από τα λεφτά'),
    }
  ]


###############################################################################
# Profile View
###############################################################################
def founder_years(today):
  """Full years since Poures started (config.FOUNDED)."""
  return config.founded_years(today)


@app.route('/<username>/')
def player_profile(username):
  user_db = model.User.get_by('username', username)
  if not user_db:
    flask.abort(404)
  team_module = importlib.import_module('control.team')
  if user_db.outsider:
    return team_module.outsider_page(user_db)

  # Newest first; matches of the same day in the order they were logged, the
  # same order the achievements use, so streak headers and badges agree.
  match_dbs = match_cache.player_matches(user_db.key)

  if match_dbs and user_db.sets_won + user_db.sets_lost == 0:
    task.calculate_sets(user_db)

  # Members who don't play tennis (no Tennis club, not on the ranking, no
  # matches) get a page with their tags and clubs only, no tennis stats.
  # Everyone who does, on the ranking, inactive or retired, gets a tennis
  # profile: nothing about the Poures themselves, like Founder or Godfather
  # (Lipis, 2026-12-22).
  tennis = bool(match_dbs) or user_db.plays_tennis
  days_seen = 0
  recent_players = []
  rows = []
  badges, my_stats = [], None
  ranked_count = 0
  streaks = {}
  bet = None
  viewer_db = auth.current_user_db()
  if tennis:
    if user_db.seen:
      days_seen = (slam_store.today() - user_db.seen).days

    # Recent Elo of this player next to the players ranked closest to them.
    # (control.progress is shadowed by its view function in the package.)
    progress_module = importlib.import_module('control.progress')
    player_dbs = model.User.players()
    recent_players = progress_module.nearest_players(
      progress_module.chart_players(player_dbs), user_db
    )

    badges, my_stats = player_achievements(user_db)
    ranked_count = len([u for u in player_dbs if 0 < u.rank < config.MAX_PLAYERS])
    streaks = match_cache.cached(
      'streak_headers:%s' % user_db.key.id(), lambda: streak_headers(user_db, match_dbs)
    )
    rows = result_rows(user_db, viewer_db)
    if bets.can_take_part(viewer_db) and viewer_db.key != user_db.key and user_db.is_player:
      # The bet of the two, or whether the button next to the name can offer one.
      everything = bets.everything()
      bet = busy_with(viewer_db, everything).get(user_db.key)
      bet = bet or bets.problem(viewer_db, user_db, everything) or 'can'

  badges = badges + poker_badges(user_db, viewer_db)

  # Members only: the phone never reaches visitors, share cards or the API.
  whatsapp = ''
  if viewer_db and viewer_db.key != user_db.key and viewer_db.sees_phone_of(user_db):
    whatsapp = user_db.whatsapp_url()

  secret_page = importlib.import_module('control.secret_page')
  own = own_pages.on_profile(user_db, viewer_db, secret_page.is_public)

  return flask.render_template(
    'player/player.html',
    title=user_db.name,
    founder_years=founder_years(slam_store.today()),
    html_class='player-view',
    description=player_description(user_db, match_dbs, tennis),
    tennis=tennis,
    share_title=player_share_title(user_db),
    og_type='profile',
    og_image=flask.url_for(
      'og_player',
      username=username,
      v='-'.join(
        v for v in (share_version(user_db), clubs_version(user_db), club_elo.version(user_db)) if v
      ),
    ),
    og_image_alt=_(
      'Η κάρτα του {name}: θέση, Elo, σετ και τελευταίοι αγώνες.', name=user_db.nickname
    )
    if tennis
    else _('Η κάρτα του {name} και τα club του.', name=user_db.nickname),
    user_db=user_db,
    match_dbs=match_dbs,
    row_groups=row_groups(rows, streaks),
    days_seen=days_seen,
    ranked_count=ranked_count,
    recent_players=recent_players,
    badges=badges,
    my_stats=my_stats,
    streaks=streaks,
    bet=bet,
    bet_max=bets.MAX_OFFERS,
    whatsapp=whatsapp,
    team=team_module.team(user_db),
    own_pages=[
      (page, secret_page.is_public(page), secret_page.is_new(page))
      for page in own
      if secret_page.may_open(page, viewer_db)
    ],
    today=slam_store.today().isoformat(),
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
        elo=sum(player_elo_diff(user_db, m) for m in match_dbs[start : end + 1]),
        first=match_dbs[end].date,
        last=match_dbs[start].date,
      )
    start = end + 1
  return runs


###############################################################################
# The results table
###############################################################################
# A match seen from one player's side. Plain values, worked out once per
# change of the matches: reading a Match property hundreds of times a page
# is slow.
Played = collections.namedtuple(
  'Played', 'match_db match_id date surface opponent_key result won lost elo_diff'
)
ResultRow = collections.namedtuple(
  'ResultRow',
  'surface surface_label href match_url result result_text won lost '
  'elo_class elo_text opponent date_text edit_url',
)
RESULT_TEXT = {'win': 'Νίκη', 'loss': 'Ήττα', 'draw': 'Ισοπαλία'}


def played_matches(user_db):
  """The player's matches from their side, newest first (see Played)."""
  me = user_db.key

  def compute():
    played = []
    for match_db in match_cache.player_matches(me):
      second = match_db.player2_key == me
      result = match_db.player2_result if second else match_db.player1_result
      sets = (match_db.player1_sets, match_db.player2_sets)
      played.append(
        Played(
          match_db=match_db,
          match_id=match_db.key.id(),
          date=match_db.date,
          surface=match_db.surface,
          opponent_key=match_db.player1_key if second else match_db.player2_key,
          result=result,
          won=sets[0] if result == 'win' else sets[1],
          lost=sets[1] if result == 'win' else sets[0],
          elo_diff=(match_db.elo2_diff if second else match_db.elo1_diff) or 0,
        )
      )
    return played

  return match_cache.cached('played_matches:%s' % me.id(), compute)


def url_pattern(endpoint, **values):
  """url_for() once, for many links that differ in one number: the value
  given as None is the number, filled in with `pattern % number`."""
  marker = 987654321987
  (name,) = [key for key, value in values.items() if value is None]
  url = flask.url_for(endpoint, **dict(values, **{name: marker}))
  return url.replace('%', '%%').replace(str(marker), '%d')


def can_edit_check(viewer_db):
  """can_edit(played) for the visitor, the same answer as
  match_my.can_change_match but cheap for a long list: admins can fix any
  match, players only recent ones, so the old ones aren't looked at."""
  from control import match_my

  if not viewer_db:
    return lambda played: False
  if viewer_db.admin:
    return lambda played: True
  if match_my.edit_days() <= 0:
    return lambda played: False
  since = match_my.edit_since()
  return lambda played: bool(
    played.date
    and played.date >= since
    and match_my.can_change_match(played.match_db, viewer_db)[0]
  )


def result_rows(user_db, viewer_db):
  """A row of the results table for every match, newest first. A long
  career is hundreds of rows, so whatever repeats (the opponent's name and
  photo, the links, the words) is worked out once and not once per row."""
  played_list = played_matches(user_db)
  opponent_keys = list({played.opponent_key for played in played_list})
  opponent_cell = flask.get_template_attribute('player/opponent.html', 'opponent')
  opponents = {}
  for key, opponent_db in zip(opponent_keys, former.members(opponent_keys)):
    opponents[key.id()] = (
      flask.url_for('h2h', username1=user_db.username, username2=opponent_db.username)
      if opponent_db.username
      else None,
      opponent_cell(opponent_db),
    )
  match_url = url_pattern('match_view', match_id=None)
  edit_url = url_pattern('match_submit', match_id=None)
  result_text = {result: _(text) for result, text in RESULT_TEXT.items()}
  surface_label = {}
  dates = {}
  can_edit = can_edit_check(viewer_db)

  rows = []
  for played in played_list:
    h2h_url, cell = opponents[played.opponent_key.id()]
    surface = played.surface
    if surface not in surface_label:
      surface_label[surface] = i18n.surface_name(surface)
    if played.date not in dates:
      dates[played.date] = i18n.format_date(played.date, 'short')
    link = match_url % played.match_id
    elo_diff = played.elo_diff
    rows.append(
      ResultRow(
        surface=surface,
        surface_label=surface_label[surface],
        href=h2h_url or link,
        match_url=link,
        result=played.result,
        result_text=result_text[played.result],
        won=played.won,
        lost=played.lost,
        elo_class='win' if elo_diff > 0 else 'loss' if elo_diff < 0 else 'draw',
        elo_text=('+' if elo_diff > 0 else '') + i18n.format_number(elo_diff, 1)
        if elo_diff
        else '0.0',
        opponent=cell,
        date_text=dates[played.date],
        edit_url=edit_url % played.match_id if can_edit(played) else None,
      )
    )
  return rows


def player_result(user_db, match_db):
  if user_db.key == match_db.player2_key:
    return match_db.player2_result
  return match_db.player1_result


def player_elo_diff(user_db, match_db):
  if user_db.key == match_db.player2_key:
    return match_db.elo2_diff or 0
  return match_db.elo1_diff or 0


def row_groups(rows, streaks):
  """The rows as [(run, rows)]: every long streak (see streak_headers) with
  its own rows, and the rows between streaks together with run None."""
  groups = []
  start = 0
  for index, run in sorted(streaks.items()):
    if index > start:
      groups.append((None, rows[start:index]))
    start = index + run['count']
    groups.append((run, rows[index:start]))
  if start < len(rows):
    groups.append((None, rows[start:]))
  return groups
