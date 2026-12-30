"""The pages of invites.py: the door of every club, and the invitation.

Whoever runs a club opens its door: on the page where they run its members
(control/club.py), or for a club by invitation on the club's own page. The header
says when somebody waits there.

An invitation has a page of its own, for whoever is called. The one of the Agents is a scene
from a film. The rest say who wants them in and ask for a yes or a no, like the lobby and the
club's own page do (macro/club_join.html). Whoever calls does it next to the door that they
open, and sees there who hasn't answered."""

from datetime import datetime

import flask
from google.appengine.ext import ndb

import academy
import auth
import clubs
import i18n
from i18n import gettext as _
import invites
import meetings
import model
import poker_store
import push
import slam_store

from main import app
from .club import say_in
from .club_join import ClubTapForm
from .club_home import url_of
from .club_join import club_page
from .club_join import door_of
from .meeting import slot_words

SCENES = (invites.ASKED, invites.YES, invites.NO, invites.IN)  # for ?look=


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
def invitation(key, scene, reader_db=None, by_db=None, **more):
  """The one of the Agents. scene: one of the states of an invitation, or 'who' for a
  visitor."""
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
  """One address for everybody, so that it can also be sent by hand. It opens for whoever is
  called; for everybody else there is only the club's page. A member of the Agents sees there
  what it looks like (?look=)."""
  if key not in clubs.KEYS:
    flask.abort(404)
  me, now = viewer(), datetime.utcnow()
  if key not in clubs.BY_INVITATION:
    if not me:
      return flask.redirect(flask.url_for('signin', next=flask.request.url))
    return plain_invitation(key, me, now)
  if not me:
    here = flask.url_for('club_invitation', key=key)
    return invitation(key, 'who', signin_urls=auth.urls_for_oauth(here))
  is_member = invites.is_member(me, key)
  # A member may send the address of what they are looking at, by hand.
  look = flask.request.args.get('look') if is_member else None
  invite = None if look else invites.of(me, key, now)
  if invite:
    scene = invites.reads(invite, now)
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
  return nothing_here(key)


def nothing_here(key):
  flask.flash(_('Δεν υπάρχει πρόσκληση για σένα εδώ. Ακόμα.'), category='warning')
  return club_page(key)


def plain_invitation(key, me, now):
  """The one of every other club, and what became of it. Also before the news has left, as
  somebody may have sent them the address."""
  if invites.is_member(me, key):
    return club_page(key)
  invite = invites.of(me, key, now)
  state = invites.reads(invite, now) if invite else None
  undo_until = leaves_at(invite, now) if state == invites.NO else None
  if not state or (state == invites.NO and not undo_until):
    if key in poker_store.unheard_clubs(me):
      flask.abort(404)
    return nothing_here(key)
  if state == invites.ASKED:
    stand = invites.Stand('called', by=invite.by)
  else:
    stand = invites.stand(me, key, invite, now)
  return flask.render_template(
    'club_invitation.html',
    html_class='club-invitation-page',
    title=_('Πρόσκληση'),
    key=key,
    icon=next(icon for club, icon, _name in clubs.CLUBS if club == key),
    door=door_of(me, key, stand),
    undo_until=undo_until,
    tap=ClubTapForm(),
    has_page=url_of(key) != flask.url_for('clubs') and key not in poker_store.unheard_clubs(me),
    club_url=url_of(key),
  )


@app.route('/clubs/<key>/invitation/', methods=['POST'])
@auth.login_required
def club_invitation_answer(key):
  if key not in clubs.KEYS:
    flask.abort(404)
  tapped_or_400()
  me, now = auth.current_user_db(), datetime.utcnow()
  said = flask.request.form.get('say')
  if said == 'undo':
    invites.answer_again(key, me, now)
  elif said in ('yes', 'no'):
    invite = invites.answer(key, me, said == 'yes', now)
    if invite and invite.state == invites.IN and key not in clubs.BY_INVITATION:
      say_in(key)
  else:
    flask.abort(400)
  return flask.redirect(flask.url_for('club_invitation', key=key))


