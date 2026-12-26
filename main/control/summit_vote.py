"""Where to next: /summits/vote/, where the founders decide on the next summit
(Lipis, 2026-12-26). For everybody else, admins too, the page doesn't exist.

The founders put cities on the ballot (summit_cities.py) and each votes for as
many as they like: a tap votes for a city, another one takes it back. Everyone
sees who voted for what, and the open phones follow along (site/summits.ts asks
/summits/vote/live/ every few seconds). A city leaves the ballot only while
nobody has voted for it. Those to add start with the most in the middle for the
countries the founders live in, and leave out wherever there was a summit and
wherever we know of no casino. Once a founder says when the first hand is dealt,
the page counts down to it. The founders' header counts down to the end of the
vote, brighter until they vote, and after that to the first hand.

The vote closes after LAST_DAY, unless it is a tie: then it goes on until
somebody changes their mind."""

import datetime
import functools
import hashlib

import flask
from google.appengine.ext import ndb

import auth
import countries
import model
import slam_store
import summit_cities
import summits

from main import app

from .summit import SummitTapForm
from .summit import all_summits
from .summit import can_read

BALLOT = 'next'
LAST_DAY = datetime.date(2027, 1, 31)  # to vote, in Greece
NO_DAY = 120  # days ahead


def can_vote(user_db):
  return bool(user_db and user_db.active and user_db.founder)


def founders_only(f):
  @functools.wraps(f)
  def decorated_function(*args, **kwargs):
    if not can_vote(auth.current_user_db()):
      flask.abort(404)
    return f(*args, **kwargs)

  return auth.login_required(decorated_function)


def on_ballot():
  ballot_db = model.SummitBallot.get_by_id(BALLOT)
  return summit_cities.known(ballot_db.cities) if ballot_db else []


def first_hand():
  """How far the first hand of the coming summit is (slam_store.until), for
  the founders: on the page and in their header."""
  if not can_vote(auth.current_user_db()):
    return None
  ballot_db = model.SummitBallot.get_by_id(BALLOT)
  return slam_store.until(ballot_db.first_hand_at) if ballot_db else None


def last_vote():
  """How far the end of the vote is (slam_store.until), with `voted` for
  whether they have, for the founders' header while there is a vote."""
  me = auth.current_user_db()
  if not can_vote(me):
    return None
  ends = datetime.datetime.combine(LAST_DAY + datetime.timedelta(days=1), datetime.time())
  left = slam_store.until(slam_store.to_utc(ends))
  cities = on_ballot() if left else []
  if not cities:
    return None
  vote_db = model.SummitVote.get_by_id(me.key.id())
  voted = bool(vote_db and {city.key for city in cities} & set(vote_db.cities))
  return {**left, 'voted': voted}


def typed_time(text):
  try:
    return datetime.datetime.strptime(text or '', '%Y-%m-%dT%H:%M')
  except ValueError:
    return None


def tally(me):
  """The vote as it stands, for the page and its live part."""
  cities = on_ballot()
  voters = [
    db
    for db in model.User.query(model.User.founder == True)  # noqa: E712
    if can_vote(db) and not (db.username or '').startswith('_')
  ]
  voters.sort(key=lambda db: (db.nickname or db.name).lower())
  vote_dbs = ndb.get_multi([ndb.Key(model.SummitVote, db.key.id()) for db in voters])
  keys = [city.key for city in cities]
  picked = {
    db.key: [key for key in keys if vote_db and key in vote_db.cities]
    for db, vote_db in zip(voters, vote_dbs)
  }
  counts = {key: sum(key in votes for votes in picked.values()) for key in keys}
  first = summit_cities.leaders(counts)
  days_left = (LAST_DAY - slam_store.today()).days
  closed = days_left < 0 and len(first) == 1
  hand = first_hand()
  # With no day yet the flights are for some months from now.
  some_day = slam_store.today() + datetime.timedelta(days=NO_DAY)
  day = hand['local'].date() if hand else summit_cities.long_weekend(some_day)[0]
  homes = {countries.clean(db.country) for db in voters}
  # Only for whoever may know of the summits.
  summit_dbs = all_summits() if can_read(me) else []
  waiting = [db for db in voters if not picked[db.key]]
  state = (
    [str(day) if hand else '', str(days_left)]
    + keys
    + sorted('%s:%s' % (db.key.id(), ','.join(picked[db.key])) for db in voters)
  )
  return {
    'step': hashlib.sha256('|'.join(state).encode()).hexdigest()[:12],
    'rows': [
      {
        'city': city,
        'casino': summit_cities.CASINOS.get(city.key),
        'trips': [
          (summit_cities.HOMES[home], home, km, summit_cities.flights(home, city, day))
          for home, km in summit_cities.trips(city, homes)
        ],
        'been': summit_cities.been(city, summit_dbs),
        'people': [db for db in voters if city.key in picked[db.key]],
        'mine': city.key in picked.get(me.key, []),
        'first': city.key in first,
      }
      for city in cities
    ],
    'chart': summits.chart(cities, [city.name for city in cities]),
    'counts': counts,
    'first': summit_cities.known(first),
    'waiting': waiting,
    'voters': len(voters),
    'homes': homes,
    'last_day': LAST_DAY,
    'days_left': days_left,
    'closed': closed,
  }


