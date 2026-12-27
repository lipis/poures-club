"""Where to next: /summits/vote/, where the founders decide on the next summit
(Lipis, 2026-12-26). For everybody else, admins too, the page doesn't exist.

The founders put cities on the ballot (summit_cities.py) and each votes for as
many as they like: a tap votes for a city, another one takes it back. Everyone
sees who voted for what, and the open phones follow along (site/summits.ts asks
/summits/vote/live/ every few seconds). A city leaves the ballot only while
nobody has voted for it. Those to add start with the most in the middle for the
countries the founders live in, and leave out wherever there was a summit and
wherever we know of no casino.

The dates have a vote of their own, for the long weekends of April and May. The
first hand is dealt on the Thursday of the one ahead, and the page counts down to
it. The founders' header counts down to the end of the vote, brighter until they
have voted for both, and after that to the first hand.

Each vote closes after LAST_DAY, unless it is a tie: then it goes on until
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
WEEKENDS = summit_cities.weekends(LAST_DAY)  # their Thursdays
FIRST_HAND = datetime.time(19)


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


def all_votes():
  """[(founder, their vote or None)], by name."""
  voters = [
    db
    for db in model.User.query(model.User.founder == True)  # noqa: E712
    if can_vote(db) and not (db.username or '').startswith('_')
  ]
  voters.sort(key=lambda db: (db.nickname or db.name).lower())
  keys = [ndb.Key(model.SummitVote, db.key.id()) for db in voters]
  return list(zip(voters, ndb.get_multi(keys)))


def count_up(votes, keys, field):
  """One of the two votes, for the cities or for the weekends."""
  people = {
    key: [db for db, vote_db in votes if vote_db and key in getattr(vote_db, field)] for key in keys
  }
  voted = {db.key for dbs in people.values() for db in dbs}
  first = summit_cities.leaders({key: len(dbs) for key, dbs in people.items()})
  return {
    'people': people,
    'first': first,
    'waiting': [db for db, _ in votes if db.key not in voted],
    'closed': days_left() < 0 and len(first) == 1,
  }


def days_left():
  return (LAST_DAY - slam_store.today()).days


def count_weekends(votes):
  return count_up(votes, [str(day) for day in WEEKENDS], 'weekends')


def deal(weekend):
  """How far the first hand is (slam_store.until), on a weekend's Thursday."""
  day = datetime.date.fromisoformat(weekend)
  return slam_store.until(slam_store.to_utc(datetime.datetime.combine(day, FIRST_HAND)))


def first_hand():
  """How far the first hand of the coming summit is, for the founders' header:
  once one weekend is ahead."""
  if not can_vote(auth.current_user_db()):
    return None
  first = count_weekends(all_votes())['first']
  return deal(first[0]) if len(first) == 1 else None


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
  voted = bool(
    vote_db
    and {city.key for city in cities} & set(vote_db.cities)
    and {str(day) for day in WEEKENDS} & set(vote_db.weekends)
  )
  return {**left, 'voted': voted}


def tally(me):
  """The vote as it stands, for the page and its live part."""
  cities = on_ballot()
  votes = all_votes()
  voters = [db for db, _ in votes]
  by_city = count_up(votes, [city.key for city in cities], 'cities')
  by_weekend = count_weekends(votes)
  first = by_city['first']
  # The flights are for the weekend ahead; in a tie, for the sooner one.
  day = datetime.date.fromisoformat((by_weekend['first'] or list(by_weekend['people']))[0])
  homes = {countries.clean(db.country) for db in voters}
  # Only for whoever may know of the summits.
  summit_dbs = all_summits() if can_read(me) else []
  state = [str(days_left())] + [
    '%s:%s' % (key, ','.join(str(db.key.id()) for db in people))
    for vote in (by_city, by_weekend)
    for key, people in vote['people'].items()
  ]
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
        'people': by_city['people'][city.key],
        'mine': me in by_city['people'][city.key],
        'first': city.key in first,
      }
      for city in cities
    ],
    'chart': summits.chart(cities, [city.name for city in cities]),
    'counts': {key: len(people) for key, people in by_city['people'].items()},
    'first': summit_cities.known(first),
    'waiting': by_city['waiting'],
    'weekends': [
      {
        'key': key,
        'start': datetime.date.fromisoformat(key),
        'end': summit_cities.long_weekend(datetime.date.fromisoformat(key))[1],
        'people': people,
        'mine': me in people,
        'first': key in by_weekend['first'],
      }
      for key, people in by_weekend['people'].items()
    ],
    'dates': by_weekend,
    'voters': len(voters),
    'homes': homes,
    'last_day': LAST_DAY,
    'days_left': days_left(),
    'closed': by_city['closed'],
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
  return flask.render_template(
    'summit_vote.html',
    html_class='summits-page',
    title='Next summit',
    og_image=flask.url_for('og_vote'),
    vote=vote,
    casinos=summit_cities.CASINOS,
    others=summit_cities.middle_first(others, vote['homes']),
    suggested=[city.key for city in others if city.key in asked],
    hand=first_hand(),
    form=SummitTapForm(),
    sees_all=can_read(me),
  )


@app.route('/summits/vote/live/')
@founders_only
def summit_vote_live():
  return live_part('bit/summit_vote_live.html')


@app.route('/summits/vote/live/dates/')
@founders_only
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


@ndb.transactional()
def change_ballot(add=(), remove=()):
  """Two may tap at the same moment."""
  ballot_db = model.SummitBallot.get_or_insert(BALLOT)
  cities = [key for key in ballot_db.cities if key not in remove]
  ballot_db.cities = cities + [key for key in add if key not in cities]
  ballot_db.put()


@ndb.transactional()
def change_vote(user_id, field, key, back):
  """The button says what it does, so a tap that arrives twice does it once."""
  vote_db = model.SummitVote.get_by_id(user_id) or model.SummitVote(id=user_id)
  others = [other for other in getattr(vote_db, field) if other != key]
  setattr(vote_db, field, others if back else others + [key])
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
    change_vote(me.key.id(), 'cities', key, back=bool(flask.request.form.get('back')))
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


@app.route('/summits/vote/weekend/', methods=['POST'])
@founders_only
def summit_vote_weekend():
  tapped()
  key = flask.request.form.get('weekend')
  if key not in [str(day) for day in WEEKENDS]:
    flask.abort(400)
  me = auth.current_user_db()
  if not count_weekends(all_votes())['closed']:
    change_vote(me.key.id(), 'weekends', key, back=bool(flask.request.form.get('back')))
  return flask.redirect(flask.url_for('summit_vote') + '#dates')


app.jinja_env.globals['votes_for_summit'] = can_vote
app.jinja_env.globals['first_hand'] = first_hand
app.jinja_env.globals['last_vote'] = last_vote
