from datetime import date
from datetime import timedelta
import importlib

import flask
import flask_wtf
from google.appengine.ext import ndb
import markupsafe

import auth
import bets
import chess_club
import clubs
import config
import i18n
import match_cache
import model
import poker_store
import poker_tour
import rating
import rule_changes
import slam_store
import util

from main import app
from . import club_home
from .bet import busy_with
from .family import family_guest
from .rally import rally_of

RECENT_MATCHES = 30
BET_PICKS = 3


MOVES_DAYS = 30


def match_batches(match_dbs, size=RECENT_MATCHES):
  """The matches, newest first, in lists of at least `size` that never cut a
  day in two. The homepage shows the first one and adds the rest under it
  (site/matches.ts), so what is on screen stays where it is."""
  batches = []
  for match_db in match_dbs:
    last = batches[-1] if batches else None
    if last is None or (len(last) >= size and last[-1].date != match_db.date):
      batches.append([])
    batches[-1].append(match_db)
  return batches


def day_infos(batches):
  """{day: what its header says}. Days with more than two players are a
  tournament: count the players and find who gained the most Elo that day."""
  match_dbs = [m for batch in batches for m in batch]
  # Warm the context cache so the template's key.get() calls are cheap.
  ndb.get_multi({k for m in match_dbs for k in (m.player1_key, m.player2_key) if k})
  days = {}
  for m in match_dbs:
    info = days.setdefault(m.date, {'gains': {}, 'matches': 0})
    info['matches'] += 1
    for key, diff in ((m.player1_key, m.elo1_diff), (m.player2_key, m.elo2_diff)):
      info['gains'][key] = info['gains'].get(key, 0) + (diff or 0)
  for info in days.values():
    gains = info.pop('gains')
    info['players'] = len(gains)
    info['tournament'] = len(gains) > 2
    if info['tournament']:
      best = max(gains, key=gains.get)
      info['winner'] = best.get()
      info['gain'] = gains[best]
  return days


def old_matches(batches, user_db):
  """The HTML of the lists with the older matches. Hundreds of matches take
  seconds to write out, and they read the same for everybody, except that an
  admin can edit every one of them. So they are kept (match_cache) until
  something they show changes: a match, a player or a Slam."""
  keys = {k for batch in batches for m in batch for k in (m.player1_key, m.player2_key) if k}
  keys = sorted(keys, key=lambda key: key.id())
  shown = (
    len(batches),
    [(key.id(), db.modified if db else None) for key, db in zip(keys, ndb.get_multi(keys))],
    [(db.key.id(), db.modified) for db in slam_store.safely(slam_store.real_slams) or []],
    config.FOUNDED_YEAR,  # on a founder's name
  )

  def write():
    days = day_infos(batches)
    return ''.join(
      flask.render_template('matches.html', match_dbs=batch, day_info=days) for batch in batches
    )

  name = 'old_matches:%s%s' % (i18n.get_lang(), ':admin' if user_db and user_db.admin else '')
  return markupsafe.Markup(match_cache.cached_text(name, write, extra=shown))


def rank_moves(player_dbs, history, since=None):
  """How many places each active player moved in the last MOVES_DAYS days:
  {username: +2 (up) / -1 (down) / 0}, or 'new' if they had no rating then.
  Old ranks are among the same active players, so the numbers only show
  what the recent matches changed."""
  active = [p for p in player_dbs if p.rank and p.rank < config.MAX_PLAYERS]
  last_day = (since or date.today() - timedelta(MOVES_DAYS - 1)).isoformat()
  before = {}
  for player_db in active:
    elos = [elo for day, elo in history.get(player_db.key, []) if day < last_day]
    if elos:
      before[player_db.key] = elos[-1]
  old_rank = {key: i + 1 for i, key in enumerate(sorted(before, key=lambda k: -before[k]))}
  return {p.username: (old_rank[p.key] - p.rank if p.key in old_rank else 'new') for p in active}


###############################################################################
# Welcome
###############################################################################
@app.route('/')
def welcome():
  if family_guest():
    return flask.redirect(flask.url_for('family'))
  user_db = auth.current_user_db()
  if club_home.is_theirs(user_db):
    return club_home.show(user_db)
  return tennis_home(user_db)


