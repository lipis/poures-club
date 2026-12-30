"""Where to next: /summits/vote/, where the founders and one guest star decide on the
next summit (Lipis, 2026-12-26 and 27). Only they and the admins see the page; for
everybody else it doesn't exist.

They put cities on the ballot (summit_cities.py) and each votes for as many as they
like: a tap votes for a city, another one takes it back. Everyone sees who voted for
what, and the open phones follow along (site/summits.ts asks /summits/vote/live/
every few seconds). A city leaves the ballot only while nobody has voted for it.
Those to add start with the most in the middle for the countries the voters live in,
and leave out wherever there was a summit and wherever we know of no casino.

The dates have a vote of their own, for the long weekends of April and May. The
first hand is dealt on the Thursday of the one ahead, and the page counts down to
it. The voters' header counts down to the end of the vote, brighter until they
have voted for both, and after that to the first hand.

The guest star is somebody else every time. An admin picks them on the page, and there
is no summit without them: their no, to a city or to a weekend, is a veto. The others
can still vote for it, but it is never ahead, and a tie goes to what the guest star
wants. They hear of it after invites.QUIET, so that a slip is taken back and nobody
knows; for a link sent by hand the page opens at once. They can leave with one tap, no
questions asked: what they had said no longer counts and nobody hears of it. Only the
admins see it on the page, where they can pick somebody else.

Each vote closes after LAST_DAY, unless it is a tie: then it goes on until
somebody changes their mind. But the votes only advise. Any admin, a voter or not, has
the last word: what one makes final is where or when we go, whatever the votes and the
veto say, and it closes that vote whenever it is."""

import collections
import datetime
import functools
import hashlib

import flask
from google.appengine.ext import deferred
from google.appengine.ext import ndb

import auth
import club_notify
import countries
import i18n
from i18n import gettext as _
import invites
import model
import push
import slam_store
import summit_cities
import summit_shirt_store
import summits
import util

from main import app

from .summit import SummitTapForm
from .summit import all_summits
from .summit import can_read
from .summit import people
from .summit import span

BALLOT = summit_shirt_store.BALLOT
LAST_DAY = datetime.date(2027, 1, 31)  # to vote, in Greece
WEEKENDS = summit_cities.weekends(LAST_DAY)  # their Thursdays
FIRST_HAND = datetime.time(19)

# The next summit, as the votes have it (ahead()). There is no city, or no start, before the first
# vote for one. when is what is drawn, in English.
Ahead = collections.namedtuple('Ahead', 'city start when final voters')


def ballot():
  return model.SummitBallot.get_by_id(BALLOT) or model.SummitBallot(id=BALLOT)


def on_ballot():
  return summit_cities.known(ballot().cities)


def here(user_dbs):
  return [db for db in people(user_dbs) if db.active]


def member(key):
  return next(iter(here([key.get()])), None) if key else None


def guest_star():
  """Whoever holds the veto this time, None until somebody is picked."""
  return member(ballot().star_key)


def can_vote(user_db):
  if not user_db or not user_db.active:
    return False
  return user_db.founder or user_db.key == ballot().star_key


def is_admin(user_db):
  return bool(user_db and user_db.active and user_db.admin)


def can_see(user_db):
  return is_admin(user_db) or can_vote(user_db)


def is_or_was_star(user_db):
  """The guest star, or whoever said no while there is no other."""
  return bool(user_db) and user_db.key in (ballot().star_key, ballot().declined_key)


def leaves():
  """When the guest star hears of it, None once they have."""
  invited = ballot().invited
  at = invited + invites.QUIET if invited else None
  return at if at and at > datetime.datetime.utcnow() else None


def finds(user_db):
  """Whether the site shows them the way to the vote."""
  return can_see(user_db) and not (user_db.key == ballot().star_key and leaves())


def only_for(check):
  def decorator(f):
    @functools.wraps(f)
    def decorated_function(*args, **kwargs):
      if not check(auth.current_user_db()):
        flask.abort(404)
      return f(*args, **kwargs)

    return auth.login_required(decorated_function)

  return decorator


def all_votes():
  """[(voter, their vote or None)], by name."""
  founders = model.User.query(model.User.founder == True)  # noqa: E712
  voters = list({db.key: db for db in here([*founders, guest_star()])}.values())
  voters.sort(key=lambda db: (db.nickname or db.name).lower())
  keys = [ndb.Key(model.SummitVote, db.key.id()) for db in voters]
  return list(zip(voters, ndb.get_multi(keys)))


