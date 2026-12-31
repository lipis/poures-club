"""Poures TV: what the channel shows between the matches, and in its small window while
somebody plays (control/tv.py).

Nobody pays for one. An ad is the crew's own news dressed up as something from TV: a medicine
for whoever just lost Elo, the place above yours as a flat for sale, the last game of chess, a
pub that knows nothing about its basement. Everything one of them says is true. What the shop
has is in tv_shop.py, the blackboard outside the pub in tv_board.py, what No. 1 wears, drives
and gives away in tv_number_one.py, a night of poker that is ahead in tv_reunion.py and
tv_new_york.py, and the few that are real ads, for the work of somebody from the club, in
tv_friends.py. Two of them are no ads at all, but the real news (tv_real.py).

They are targeted. Each kind has a function here that takes a Viewer and answers with what
the ad needs, or None when it has nothing to say to them, and each says on the screen why
it is there. Nobody is asked what they like, and nothing about it is saved: the reasons
are what the site knows anyway, their clubs, their last match and the two on the court.
What somebody skips or opens stays in their own browser (site/tv.ts), and only how many did
is counted (tv_ratings.py). The music is another thing (gigs.py): somebody puts it on by hand,
the same for everybody.

They are called spots everywhere, also in the addresses and the classes: a browser that
blocks ads would block these as well.

An ad only says what its viewer finds on the site too, so it asks the same function as
the page that it opens. Mind that a TV can hang on a wall: nothing that is a secret, no
money and nobody's address, whoever is watching, and of a closed club (clubs.CLOSED) only
its door, and what it says itself of a night that is ahead (tv_reunion.py). Only what is on the
match that they watch has its euros (coupons()), for the ones who see them on the site too, and
what a thing costs in a shop.

The words are in templates/tv/spot/<kind>.html, the looks in tv-spots.css.
"""

import collections
from datetime import timedelta
import itertools
import logging
import random

import flask

import auth
import bet_places
import bets
import chess_club
import chess_store
from chess_title import halves
import chess_tour
import club_elo
import clubs
import config
import former
from i18n import format_number
from i18n import gettext as _
import live_store
import match_cache
import model
from once import once
import poker_club
import rating
import slam_store
import slips
import teams
import tv_desk

from .bet import bet_url
from .chess_tour import reigning
from .chess_tour import seen
from .chess_tour import title_url
from .club_home import birthday_rows
from .club_home import url_of
from .h2h import h2h_record
from .history import garmin_members
from .progress import elo_history
from .watch import rankings

# Days. A result is news for so long, and whoever hasn't played for RUSTY gets oiled.
NEWS, SORE, RUSTY = 10, 14, 21
WEATHER = 30
BIRTHDAY = 7
STREAK = 3  # wins in a row that make somebody wanted
RIVALS = 4  # matches that two people need for a film about them
SKY = 5  # people on the weather map
CHESS_MOVES = 6
TITLE_DAYS = 60  # after a chess tour, for as long as nobody makes the draw
COUPONS = 3  # of a match in one ad, the biggest ones
MOST = 16  # ads in one go; then the page asks for more

# Whose news it is, in the order that they take turns. LIVE is everybody's: it's happening.
LIVE, ME, MINE, COURT, SALE, REST = 'live', 'me', 'mine', 'court', 'sale', 'rest'
NIGHT = 'night'  # what everybody talks about today (tv_reunion.py)
LOUD = 3  # of those for every other one

# sign: what the boards behind the court write, in English as everything on them.
# title: how the programme calls it. seconds: how long it takes to read.
Kind = collections.namedtuple('Kind', 'name club sign title seconds build')
# near: ME and so on. why: the line under it. news: all of it in one line, for the ticker
# and for whoever can't see it. show: what its template asks for.
Spot = collections.namedtuple('Spot', 'kind club sign title seconds near url why news show')

KINDS = []


def spot(name, club, sign, title, seconds=12):
  """Puts a function on the list, as the ad of this name."""

  def add(build):
    KINDS.append(Kind(name, club, sign, title, seconds, build))
    return build

  return add


class Viewer:
  """Whoever is watching, and what: their account or None, and the match that is on.
  With `all_of_them` the ones that they have no reason to see come too, with values that
  could be theirs: for whoever runs Tennis, in a match that plays itself."""

  def __init__(self, user_db=None, live_db=None, all_of_them=False):
    self.user_db = user_db
    self.live_db = live_db
    self.all = all_of_them
    self.today = slam_store.today()
    is_in = bool(user_db and user_db.in_crew)
    self.member_db = user_db if is_in else None
    # Whether they hear of poker. The shows of the TV are made for nobody in particular, so
    # tv_programme.py says it for them.
    self.in_crew = is_in
    self.sees_bets = bets.can_see(self.member_db)
    self.clubs = set(user_db.club_tags_keys()) if is_in else set()
    self.is_player = clubs.TENNIS in self.clubs
    # Who their tennis is about: themselves, or the player whose team they are in.
    self.player_db = self.member_db if self.is_player else self._from_the_box()
    self.court = list(live_db.player_keys) if live_db else []
    self.had = []  # what this screen has had already of the ones that are many (tv_real.py)

  def _from_the_box(self):
    jobs = teams.of_worker(self.user_db) if self.user_db else []
    return next((job.user for job in jobs if job.is_on and job.sport == clubs.TENNIS), None)

  @property
  def key(self):
    return self.player_db.key if self.player_db else None

  def is_me(self, user_db):
    return bool(self.member_db and user_db and user_db.key == self.member_db.key)

  def near(self, *user_dbs, club=None):
    """Whose news something about these people is."""
    keys = {user_db.key for user_db in user_dbs if user_db}
    if self.key in keys or (self.member_db and self.member_db.key in keys):
      return ME
    if keys & set(self.court):
      return COURT
    return MINE if club in self.clubs else REST