@app.route('/clubs/tennis/')
def club_tennis():
  """The same ranking and matches, for the members whose homepage is another
  club's. For everybody else that is the homepage."""
  user_db = auth.current_user_db()
  if club_home.is_theirs(user_db):
    return tennis_home(user_db, own_home=False)
  return club_home.go('welcome')


def tennis_home(user_db, own_home=True):
  """The ranking and the matches. own_home: it is the homepage of whoever is
  looking, so it has the cards that are only for them too."""
  show_all = bool(flask.request.args.get('all'))
  # Newest first, from the shared copy of every match.
  batches = match_batches(reversed(match_cache.matches()))
  has_more = not show_all and len(batches) > 1
  batches = batches[:1] if has_more else batches
  match_dbs = [m for batch in batches for m in batch]
  # The lists under the first one, once their matches are too old for the
  # players to change them, come ready made.
  since = importlib.import_module('control.match_my').edit_since()
  new_batches = [batch for i, batch in enumerate(batches) if i == 0 or batch[0].date >= since]
  old_batches = batches[len(new_batches) :]

  player_dbs = model.User.by_rank()
  ranked_player_dbs = []
  # In Tennis but no games yet: listed at the bottom as invited (Lipis).
  invited_dbs = []
  for player_db in player_dbs:
    if player_db.elo > 0 and player_db.seen:
      ranked_player_dbs.append(player_db)
    elif player_db.active:
      invited_dbs.append(player_db)
  invited_dbs = clubs.member_order(invited_dbs, clubs.TENNIS)

  # control.progress is shadowed by its view function in the package.
  history = importlib.import_module('control.progress').elo_history()
  moves = rank_moves(ranked_player_dbs, history)

  me_db = None
  if user_db and (user_db.admin or user_db.is_player):
    me_db = user_db
  days_seen = (date.today() - me_db.seen).days if me_db and me_db.seen else None
  my_recent_dbs = (
    importlib.import_module('control.match_my').my_recent_matches(me_db) if me_db else []
  )
  ndb.get_multi({k for m in my_recent_dbs for k in (m.player1_key, m.player2_key) if k})

  # Bets: one that isn't finished on top (bit/bet_card.html), what waits for you and your
  # own, and somebody to bet with when you haven't played for a while.
  all_bets = bets.everything()
  bet_on_top = bets.on_top(all_bets)
  unfinished = [shown for shown in all_bets if bets.is_unfinished(shown)]
  bets_waiting, my_bets, bet_picks = [], [], []
  if bets.can_take_part(me_db) or bets.can_set(me_db):
    bets_waiting, my_bets = bets.mine(all_bets, me_db)
    my_bets = [shown for shown in my_bets if shown is not bet_on_top]
    if bets.should_nudge(me_db, all_bets):
      busy = busy_with(me_db, all_bets)
      bet_picks = [r for r in bets.opponents(me_db) if r[0].key not in busy][:BET_PICKS]

  return flask.render_template(
    'welcome.html',
    html_class='welcome',
    birthday_rows=club_home.birthday_rows(user_db) if own_home else [],
    viewer_db=user_db,
    share_title=i18n.gettext(
      '{brand}, est. {year}: τένις, πόκερ, σκάκι κι άλλα',
      brand=config.BRAND_NAME,
      year=config.FOUNDED_YEAR,
    ),
    description=i18n.gettext(
      'Μια παρέα που παίζει μαζί από το {year}: τένις με Elo, πόκερ, σκάκι, τρέξιμο, ποδήλατο, Warcraft III και ό,τι άλλο βρεθεί.',
      year=config.FOUNDED_YEAR,
    ),
    og_image_alt=i18n.gettext('Ένα κομμάτι από κάθε club των Πουρέδων γύρω από την πατάτα.'),
    own_home=own_home,
    match_dbs=match_dbs,
    match_batches=new_batches,
    old_matches=old_matches(old_batches, user_db) if old_batches else '',
    has_more=has_more,
    day_info=day_infos(new_batches),
    player_dbs=player_dbs,
    ranked_player_dbs=ranked_player_dbs,
    invited_dbs=invited_dbs,
    me_db=me_db,
    nudge_db=user_db,
    moves=moves,
    days_seen=days_seen,
    my_recent_dbs=my_recent_dbs,
    all_bets=all_bets,
    bet_on_top=bet_on_top,
    more_bets=len([shown for shown in unfinished if shown is not bet_on_top]),
    rally=rally_of(user_db, player_dbs),
    bets_waiting=bets_waiting,
    my_bets=my_bets,
    bet_picks=bet_picks,
  )


