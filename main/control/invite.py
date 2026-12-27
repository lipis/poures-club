"""The pages of an invitation to a club nobody gets into by themselves
(invites.py). It has one of its own, for whoever is invited. The club's page has the
rest: the members invite there and see who hasn't answered, and whoever runs the
club opens the door."""

from datetime import date
from datetime import datetime

import flask
from google.appengine.ext import ndb

import auth
import clubs
import i18n
from i18n import gettext as _
import invites
import meetings
import model
import push

from main import app
from .club_join import ClubTapForm
from .club_join import club_page
from .meeting import slot_words

SCENES = (invites.ASKED, invites.YES, invites.NO, invites.IN)  # for ?look=


def by_invitation_or_404(key):
  if key not in clubs.BY_INVITATION:
    flask.abort(404)


def viewer():
  return auth.current_user_db() if auth.is_logged_in() else None


def tapped_or_400():
  if not ClubTapForm().validate_on_submit():
    flask.abort(400)


def leaves_at(invite, now):
  """When the news of it leaves, Athens time; None once it has."""
  return None if invites.is_out(invite, now) else meetings.to_local(invite.at + invites.QUIET)


###############################################################################
# The invitation
###############################################################################
def reads(invite, now):
  """The state its own reader is in: what they said themselves they know."""
  return invite.state if invite.state == invites.NO else invites.known(invite, now)


def invitation(key, scene, reader_db=None, by_db=None, **more):
  """scene: one of the states of an invitation, or 'who' for a visitor."""
  captain_db = invites.captain(key)
  return flask.render_template(
    'agents/invitation.html',
    html_class='agents-invite-page' + (' is-day' if scene in ('no', 'refused') else ''),
    title=_('Πρόσκληση'),
    share_title=_('Ξύπνα…'),
    description=_('Έχεις πρόσκληση. Κόκκινο ή μπλε;'),
    og_image='/p/img/clubs/agents-invitation.jpg?v=1',  # main/og/README.md
    og_image_alt=_('Μια πατάτα με μαύρα γυαλιά κρατάει ένα κόκκινο και ένα μπλε χάπι.'),
    key=key,
    scene=scene,
    reader=(reader_db.nickname or reader_db.name) if reader_db else 'Neo',
    by_db=by_db,
    captain_db=captain_db,
    second_name=clubs.SECOND_NAMES[key],
    slot=slot_words(key),
    tap=ClubTapForm(),
    **more,
  )


@app.route('/clubs/<key>/invitation/')
def club_invitation(key):
  """One address for everybody, so that a member can also send it by hand. It opens
  for whoever is invited, and a member of the club sees there what it looks like
  (?look=); for everybody else there is only the club's page."""
  by_invitation_or_404(key)
  me = viewer()
  if not me:
    here = flask.url_for('club_invitation', key=key)
    return invitation(key, 'who', signin_urls=auth.urls_for_oauth(here))
  now = datetime.utcnow()
  is_member = invites.is_member(me, key)
  # A member may send the address of what they are looking at, by hand.
  look = flask.request.args.get('look') if is_member else None
  invite = None if look else invites.of(me, key, now)
  if invite:
    scene = reads(invite, now)
    return invitation(
      key,
      scene,
      reader_db=me,
      by_db=model.User.get_by_id(invite.by),
      waits=scene == invites.ASKED and invites.needs_captain(key, invite.by),
      undo_until=leaves_at(invite, now) if scene == invites.NO else None,
      deaf=scene == invites.YES and not push.has_devices(me),
    )
  if is_member:
    scene = look if look in SCENES else invites.ASKED
    return invitation(
      key,
      scene,
      by_db=me,
      preview=True,
      waits=invites.needs_captain(key, me.key.id()),
      undo_until=meetings.to_local(now + invites.QUIET) if scene == invites.NO else None,
    )
  flask.flash(_('Δεν υπάρχει πρόσκληση για σένα εδώ. Ακόμα.'), category='warning')
  return club_page(key)


@app.route('/clubs/<key>/invitation/', methods=['POST'])
@auth.login_required
def club_invitation_answer(key):
  by_invitation_or_404(key)
  tapped_or_400()
  me, now = auth.current_user_db(), datetime.utcnow()
  said = flask.request.form.get('say')
  if said == 'undo':
    invites.answer_again(key, me, now)
  elif said in ('yes', 'no'):
    invites.answer(key, me, said == 'yes', now)
  else:
    flask.abort(400)
  return flask.redirect(flask.url_for('club_invitation', key=key))


@app.route('/clubs/<key>/invitation/state/')
@auth.login_required
def club_invitation_state(key):
  """For the page that waits for the captain (site/agents.ts)."""
  by_invitation_or_404(key)
  now = datetime.utcnow()
  invite = invites.of(auth.current_user_db(), key, now)
  response = flask.jsonify(state=reads(invite, now) if invite else '')
  response.headers['Cache-Control'] = 'no-store'
  return response


###############################################################################
# On the club's page
###############################################################################
def for_page(key, me):
  """What the club's page says about getting in, to whoever is reading."""
  now = datetime.utcnow()
  mine = invites.of(me, key, now)
  if mine and mine.state == invites.ASKED and not invites.is_out(mine, now):
    mine = None  # it may still be taken back, and then nobody ever knew
  can_invite = invites.can_invite(me, key)
  shown = guest_list(key, me, now) if can_invite else {}
  return dict(shown, mine=reads(mine, now) if mine else None, can_invite=can_invite)