@app.route('/clubs/<key>/invitation/state/')
@auth.login_required
def club_invitation_state(key):
  """For the page of the Agents that waits for the captain (site/agents.ts)."""
  if key not in clubs.BY_INVITATION:
    flask.abort(404)
  now = datetime.utcnow()
  invite = invites.of(auth.current_user_db(), key, now)
  response = flask.jsonify(state=invites.reads(invite, now) if invite else '')
  response.headers['Cache-Control'] = 'no-store'
  return response


###############################################################################
# At the door, and who is called
###############################################################################
def for_page(key, me):
  """What the page of the Agents says about getting in, to whoever is reading."""
  now = datetime.utcnow()
  mine = invites.of(me, key, now)
  if mine and mine.state == invites.ASKED and not invites.is_out(mine, now):
    mine = None  # it may still be taken back, and then nobody ever knew
  can_invite = invites.can_invite(me, key)
  shown = guest_list(key, me, now) if can_invite else {}
  return dict(shown, mine=invites.reads(mine, now) if mine else None, can_invite=can_invite)


def is_at_door(invite, now):
  """Also whoever was refused a moment ago: it is still theirs to undo."""
  if invite.state == invites.REFUSED:
    return leaves_at(invite, now) is not None
  return invite.state == invites.YES


def days_here(user_db):
  """How long they have been around, in words."""
  days = (slam_store.today() - slam_store.local_date(user_db.created)).days
  if days < 1:
    return _('Ήρθε σήμερα')
  words = i18n.plural(days, '1 μέρα στο site', '{n} μέρες στο site')
  return words.format(n=i18n.format_number(days))


def door(key, me, now):
  """Who is at a club's door, whoever has been around the longest first. A no leaves them in
  their place, so that nobody else comes under the finger. Never themselves: nobody answers
  for themselves."""
  rows = []
  for user_db, invite in invites.everyone(key, now):
    if user_db.key == me.key or not is_at_door(invite, now):
      continue
    by_db = model.User.get_by_id(invite.by) if invite.by != user_db.key.id() else None
    refused = invite.state == invites.REFUSED
    rows.append(
      {
        'user': user_db,
        'by': push.signed(by_db, key) if by_db else None,
        'refused': refused,
        'leaves': leaves_at(invite, now) if refused else None,
        'days': days_here(user_db),
        'clubs': [club for club in user_db.club_tags if club[0] in user_db.public_club_keys],
      }
    )
  return sorted(rows, key=lambda row: row['user'].created)


def guest_list(key, me, now):
  rows = invites.everyone(key, now)
  by_dbs = ndb.get_multi([ndb.Key(model.User, invite.by) for _db, invite in rows])
  decides = invites.decides(me, key)
  sent = []
  for (user_db, invite), by_db in zip(rows, by_dbs):
    if user_db.key == me.key:
      continue  # an admin who is invited: they have their own page for it
    row = {'user': user_db, 'by': by_db, 'state': invites.known(invite, now)}
    leaves = leaves_at(invite, now)
    if decides and is_at_door(invite, now):
      continue  # at the door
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
    for db in model.User.members()
    if db.key != me.key
    and not invites.is_member(db, key)
    and invites.can_ask(me, key, theirs.get(db.key), now)
  ]
  return {
    'door': door(key, me, now) if decides else [],
    'sent': sent,
    'others': sorted(others, key=lambda db: (db.nickname or db.name or '').lower()),
    'opens': not invites.needs_captain(key, me.key.id()),
    'link': flask.url_for('club_invitation', key=key, _external=True),
  }


def call_list(key, me, now):
  """guest_list() for the page of whoever runs a club that anybody can ask for: `calls` is
  everybody who is out of it, one row each. Whoever hasn't answered comes first, then whoever
  is in no club yet, the newest first, and then the other members. A row stays where it was
  tapped for as long as the call can still be taken back. `words` go with the link to a phone
  that hears nothing from us, and out there a closed club has no name."""
  guests = guest_list(key, me, now)
  how = {row['user'].key: row for row in guests['sent']}
  rows = [row for row in guests['sent'] if row['state'] == invites.ASKED]
  rows += [{'user': db, 'state': how.get(db.key, {}).get('state')} for db in guests['others']]

  def place(row):
    user_db = row['user']
    waits = row['state'] == invites.ASKED and not row['leaves']
    is_new = not user_db.public_club_keys
    since = -user_db.created.timestamp() if is_new else 0
    return not waits, not is_new, since, (user_db.nickname or user_db.name or '').lower()

  for row in rows:
    row['days'] = days_here(row['user'])
  if key in clubs.CLOSED:
    words = _('Έχεις πρόσκληση. Μπες και θα τη δεις:')
    guests['link'] = flask.url_for('welcome', _external=True)
  else:
    words = _('Σε θέλουμε στο club {club}. Μπαίνεις;', club=invites.club_name(key))
  return dict(guests, calls=sorted(rows, key=place), words=words)


