"""Stoixismash (slips.py): its page /stoixismash/, with the court where somebody puts money on
a match and all the slips, what the pages of tennis show of it, and the taps."""

import collections
import urllib.parse

import flask

import auth
import bets
import club_notify
import model
import push
import slips
import stakes
import util

from i18n import gettext as _

from main import app
from .bet import BetForm

COIN = 5  # euros of one coin of the piles on the court, as in smash.ts


def show_slips():
  """Whether whoever is looking hears about the money at all."""
  return slips.can_see(auth.current_user_db())


def slip_url(shown, **kwargs):
  """The place of a slip on the page."""
  return flask.url_for('stoixismash', _anchor='slip-%d' % shown.db.key.id(), **kwargs)


def coins(euros):
  return max(1, round(euros / COIN))


# What the homepage, a bet and a head-to-head have of it: whoever is looking, the two sides of
# the match to tap (None when they can't put money on it), what waits for their answer, and
# the rest to show.
Table = collections.namedtuple('Table', 'me sides asks shown')


def _table(me_db, all_slips, shown, players):
  sides = None
  if players and not slips.problem(all_slips, me_db, players):
    sides = slips.sides(players)
  asks = [one for one in shown if slips.waits_for(one, me_db)]
  return Table(me_db, sides, asks, [one for one in shown if one not in asks])


def on_homepage(bet_on_top):
  """What is theirs, and the next match of the two of the bet on top, if there is one."""
  me_db = auth.current_user_db()
  if not slips.can_see(me_db):
    return None
  all_slips = slips.everything()
  players = bet_on_top.players if bet_on_top and bet_on_top.stage == 'on' else None
  return _table(me_db, all_slips, slips.for_home(all_slips, me_db), players)


def on_match(first_db, second_db):
  """The next match of these two: its sides, and the slips on it that wait or are on."""
  me_db = auth.current_user_db()
  if not slips.can_see(me_db):
    return None
  all_slips, players = slips.everything(), [first_db, second_db]
  shown = [
    one
    for one in slips.seen_by(all_slips, me_db)
    if one.stage in slips.LIVE and {p.key for p in one.players} == {p.key for p in players}
  ]
  return _table(me_db, all_slips, shown, players)


def bet_between(first_db, second_db):
  """The bet that these two have on, or None."""
  if not bets.can_see(auth.current_user_db()):
    return None
  for bet in bets.everything():
    if bet.stage == 'on' and bets.is_in(bet, first_db) and bets.is_in(bet, second_db):
      return bet
  return None


def whatsapp(shown):
  """Opens the chat with whoever was asked, or WhatsApp to pick it when whoever is looking
  doesn't see their phone. The link is the page with the yes and the no."""
  me_db, friend_db = auth.current_user_db(), shown.friend
  chat = friend_db.whatsapp_url() if me_db.sees_phone_of(friend_db) else ''
  text = 'Stoixismash! %s %s%s' % (push.slip_offer(shown), util.site_root(), slip_url(shown))
  return '%s?text=%s' % (chat or 'https://wa.me/', urllib.parse.quote(text, safe=''))


app.jinja_env.globals.update(
  slips=slips,
  stakes=stakes,
  show_slips=show_slips,
  slip_url=slip_url,
  slip_coins=coins,
  slip_whatsapp=whatsapp,
  slips_on_homepage=on_homepage,
  slips_on_match=on_match,
  bet_between=bet_between,
)


###############################################################################
# The page
###############################################################################
def _whoever_looks():
  me_db = auth.current_user_db()
  if not slips.can_see(me_db):
    flask.abort(404)
  return me_db


def _players(*usernames):
  """The two of a match by their usernames, or None."""
  player_dbs = [model.User.get_by('username', name) if name else None for name in usernames]
  if not all(player_dbs) or player_dbs[0].key == player_dbs[1].key:
    return None
  return player_dbs


@app.route('/stoixismash/')
@app.route('/stoixismash/<username1>/<username2>/')
@auth.login_required
def stoixismash(username1=None, username2=None):
  """The court has the match of the address, with the first of the two picked already, or the
  one that may be next. In the address there may also be the euros and whom to ask."""
  me_db, players = _whoever_looks(), None
  if username1:
    players = _players(username1, username2) or flask.abort(404)
  all_slips = slips.everything()
  matches = slips.next_matches(all_slips, me_db)
  if not players and matches:
    players = [side.player for side in matches[0]]
  problem = slips.problem(all_slips, me_db, players) if players else None
  sides = slips.sides(players) if players and not problem else None
  euros = flask.request.args.get('euros', type=int) or stakes.START
  if sides:
    euros = min(max(euros, 1), stakes.most(sides[0].percent))
  return flask.render_template(
    'stoixismash.html',
    html_class='stoixismash',
    title='Stoixismash',
    me_db=me_db,
    shown=slips.seen_by(all_slips, me_db),
    players=players,
    problem=problem,
    sides=sides,
    euros=euros,
    against=stakes.against(euros, sides[0].percent) if sides else None,
    friends=slips.friends(all_slips, me_db, players) if sides else [],
    asked=flask.request.args.get('with'),
    matches=matches,
    anybody=[db for db in model.User.by_rank() if slips.can_be_picked(db) and db.key != me_db.key],
  )


