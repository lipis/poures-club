"""The back room of whoever runs the summits (/summits/camp/), and the word that everybody who is
in them gives once (/summits/omerta/). Who is in and who runs them is in summit_crew.py, and for
whoever isn't neither of the two exists.

The next one is always on top. While it is put to the vote (summit_vote.py) the room says who is
ahead and whose vote is missing. Once both are final, one tap makes a summit out of them. From
then on it is about who comes, who hasn't said and the plan, until its last day is over.

Whoever doesn't vote or doesn't say whether they come is reminded on the phone with one tap, and
not twice in a day. A message to everybody is kept nowhere."""

import collections
import math

import flask
from google.appengine.ext import ndb
import wtforms

import auth
import i18n
from i18n import gettext as _
import model
import push
import slam_store
import summit_crew
import summit_shirt_store
import summits
import util

from main import app

from .club import ClubMessageForm
from .summit import all_summits
from .summit import can_read
from .summit import change_people
from .summit import get_summit
from .summit import people
from .summit import show
from .summit import split
from .summit import users_of
from .summit import word_first
from .summit import writers_only
from .summit_shirts import next_rack
from .summit_shirts import rack_of
from .summit_shirts import wishes_of
from .summit_vote import all_votes
from .summit_vote import ballot
from .summit_vote import can_see
from .summit_vote import count_cities
from .summit_vote import count_weekends
from .summit_vote import first_today
from .summit_vote import made
from .summit_vote import make
from .summit_vote import only_for
from .summit_vote import tally
from .summit_vote import waiting
from .summit_vote import who_could
from .team import TeamTapForm
from .team import tapped_or_400

UNDO = 'camp-undo'  # in the session: [[who, their User.summits, where they were coming]]

# Somebody of the crew. times: how many they have been to. word: the day that they gave it.
# fixed: in for as long as they run them, so nobody puts them out.
Person = collections.namedtuple('Person', 'user times word fixed')

# The way up from the hut to the top, on the drawing (macro/summit_camp.html), and how many days
# before it starts the potato sets off.
TRAIL = [(690, 344), (752, 316), (704, 278), (792, 248), (756, 208), (830, 176), (804, 138)]
TRAIL += [(848, 104), (840, 74)]
CLIMB = 120


class PlanForm(TeamTapForm):
  plan = wtforms.TextAreaField(
    filters=[util.strip_filter],
    validators=[wtforms.validators.Length(max=5000)],
  )


###############################################################################
# The word
###############################################################################
def may_give(user_db):
  """Whoever is in, and whoever only votes for the next one."""
  return can_read(user_db) or can_see(user_db)


@app.route('/summits/omerta/', methods=['GET', 'POST'])
@only_for(may_give)
def summit_omerta():
  """Before anything else of theirs, once. After that it is there to be read again."""
  me = auth.current_user_db()
  if flask.request.method == 'POST':
    tapped_or_400()
    if not summit_crew.word_on(me):
      summit_crew.give_word(me, slam_store.today())
      me.put()
    first = flask.url_for('summit_list' if can_read(me) else 'summit_vote')
    return flask.redirect(util.is_trusted_url(util.param('next')) or first)
  return flask.render_template(
    'summit_omerta.html',
    html_class='summits-page',
    title='Summits',
    og_image=flask.url_for('og_summits') if can_read(me) else None,
    given=summit_crew.word_on(me),
    owner=summit_crew.holder(),
    is_in=can_read(me),
    form=TeamTapForm(),
  )


###############################################################################
# The room
###############################################################################
def way_up(far):
  """Where on the drawing the potato is: 0 for the hut, 1 for the top."""
  legs = list(zip(TRAIL, TRAIL[1:]))
  left = far * sum(math.dist(*leg) for leg in legs)
  for (x, y), (to_x, to_y) in legs:
    long = math.dist((x, y), (to_x, to_y))
    if left <= long:
      return x + (to_x - x) * left / long, y + (to_y - y) * left / long
    left -= long
  return TRAIL[-1]


def times_been(summit_dbs):
  """How many of these each has been to, by key."""
  return collections.Counter(key for db in summit_dbs for key in db.user_keys)


def said_of(summit_db):
  """The keys of whoever has said if they come or, while it has no days, when they can."""
  if summits.is_open(summit_db):
    user_ids = {user_id for could in summits.could(summit_db).values() for user_id in could}
    return {ndb.Key(model.User, user_id) for user_id in user_ids}
  return {*summit_db.user_keys, *summit_db.out_keys}


def by_name(user_db):
  return (user_db.nickname or user_db.name).lower()


def crew_of(user_dbs, been):
  """Whoever has been to the most first."""
  user_dbs = sorted(user_dbs, key=lambda db: (-been[db.key], by_name(db)))
  return [
    Person(db, been[db.key], summit_crew.word_on(db), summit_crew.runs(db)) for db in user_dbs
  ]