def days_ago(viewer, day):
  return (viewer.today - day).days


def score_of(match_db, key):
  """The match as one of its two sees it: (their sets, the other's, the other's key,
  their Elo)."""
  first = match_db.player1_key == key
  mine, theirs = match_db.player1_sets or 0, match_db.player2_sets or 0
  other_key = match_db.player2_key if first else match_db.player1_key
  diff = match_db.elo1_diff if first else match_db.elo2_diff
  return (mine, theirs, other_key, diff or 0) if first else (theirs, mine, other_key, diff or 0)


def match_show(match_db):
  """The two and the sets of each, the winner first."""
  dbs = former.members([match_db.player1_key, match_db.player2_key])
  rows = list(zip(dbs, [match_db.player1_sets or 0, match_db.player2_sets or 0]))
  rows.sort(key=lambda row: -row[1])
  return {
    'rows': rows,
    'draw': rows[0][1] == rows[1][1],
    'day': match_db.date,
    'surface': match_db.surface,
  }


def match_line(show):
  (first_db, mine), (second_db, theirs) = show['rows']
  return '%s – %s %d–%d' % (first_db.nickname, second_db.nickname, mine, theirs)


def match_url(match_db):
  return flask.url_for('match_view', match_id=match_db.key.id())


def h2h_url(first_db, second_db):
  return flask.url_for('h2h', username1=first_db.username, username2=second_db.username)


def ranked():
  """The ranking, without whoever never played."""
  return [user_db for user_db in model.User.by_rank() if user_db.place and user_db.seen]


###############################################################################
# Tennis
###############################################################################
@spot('news', clubs.TENNIS, 'POURES NEWS', 'Έκτακτο δελτίο')
def news(viewer):
  """The last match. When there hasn't been one for a while, that is the news."""
  matches = match_cache.matches()
  if not matches:
    return None
  match_db = matches[-1]
  show, days = match_show(match_db), days_ago(viewer, match_db.date)
  dbs = [user_db for user_db, _sets in show['rows']]
  near = viewer.near(*dbs)
  if days > NEWS:
    why = _('Το βλέπεις γιατί και το τίποτα είναι είδηση.')
    line = _('Καμία είδηση από τα γήπεδα εδώ και {n} μέρες', n=days)
    return dict(near=REST, url=match_url(match_db), why=why, news=line, quiet=days)
  why = (
    _('Το βλέπεις γιατί ήσουν εκεί. Η πατάτα επίσης.')
    if near == ME and viewer.is_player
    else _('Το βλέπεις γιατί είναι το τελευταίο νέο από τα γήπεδα.')
  )
  return dict(show, near=near, url=match_url(match_db), why=why, news=match_line(show))


@spot('medicine', clubs.TENNIS, 'ELODOL', 'Υγεία και Elo')
def medicine(viewer):
  """For whoever lost Elo in their last match."""
  found = match_cache.player_matches(viewer.key)[:1] if viewer.is_player else []
  lost = 0
  if found and days_ago(viewer, found[0].date) <= SORE:
    lost = -round(score_of(found[0], viewer.key)[3])
  why = _('Το βλέπεις γιατί ο τελευταίος σου αγώνας κόστισε {n} Elo.', n=lost)
  if lost < 1:
    if not viewer.all:
      return None
    lost, why = 14, for_whom(_('όποιον έχασε τον τελευταίο του αγώνα'))
  line = _('Elodol, για πόνους στο Elo')
  return dict(near=ME, url=flask.url_for('rules'), why=why, news=line, lost=lost)


@spot('rust', clubs.TENNIS, 'SKOURIOL', 'Το σπίτι και η ρακέτα')
def rust(viewer):
  """For whoever hasn't played for weeks."""
  found = match_cache.player_matches(viewer.key)[:1] if viewer.is_player else []
  days = days_ago(viewer, found[0].date) if found else 0
  why = _('Το βλέπεις γιατί έχεις {n} μέρες να παίξεις.', n=days)
  if days < RUSTY:
    if not viewer.all:
      return None
    days, why = 33, for_whom(_('όποιον έχει τρεις βδομάδες να παίξει'))
  line = _('Σκουριόλ, για ρακέτες που τρίζουν')
  return dict(near=ME, url=flask.url_for('live_new'), why=why, news=line, days=days)


@spot('movie', clubs.TENNIS, 'COMING SOON', 'Σινεμά')
def movie(viewer):
  """The next part of the story of two rivals: theirs, the one of the two on the court, or
  the longest of all."""
  met = collections.Counter(
    frozenset((match_db.player1_key, match_db.player2_key)) for match_db in match_cache.matches()
  )
  mine = [(pair, count) for pair, count in met.most_common() if viewer.key in pair]
  court = frozenset(viewer.court)
  picks = [(mine[0] if mine else None, ME), ((court, met[court]) if court else None, COURT)]
  picks.append((met.most_common(1)[0] if met else None, REST))
  for pick, near in picks:
    if not pick or pick[1] < RIVALS:
      continue
    keys = sorted(pick[0], key=lambda key: (key != viewer.key, key.id()))
    first_db, second_db = former.members(keys)
    if not (getattr(first_db, 'username', '') and getattr(second_db, 'username', '')):
      continue
    count = pick[1]
    record = h2h_record(first_db, second_db)
    on = set(keys) == set(viewer.court)
    if on:
      why = _('Το βλέπεις γιατί πρωταγωνιστούν μπροστά στα μάτια σου.')
    elif near == ME and viewer.is_player:
      why = _('Το βλέπεις γιατί έχετε παίξει {n} φορές και η ιστορία δεν τελειώνει.', n=count)
    elif near == ME:
      why = _('Το βλέπεις γιατί παίζει ο παίχτης σου, και αυτό το έργο δεν τελειώνει.')
    else:
      why = _('Το βλέπεις γιατί κανένα άλλο ζευγάρι δεν έχει παίξει τόσες φορές.')
    names = '%s v %s' % (first_db.nickname, second_db.nickname)
    return dict(
      near=near,
      url=h2h_url(first_db, second_db),
      why=why,
      news=_('{names}: Μέρος {n}, σύντομα στα γήπεδα', names=names, n=count + 1),
      dbs=[first_db, second_db],
      sets=record[1:],
      count=count,
      part=count if on else count + 1,
      on=on,
    )
  return None


