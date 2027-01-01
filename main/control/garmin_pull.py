"""The pull from Garmin for the pages that have every run of somebody: /42195/ (my_runs.py)
and the one of road.py. Nobody carries a file to them (Lipis, 2026-12-30). And for the river of
everybody's last twelve months (flow.py).

1. The one who made them opens /clubs/garmin/pull.json, signed in. It says whose runs to get
   and since when, and whose months. It has a pass: for a quarter of an hour it opens the door
   below to whoever shows it.
2. With that in its hands bin/garmin_pages.js reads what is public in a tab of Garmin Connect
   and brings it straight here. It never goes through the repository, as that is public too
   and a route starts at somebody's door (doors.py).
3. From the first of those days on the page has what Garmin has now: what is new comes in,
   what was corrected there changes, and what was deleted or hidden there goes. Whatever is
   from before stays as it is (my_runs.mix()).

A pull with nothing in it changes nothing: more likely somebody closed their profile than
sat down for a month. The words and the photos of the page of road.py are in a whole file, and
that one has a door of its own (control/page_files.py).

Of the months there is only the last pull: Garmin has all thirteen of them every time.
"""

import collections
from datetime import date
from datetime import timedelta
import functools
import json

import flask
import itsdangerous

import flow_store
import model
import my_runs
import road
import util
import watches

from main import app
from .history import viewer
from .my_runs import saved as saved_runs
from .my_runs import take_in as take_runs
from .road import saved as saved_road
from .road import take_in as take_road

GARMIN = 'https://connect.garmin.com'  # the only other site that may read the answer
SALT = 'garmin-pull'
OPEN = 15 * 60  # seconds that a pass lasts
AGAIN = timedelta(days=30)  # before the last pull: they may have changed there since
MOST_BYTES = 16 * 1024 * 1024  # of a file

# Whose it is, {what is on it: its type on Garmin}, saved(member_db) for all of it and
# take_in(member_db, file) for more: ({the ids of what it had}, {of what it has now}).
Page = collections.namedtuple('Page', 'username sports saved take_in')
PAGES = {
  'runs': Page(my_runs.OWNER, {'runs': 1}, saved_runs, take_runs),
  'road': Page(road.RIDER, {'runs': 1, 'rides': 2}, lambda _: saved_road(), take_road),
}


def _signer():
  return itsdangerous.URLSafeTimedSerializer(flask.current_app.secret_key, salt=SALT)


def has_pass():
  """Whether somebody who may add to the pages made the pass of this request, just now."""
  try:
    maker_id = _signer().loads(flask.request.form.get('pass', ''), max_age=OPEN)
  except itsdangerous.BadData:
    return False
  return my_runs.is_owner(model.User.get_by_id(maker_id))


def member_of(key):
  """Whose page it is, while their runs come from Garmin (watches.py), or None."""
  member_db = model.User.known(PAGES[key].username)
  if member_db and member_db.active and member_db.garmin and member_db.watch == watches.GARMIN:
    return member_db
  return None


def since(data):
  """The first day that a pull has to look at, '' for everything."""
  return (date.fromisoformat(data['until']) - AGAIN).isoformat() if data else ''


@app.route('/clubs/garmin/pull.json')
def garmin_pull_pass():
  if not my_runs.is_owner(viewer()):
    flask.abort(404)
  pages = []
  for key, page in PAGES.items():
    member_db = member_of(key)
    if member_db:
      day = since(page.saved(member_db))
      pages.append({'page': key, 'id': member_db.garmin, 'since': day, 'sports': page.sports})
  response = flask.jsonify(
    {
      'pass': _signer().dumps(viewer().key.id()),
      'to': util.site_root() + flask.url_for('garmin_pull_in'),
      'pages': pages,
      flow_store.PAGE: flow_store.garmin_ids(),
    }
  )
  response.headers['Cache-Control'] = 'private, no-store'
  return response


def read_file():
  upload = flask.request.files.get('file')
  raw = upload.read(MOST_BYTES + 1) if upload else b''
  if not raw or len(raw) > MOST_BYTES:
    raise ValueError('No file, or too big')
  return json.loads(raw)


def runs_in(page, member_db, file):
  """Puts the runs of a file on the page of somebody: (what it had, what it has now)."""
  if not isinstance(file, dict) or 'since' not in file:
    raise ValueError('Not a pull')
  if file['since']:
    date.fromisoformat(file['since'])
  if not any(file.get(sport) for sport in page.sports):
    return set(), set()
  return page.take_in(member_db, file)


def door_of(key):
  """What takes in a file for this page, or None if there is no such page."""
  if key == flow_store.PAGE:
    return flow_store.save
  member_db = member_of(key) if key in PAGES else None
  return functools.partial(runs_in, PAGES[key], member_db) if member_db else None


@app.route('/clubs/garmin/pull/', methods=['POST'])
def garmin_pull_in():
  take_in = door_of(flask.request.form.get('page')) if has_pass() else None
  if not take_in:
    told, status = {'error': 'No such page, or a pass that is over.'}, 403
  else:
    try:
      old, now = take_in(read_file())
      told, status = {'new': len(now - old), 'gone': len(old - now)}, 200
    except (TypeError, ValueError) as error:
      told, status = {'error': str(error)}, 400
  response = flask.jsonify(told)
  response.headers['Access-Control-Allow-Origin'] = GARMIN
  return response, status
