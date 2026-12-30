"""The way to the Finals on the pages (camps.py): the postcards on the page of the Finals and
on the tennis profiles, the card of the homepage for the last days before the draw, a chip
next to whoever has a place wherever there is a box (macro/team.html, finals), and what each
player can still do to get ready.

That is one thing at a time, and a tap does it (Step): whoever asks for a seat in their box
gets an answer, they say where they prepare, they pick a flag, and somebody has to shout from
the stand. Of a player with no place in the Finals that is the box of one of those who have.
With nothing left to do there is nothing to see."""

import collections
from datetime import datetime
from datetime import timedelta
import zlib

import flask

import auth
import avatars
import camps
import i18n
from i18n import gettext as _
import og_cards
import slam_store
import teams
import tennis_profile

from main import app
from .og import brand
from .og import drawn
from .og import jpg
from .team import TeamTapForm
from .tennis import edit_url
from .tennis import nation

AHEAD = timedelta(days=14)  # so long before the draw the homepage starts with the Finals
FLAGS = 12  # to tap, and all the others are a tap away

# The Finals that are coming, for the homepage. mine: the Contender that whoever looks is,
# or None. is_next: the next "no" gives them a place. boxes: the finalists they work for.
Ahead = collections.namedtuple('Ahead', 'slam_db draw_local stamp contenders mine is_next boxes')
# me: whoever looks. what: 'answer', 'camp', 'flag' or 'coach'. about: the requests, the
# places, the flags, or the finalists without a coach, None when they are one themselves.
Step = collections.namedtuple('Step', 'me what about tap')


@app.template_global('camp_name')
def name_of(camp, inside=False):
  """The place in the language of the page. inside: in the middle of a sentence."""
  name = _(camp.name)
  return name[0].lower() + name[1:] if inside else name


app.template_global('camp_of')(camps.where)


def field():
  """camps.field(), once per page."""
  if 'finals_field' not in flask.g:
    flask.g.finals_field = camps.field()
  return flask.g.finals_field


@app.template_global()
def finals_of(user_db):
  """The Finals that they have a place in, or None."""
  slam_db, ids = field()
  return slam_db if user_db.key.id() in ids else None


@app.template_global()
def postcard_of(user_db):
  """For their tennis profile, what macro/camps.html needs of them, or None. Where they said
  they are stays there, and a rumour goes when the Finals are over."""
  slam_db, _ids = field()
  where = camps.where(user_db)
  if not user_db.is_player or (where.rumour and not slam_db):
    return None
  return {'where': where, 'flag': teams.flag_of(user_db)}


@app.template_global()
def camp_edit_url(user_db):
  """Where they say where they are, None for everybody else."""
  return edit_url(user_db, _anchor='camp') if user_db.key == auth.current_user_key() else None


@app.template_global()
def coach_seat_url(user_db):
  """Where the empty seat of a coach is one to fill: for the player to hire somebody, and
  for whoever could sit there to ask for it. None for everybody else."""
  me = auth.account_db()
  if me and me.key == user_db.key:
    return edit_url(user_db, seat='tennis-main', _anchor='seat')
  if me and teams.can_work(me, user_db):
    return flask.url_for('player_profile', username=user_db.username, _anchor='box')
  return None


@app.template_global()
def finals_ahead():
  """An Ahead, or None: with no date, too early, or once they are drawn."""
  slam_db, now = slam_store.running_finals(), datetime.utcnow()
  if not slam_db or slam_db.status not in ('open', 'draw'):
    return None
  if not slam_db.draw_at or now < slam_db.draw_at - AHEAD:
    return None
  contenders = camps.contenders(slam_db)
  if not contenders:
    return None
  # A coach from outside is signed in too.
  who_db = auth.account_db()
  me = who_db.key if who_db else None
  out = {*camps.ids_in(slam_db), *slam_db.declined}
  waiting = [one for one in slam_store.race_order(slam_db.finals_year) if one not in out]
  return Ahead(
    slam_db=slam_db,
    draw_local=slam_store.to_local(slam_db.draw_at),
    stamp=slam_store.stamp(slam_db.draw_at),
    contenders=contenders,
    mine=next((one for one in contenders if one.user_db.key == me), None),
    is_next=bool(me and waiting) and waiting[0] == me.id(),
    boxes=[one.user_db for one in contenders if any(job.worker.key == me for job in one.team)],
  )


@app.template_global()
def step_ahead(contenders):
  """The Step that whoever looks is at, or None."""
  me = auth.current_user_db()
  if not me or not me.key or not me.is_player or not me.active:
    return None
  what, about = _step(me, contenders)
  return Step(me, what, about, TeamTapForm()) if what else None


###############################################################################
# The picture of their link
###############################################################################
def finals_picture(slam_db, contenders):
  """Its address, another one whenever something on it is, or None once they are over."""
  if not contenders:
    return None
  told = [(one.user_db.key.id(), one.where.camp.key, one.flag) for one in contenders]
  mark = zlib.crc32(repr((slam_db.status, slam_db.draw_at, told)).encode())
  return flask.url_for('og_finals', ref=slam_db.ref, v='%08x' % mark)


@app.route('/og/finals/<ref>.jpg')
def og_finals(ref):
  slam_db = slam_store.by_ref(ref)
  contenders = camps.contenders(slam_db) if slam_db and slam_db.finals_year else []
  if not contenders or slam_db.status == 'finished':
    flask.abort(404)
  draw_local = slam_store.to_local(slam_db.draw_at) if slam_db.draw_at else None
  if slam_db.status != 'open':
    line = _('Σε εξέλιξη')
  elif draw_local:
    line = '%s: %s' % (
      _('Κλήρωση'),
      _(
        '{day} στις {time}',
        day=i18n.format_date(draw_local.date(), 'weekday'),
        time=draw_local.strftime('%H:%M'),
      ),
    )
  else:
    line = 'Race %d' % slam_db.finals_year
  photos = avatars.many([one.user_db for one in contenders])
  people = [
    (photos.get(one.user_db.key.id()), one.user_db.nickname, one.where.camp.key, one.flag)
    for one in contenders
  ]
  return jpg(drawn(og_cards.finals_card, slam_db.name, line, people, brand()), 3600)


def _step(me, contenders):
  asking = teams.applicants(me)
  if asking:
    return 'answer', asking
  if not me.tennis_camp:
    return 'camp', tennis_profile.CAMPS
  if not me.tennis_flag:
    return 'flag', [(key, nation(key)) for key in tennis_profile.FIRST[:FLAGS]]
  if any(one.user_db.key == me.key for one in contenders):
    # Whoever thinks about it counts too.
    has_coach = any(job.is_coach and not job.is_over for job in teams.of_member(me))
    return (None, None) if has_coach else ('coach', None)
  keys = {one.user_db.key for one in contenders}
  jobs = teams.of_worker(me) + teams.applications(me, datetime.utcnow())
  alone = [one for one in contenders if not any(job.is_coach for job in one.team)]
  busy = any(job.user.key in keys and not job.is_over for job in jobs)
  return ('coach', alone) if alone and not busy else (None, None)