@spot('estate', clubs.TENNIS, 'POURES HOMES', 'Αγγελίες ακινήτων')
def estate(viewer):
  """The place above theirs on the ranking, for sale. Its price is what it takes."""
  floors = ranked()
  at = next((n for n, user_db in enumerate(floors) if user_db.key == viewer.key), None)
  if at is None or len(floors) < 3:
    return None
  mine = viewer.is_player
  # Three floors above and one below, as far as there are any.
  first = max(0, min(at - 2, len(floors) - 4))
  show = {'floors': floors[first : first + 4], 'me': floors[at], 'top': at == 0}
  if at == 0:
    below_db = floors[1]
    price = max(1, round(floors[0].elo - below_db.elo))
    why = _('Το βλέπεις γιατί το No. 1 είσαι εσύ.')
    line = _('Το ρετιρέ της κατάταξης δεν πωλείται')
    show.update(other=below_db, price=price)
  else:
    above_db = floors[at - 1]
    price = max(1, round(above_db.elo - floors[at].elo))
    why = _('Το βλέπεις γιατί μένεις ακριβώς από κάτω.')
    line = _('Πωλείται το #{n}, {price} Elo', n=at, price=price)
    show.update(other=above_db, price=price)
  if not mine:
    why = _('Το βλέπεις γιατί ο παίχτης σου ψάχνει σπίτι με θέα.')
  return dict(show, near=ME, url=url_of(clubs.TENNIS), why=why, news=line)


@spot('weather', clubs.TENNIS, 'ELO METEO', 'Ο καιρός')
def weather(viewer):
  """Who went up and who went down in a month, as a weather map."""
  history = elo_history()
  since = (viewer.today - timedelta(WEATHER)).isoformat()
  changes = {}
  for user_db in ranked():
    days = history.get(user_db.key) or []
    before = [elo for day, elo in days if day < since]
    if days and days[-1][0] >= since:
      start = before[-1] if before else config.START_ELO
      changes[user_db.key] = (user_db, round(days[-1][1] - start))
  if len(changes) < 3:
    return None
  rows = sorted(changes.values(), key=lambda row: -abs(row[1]))
  first = [key for key in [viewer.key, *viewer.court] if key in changes]
  picked = [changes[key] for key in dict.fromkeys(first)]
  picked += [row for row in rows if row not in picked]
  mine = changes.get(viewer.key)
  if mine and not viewer.is_player:
    why = _('Το βλέπεις γιατί κάτω από αυτόν τον ουρανό παίζει ο παίχτης σου.')
  elif mine and mine[1] < 0:
    why = _('Το βλέπεις γιατί έξω βρέχει και δεν πήρες ομπρέλα.')
  elif mine and mine[1] > 0:
    why = _('Το βλέπεις γιατί πάνω από εσένα έχει λιακάδα.')
  else:
    why = _('Το βλέπεις γιατί για κάτι πρέπει να μιλάμε.')
  best_db, up = max(changes.values(), key=lambda row: row[1])
  return dict(
    near=ME if mine else REST,
    url=flask.url_for('progress'),
    why=why,
    news=_('Λιακάδα πάνω από: {name}, {n} Elo', name=best_db.nickname, n='%+d' % up),
    rows=picked[:SKY],
    days=WEATHER,
  )


@spot('wanted', clubs.TENNIS, 'WANTED', 'Καταζητούνται')
def wanted(viewer):
  """Whoever nobody can stop. The reward is what a set against them is worth."""
  running = [db for db in ranked() if (db.streak or 0) >= STREAK]
  fresh = [db for db in running if db.seen and days_ago(viewer, db.seen) <= config.ACTIVE_DAYS]
  if not fresh:
    return None
  user_db = max(fresh, key=lambda db: (db.streak, db.elo))
  url, reward = flask.url_for('player_profile', username=user_db.username), None
  if viewer.is_me(user_db):
    why = _('Το βλέπεις γιατί σε ψάχνουν. Κρύψου.')
  elif viewer.is_player and viewer.player_db.elo:
    why = _('Το βλέπεις γιατί κάποιος πρέπει να βάλει ένα τέλος.')
    url = h2h_url(viewer.player_db, user_db)
    gain = rating.set_diff(viewer.player_db.elo, user_db.elo, 1, config.K_FACTOR)[0]
    reward = max(1, round(gain))
  else:
    why = _('Το βλέπεις γιατί ίσως ξέρεις κάτι.')
  return dict(
    near=ME if reward else viewer.near(user_db, club=clubs.TENNIS),
    url=url,
    why=why,
    news=_('Καταζητείται: {name}, {n} νίκες στη σειρά', name=user_db.nickname, n=user_db.streak),
    db=user_db,
    reward=reward,
  )


