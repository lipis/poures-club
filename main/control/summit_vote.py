"""Where to next: /summits/vote/, where the founders decide on the next summit
(Lipis, 2026-12-26). For everybody else, admins too, the page doesn't exist.

The founders put cities on the ballot (summit_cities.py) and each has one vote:
a tap gives it, a tap on another city moves it, a tap on the same one takes it
back. Everyone sees who voted for what, and the open phones follow along
(site/summits.ts asks /summits/vote/live/ every few seconds). A city leaves the
ballot only while nobody has voted for it."""

import functools
import hashlib

import flask
from google.appengine.ext import ndb

import auth
import model
import summit_cities
import summits

from main import app

from .summit import SummitTapForm
from .summit import can_read

BALLOT = 'next'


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
  picked = {
    db.key: vote_db.city
    for db, vote_db in zip(voters, vote_dbs)
    if vote_db and any(city.key == vote_db.city for city in cities)
  }
  counts = {city.key: list(picked.values()).count(city.key) for city in cities}
  first = summit_cities.leaders(counts)
  waiting = [db for db in voters if db.key not in picked]
  state = [city.key for city in cities] + sorted(
    '%s:%s' % (db.key.id(), picked.get(db.key, '')) for db in voters
  )
  return {
    'step': hashlib.sha256('|'.join(state).encode()).hexdigest()[:12],
    'rows': [
      {
        'city': city,
        'distance': summit_cities.distance(city),
        'people': [db for db in voters if picked.get(db.key) == city.key],
        'mine': picked.get(me.key) == city.key,
        'first': city.key in first,
      }
      for city in cities
    ],
    'chart': summits.chart(cities, [city.name for city in cities]),
    'counts': counts,
    'first': summit_cities.known(first),
    'waiting': waiting,
    'voters': len(voters),
  }


@app.route('/summits/vote/')
@founders_only
def summit_vote():
  me = auth.current_user_db()
  vote = tally(me)
  taken = {row['city'].key for row in vote['rows']}
  # ?cities=a,b ticks them for the first ballot, so a link can suggest them.
  suggested = flask.request.args.get('cities', '').split(',') if not taken else []
  return flask.render_template(
    'summit_vote.html',
    html_class='summits-page',
    title='Next summit',
    vote=vote,
    others=[city for city in summit_cities.CITIES if city.key not in taken],
    suggested=suggested,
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


@app.route('/summits/vote/', methods=['POST'])
@founders_only
def summit_vote_cast():
  cities = tapped()
  if len(cities) != 1:
    flask.abort(400)
  me = auth.current_user_db()
  key = cities[0].key
  # Somebody took it off the ballot meanwhile: the page shows that.
  if key in [city.key for city in on_ballot()]:
    # The button says what it does, so a tap that arrives twice does it once.
    if flask.request.form.get('back'):
      vote_db = model.SummitVote.get_by_id(me.key.id())
      if vote_db and vote_db.city == key:
        vote_db.key.delete()
    else:
      model.SummitVote(id=me.key.id(), city=key).put()
  return flask.redirect(flask.url_for('summit_vote'))


@app.route('/summits/vote/cities/', methods=['POST'])
@founders_only
def summit_vote_add():
  change_ballot(add=[city.key for city in tapped()])
  return flask.redirect(flask.url_for('summit_vote'))


@app.route('/summits/vote/cities/remove/', methods=['POST'])
@founders_only
def summit_vote_remove():
  counts = tally(auth.current_user_db())['counts']
  change_ballot(remove=[city.key for city in tapped() if not counts.get(city.key)])
  return flask.redirect(flask.url_for('summit_vote'))


app.jinja_env.globals['votes_for_summit'] = can_vote
