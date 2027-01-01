"""The vote for the days of a summit whose place is already known, on its own page.

Whoever writes it (control/summit.py) picks a month in the place of its days, and the long
weekends of that month are what there is to choose from. Everybody who can open its page votes
for as many as they like: a tap votes, another one takes it back. Everyone sees who said what,
and the open phones follow along, as at the vote for the next one (summit_vote.py).

The votes only advise, and they don't close by themselves. Whoever writes it makes one of the
weekends final: then it has its days, and whoever could on them comes. Whoever had voted for
others only hasn't said, so they are asked like anybody else. It can be opened again for as long
as it is ahead of us, with all the votes as they were."""

import hashlib

import flask
from google.appengine.ext import ndb

import auth
from i18n import gettext as _
import model
import slam_store
import summit_cities
import summit_crew
import summits
import util

from main import app
from .summit import SummitTapForm
from .summit import get_summit
from .summit import may_fix
from .summit import on_days
from .summit import people
from .summit import readers_only
from .summit import word_first
from .summit import writers_only


def voters_of(summit_db):
  """{the Thursday: whoever can}, by name."""
  could = summits.could(summit_db)
  keys = {ndb.Key(model.User, user_id) for user_ids in could.values() for user_id in user_ids}
  found = {db.key.id(): db for db in people(ndb.get_multi(keys)) if db.active}
  return {
    day: sorted(
      (found[user_id] for user_id in user_ids if user_id in found),
      key=lambda db: (db.nickname or db.name).lower(),
    )
    for day, user_ids in could.items()
  }


@app.template_global('summit_days')
def tally(summit_db):
  """The vote as it stands, None for one that has its days."""
  if not summits.is_open(summit_db):
    return None
  me, voters = auth.current_user_db(), voters_of(summit_db)
  most = max(map(len, voters.values()))
  state = [(str(day), [db.key.id() for db in dbs]) for day, dbs in voters.items()]
  return {
    'ref': summit_db.key.id(),
    'step': hashlib.sha256(repr(state).encode()).hexdigest()[:12],
    'voted': len({db.key for dbs in voters.values() for db in dbs}),
    'most': most,
    'can_fix': may_fix(me, summit_db),
    'rows': [
      {
        'key': str(day),
        'start': day,
        'end': summit_cities.long_weekend(day)[1],
        'people': dbs,
        'mine': me in dbs,
        'first': bool(dbs) and len(dbs) == most,
      }
      for day, dbs in voters.items()
    ],
  }


def tapped_day(summit_db):
  """One of its weekends. 400 for anything else."""
  if not SummitTapForm().validate_on_submit():
    flask.abort(400)
  key = flask.request.form.get('weekend')
  if key not in summit_db.weekends:
    flask.abort(400)
  return key


def back_to(ref):
  return flask.redirect(flask.url_for('summit_view', ref=ref) + '#days')


@app.route('/summits/<ref>/days/live/')
@readers_only
@word_first
def summit_days_live(ref):
  """204 while nothing changed since `step`."""
  days = tally(get_summit(ref))
  if not days or flask.request.args.get('step') == days['step']:
    return '', 204
  return flask.render_template('bit/summit_days.html', days=days, form=SummitTapForm())


@ndb.transactional()
def change_vote(summit_key, user_id, day, back):
  """The button says what it does, so a tap that arrives twice does it once."""
  summit_db = summit_key.get()
  if not summits.is_open(summit_db):
    return
  said = summits.said(day, user_id)
  could = [one for one in summit_db.could if one != said]
  summit_db.could = could if back else [*could, said]
  summit_db.put()


@app.route('/summits/<ref>/days/', methods=['POST'])
@readers_only
@word_first
def summit_days_vote(ref):
  summit_db = get_summit(ref)
  day = tapped_day(summit_db)
  user_id = auth.current_user_key().id()
  change_vote(summit_db.key, user_id, day, bool(flask.request.form.get('back')))
  return back_to(ref)


@ndb.transactional()
def decide(summit_key, day, could, others):
  """It has its days, and whoever could on them comes. others: whoever voted, but not for these.
  Returns whether this tap did it."""
  summit_db = summit_key.get()
  if not summits.is_open(summit_db):
    return False
  on_days(summit_db, day)
  stay = [key for key in summit_db.user_keys if key not in (*could, *others)]
  summit_db.user_keys = stay + could
  summit_db.out_keys = [key for key in summit_db.out_keys if key not in could]
  summit_db.put()
  return True


@app.route('/summits/<ref>/days/final/', methods=['POST'])
@writers_only
def summit_days_final(ref):
  summit_db = get_summit(ref)
  key = tapped_day(summit_db)
  voters = {str(day): dbs for day, dbs in voters_of(summit_db).items()}
  could = voters[key]
  others = {db.key: db for dbs in voters.values() for db in dbs if db not in could}
  if summit_db.apart:
    others = {}  # only who is in it can open it, so nobody leaves it
  for user_db in others.values():
    # They don't lose the summits because of their days.
    if not user_db.summits and summit_crew.may_read(user_db):
      user_db.summits = summit_crew.IN
      user_db.put()
  day = next(one for one in summits.could(summit_db) if str(one) == key)
  if decide(summit_db.key, day, [db.key for db in could], list(others)):
    undo = flask.url_for('summit_days_open', ref=ref)
    util.flash_undo(_('Οι μέρες είναι οριστικές.'), _('Αναίρεση'), undo)
  return flask.redirect(flask.url_for('summit_view', ref=ref))


@ndb.transactional()
def reopen(summit_key):
  summit_db = summit_key.get()
  if summit_db.weekends and summit_db.starts:
    summits.to_vote(summit_db, summit_db.weekends)
    summit_db.put()


@app.route('/summits/<ref>/days/open/', methods=['POST'])
@writers_only
def summit_days_open(ref):
  """They vote again. Whoever comes by now still does."""
  if not SummitTapForm().validate_on_submit():
    flask.abort(400)
  summit_db = get_summit(ref)
  if summits.is_ahead(summit_db, slam_store.today()):
    reopen(summit_db.key)
  return back_to(ref)
