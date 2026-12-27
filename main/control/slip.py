"""Money on a bet (slips.py): what /bets/, the page of a bet, the homepage and a
head-to-head show of it, and the taps, which leave everybody on the page that they were
on."""

import collections
import itertools

import flask

import auth
import bets
import club_notify
import slips
import stakes
import util

from i18n import gettext as _

from main import app
from .bet import BetForm


def show_slips():
  """Whether whoever is looking hears about the money at all."""
  return slips.can_see(auth.current_user_db())


# What a page needs: whoever is looking, every bet, the slips to show in order, the free side
# of each that they can take (or None), and by the ref of a bet the two sides of it.
Table = collections.namedtuple('Table', 'me bets shown sides rows')


def _table(me_db, all_bets, choose, on):
  """choose: which of all the slips to show, on: the bets to put money on."""
  all_slips = slips.everything(all_bets)
  shown = choose(all_slips)
  sides = [slips.free_side(all_slips, one, me_db) for one in shown]
  return Table(me_db, all_bets, shown, sides, slips.rows(all_slips, me_db, on))


def on_bets_page(all_bets):
  """All there is, with the two sides of every bet."""
  me_db = auth.current_user_db()
  if not slips.can_see(me_db):
    return None
  return _table(me_db, all_bets, lambda some: slips.in_order(some, me_db), all_bets)


def on_homepage(all_bets, on_top):
  """What is for them, with the two sides of the bet that is on top, if there is one."""
  me_db = auth.current_user_db()
  if not slips.can_see(me_db):
    return None
  on = [on_top] if on_top else []
  return _table(me_db, all_bets, lambda some: slips.for_home(some, me_db), on)


def on_bet(bet):
  """The two sides of a bet and the slips on it that aren't over. One that they can take is
  the side itself."""
  me_db = auth.current_user_db()
  if not bet or bet.stage not in ('on', 'over') or not slips.can_see(me_db):
    return None

  def choose(all_slips):
    return [
      shown
      for shown in slips.in_order(all_slips, me_db)
      if shown.stage in slips.LIVE
      and slips.is_on(shown, bet)
      and not slips.free_side(all_slips, shown, me_db)
    ]

  return _table(me_db, bets.everything(), choose, [bet])


def bet_between(first_db, second_db):
  """The bet that these two have on, or None."""
  if not bets.can_see(auth.current_user_db()):
    return None
  for bet in bets.everything():
    if bet.stage == 'on' and bets.is_in(bet, first_db) and bets.is_in(bet, second_db):
      return bet
  return None


app.jinja_env.globals.update(
  slips=slips,
  stakes=stakes,
  show_slips=show_slips,
  slips_on_bets_page=on_bets_page,
  slips_on_homepage=on_homepage,
  slips_on_bet=on_bet,
  bet_between=bet_between,
)


def _back(text='', category='success'):
  if text:
    flask.flash(text, category=category)
  return flask.redirect(util.get_next_url() or flask.url_for('bets_page'))


def _look_again():
  """What they saw isn't so any more, and it's money: nothing happens before they see it."""
  return _back(_('Κάτι άλλαξε στο μεταξύ. Ρίξε άλλη μια ματιά στα ποσά.'), 'warning')


def _whoever_taps():
  me_db = auth.current_user_db()
  if not slips.can_see(me_db):
    flask.abort(404)
  if not BetForm().validate_on_submit():
    flask.abort(400)
  return me_db


@app.route('/bets/money/', methods=['POST'])
@auth.login_required
def slip_say():
  """Who wins a bet. It is on at once when somebody waits on the other side."""
  me_db, form = _whoever_taps(), flask.request.form
  bet = bets.by_ref(form.get('bet', ''))
  sides = slips.row(slips.everything(), me_db, bet) if bet else None
  side = next((side for side in sides or () if side.player.username == form.get('pick')), None)
  if not side or not side.can:
    return _look_again()
  against = side.against.db.key.id() if side.against else 0
  if (form.get('slip', type=int), form.get('euros', type=int)) != (against, side.euros):
    return _look_again()
  if not side.against:
    club_notify.queue_slip(slips.start(me_db, side))
    return _back(_('Είναι στο τραπέζι και περιμένει κάποιον απέναντι.'))
  slip_db = slips.take(side.against.db.key, me_db)
  if not slip_db:
    return _look_again()
  club_notify.queue_slip(slip_db)
  return _back(_('Παίζεται! Απέναντι: {name}.', name=side.against.people[0].nickname))


def _one(slip_id):
  me_db = _whoever_taps()
  shown = slips.by_id(slip_id)
  if not shown:
    flask.abort(_back(_('Αυτό το στοίχημα δεν υπάρχει πια.'), 'warning'))
  return me_db, shown


@app.route('/bets/money/<int:slip_id>/comeback/', methods=['POST'])
@auth.login_required
def slip_comeback(slip_id):
  me_db, shown = _one(slip_id)
  seen = [flask.request.form.get(name) for name in ('bet', 'pick', 'win', 'lose')]
  for comeback in itertools.chain(*slips.comebacks(shown, me_db, bets.everything())):
    ref, pick = bets.ref_of(comeback.bet.db), comeback.player.username
    if seen == [ref, pick, str(comeback.win), str(comeback.lose)]:
      slip_db = slips.come_back(shown, comeback)
      if slip_db:
        club_notify.queue_slip(slip_db)
        return _back(_('Ρεβάνς! Είμαστε όλοι μαζί σου.'))
  return _look_again()


@app.route('/bets/money/<int:slip_id>/fan/', methods=['POST'])
@auth.login_required
def slip_fan(slip_id):
  me_db, shown = _one(slip_id)
  if slips.can_be_fan(shown, me_db) and slips.be_fan(shown.db.key, me_db):
    club_notify.queue_fan(shown.db, me_db)
  return _back()


@app.route('/bets/money/<int:slip_id>/eaten/', methods=['POST'])
@auth.login_required
def slip_eaten(slip_id):
  """They had the dinner, or not yet after all."""
  me_db, shown = _one(slip_id)
  if slips.can_say_eaten(shown, me_db):
    slips.say_eaten(shown.db.key, shown.stage != 'eaten')
  return _back()


@app.route('/bets/money/<int:slip_id>/delete/', methods=['POST'])
@auth.login_required
def slip_delete(slip_id):
  """Gone at once, and nobody is told."""
  me_db, shown = _one(slip_id)
  if not slips.can_delete(shown, me_db) or not slips.delete(shown, me_db):
    return _look_again()
  return _back(_('Το στοίχημα σβήστηκε.'))