@app.route('/stoixismash/match/')
@auth.login_required
def stoixismash_match():
  """The two selects end up here, and it goes on to the match."""
  _whoever_looks()
  players = _players(flask.request.args.get('player1'), flask.request.args.get('player2'))
  return flask.redirect(_court(*players) if players else flask.url_for('stoixismash'))


def _court(pick_db, other_db, **more):
  return flask.url_for(
    'stoixismash', username1=pick_db.username, username2=other_db.username, **more
  )


app.jinja_env.globals['slip_court'] = _court


###############################################################################
# The taps
###############################################################################
def _whoever_taps():
  me_db = _whoever_looks()
  if not BetForm().validate_on_submit():
    flask.abort(400)
  return me_db


def _go(url, text, category='success'):
  flask.flash(text, category=category)
  return flask.redirect(url)


def _look_again(url=None):
  """What they saw isn't so any more, and it's money: nothing happens before they see it."""
  text = _('Κάτι άλλαξε στο μεταξύ. Ρίξε άλλη μια ματιά στα ποσά.')
  return _go(url or flask.url_for('stoixismash'), text, 'warning')


@app.route('/stoixismash/', methods=['POST'])
@auth.login_required
def stoixismash_new():
  """Money on one of the two, and a friend who has to say yes."""
  me_db, form = _whoever_taps(), flask.request.form
  players = _players(form.get('player1'), form.get('player2'))
  if not players or form.get('pick') not in [player_db.username for player_db in players]:
    return _look_again()
  players.sort(key=lambda player_db: player_db.username != form.get('pick'))
  all_slips, euros = slips.everything(), form.get('euros', type=int) or 0
  problem = slips.problem(all_slips, me_db, players)
  if problem == slips.HAS:  # a second tap: the slip is there
    return flask.redirect(flask.url_for('stoixismash'))
  side = slips.sides(players)[0]
  who = form.get('with')
  free = [user_db for user_db, first in slips.friends(all_slips, me_db, players) if not first]
  friend_db = next((user_db for user_db in free if user_db.username == who), None)
  if (
    problem
    or not friend_db
    or not 1 <= euros <= stakes.most(side.percent)
    or form.get('against', type=int) != stakes.against(euros, side.percent)
  ):
    return _look_again(_court(*players, euros=euros, **{'with': who}))
  slip_db = slips.start(me_db, friend_db, side, euros)
  club_notify.queue_slip(slip_db, 'asked')
  text = _('Το κουπόνι έφυγε. Περιμένει ένα ναι: {name}.', name=friend_db.nickname)
  return _go(slip_url(slips.by_id(slip_db.key.id())), text)


def _one(slip_id):
  me_db = _whoever_taps()
  shown = slips.by_id(slip_id)
  if not shown:
    gone = _('Αυτό το κουπόνι δεν υπάρχει πια.')
    flask.abort(_go(flask.url_for('stoixismash'), gone, 'warning'))
  return me_db, shown


@app.route('/stoixismash/<int:slip_id>/<any(yes, no):said>/', methods=['POST'])
@auth.login_required
def slip_answer(slip_id, said):
  """Whoever was asked is in, or not."""
  me_db, shown = _one(slip_id)
  if not slips.waits_for(shown, me_db):
    return flask.redirect(slip_url(shown))  # a second tap
  if said == 'yes' and slips.on_court(shown.players):
    text = _('Παίζουν τώρα. Το ταμείο έκλεισε.')
    return _go(flask.url_for('stoixismash'), text, 'warning')
  slip_db = slips.answer(shown.db.key, me_db, said == 'yes')
  if not slip_db:
    return _look_again()
  club_notify.queue_slip(slip_db, said)
  if said == 'no':
    return _go(flask.url_for('stoixismash'), _('Πάσο. Ίσως στο επόμενο.'))
  return _go(slip_url(shown), _('Μέσα! Τώρα μιλάει το γήπεδο.'))


@app.route('/stoixismash/<int:slip_id>/delete/', methods=['POST'])
@auth.login_required
def slip_delete(slip_id):
  """Gone at once, and nobody is told."""
  me_db, shown = _one(slip_id)
  if not slips.can_delete(shown, me_db) or not slips.delete(shown, me_db):
    return _look_again()
  return _go(flask.url_for('stoixismash'), _('Το κουπόνι σβήστηκε.'))