@spot('watch', clubs.TENNIS, 'PATATEK', 'Η ώρα η καλή')
def watch(viewer):
  """The time, as at every tournament: until the next draw when there is one."""
  slam_db = slam_store.current()
  show = {'state': '', 'slam': slam_db, 'days': None}
  url = url_of(clubs.TENNIS)
  why = _('Το βλέπεις γιατί η ώρα περνάει.')
  line = _('Ώρα για τένις')
  if slam_db and not slam_db.demo:
    url = flask.url_for('slam_view', ref=slam_db.ref)
    if slam_db.status == 'open' and slam_db.draw_at:
      days = (slam_store.local_date(slam_db.draw_at) - viewer.today).days
      if days >= 0:
        show.update(state='draw', days=days)
        line = _('Η κλήρωση για το {slam} πλησιάζει', slam=slam_db.name)
        if viewer.member_db and viewer.member_db.key.id() in slam_db.signed:
          why = _('Το βλέπεις γιατί δήλωσες συμμετοχή, και η κλήρωση δεν περιμένει κανέναν.')
    elif slam_db.status == 'playing':
      show.update(state='on')
      line = _('{slam}: παίζεται τώρα', slam=slam_db.name)
  return dict(show, near=MINE if viewer.is_player else REST, url=url, why=why, news=line)


@spot('archive', clubs.TENNIS, 'EPIKAIRA', 'Πουρές Επίκαιρα')
def archive(viewer):
  """What happened on this day in another year, or in this week."""
  found = []
  for match_db in match_cache.matches():
    is_other = viewer.key not in (match_db.player1_key, match_db.player2_key)
    # New Year's Eve is close to New Year's Day.
    for year in range(viewer.today.year - 1, viewer.today.year + 2):
      try:
        off = abs((match_db.date.replace(year=year) - viewer.today).days)
      except ValueError:  # 29 February
        continue
      if off <= 3 and year > match_db.date.year:
        found.append((off, is_other, year - match_db.date.year, match_db.key.id(), match_db))
  if not found:
    return None
  exact = [row for row in found if row[0] == 0]
  _off, is_other, years, _id, match_db = min(exact or found, key=lambda row: row[:4])
  show = match_show(match_db)
  mine = not is_other and viewer.is_player
  why = (
    _('Το βλέπεις γιατί ήσουν εκεί, με λιγότερους πόνους στη μέση.')
    if mine
    else _('Το βλέπεις γιατί όλα έχουν ξαναγίνει.')
  )
  return dict(
    show,
    near=ME if mine else viewer.near(*[db for db, _sets in show['rows']]),
    url=match_url(match_db),
    why=why,
    news='%d: %s' % (match_db.date.year, match_line(show)),
    exact=bool(exact),
  )


@spot('bet', clubs.TENNIS, 'FREE DINNER', 'Κουζίνα')
def bet(viewer):
  """The bet that everybody waits for: who eats for free."""
  shown = bet_to_show(viewer)
  if not shown:
    return None
  mine = any(viewer.is_me(player_db) for player_db in shown.players)
  owed = shown.stage == 'over'
  if owed and mine:
    return None  # they get the one of debt()
  if owed and (bets.comment(shown) is False or bets.is_on_tv(shown) and bets.news_of(shown.table)):
    return None  # the paparazzi have it, or nobody does (dinner_news.py)
  if owed:
    why = _('Το βλέπεις γιατί τα χρέη τιμής λέγονται στην τηλεόραση.')
    line = _('Χρωστάει δείπνο: {name}', name=bets.owes(shown).nickname)
  else:
    why = (
      _('Το βλέπεις γιατί τον λογαριασμό μπορεί να τον πληρώσεις εσύ.')
      if mine
      else _('Το βλέπεις γιατί κάποιος θα φάει τζάμπα, και δεν είσαι εσύ.')
    )
    names = ' – '.join(player_db.nickname for player_db in shown.players)
    line = _('Ποιος κερνάει; {names}', names=names)
  return dict(
    near=ME if mine else viewer.near(*shown.players),
    url=bet_url(shown),
    why=why,
    news=line,
    owed=owed,
    host=bets.owes(shown),
    days=bets.owed_days(shown) if owed else 0,
    rows=list(zip(shown.players, shown.now['sets'], shown.goals)),
    **food_show(shown),
  )


@spot('debt', clubs.TENNIS, 'ONLY TODAY', 'Τηλεαγορά')
def debt(viewer):
  """For the two of a bet that is over, until the dinner has been eaten: a call to order
  for one of them, and a table for the other."""
  shown = bet_to_show(viewer, mine=True)
  if shown:
    owes, days = viewer.is_me(bets.owes(shown)), bets.owed_days(shown)
    if not owes:
      why = _('Το βλέπεις γιατί έχασες, και ακόμα δεν έφαγες.')
    elif days > 1:
      why = _('Το βλέπεις γιατί το χρωστάς εδώ και {n} μέρες.', n=days)
    elif days:
      why = _('Το βλέπεις γιατί το χρωστάς. Από χθες.')
    else:
      why = _('Το βλέπεις γιατί το χρωστάς. Από σήμερα.')
    host_db, guest_db = bets.winner(shown), bets.loser(shown)
    url = bet_url(shown)
    food = food_show(shown)
  elif viewer.all and viewer.sees_bets and len(ranked()) > 1:
    owes, why = True, for_whom(_('όποιον χρωστάει δείπνο'))
    host_db, guest_db = ranked()[:2]
    url, food = flask.url_for('bets_page'), food_of_place(next(iter(bet_places.PLACES)))
  else:
    return None
  line = _('Μόνο σήμερα: ένα δείπνο που το έχεις ήδη κερδίσει')
  if not owes:
    line = _('Ένα δείπνο σε περιμένει')
  show = {'owes': owes, 'host': host_db, 'guest': guest_db}
  return dict(show, near=ME, url=url, why=why, news=line, **food)


