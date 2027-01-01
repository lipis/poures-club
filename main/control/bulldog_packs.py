"""The groups of the Bulldogs with a night of their own every week (packs.py), on the page of the
club (bulldog.py): what each of them shows, the taps to sign up and to leave, the form and the
votes. To be in for the next night is the same tap as on the blackboard."""

import flask
import flask_wtf
import wtforms

import auth
import bulldogs
import bulldogs_notify
import i18n
from i18n import gettext as _
import packs
import util

from .bulldog import HOURS
from .bulldog import hour_text
from .bulldog import room_for
from .bulldog import tapped_or_400
from .bulldog import twice


def pack_rows(room, rows):
  """rows: the evenings ahead, as the page has them."""
  people = {user_db.key: user_db for user_db in room.members}
  by_page = {one['page']: one for one in rows}
  return [pack_row(db, room, people, by_page) for db in room.packs]


def pack_row(pack_db, room, people, by_page):
  day, elo = packs.next_day(pack_db, room.now), elo_of(room, pack_db)
  page = bulldogs.page_of(day)
  one = by_page.get(page)
  crew = [(people[key], elo[key]) for key in pack_db.crew_keys if key in elo]
  return {
    'id': pack_db.key.id(),
    'name': pack_db.name,
    'weekday': i18n.WEEKDAYS[i18n.get_lang()][pack_db.weekday],
    'at': hour_text(pack_db.at),
    'day': bulldogs.day_text(day, room.now),
    'next': one or {'page': page},
    'crew': sorted(crew, key=lambda one: -one[1]),
    'is_ours': room.me.key in pack_db.crew_keys,
    'vote': vote_row(pack_db, room, people, elo) if pack_db.idea else None,
  }


def vote_row(pack_db, room, people, elo):
  votes, me = packs.count(pack_db, elo), room.me.key
  ends = bulldogs.to_local(pack_db.idea_at + packs.VOTE)
  return {
    'stamp': packs.stamp(pack_db),
    'by': people.get(pack_db.idea_key),
    'what': bulldogs_notify.idea_text(pack_db.idea),
    'yes': votes.yes,
    'no': votes.no,
    'yes_share': round(100 * votes.yes / max(1, votes.all)),
    'no_share': round(100 * votes.no / max(1, votes.all)),
    'missing': votes.crew - votes.voted,
    'mine': 'yes' if me in pack_db.yes_keys else 'no' if me in pack_db.no_keys else '',
    'is_mine': me == pack_db.idea_key,
    'weight': elo.get(me),
    'ends': ends.date(),
  }


def elo_of(room, pack_db):
  return packs.in_pack(pack_db, room.older, room.members)


def pack_or_404(room, pack_id):
  pack_db = room.book.pack(pack_id)
  if not pack_db:
    flask.abort(404)
  return pack_db


def members_room(demo):
  """The room, for a tap that only a member has."""
  room = room_for(demo)
  if not bulldogs.is_member(room.me):
    flask.abort(403)
  return room


def back_to(room):
  return flask.redirect(room.home + '#packs')


@twice('/packs/<int:pack_id>/join/', methods=['POST'])
@auth.login_required
def bulldogs_pack_join(pack_id, demo):
  room = members_room(demo)
  tapped_or_400()
  pack_or_404(room, pack_id)
  packs.join(room.book, pack_id, room.me, room.now)
  return back_to(room)


@twice('/packs/<int:pack_id>/leave/', methods=['POST'])
@auth.login_required
def bulldogs_pack_leave(pack_id, demo):
  room = members_room(demo)
  tapped_or_400()
  elo = elo_of(room, pack_or_404(room, pack_id))
  elo.pop(room.me.key, None)
  pack_db, idea = packs.leave(room.book, pack_id, room.me, room.now, elo)
  if idea:
    room.tell(bulldogs_notify.changed, pack_db, idea)
  util.flash_undo(
    _('Βγήκες: {name}.', name=pack_db.name),
    _('Αναίρεση'),
    room.url('bulldogs_pack_join', pack_id=pack_id),
  )
  return back_to(room)


@twice('/packs/<int:pack_id>/vote/', methods=['POST'])
@auth.login_required
def bulldogs_pack_vote(pack_id, demo):
  """Yes or no, or the other one than before."""
  room, said = members_room(demo), flask.request.form
  tapped_or_400()
  elo = elo_of(room, pack_or_404(room, pack_id))
  yes, asked_at = said.get('say') == 'yes', said.get('about', '')
  pack_db, idea = packs.vote(room.book, pack_id, room.me, room.now, yes, asked_at, elo)
  if idea:
    room.tell(bulldogs_notify.changed, pack_db, idea)
  return back_to(room)


class PackForm(flask_wtf.FlaskForm):
  name = wtforms.StringField(
    'Πώς σας λένε;',
    [
      wtforms.validators.DataRequired('Βάλε ένα όνομα.'),
      wtforms.validators.Length(max=packs.NAME),
    ],
    filters=[util.strip_filter],
  )
  weekday = wtforms.SelectField('Ποια μέρα;', [wtforms.validators.InputRequired()], coerce=int)
  at = wtforms.SelectField('Τι ώρα;', [wtforms.validators.InputRequired()])

  def values(self):
    return packs.read({name: self[name].data for name in packs.FIELDS})


def open_form(room, pack_db=None):
  form, first = PackForm(), bulldogs.tonight(room.now)
  at = pack_db.at if pack_db else bulldogs.OPENS
  days = i18n.WEEKDAYS[i18n.get_lang()]
  form.weekday.choices = [(n, day.capitalize()) for n, day in enumerate(days)]
  form.at.choices = [(hour_text(one), hour_text(one)) for one in sorted({*HOURS, at})]
  if flask.request.method == 'GET':
    form.name.data = pack_db.name if pack_db else ''
    form.weekday.data = pack_db.weekday if pack_db else first.weekday()
    form.at.data = hour_text(at)
  return form


def form_page(room, form, pack_db=None):
  return flask.render_template(
    'bulldogs_pack.html',
    html_class='clubs-page',
    title=pack_db.name if pack_db else _('Νέα παρέα'),
    room=room,
    form=form,
    pack=pack_db,
    alone=bool(pack_db) and len(elo_of(room, pack_db)) < 2,
  )


@twice('/packs/new/', methods=['GET', 'POST'])
@auth.login_required
def bulldogs_pack_new(demo):
  room = members_room(demo)
  form = open_form(room)
  if not form.validate_on_submit():
    return form_page(room, form)
  packs.start(room.book, room.me, room.now, **form.values())
  return back_to(room)


@twice('/packs/<int:pack_id>/', methods=['GET', 'POST'])
@auth.login_required
def bulldogs_pack(pack_id, demo):
  """What somebody of the group wants to change. The others vote on it."""
  room = members_room(demo)
  pack_db = pack_or_404(room, pack_id)
  if room.me.key not in pack_db.crew_keys:
    flask.abort(403)
  if pack_db.idea:
    return back_to(room)
  form = open_form(room, pack_db)
  if not form.validate_on_submit():
    return form_page(room, form, pack_db)
  elo = elo_of(room, pack_db)
  pack_db, idea = packs.suggest(room.book, pack_id, room.me, room.now, form.values(), elo)
  if pack_db.idea and pack_db.idea_key == room.me.key:
    room.tell(bulldogs_notify.suggested, pack_db)
  return back_to(room)
