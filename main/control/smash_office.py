"""The people of Stoixismash (chips.py): the contract that somebody signs to be on its roster, and
the control room of its owner, whoever that is, who says yes or no to them."""

import flask

import auth
import chips
import club_notify
import former
import model
import slips

from i18n import gettext as _

from main import app
from .bet import BetForm
from .slip import GUEST_COOKIE
from .slip import guest
from .slip import until_text


def _check():
  if not BetForm().validate_on_submit():
    flask.abort(400)


@app.route('/stoixismash/contract/', methods=['GET', 'POST'])
@auth.login_required
def smash_contract():
  """Whoever has an account signs it, and the owner after them. The members are on the roster
  without one."""
  me_db = auth.current_user_db()
  if slips.is_member(me_db):
    return flask.redirect(flask.url_for('stoixismash', chips=1))
  if flask.request.method == 'GET':
    return flask.render_template(
      'smash_contract.html',
      html_class='stoixismash',
      title=_('Το συμβόλαιο'),
      me_db=me_db,
      on_roster=chips.is_on_roster(me_db),
      chips=chips,
    )
  _check()
  if chips.sign(me_db):
    club_notify.queue_smash(me_db, chips.ASKED)
  response = flask.redirect(flask.url_for('smash_contract'))
  code = guest()
  if code:
    chips.adopt(me_db, code)
    response.delete_cookie(GUEST_COOKIE)
  return response


def _runner():
  """The owner or an admin. Nobody else hears that there is a room."""
  me_db = auth.current_user_db()
  if not chips.runs_it(me_db):
    flask.abort(404)
  return me_db


@app.route('/stoixismash/office/')
@auth.login_required
def smash_office():
  me_db, office = _runner(), chips.office()
  slips_on = [shown for shown in slips.everything() if shown.stage == 'on']
  return flask.render_template(
    'smash_office.html',
    html_class='stoixismash',
    title='Control room',
    me_db=me_db,
    office=office,
    owner=slips.owner(),
    slips_on=slips_on,
    until=slips.until(),
    matches=_on_each(office.on, slips_on),
  )


def _on_each(chips_on, slips_on):
  """What is on each match that is on: [(its two, the match, [(chips, how many bets) of each],
  euros)]."""
  found = []
  for live_db in slips.live_matches():
    players = former.there(live_db.player_keys)
    if live_db.demo or not all(players):
      continue
    here = [one for one in chips_on if one.live and one.live.key == live_db.key]
    each = []
    for player_db in players:
      some = [one.db.chips for one in here if one.db.pick_key == player_db.key]
      each.append((sum(some), len(some)))
    euros = sum(one.pot for one in slips_on if one.live and one.live.key == live_db.key)
    found.append((players, live_db, each, euros))
  return found


@app.route('/stoixismash/office/until/<any(half, set, match):said>/', methods=['POST'])
@auth.login_required
def smash_until(said):
  """Until when in a match the bets are open, also in the one that is on."""
  _runner()
  _check()
  config_db = model.Config.get_master_db()
  if config_db.smash_until != said:
    config_db.smash_until = said
    config_db.put()
  flask.flash(until_text(said), category='success')
  return flask.redirect(flask.url_for('smash_office'))


@app.route('/stoixismash/office/<int:user_id>/<any(in, out):said>/', methods=['POST'])
@auth.login_required
def smash_decide(user_id, said):
  me_db = _runner()
  _check()
  user_db = model.User.get_by_id(user_id) if 0 < user_id < 2**63 else None
  if not chips.can_change(user_db, me_db):
    flask.abort(404)
  is_new = user_db.smash == chips.ASKED
  if chips.decide(user_db, said):
    if is_new and said == chips.IN:
      club_notify.queue_smash(user_db, said)
    name = user_db.nickname or user_db.name
    text = _('Στο ρόστερ: {name}.', name=name)
    if said == chips.OUT:
      text = _('Εκτός ρόστερ: {name}.', name=name)
    flask.flash(text, category='success')
  return flask.redirect(flask.url_for('smash_office'))