def bet_to_show(viewer, mine=False):
  """The bet of the ads: with `mine` the one that is over and still owed to the viewer or
  by them, and without it the one on top of the tennis homepage."""
  if not viewer.sees_bets:
    return None
  # With the bill in they have had it, and only its picture is missing.
  every = [shown for shown in bets.everything() if bets.phase(shown) != bets.PAID]
  if not mine:
    return bets.on_top([shown for shown in every if not shown.dinner])
  if not viewer.is_player:
    return None
  owed = [shown for shown in every if bets.owes(shown)]
  return next((shown for shown in owed if any(map(viewer.is_me, shown.players))), None)


def food_show(shown):
  return food_of_place(shown.place)


def food_of_place(key):
  place = bet_places.PLACES[key]
  food = bet_places.FOODS[place.food]
  return {'place': place, 'food': food, 'pieces': [piece.name for piece in food.pieces]}


###############################################################################
# The other clubs
###############################################################################
@spot('pub', clubs.POKER, poker_club.PUB.upper(), 'Νυχτερινή ζώνη')
def pub(viewer):
  """The pub over a closed club (poker_club.py): the same for all of us, whoever is in it too,
  who may not be watching alone. A visitor doesn't hear that it is there."""
  if not viewer.in_crew:
    return None
  return dict(
    near=REST,
    url=flask.url_for('club_poker'),
    why=_('Το βλέπεις γιατί από εκεί κάτω στην TV βγαίνει μόνο η παμπ.'),
    news='%s: %s' % (poker_club.PUB, _('Για το υπόγειο δεν ξέρουμε τίποτα.')),
  )


@spot('chess', clubs.CHESS, 'CHECKMATE', 'Αθλητισμός χωρίς ιδρώτα', seconds=14)
def chess(viewer):
  """The end of the last game between two of us, move by move."""
  known = {
    handle.lower(): member for handle, _x, member in chess_club.handles(club_elo.chess_members())
  }
  game = next(iter(chess_club.recent(list(known), 1)), None)
  if not game:
    return None
  end = chess_club.ending(game['moves'], CHESS_MOVES)
  if not end:
    return None
  pair = [known[game['white']], known[game['black']]]
  mine = any(viewer.is_me(user_db) for user_db in pair)
  if mine:
    why = _('Το βλέπεις γιατί έπαιζες κι εσύ. Πάμε πάλι από την αρχή του τέλους.')
  elif clubs.CHESS in viewer.clubs:
    why = _('Το βλέπεις γιατί ξέρεις πώς πάει το άλογο.')
  else:
    why = _('Το βλέπεις γιατί κάθεσαι ήδη.')
  won = {'1-0': 0, '0-1': 1}.get(game['result'])
  names = [user_db.nickname for user_db in pair]
  line = _('Σκάκι: ισοπαλία, {names}', names=' – '.join(names))
  if won is not None:
    line = _('Σκάκι: κέρδισε {name}, με {other}', name=names[won], other=names[1 - won])
  return dict(
    near=ME if mine else viewer.near(*pair, club=clubs.CHESS),
    url=flask.url_for('club_chess'),
    why=why,
    news=line,
    dbs=pair,
    won=won,
    day=game['date'],
    end=end,
  )


@spot('champion', clubs.CHESS, 'AND STILL', 'Ο θρόνος')
def champion(viewer):
  """The World Champion of chess, with everything that they have won."""
  now = reigning()
  if not now:
    return None
  if viewer.is_me(now.user_db):
    why = _('Το βλέπεις γιατί ο θρόνος είναι δικός σου. Κάτσε όσο προλαβαίνεις.')
  elif clubs.CHESS in viewer.clubs:
    why = _('Το βλέπεις γιατί είσαι στο club, κι ο θρόνος δεν παίρνεται από τον καναπέ.')
  else:
    why = _('Το βλέπεις γιατί κι εσύ κάθεσαι, αλλά όχι σε θρόνο.')
  return dict(
    near=viewer.near(now.user_db, club=clubs.CHESS),
    url=flask.url_for('chess_championship'),
    why=why,
    news='%s: %s' % (_('Παγκόσμιος πρωταθλητής στο σκάκι'), now.user_db.nickname),
    champion=now,
  )