def door_url(key, part='requests'):
  """Where whoever runs a club opens its door, or calls somebody (part='invite')."""
  if key in clubs.BY_INVITATION:
    return flask.url_for('club_%s' % key) + '#' + part
  return flask.url_for('club_manage', key=key) + '#' + part


def say_how(invite, user_id):
  """What became of a tap on somebody, to whoever tapped."""
  if not invite:
    flask.flash(_('Κάποιος πρόλαβε. Δες τη λίστα.'), category='warning')
  elif invite.state == invites.IN:
    user_db = model.User.get_by_id(user_id)
    flask.flash(_('{name} είναι μέσα.', name=user_db.nickname or user_db.name), category='success')


@app.route('/clubs/<key>/invite/', methods=['POST'])
@auth.login_required
def club_invite(key):
  """Somebody is called, or not any more (off)."""
  if key not in clubs.KEYS:
    flask.abort(404)
  me, now = auth.current_user_db(), datetime.utcnow()
  if not invites.can_invite(me, key):
    flask.abort(403)
  tapped_or_400()
  user_id = flask.request.form.get('user_id', 0, type=int)
  if flask.request.form.get('off'):
    invites.take_back(key, me, user_id, now)
  elif user_id:
    say_how(invites.ask(key, me, user_id, now), user_id)
  return flask.redirect(door_url(key, 'invite'))


@app.route('/clubs/<key>/requests/<int:user_id>/', methods=['POST'])
@auth.login_required
def club_request(key, user_id):
  """The captain's word on somebody at the door."""
  if key not in clubs.KEYS:
    flask.abort(404)
  me, now = auth.current_user_db(), datetime.utcnow()
  if not invites.decides(me, key):
    flask.abort(403)
  tapped_or_400()
  said = flask.request.form.get('say')
  if said == 'undo':
    invites.decide_again(key, me, user_id, now)
  elif said in ('yes', 'no'):
    say_how(invites.decide(key, me, user_id, said == 'yes', now), user_id)
  else:
    flask.abort(400)
  return flask.redirect(door_url(key))


###############################################################################
# In the header
###############################################################################
def header_door():
  """The one thing about getting into a club that waits for this reader: their own
  invitation, once it has left, or for a captain how many are at the door, and for
  the admins at the doors that have no captain. None for everybody else, and on the
  invitation itself. Never breaks a page."""
  try:
    me = viewer()
    if not me or flask.request.endpoint == 'club_invitation':
      return None
    now = datetime.utcnow()
    icons = {key: icon for key, icon, _name in clubs.CLUBS}
    for key, stand in invites.stands(me, now).items():
      if stand.how == 'called':
        sign = {'url': flask.url_for('club_invitation', key=key), 'label': _('Έχεις πρόσκληση')}
        if key in clubs.BY_INVITATION:
          return dict(sign, icon=key + '-pill')
        label = '%s: %s' % (invites.club_name(key), sign['label'])
        return dict(sign, icon=icons[key], label=label, waiting=1)
    if not (me.open_clubs or me.admin):
      return None
    for key, count in invites.waiting(me, now).items():
      if key in academy.CLUBS and academy.manages(me):
        continue  # with everything else that waits for them there (control/branch_desk.py)
      if invites.keeps(me, key) or not invites.captain(key):
        label = i18n.plural(count, 'Κάποιος περιμένει στην πόρτα', '{n} περιμένουν στην πόρτα')
        return {
          'url': door_url(key),
          'icon': icons[key],
          'waiting': count,
          'label': '%s: %s' % (invites.club_name(key), label.format(n=count)),
        }
    return None
  except Exception:
    app.logger.exception('invite.header failed')
    return None


app.jinja_env.globals.update(
  header_door=header_door,
  door_url=door_url,
  by_invitation=clubs.BY_INVITATION,
)