def count_up(votes, keys, field, final):
  """One of the two votes, for the cities or for the weekends. `final` is what an
  admin decided, if one did."""
  wants = {
    key: [db for db, vote_db in votes if vote_db and key in getattr(vote_db, field)] for key in keys
  }
  star = guest_star()
  noes = next((vote_db.vetoes for db, vote_db in votes if vote_db and db == star), [])
  vetoes = [key for key in keys if key in noes]
  first = summit_cities.leaders(
    {key: len(dbs) for key, dbs in wants.items()},
    vetoes,
    [key for key, dbs in wants.items() if star in dbs],
  )
  if final in keys:
    first = [final]
  voted = {db.key for dbs in wants.values() for db in dbs}
  if vetoes:
    voted.add(star.key)
  waiting = [db for db, _vote in votes if db.key not in voted]
  late = days_left() < 0
  return {
    'people': wants,
    'vetoes': vetoes,
    'first': first,
    'waiting': waiting,
    'final': final in keys,
    'closed': final in keys or (late and len(first) == 1),
    # Only an admin's word is missing.
    'ready': final not in keys and len(first) == 1 and (late or not waiting),
  }


def owes(user_db, *counts):
  """Whether they have something left to vote for."""
  return any(user_db in count['waiting'] for count in counts)


def days_left():
  return (LAST_DAY - slam_store.today()).days


def count_cities(votes):
  return count_up(votes, [city.key for city in on_ballot()], 'cities', ballot().city)


def count_weekends(votes):
  return count_up(votes, [str(day) for day in WEEKENDS], 'weekends', ballot().weekend)


def next_year():
  return WEEKENDS[0].year


def ahead():
  """What the next summit would be if the vote ended now. In a tie it is the first of them, and it
  is final once an admin has had the last word on both."""
  votes = all_votes()
  cities, weekends = count_cities(votes), count_weekends(votes)
  city = next(iter(cities['first']), None)
  key = next(iter(weekends['first']), None)
  start = datetime.date.fromisoformat(key) if key else None
  with i18n.speaking('en'):
    days = span(*summit_cities.long_weekend(start)) if start else None
  return Ahead(
    summit_cities.BY_KEY.get(city),
    start,
    days or 'Spring %d' % next_year(),
    cities['final'] and weekends['final'],
    [db for db, _vote in votes],
  )


def deal(count):
  """How far the first hand is (slam_store.until), once one weekend is ahead."""
  if len(count['first']) != 1:
    return None
  day = datetime.date.fromisoformat(count['first'][0])
  return slam_store.until(slam_store.to_utc(datetime.datetime.combine(day, FIRST_HAND)))


def first_hand():
  """How far the first hand of the coming summit is, for the voters' header."""
  me = auth.current_user_db()
  return deal(count_weekends(all_votes())) if can_vote(me) and finds(me) else None


def last_vote():
  """How far the end of the vote is (slam_store.until), with `voted` for
  whether they have, for the voters' header while there is something to vote for."""
  me = auth.current_user_db()
  if not can_vote(me) or not finds(me):
    return None
  ends = datetime.datetime.combine(LAST_DAY + datetime.timedelta(days=1), datetime.time())
  left = slam_store.until(slam_store.to_utc(ends))
  cities = on_ballot() if left else []
  if not cities:
    return None
  still_open = [
    keys
    for keys, final in (
      ({city.key for city in cities}, ballot().city),
      ({str(day) for day in WEEKENDS}, ballot().weekend),
    )
    if final not in keys
  ]
  if not still_open:
    return None
  vote_db = model.SummitVote.get_by_id(me.key.id())
  said = {*vote_db.cities, *vote_db.weekends, *vote_db.vetoes} if vote_db else set()
  return {**left, 'voted': all(keys & said for keys in still_open)}


def row_of(count, key, me):
  """A city or a weekend, as the votes have it."""
  dbs = count['people'][key]
  return {
    'key': key,
    'people': dbs,
    'mine': me in dbs,
    'veto': key in count['vetoes'],
    'first': key in count['first'],
    'final': count['final'] and key in count['first'],
  }