@spot('title_match', clubs.CHESS, 'THE BIG ONE', 'Το μεγάλο ματς')
def title_match(viewer):
  """The World Championship of chess for as long as it is on: who comes for the title, and
  then the match with the last move. It knows what its page knows, so no name comes out of
  the draw earlier here."""
  title_db = chess_store.of_year(chess_store.current_year(viewer.today))
  phase, closed = chess_store.phase(title_db), chess_tour.window(title_db.year)[1]
  is_old = phase == chess_store.FIELD and days_ago(viewer, closed) > TITLE_DAYS
  if phase == chess_store.OVER or is_old:
    return None
  found = seen(title_db, None)
  table = next(iter(found['tables']), None)
  name = 'World Championship %d' % title_db.year
  show = dict(name=name, score=None, stage='', games=None, is_live=False, starts=None)
  if table:
    sides = [[side['member']] for side in table['sides']]
    match, score = table['match'], [halves(side['score']) for side in table['sides']]
    show.update(score=score, stage=match.label, is_live=table['board']['is_live'])
    show['games'] = (table['number'] or table['next']['number'], match.count)
    one, other = [side['member'].nickname for side in table['sides']]
    line = '%s, %s: %s %s, %s %s' % (name, match.label, one, score[0], other, score[1])
  else:
    field, people = found['field'], found['people']
    comes = [people[user_id] for user_id in field.candidates]
    if not comes:
      return None
    # With nobody to defend the title, half of them stand on each side.
    half = (len(comes) + 1) // 2
    sides = [[people[field.champion]], comes] if field.champion else [comes[:half], comes[half:]]
    if phase == chess_store.COUNTDOWN:
      show['starts'] = slam_store.to_local(title_db.draw_at)
    line = '%s. %s' % (name, _('Ποιος θα πάρει τον τίτλο;'))
  everybody = [user_db for side in sides for user_db in side]
  if any(viewer.is_me(user_db) for user_db in everybody):
    why = _('Το βλέπεις γιατί είσαι κι εσύ μέσα. Τα άλογα δεν προπονούνται μόνα τους.')
  elif clubs.CHESS in viewer.clubs:
    why = _('Το βλέπεις γιατί είσαι στο club του σκακιού, κι όποιος δεν παίζει βλέπει.')
  else:
    why = _('Το βλέπεις γιατί το τένις έχει διάλειμμα. Εδώ μια κίνηση κρατάει και τρεις μέρες.')
  return dict(
    show,
    near=viewer.near(*everybody, club=clubs.CHESS),
    url=title_url(title_db),
    why=why,
    news=line,
    sides=sides,
  )


def best_of(club, *wanted):
  """The first of these records of a club that somebody has."""
  boards = rankings(club, garmin_members(club))
  rows = {board['key']: board for board in boards if board['rows']}
  key = next((key for key in wanted if key in rows), None)
  return (key, rows[key]['name'], rows[key]['rows'][0]) if key else (None, '', None)


@spot('run', clubs.MARATHON, '42 195 M', 'Γυμναστική στο σαλόνι')
def run(viewer):
  key, name, best = best_of(clubs.MARATHON, 'marathon', 'half', '10k', '5k')
  if not best:
    return None
  mine = viewer.is_me(best['member'])
  if mine:
    why = _('Το βλέπεις γιατί αυτός ο χρόνος είναι δικός σου. Κάτσε λίγο.')
  elif clubs.MARATHON in viewer.clubs:
    why = _('Το βλέπεις γιατί τρέχεις κι εσύ, όταν δεν βλέπεις τηλεόραση.')
  else:
    why = _('Το βλέπεις γιατί κάθεσαι πολλή ώρα και βλέπεις τηλεόραση.')
  metres = {'marathon': 42195, 'half': 21097, '10k': 10000, '5k': 5000}[key]
  return dict(
    near=ME if mine else viewer.near(best['member'], club=clubs.MARATHON),
    url=flask.url_for('club_marathon'),
    why=why,
    news='%s: %s, %s' % (_(name), best['shown'], best['member'].nickname),
    metres=metres,
    time=best['shown'],
    db=best['member'],
  )


@spot('ride', clubs.CYCLING, 'GREETINGS', 'Ταξίδια')
def ride(viewer):
  key, name, best = best_of(clubs.CYCLING, 'farthest', 'climb')
  if not best:
    return None
  mine = viewer.is_me(best['member'])
  if mine:
    why = _('Το βλέπεις γιατί η κάρτα είναι από εσένα.')
  elif clubs.CYCLING in viewer.clubs:
    why = _('Το βλέπεις γιατί το ποδήλατό σου ρωτάει πού είσαι.')
  else:
    why = _('Το βλέπεις γιατί κάποιος σε σκέφτηκε στην ανηφόρα.')
  climb = key == 'climb'
  value = '%s %s' % (format_number(round(best['value'] / (1 if climb else 1000))), best['unit'])
  return dict(
    near=ME if mine else viewer.near(best['member'], club=clubs.CYCLING),
    url=flask.url_for('club_cycling'),
    why=why,
    news='%s: %s, %s' % (_(name), value, best['member'].nickname),
    value=value,
    climb=climb,
    db=best['member'],
    day=best['date'],
  )


@spot('air', clubs.TRAILS, 'FRESH AIR', 'Καθαρός αέρας')
def air(viewer):
  _key, name, best = best_of(clubs.TRAILS, 'top')
  if not best:
    return None
  mine = viewer.is_me(best['member'])
  if mine:
    why = _('Το βλέπεις γιατί εκεί πάνω ήσουν εσύ.')
  elif clubs.TRAILS in viewer.clubs:
    why = _('Το βλέπεις γιατί λαχάνιασες κι εσύ σε ανηφόρα.')
  else:
    why = _('Το βλέπεις γιατί έχεις ώρα να ανοίξεις το παράθυρο.')
  value = '%s %s' % (best['shown'], best['unit'])
  return dict(
    near=ME if mine else viewer.near(best['member'], club=clubs.TRAILS),
    url=flask.url_for('club_trails'),
    why=why,
    news='%s: %s, %s' % (_(name), value, best['member'].nickname),
    value=value,
    db=best['member'],
    day=best['date'],
  )