###############################################################################
# Privacy
###############################################################################
# Google's sign-in setup links here (privacy policy and terms of use).
@app.route('/privacy/')
def privacy():
  return flask.render_template(
    'privacy.html',
    title='Απόρρητο',
    html_class='privacy rules',
    description=i18n.gettext('Τι κρατάμε για σένα στο {brand} και γιατί.', brand=config.BRAND_NAME),
    og_image=flask.url_for('og_privacy'),
  )


###############################################################################
# Rules
###############################################################################
@app.route('/rules/')
def rules():
  player_dbs = model.User.ranked()
  player_dbs = None if len(player_dbs) < 3 else player_dbs
  k = config.K_FACTOR
  # Points per set for the favourite (higher Elo) at a few rating gaps.
  elo_examples = []
  for gap in (0, 100, 200, 300, 400):
    win, _ = rating.set_diff(1500 + gap, 1500, 1, k)
    loss, _ = rating.set_diff(1500 + gap, 1500, 0, k)
    elo_examples.append({'gap': gap, 'win': win, 'loss': loss})
  return flask.render_template(
    'rules.html',
    title='Κανόνες',
    html_class='rules',
    description=i18n.gettext(
      'Πώς παίζεται το {brand}: αγώνες, σετ, Elo και κατάταξη.', brand=config.BRAND_NAME
    ),
    player_dbs=player_dbs,
    elo_examples=elo_examples,
    chess_start=chess_club.ELO_START,
    chess_k=chess_club.ELO_K,
    **poker_elo(),
  )


def poker_elo():
  """What the poker Elo rules show: the start, K and eight players of the
  same Elo, in the order they finished."""
  changes = poker_tour.elo_changes([[n] for n in range(8)], {})
  return {
    'poker_start': poker_tour.START,
    'poker_k': poker_tour.K,
    'poker_example': [change for _pid, change in sorted(changes.items())],
  }


@app.route('/rules/poker/')
def rules_poker():
  """The poker house rules, numbered like the tennis ones (Lipis, 2026-12-21).
  Only for the club (Lipis, 2026-12-23): anyone signed out goes to sign in, and
  for any other member the page doesn't exist. Whoever comes from a table they
  sit at (?night=) reads them as well, without the ideas for changing them."""
  user_db = auth.current_user_db()
  is_club = rule_changes.can_join(user_db)
  night_db = poker_store.by_ref(flask.request.args.get('night'))
  if night_db and not poker_store.reads_rules(user_db, night_db):
    night_db = None
  if not is_club and not night_db:
    if not auth.is_logged_in():
      return flask.redirect(flask.url_for('signin', next=flask.request.url))
    flask.abort(404)
  return flask.render_template(
    'rules_poker.html',
    title='Κανόνες πόκερ',
    html_class='poker-rules-page',
    description=i18n.gettext(
      'Οι κανόνες του πόκερ στο {brand}: τουρνουά, cash game και τρόποι στο τραπέζι.',
      brand=config.BRAND_NAME,
    ),
    night_db=night_db,
    changes=rule_changes.for_page(user_db) if is_club else None,
    form=flask_wtf.FlaskForm(),
    **poker_elo(),
  )


###############################################################################
# Robots and sitemap
###############################################################################
@app.route('/robots.txt')
def robots():
  response = flask.make_response(flask.render_template('robots.txt', root=util.site_root()))
  response.headers['Content-Type'] = 'text/plain; charset=utf-8'
  return response


###############################################################################
# Sitemap stuff
###############################################################################
@app.route('/sitemap.xml')
def sitemap():
  player_dbs = model.User.by_rank()
  response = flask.make_response(
    flask.render_template(
      'sitemap.xml',
      root=util.site_root(),
      lastmod=config.CURRENT_VERSION_DATE.strftime('%Y-%m-%d'),
      player_dbs=[p for p in player_dbs if p.elo > 0 and p.active],
    )
  )
  response.headers['Content-Type'] = 'application/xml'
  return response


###############################################################################
# Warmup request
###############################################################################
@app.route('/_ah/warmup')
def warmup():
  # A new instance loads every match before it takes real traffic, so the
  # first visitor doesn't wait for the datastore.
  match_cache.rows()
  importlib.import_module('control.progress').elo_history()
  return 'success'