def outside_of(user_dbs, been):
  """Everybody else, first whoever has been to one and was put out, last whoever is new."""
  inside = {db.key for db in user_dbs}
  rest = [db for db in people(model.User.members()) if db.key not in inside]
  return sorted(rest, key=lambda db: (not been[db.key], db.in_lobby, by_name(db)))


def signature(by_db):
  """What a message from here says on top, in the language of the moment. It doesn't say of
  what: a phone may lie on a table."""
  if summit_crew.KEY in by_db.branches:
    return _('Ο σέρπα')
  return push.signed(by_db)


def vote_now(me):
  """The vote as it stands, None once there is a summit out of it."""
  if made():
    return None
  vote = tally(me)
  counts, rack = (vote['cities'], vote['dates']), next_rack()
  return {
    **vote,
    'shirts': len(wishes_of(rack)) if rack else 0,
    'missing': waiting(*counts) if vote['rows'] else [],
    'nudged': ballot().nudged == slam_store.today(),
    'over': all(count['final'] for count in counts),
    'can': util.names_of(who_could(vote['dates'])),
  }


@app.route('/summits/camp/')
@writers_only
@word_first
def summit_camp():
  me, today = auth.current_user_db(), slam_store.today()
  summit_dbs = all_summits()
  past_dbs, ahead_dbs = split(summit_dbs)
  crew_dbs, been, on = summit_crew.everybody(summit_dbs), times_been(past_dbs), push.on_keys()
  users = users_of(summit_dbs) | {db.key: db for db in crew_dbs}
  numbers = summits.numbers(summit_dbs)
  ahead = [
    {
      **show(db, users, numbers),
      'silent': [one for one in crew_dbs if one.key not in said_of(db)],
      'asked': db.asked == today,
      'going': bool(db.starts and db.starts <= today),
      'shirts': len(wishes_of(rack_of(db, me))),
    }
    for db in ahead_dbs
  ]
  first = ahead[0] if ahead else None
  photos = model.SummitPhoto.query().fetch(projection=[model.SummitPhoto.summit])
  others = [db for db in crew_dbs if db.key != me.key]
  hear = {'': sum(db.key in on for db in others)}
  hear |= {
    db.key.id(): sum(one.key in on for one in others if one.key in db.user_keys) for db in ahead_dbs
  }
  return flask.render_template(
    'summit_camp.html',
    html_class='summits-page',
    title='Summits',
    og_image=flask.url_for('og_summits'),
    me=me,
    ahead=ahead,
    vote=vote_now(me),
    potato=way_up(max(0, 1 - first['left'] / CLIMB) if first and not first['open'] else 0),
    trail=TRAIL,
    crew=crew_of(crew_dbs, been),
    outside=outside_of(crew_dbs, been),
    been=been,
    rows=[show(db, users, numbers) for db in reversed(past_dbs)],
    photos=collections.Counter(photo_db.summit for photo_db in photos),
    signature=signature(me),
    hear=hear,
    off_names=util.names_of(db for db in others if db.key not in on),
    message_form=ClubMessageForm(),
    form=TeamTapForm(),
  )


def back_to(place=''):
  return flask.redirect(flask.url_for('summit_camp') + place)


def tapped_members():
  tapped_or_400()
  keys = [
    ndb.Key(model.User, user_id) for user_id in flask.request.form.getlist('user_id', type=int)
  ]
  return [db for db in people(ndb.get_multi(keys)) if db.active and not db.outsider]


def phones(heard, missed=()):
  """Says how many heard something, and who didn't."""
  if missed:
    flask.flash(_('Δεν έφτασε σε: {names}.', names=util.names_of(missed)), category='danger')
  if heard:
    text = i18n.plural(len(heard), 'Στάλθηκε σε 1 μέλος.', 'Στάλθηκε σε {n} μέλη.')
    flask.flash(text.format(n=len(heard)), category='success')


###############################################################################
# Who is in
###############################################################################
@app.route('/summits/camp/people/', methods=['POST'])
@writers_only
def summit_camp_people():
  """Lets them in or puts them out. Whoever goes out isn't coming to the next one either."""
  lets_in = bool(flask.request.form.get('in'))
  user_dbs = [db for db in tapped_members() if can_read(db) != lets_in and not summit_crew.runs(db)]
  past_dbs, ahead_dbs = split(all_summits())
  been, was = times_been(past_dbs), []
  for user_db in user_dbs:
    coming = [db for db in ahead_dbs if user_db.key in (*db.user_keys, *db.out_keys)]
    said = [[db.key.id(), user_db.key in db.user_keys] for db in coming]
    was.append([user_db.key.id(), user_db.summits, said])
    # Of whoever was let in by a slip nothing is left.
    out = summit_crew.OUT if been[user_db.key] else ''
    user_db.summits = summit_crew.IN if lets_in else out
    if not lets_in:
      for db in coming:
        change_people(db.key, remove=[user_db.key])
  if user_dbs:
    ndb.put_multi(user_dbs)
    if lets_in:
      summit_crew.welcome(user_dbs)
    flask.session[UNDO] = was
    names = util.names_of(user_dbs)
    text = _('Μέσα: {names}.', names=names) if lets_in else _('Έξω: {names}.', names=names)
    util.flash_undo(text, _('Αναίρεση'), flask.url_for('summit_camp_undo'))
  return back_to()