@spot('regulars', clubs.BULLDOGS, 'THE USUAL', 'Μετά τη δουλειά')
def regulars(viewer):
  """The pub of the Bulldogs, that isn't on any map here. The same for all of us: nothing of
  who is in there, or when."""
  why = _('Το βλέπεις γιατί όλοι έχουν ένα τέτοιο μαγαζί. Αυτό είναι των Bulldogs.')
  if clubs.BULLDOGS in viewer.clubs:
    why = _('Το βλέπεις γιατί το ποτήρι σου σε περιμένει στο ράφι.')
  return dict(
    near=viewer.near(club=clubs.BULLDOGS),
    url=flask.url_for('club_bulldogs'),
    why=why,
    news='Bulldogs: %s' % _('Τα συνηθισμένα;'),
  )


@spot('vhs', clubs.WARCRAFT, 'WORK WORK', 'Από το αρχείο')
def vhs(viewer):
  founder = bool(viewer.member_db and viewer.member_db.founder)
  why = (
    _('Το βλέπεις γιατί ήσουν εκεί, και ακόμα χρωστάς ύπνο.')
    if founder
    else _('Το βλέπεις γιατί κάπως πρέπει να άρχισαν όλα.')
  )
  line = _('Καλοκαίρι {year}: μπήκαμε για μια ώρα', year=config.FOUNDED_YEAR)
  return dict(
    near=ME if founder else viewer.near(club=clubs.WARCRAFT),
    url=flask.url_for('club_warcraft'),
    why=why,
    news=line,
  )


@spot('agents', clubs.AGENTS, '404', '█████', seconds=9)
def agents(viewer):
  knows = clubs.AGENTS in viewer.clubs
  why = _('Ξέρεις γιατί το βλέπεις.') if knows else _('Δεν μπορούμε να σου πούμε γιατί το βλέπεις.')
  return dict(
    near=ME if knows else REST,
    url=flask.url_for('club_agents'),
    why=why,
    news=_('Αυτή η διαφήμιση δεν υπάρχει.'),
  )


###############################################################################
# The crew, and the channel itself
###############################################################################
@spot('birthday', None, 'HAPPY BDAY', 'Χρόνια πολλά')
def birthday(viewer):
  """The next one, for whoever sees the birthdays."""
  if not viewer.member_db:
    return None
  rows = [row for row in birthday_rows(viewer.member_db) if row[1] <= BIRTHDAY]
  if not rows:
    return None
  _day, away, user_db = rows[0]
  mine = viewer.is_me(user_db)
  if mine and not away:
    why = _('Το βλέπεις γιατί είναι η μέρα σου. Φύσα.')
  elif mine:
    why = _('Το βλέπεις γιατί πλησιάζει η μέρα σου. Κάνε ότι δεν το ξέρεις.')
  elif away:
    why = _('Το βλέπεις γιατί έχεις ακόμα χρόνο να βρεις δώρο.')
  else:
    why = _('Το βλέπεις γιατί δεν έχεις πια χρόνο να βρεις δώρο.')
  return dict(
    near=ME if mine else MINE,
    url=flask.url_for('birthday_list'),
    why=why,
    news='%s: %s' % (_('Χρόνια πολλά'), user_db.nickname),
    db=user_db,
    away=away,
  )


@spot('umpire', clubs.TENNIS, 'JOB OFFER', 'Μικρές αγγελίες')
def umpire(viewer):
  """While somebody plays with nobody in the chair."""
  live_db = viewer.live_db
  if not live_db or live_db.has_umpire or live_db.status != 'on':
    return None
  if viewer.key in live_db.player_keys:
    return None
  # The door of the chair says who can sit in it; without an account there is none.
  door = 'live_chair' if viewer.user_db and not live_db.demo else 'live_watch'
  return dict(
    near=COURT,
    url=flask.url_for(door, ref=live_db.ref),
    why=_('Το βλέπεις γιατί η καρέκλα είναι άδεια, και φωνάζεις ήδη out.'),
    news=_('Ζητείται διαιτητής'),
    is_free=live_store.can_help(viewer.user_db, live_db),
  )


@spot('smash', clubs.TENNIS, 'STOIXISMASH', 'Stoixismash')
def smash(viewer):
  """For whoever can put money on a match (slips.py) and hasn't yet: on the one that is on,
  before anything else, and with nobody on court, when the till opens. The two who play see it
  too, though it's not for them. Never an amount."""
  me_db, live_db = viewer.user_db, viewer.live_db
  if not slips.can_see(me_db):
    return _for_chips(live_db)
  url, players, plays = flask.url_for('stoixismash'), [], False
  if live_db and live_db.status == 'on':
    players = former.members(live_db.player_keys)
    if not live_db.demo:
      plays = me_db.key in live_db.player_keys
      if not slips.sides(live_db, players):
        return None
      if not plays and slips.problem(slips.everything(), me_db, players, live_db):
        return None
      names = {'username%d' % n: db.username for n, db in enumerate(players, 1)}
      url = flask.url_for('stoixismash', **names)
  if players:
    why = (
      _('Το βλέπεις γιατί ποντάρουν πάνω σου.')
      if plays
      else _('Το βλέπεις γιατί παίζουν τώρα, κι εσύ δεν έχεις ποντάρει ακόμα.')
    )
    news = _('Stoixismash: το ταμείο άνοιξε')
  else:
    why = _('Το βλέπεις γιατί πάντα ξέρεις ποιος θα κερδίσει.')
    news = _('Stoixismash: ανοίγει με τον επόμενο live αγώνα')
  near = ME if players else MINE
  return dict(near=near, url=url, why=why, news=news, players=players, plays=plays)