def tally(me):
  """The vote as it stands, for the page and its live part."""
  cities = on_ballot()
  votes = all_votes()
  voters = [db for db, _vote in votes]
  star = guest_star()
  by_city = count_cities(votes)
  by_weekend = count_weekends(votes)
  # The flights are for the weekend ahead; in a tie, for the sooner one.
  day = datetime.date.fromisoformat((by_weekend['first'] or list(by_weekend['people']))[0])
  homes = {countries.clean(db.country) for db in voters}
  # Only for whoever may know of the summits.
  summit_dbs = all_summits() if can_read(me) else []
  state = [days_left(), star and star.key.id()]
  for vote in (by_city, by_weekend):
    state += [vote['first'], vote['final'], vote['vetoes']]
    state += [(key, [db.key.id() for db in dbs]) for key, dbs in vote['people'].items()]
  return {
    'step': hashlib.sha256(repr(state).encode()).hexdigest()[:12],
    'rows': [
      {
        **row_of(by_city, city.key, me),
        'city': city,
        'casino': summit_cities.CASINOS.get(city.key),
        'trips': [
          (summit_cities.HOMES[home], home, km, summit_cities.flights(home, city, day))
          for home, km in summit_cities.trips(city, homes)
        ],
        'been': summit_cities.been(city, summit_dbs),
      }
      for city in cities
    ],
    'chart': summits.chart(cities, [city.name for city in cities]),
    'cities': by_city,
    'weekends': [
      {
        **row_of(by_weekend, key, me),
        'start': datetime.date.fromisoformat(key),
        'end': summit_cities.long_weekend(datetime.date.fromisoformat(key))[1],
      }
      for key in by_weekend['people']
    ],
    'dates': by_weekend,
    'voters': len(voters),
    'homes': homes,
    'last_day': LAST_DAY,
    'days_left': days_left(),
    'star': star,
    'is_star': me == star,
    'can_vote': can_vote(me),
    'can_decide': is_admin(me),
  }


def stars():
  """Who can be the guest star: any member who doesn't vote already."""
  user_dbs = [db for db in here(model.User.members()) if not db.founder]
  return sorted(user_dbs, key=lambda db: (db.nickname or db.name).lower())


@app.route('/summits/vote/')
@only_for(can_see)
def summit_vote():
  me = auth.current_user_db()
  vote = tally(me)
  star = vote['star']
  taken = {row['key'] for row in vote['rows']}
  summit_dbs = all_summits()
  others = [
    city
    for city in summit_cities.CITIES
    if city.key in summit_cities.CASINOS
    and city.key not in taken
    and not summit_cities.been(city, summit_dbs)
  ]
  # ?cities=a,b ticks them, so a link can suggest them.
  asked = flask.request.args.get('cities', '').split(',')
  return flask.render_template(
    'summit_vote.html',
    html_class='summits-page',
    title='Next summit',
    og_image=flask.url_for('og_vote'),
    vote=vote,
    casinos=summit_cities.CASINOS,
    others=summit_cities.middle_first(others, vote['homes']),
    suggested=[city.key for city in others if city.key in asked],
    hand=deal(vote['dates']),
    form=SummitTapForm(),
    sees_all=can_read(me),
    stars=stars() if vote['can_decide'] and not star else [],
    declined=member(ballot().declined_key),
    leaves=slam_store.to_local(leaves()),
    silent=owes(star, vote['cities'], vote['dates']),
    deaf=vote['can_decide'] and not push.has_devices(star),
    link=flask.url_for('summit_vote', _external=True),
  )


@app.route('/summits/vote/live/')
@only_for(can_see)
def summit_vote_live():
  return live_part('bit/summit_vote_live.html')


@app.route('/summits/vote/live/dates/')
@only_for(can_see)
def summit_vote_dates_live():
  return live_part('bit/summit_vote_dates.html')


def live_part(template):
  """204 while nothing changed since `step`."""
  vote = tally(auth.current_user_db())
  if flask.request.args.get('step') == vote['step']:
    return '', 204
  return flask.render_template(template, vote=vote, form=SummitTapForm())


def tapped():
  if not SummitTapForm().validate_on_submit():
    flask.abort(400)
  return summit_cities.known(flask.request.form.getlist('city'))


def tapped_weekend():
  key = flask.request.form.get('weekend')
  if key not in [str(day) for day in WEEKENDS]:
    flask.abort(400)
  return key


@ndb.transactional()
def change_ballot(add=(), remove=(), **decided):
  """Two may tap at the same moment."""
  ballot_db = model.SummitBallot.get_or_insert(BALLOT)
  cities = [key for key in ballot_db.cities if key not in remove]
  ballot_db.cities = cities + [key for key in add if key not in cities]
  ballot_db.populate(**decided)
  ballot_db.put()


@ndb.transactional()
def change_vote(user_id, field, key, back, veto):
  """The button says what it does, so a tap that arrives twice does it once. A yes
  takes the place of their veto, and the other way round."""
  vote_db = model.SummitVote.get_by_id(user_id) or model.SummitVote(id=user_id)
  yeses, noes = [
    [other for other in said if other != key] for said in (getattr(vote_db, field), vote_db.vetoes)
  ]
  if not back:
    (noes if veto else yeses).append(key)
  setattr(vote_db, field, yeses)
  vote_db.vetoes = noes
  vote_db.put()