def guest_list(key, me, now):
  rows = invites.everyone(key, now)
  by_dbs = ndb.get_multi([ndb.Key(model.User, invite.by) for _db, invite in rows])
  decides = invites.decides(me, key)
  door, sent = [], []
  for (user_db, invite), by_db in zip(rows, by_dbs):
    if user_db.key == me.key:
      continue  # an admin who is invited: they have their own page for it
    row = {'user': user_db, 'by': by_db, 'state': invites.known(invite, now)}
    leaves = leaves_at(invite, now)
    at_door = invite.state == invites.YES or (invite.state == invites.REFUSED and leaves)
    if decides and at_door:
      # Refused a moment ago: it is still theirs to undo.
      refused = invite.state == invites.REFUSED
      days = max((date.today() - user_db.created.date()).days, 0)
      door.append(dict(row, refused=refused, leaves=leaves if refused else None, days=days))
      continue
    if row['state'] == invites.IN:
      continue  # among the members
    if row['state'] in (invites.NO, invites.REFUSED) and not (decides or invite.by == me.key.id()):
      continue
    sent.append(
      dict(
        row,
        leaves=leaves if invite.state == invites.ASKED else None,
        can_take_back=invites.can_take_back(me, key, invite) and row['state'] == invites.ASKED,
      )
    )
  if any(row['state'] == invites.ASKED for row in sent):
    on = push.on_keys()
    for row in sent:
      row['deaf'] = row['state'] == invites.ASKED and row['user'].key not in on
  theirs = {user_db.key: invite for user_db, invite in rows}
  others = [
    db
    for db in model.User.query(model.User.active == True)  # noqa: E712
    if db.key != me.key
    and not invites.is_member(db, key)
    and invites.can_ask(me, key, theirs.get(db.key), now)
  ]
  return {
    'door': sorted(door, key=lambda row: row['refused']),
    'sent': sent,
    'others': sorted(others, key=lambda db: (db.nickname or db.name or '').lower()),
    'opens': not invites.needs_captain(key, me.key.id()),
    'link': flask.url_for('club_invitation', key=key, _external=True),
  }


def back_to(key, part):
  return flask.redirect(flask.url_for('club_%s' % key) + '#' + part)


@app.route('/clubs/<key>/invite/', methods=['POST'])
@auth.login_required
def club_invite(key):
  """A member invites somebody, or takes an invitation back (off)."""
  by_invitation_or_404(key)
  me, now = auth.current_user_db(), datetime.utcnow()
  if not invites.can_invite(me, key):
    flask.abort(403)
  tapped_or_400()
  user_id = flask.request.form.get('user_id', 0, type=int)
  if flask.request.form.get('off'):
    invites.take_back(key, me, user_id, now)
  elif user_id and not invites.ask(key, me, user_id, now):
    flask.flash(_('Κάποιος πρόλαβε. Δες τη λίστα.'), category='warning')
  return back_to(key, 'invite')


@app.route('/clubs/<key>/requests/<int:user_id>/', methods=['POST'])
@auth.login_required
def club_request(key, user_id):
  """The captain's word on somebody who said yes."""
  by_invitation_or_404(key)
  me, now = auth.current_user_db(), datetime.utcnow()
  if not invites.decides(me, key):
    flask.abort(403)
  tapped_or_400()
  said = flask.request.form.get('say')
  if said == 'undo':
    invites.decide_again(key, me, user_id, now)
  elif said in ('yes', 'no'):
    invite = invites.decide(key, me, user_id, said == 'yes', now)
    if invite and invite.state == invites.IN:
      user_db = model.User.get_by_id(user_id)
      flask.flash(
        _('{name} είναι μέσα.', name=user_db.nickname or user_db.name), category='success'
      )
  else:
    flask.abort(400)
  return back_to(key, 'requests')


###############################################################################
# In the header
###############################################################################
def header_door():
  """The one thing about getting into the Agents that waits for this reader: their
  own invitation, once it has left, or for the captain how many are at the door,
  and for the admins while there is no captain. None for everybody else, and on the
  invitation itself. Never breaks a page."""
  try:
    me, club = viewer(), clubs.AGENTS
    if not me or flask.request.endpoint == 'club_invitation':
      return None
    now = datetime.utcnow()
    invite = invites.of(me, club, now)
    if invite and invite.state == invites.ASKED and invites.is_out(invite, now):
      return {'invited': True, 'label': _('Έχεις πρόσκληση')}
    if not (club in me.owns or me.admin):
      return None
    waiting = sum(
      invite.state == invites.YES and user_db.key != me.key
      for user_db, invite in invites.everyone(club, now)
    )
    if not waiting or not (club in me.owns or not invites.captain(club)):
      return None
    label = i18n.plural(waiting, 'Κάποιος περιμένει στην πόρτα', '{n} περιμένουν στην πόρτα')
    return {'waiting': waiting, 'label': 'Agents: ' + label.format(n=waiting)}
  except Exception:
    app.logger.exception('invite.header failed')
    return None


app.jinja_env.globals.update(header_door=header_door, by_invitation=clubs.BY_INVITATION)