def _for_chips(live_db):
  """The same for a visitor and everybody else who has only the free chips (chips.py)."""
  players = []
  url, why = flask.url_for('stoixismash'), _('Το βλέπεις γιατί εδώ παίζουν όλοι, και δωρεάν.')
  news = _('Stoixismash: ανοίγει με τον επόμενο live αγώνα')
  if live_db and live_db.status == 'on':
    if not live_db.demo and not slips.sides(live_db):
      return None
    players = former.members(live_db.player_keys)
    news = _('Stoixismash: το ταμείο άνοιξε')
  return dict(
    near=ME if players else MINE, url=url, why=why, news=news, players=players, in_chips=True
  )


@spot('coupons', clubs.TENNIS, 'ALL BETS', 'Τα πονταρίσματα', seconds=14)
def coupons(viewer):
  """All that is on the match on court, for everybody who plays tennis, the two included. An
  offer without a yes is between its two, here too."""
  me_db, live_db = viewer.user_db, viewer.live_db
  if not live_db or live_db.demo or live_db.status != 'on' or not slips.can_see(me_db):
    return None
  found = [
    one
    for one in slips.everything()
    if one.stage == 'on' and one.live and one.live.key == live_db.key
  ]
  if not found:
    return None
  found.sort(key=lambda one: -one.pot)
  rows = []
  for one in found:
    sides = list(zip(one.people, one.euros))
    rows.append(sides if one.players[0].key == live_db.player1_key else sides[::-1])
  plays = me_db.key in live_db.player_keys
  return dict(
    near=ME,
    url=flask.url_for('stoixismash'),
    why=(
      _('Το βλέπεις γιατί ποντάρουν πάνω σου.')
      if plays
      else _('Το βλέπεις γιατί εδώ παίζονται και λεφτά, όχι μόνο Elo.')
    ),
    news='Stoixismash: %s'
    % ' · '.join(' – '.join(db.nickname for db in one.people) for one in found),
    players=former.members(live_db.player_keys),
    rows=rows[:COUPONS],
    more=len(rows) - COUPONS,
    pot=sum(one.pot for one in found),
  )


@spot('winner', None, 'YOU WON!!!', 'Internet του 2002', seconds=10)
def winner(viewer):
  """One of those windows that popped up on every page."""
  views = 0
  if viewer.live_db and not viewer.live_db.demo:
    views = live_store.crowd(viewer.live_db).views
  return dict(
    near=REST,
    url='',
    why=_('Το βλέπεις γιατί το internet ήταν έτσι κάποτε, και μας έλειψε.'),
    news='',
    views=views,
  )


@spot('poures', None, 'INSTANT MASH', 'Μαγειρική σε ένα λεπτό')
def poures(viewer):
  return dict(
    near=REST,
    url=flask.url_for('club_tour'),
    why=_('Το βλέπεις γιατί κάποιος πρέπει να πληρώσει το κανάλι.'),
    news='',
    year=config.FOUNDED_YEAR,
  )


###############################################################################
# Putting them on
###############################################################################
def for_whom(who):
  """Instead of a reason, for whoever sees all of them."""
  return _('Στο demo βγαίνουν όλες. Αυτή είναι για {who}.', who=who)


@once
def spot_of(kind, viewer, anyway=False):
  """An ad that is ready to go on, or None. One that breaks is only an ad that nobody
  sees, and one that somebody took out (tv_desk.py) comes only anyway."""
  if not anyway and not tv_desk.is_on(tv_desk.SPOT, kind.name):
    return None
  try:
    found = kind.build(viewer)
  except Exception:
    logging.exception('tv.spot failed kind=%s', kind.name)
    return None
  return ready(kind, found) if found else None


def ready(kind, found):
  """An ad, out of what the function of its kind has found."""
  about = {name: found.pop(name) for name in ('near', 'url', 'why', 'news')}
  about['url'] = about['url'] or ''
  return Spot(
    kind=kind.name,
    club=kind.club,
    sign=kind.sign,
    title=_(kind.title) if kind.name != 'agents' else kind.title,
    seconds=kind.seconds,
    show=found,
    **about,
  )


def spots(viewer, dice=random):
  """The ads for a viewer in the order that they go on: what everybody has to see, one about
  them, one from their clubs, one about the two on the court, one of what is for sale and one of
  the rest, and again from the start. So the first ones are the ones that matter to them, and no
  two of the same club come one after the other when it can be helped. What is for sale comes on
  less often than that (site/tv-turns.ts), and a night that is ahead more often than anything."""
  piles = {near: [] for near in (LIVE, ME, MINE, COURT, SALE, REST, NIGHT)}
  for kind in KINDS:
    ready = spot_of(kind, viewer)
    if ready:
      piles[ready.near].append(ready)
  for pile in piles.values():
    dice.shuffle(pile)
  night, found = piles.pop(NIGHT), []
  while any(piles.values()):
    for pile in piles.values():
      if pile:
        last = found[-1].club if found else ''
        at = next((n for n, one in enumerate(pile) if one.club != last), 0)
        found.append(pile.pop(at))
  if night:
    turns = [night[at : at + LOUD] for at in range(0, len(night), LOUD)]
    pairs = itertools.zip_longest(turns, found)
    found = [one for loud, other in pairs for one in [*(loud or []), other] if one]
  return found[:MOST]


def headlines(found):
  """What runs along the bottom: the news of the ads, and the top of the ranking."""
  lines = [one.news for one in found if one.news and one.kind != 'agents']
  top = ['%d. %s' % (user_db.place, user_db.nickname) for user_db in ranked()[:3]]
  return lines + ([' · '.join(top)] if top else [])


def viewer_now(live_db=None):
  """Whoever asks for a page now."""
  user_db = auth.account_db()
  user_db = user_db if user_db and user_db.key else None
  demo = bool(live_db and live_db.demo and live_store.runs_club(user_db))
  return Viewer(user_db, live_db, all_of_them=demo)