@app.route('/summits/vote/')
@founders_only
def summit_vote():
  me = auth.current_user_db()
  vote = tally(me)
  taken = {row['city'].key for row in vote['rows']}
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
  # So does ?at=2027-01-31T19:00 with the day.
  at = typed_time(flask.request.args.get('at'))
  return flask.render_template(
    'summit_vote.html',
    html_class='summits-page',
    title='Next summit',
    vote=vote,
    casinos=summit_cities.CASINOS,
    others=summit_cities.middle_first(others, vote['homes']),
    suggested=[city.key for city in others if city.key in asked],
    suggested_at=at,
    form=SummitTapForm(),
    sees_all=can_read(me),
  )


@app.route('/summits/vote/live/')
@founders_only
def summit_vote_live():
  """204 while nothing changed since `step`."""
  vote = tally(auth.current_user_db())
  if flask.request.args.get('step') == vote['step']:
    return '', 204
  return flask.render_template('bit/summit_vote_live.html', vote=vote, form=SummitTapForm())


def tapped():
  if not SummitTapForm().validate_on_submit():
    flask.abort(400)
  return summit_cities.known(flask.request.form.getlist('city'))


@ndb.transactional()
def change_ballot(add=(), remove=()):
  """Two may tap at the same moment."""
  ballot_db = model.SummitBallot.get_or_insert(BALLOT)
  cities = [key for key in ballot_db.cities if key not in remove]
  ballot_db.cities = cities + [key for key in add if key not in cities]
  ballot_db.put()


@ndb.transactional()
def change_day(at):
  ballot_db = model.SummitBallot.get_or_insert(BALLOT)
  ballot_db.first_hand_at = at
  ballot_db.put()


@ndb.transactional()
def change_vote(user_id, key, back):
  vote_db = model.SummitVote.get_by_id(user_id) or model.SummitVote(id=user_id)
  others = [city for city in vote_db.cities if city != key]
  vote_db.cities = others if back else others + [key]
  vote_db.put()


@app.route('/summits/vote/', methods=['POST'])
@founders_only
def summit_vote_cast():
  cities = tapped()
  if len(cities) != 1:
    flask.abort(400)
  me = auth.current_user_db()
  key = cities[0].key
  if tally(me)['closed']:
    return flask.redirect(flask.url_for('summit_vote'))
  # Somebody took it off the ballot meanwhile: the page shows that.
  if key in [city.key for city in on_ballot()]:
    # The button says what it does, so a tap that arrives twice does it once.
    change_vote(me.key.id(), key, back=bool(flask.request.form.get('back')))
  return flask.redirect(flask.url_for('summit_vote'))


@app.route('/summits/vote/cities/', methods=['POST'])
@founders_only
def summit_vote_add():
  cities = tapped()
  if not tally(auth.current_user_db())['closed']:
    change_ballot(add=[city.key for city in cities])
  return flask.redirect(flask.url_for('summit_vote'))


@app.route('/summits/vote/cities/remove/', methods=['POST'])
@founders_only
def summit_vote_remove():
  counts = tally(auth.current_user_db())['counts']
  change_ballot(remove=[city.key for city in tapped() if not counts.get(city.key)])
  return flask.redirect(flask.url_for('summit_vote'))


@app.route('/summits/vote/day/', methods=['POST'])
@founders_only
def summit_vote_day():
  """Left empty, the day is open again."""
  tapped()
  text = flask.request.form.get('at')
  at = typed_time(text)
  if text and not at:
    flask.abort(400)
  change_day(slam_store.to_utc(at))
  return flask.redirect(flask.url_for('summit_vote'))


app.jinja_env.globals['votes_for_summit'] = can_vote
app.jinja_env.globals['first_hand'] = first_hand
app.jinja_env.globals['last_vote'] = last_vote