def cast(field, key):
  me = auth.current_user_db()
  veto = bool(flask.request.form.get('veto'))
  if veto and me != guest_star():
    flask.abort(403)
  change_vote(me.key.id(), field, key, bool(flask.request.form.get('back')), veto)


@app.route('/summits/vote/', methods=['POST'])
@only_for(can_vote)
def summit_vote_cast():
  cities = tapped()
  if len(cities) != 1:
    flask.abort(400)
  key = cities[0].key
  # Somebody took it off the ballot or closed the vote meanwhile: the page shows that.
  if key in ballot().cities and not count_cities(all_votes())['closed']:
    cast('cities', key)
  return flask.redirect(flask.url_for('summit_vote'))


@app.route('/summits/vote/cities/', methods=['POST'])
@only_for(can_vote)
def summit_vote_add():
  cities = tapped()
  if not count_cities(all_votes())['closed']:
    change_ballot(add=[city.key for city in cities])
  return flask.redirect(flask.url_for('summit_vote'))


@app.route('/summits/vote/cities/remove/', methods=['POST'])
@only_for(can_vote)
def summit_vote_remove():
  cities = tapped()
  count = count_cities(all_votes())
  if not count['closed']:
    change_ballot(remove=[city.key for city in cities if not count['people'].get(city.key)])
  return flask.redirect(flask.url_for('summit_vote'))


@app.route('/summits/vote/weekend/', methods=['POST'])
@only_for(can_vote)
def summit_vote_weekend():
  tapped()
  key = tapped_weekend()
  if not count_weekends(all_votes())['closed']:
    cast('weekends', key)
  return flask.redirect(flask.url_for('summit_vote') + '#dates')


@app.route('/summits/vote/final/', methods=['POST'])
@only_for(is_admin)
def summit_vote_final():
  """The last word, on a city or on a weekend, or its taking back."""
  cities = tapped()
  back = flask.request.form.get('back')
  if not cities:
    change_ballot(weekend=None if back else tapped_weekend())
    return flask.redirect(flask.url_for('summit_vote') + '#dates')
  if cities[0].key in ballot().cities:
    change_ballot(city=None if back else cities[0].key)
  return flask.redirect(flask.url_for('summit_vote'))


@app.route('/summits/vote/star/', methods=['POST'])
@only_for(is_admin)
def summit_vote_star():
  """Picks the guest star, takes it back, or brings back who it was: what they had
  heard by then, or were about to, is as it was."""
  tapped()
  back = flask.url_for('summit_vote')
  user_id = flask.request.values.get('user_id', type=int)
  if not user_id:
    star = guest_star()
    change_ballot(star_key=None)
    if star:
      undo = flask.url_for('summit_vote_star', user_id=star.key.id(), undo=1)
      util.flash_undo(_('Χωρίς guest star προς το παρόν.'), _('Αναίρεση'), undo)
    return flask.redirect(back)
  if user_id not in [db.key.id() for db in stars()]:
    flask.abort(400)
  star_key = ndb.Key(model.User, user_id)
  if flask.request.values.get('undo'):
    change_ballot(star_key=star_key, declined_key=None)
    return flask.redirect(back)
  invited = datetime.datetime.utcnow()
  change_ballot(star_key=star_key, invited=invited, declined_key=None)
  wait = (invites.QUIET + invites.SLACK).total_seconds()
  deferred.defer(invite_star, user_id, invited.isoformat(), _countdown=int(wait))
  return flask.redirect(back)


@app.route('/summits/vote/star/leave/', methods=['POST'])
@only_for(is_or_was_star)
def summit_vote_leave():
  """The guest star says no, or takes that back."""
  tapped()
  me = auth.current_user_db()
  if flask.request.values.get('undo'):
    change_ballot(star_key=me.key, declined_key=None)
    return flask.redirect(flask.url_for('summit_vote'))
  if me == guest_star():
    change_ballot(star_key=None, declined_key=me.key)
    undo = flask.url_for('summit_vote_leave', undo=1)
    util.flash_undo(_('Βγήκες από την ψηφοφορία.'), _('Αναίρεση'), undo)
  return flask.redirect(flask.url_for('welcome'))


def invite_star(user_id, invited):
  """The guest star hears of it, unless it was taken back meanwhile, or they came by the
  link and have voted."""
  club_notify.ensure_config()
  star = guest_star()
  if not star or star.key.id() != user_id or ballot().invited.isoformat() != invited or leaves():
    return
  votes = all_votes()
  if owes(star, count_cities(votes), count_weekends(votes)):
    push.summit_star(star)


app.jinja_env.globals['finds_summit_vote'] = finds
app.jinja_env.globals['votes_for_summit'] = can_vote
app.jinja_env.globals['first_hand'] = first_hand
app.jinja_env.globals['last_vote'] = last_vote
