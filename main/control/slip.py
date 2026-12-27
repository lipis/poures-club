"""Money on the next match (slips.py): what /bets/, the homepage and a head-to-head show of
it, and the taps, which leave everybody on the page that they were on."""

import collections

import flask

import auth
import club_notify
import model
import slips
import stakes
import util

from i18n import gettext as _

from main import app
from .bet import BetForm


def show_slips():
  """Whether whoever is looking hears about the money at all."""
  return slips.can_see(auth.current_user_db())


# What a page needs: whoever is looking, their slips in order, the free side of each that
# they can take (or None), and the rows of the coupon.
Table = collections.namedtuple('Table', 'me shown sides rows')


def _table(all_slips, me_db, shown, rows=()):
  sides = [slips.free_side(all_slips, one, me_db) for one in shown]
  return Table(me_db, shown, sides, rows)


def on_bets_page():
  me_db = auth.current_user_db()
  if not slips.can_see(me_db):
    return None
  all_slips = slips.everything()
  shown = slips.in_order(all_slips, me_db)
  return _table(all_slips, me_db, shown, slips.coupon(all_slips, me_db))


def on_homepage():
  me_db = auth.current_user_db()
  if not slips.can_see(me_db):
    return None
  all_slips = slips.everything()
  return _table(all_slips, me_db, slips.for_home(all_slips, me_db))


def on_h2h(first_db, second_db):
  """The row of the next match of the two while they can bet on it, and the slips on it.
  One that they can take is the row itself."""
  me_db = auth.current_user_db()
  if not slips.can_see(me_db):
    return None
  all_slips = slips.everything()
  row = slips.row(all_slips, me_db, first_db, second_db)
  shown = [
    shown
    for shown in slips.in_order(all_slips, me_db)
    if shown.stage in slips.LIVE
    and slips.is_on(shown, first_db, second_db)
    and not slips.free_side(all_slips, shown, me_db)
  ]
  return _table(all_slips, me_db, shown, [row] if row else ())


app.jinja_env.globals.update(
  slips=slips,
  stakes=stakes,
  show_slips=show_slips,
  slips_on_bets_page=on_bets_page,
  slips_on_homepage=on_homepage,
  slips_on_h2h=on_h2h,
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


@app.route('/bets/match/', methods=['POST'])
@auth.login_required
def slip_say():
  """Who wins. It is on at once when somebody waits on the other side."""
  me_db = _whoever_taps()
  form = flask.request.form
  pick_db = model.User.get_by('username', form.get('pick'))
  other_db = model.User.get_by('username', form.get('other'))
  if not pick_db or not other_db:
    flask.abort(404)
  all_slips = slips.everything()
  sides = slips.row(all_slips, me_db, pick_db, other_db)
  side = next((side for side in sides or () if side.player.key == pick_db.key), None)
  if not side or not side.can:
    return _look_again()
  against = side.against.db.key.id() if side.against else 0
  if (form.get('slip', type=int), form.get('euros', type=int)) != (against, side.euros):
    return _look_again()
  if not side.against:
    club_notify.queue_slip(slips.start(me_db, pick_db, other_db, side.euros))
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


@app.route('/bets/match/<int:slip_id>/comeback/', methods=['POST'])
@auth.login_required
def slip_comeback(slip_id):
  me_db, shown = _one(slip_id)
  form = flask.request.form
  seen = (form.get('pick'), form.get('win', type=int), form.get('lose', type=int))
  for comeback in slips.comebacks(shown, me_db):
    if seen == (comeback.player.username, comeback.win, comeback.lose):
      slip_db = slips.come_back(shown, comeback)
      if slip_db:
        club_notify.queue_slip(slip_db)
        return _back(_('Ρεβάνς! Είμαστε όλοι μαζί σου.'))
  return _look_again()


@app.route('/bets/match/<int:slip_id>/fan/', methods=['POST'])
@auth.login_required
def slip_fan(slip_id):
  me_db, shown = _one(slip_id)
  if slips.can_be_fan(shown, me_db) and slips.be_fan(shown.db.key, me_db):
    club_notify.queue_fan(shown.db, me_db)
  return _back()


@app.route('/bets/match/<int:slip_id>/eaten/', methods=['POST'])
@auth.login_required
def slip_eaten(slip_id):
  """They had the dinner, or not yet after all."""
  me_db, shown = _one(slip_id)
  if slips.can_say_eaten(shown, me_db):
    slips.say_eaten(shown.db.key, shown.stage != 'eaten')
  return _back()


@app.route('/bets/match/<int:slip_id>/delete/', methods=['POST'])
@auth.login_required
def slip_delete(slip_id):
  """Gone at once, and nobody is told."""
  me_db, shown = _one(slip_id)
  if not slips.can_delete(shown, me_db) or not slips.delete(shown, me_db):
    return _look_again()
  return _back(_('Το στοίχημα σβήστηκε.'))