@app.route('/summits/camp/people/undo/', methods=['POST'])
@writers_only
def summit_camp_undo():
  """Everybody is as they were, once."""
  tapped_or_400()
  for user_id, before, said in flask.session.pop(UNDO, []):
    user_db = model.User.get_by_id(user_id)
    if not user_db:
      continue
    user_db.summits = before
    user_db.put()
    for ref, comes in said:
      change = {'add' if comes else 'out': [user_db.key]}
      change_people(ndb.Key(model.Summit, ref), **change)
  return back_to()


@app.route('/summits/camp/send/', methods=['POST'])
@writers_only
def summit_camp_send():
  """To the phones of everybody who is in, or only of whoever comes to one. It is sent right
  here and saved nowhere."""
  form, me = ClubMessageForm(), auth.current_user_db()
  if not form.validate_on_submit():
    flask.abort(400)
  summit_dbs, ref = all_summits(), flask.request.form.get('to')
  user_dbs = summit_crew.everybody(summit_dbs)
  if ref:
    keys = next((db.user_keys for db in summit_dbs if db.key.id() == ref), [])
    user_dbs = [db for db in user_dbs if db.key in keys]
  on = push.on_keys()
  to_dbs = [db for db in user_dbs if db.key in on and db.key != me.key]
  url = flask.url_for('summit_view', ref=ref) if ref else flask.url_for('summit_list')
  phones(*push.send_all(to_dbs, lambda: (signature(me), form.message.data, url), by=me.key))
  return back_to()


###############################################################################
# The next one
###############################################################################
@app.route('/summits/camp/nudge/', methods=['POST'])
@writers_only
def summit_camp_nudge():
  """Whoever hasn't voted hears it."""
  tapped_or_400()
  votes = all_votes()
  counts = count_cities(votes), count_weekends(votes)
  user_dbs = [db for db in waiting(*counts) if db.key != auth.current_user_key()]
  if user_dbs and first_today():
    heard = [db for db in user_dbs if push.summit_vote_waits(db)]
    phones(heard, [db for db in user_dbs if db not in heard])
  return back_to('#next')


@app.route('/summits/camp/next/', methods=['POST'])
@writers_only
def summit_camp_next():
  """Out of what was decided comes a summit."""
  tapped_or_400()
  could = who_could(count_weekends(all_votes()))
  outside, was = [db for db in could if not can_read(db)], made()
  summit_db = make(auth.current_user_key(), [db.key for db in could])
  if summit_db and not was:
    summit_shirt_store.settle(summit_db)
    summit_crew.welcome(outside)
    undo = flask.url_for('summit_delete', ref=summit_db.key.id())
    util.flash_undo(_('Πάμε {city}!', city=summit_db.name), _('Αναίρεση'), undo)
  return back_to()


@ndb.transactional()
def asks_today(summit_key):
  """Whether nobody has asked them today."""
  summit_db, today = summit_key.get(), slam_store.today()
  if summit_db.asked == today:
    return False
  summit_db.asked = today
  summit_db.put()
  return True


@app.route('/summits/<ref>/ask/', methods=['POST'])
@writers_only
def summit_ask(ref):
  """Whoever hasn't said if they come, or when they can, hears it."""
  tapped_or_400()
  summit_db, me = get_summit(ref), auth.current_user_db()
  if summits.is_ahead(summit_db, slam_store.today()) and not summit_db.apart:
    said = {me.key, *said_of(summit_db)}
    ask = push.summit_days_wait if summits.is_open(summit_db) else push.summit_asks
    user_dbs = [db for db in summit_crew.everybody(all_summits()) if db.key not in said]
    if user_dbs and asks_today(summit_db.key):
      heard = [db for db in user_dbs if ask(db, ref)]
      phones(heard, [db for db in user_dbs if db not in heard])
  return back_to('#' + ref)


@app.route('/summits/<ref>/plan/', methods=['POST'])
@writers_only
def summit_plan(ref):
  summit_db, form = get_summit(ref), PlanForm()
  if not form.validate_on_submit():
    flask.abort(400)
  summit_db.plan = form.plan.data
  summit_db.put()
  return back_to('#' + ref)
