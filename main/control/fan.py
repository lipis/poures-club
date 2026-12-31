"""The pages of the Poures Fan Club (fans.py): /fans/ with a gate for each of its sections, the tap
that leads through one of them, and the last thing that happened behind it, for the set in the
header (tv_header.py) and for the phones (tv_bells.py)."""

from datetime import date
from datetime import timedelta

import flask
import flask_wtf
from google.appengine.api import memcache
from google.appengine.ext import ndb

import audience
import clubs
import fans
import i18n
from i18n import gettext as _
import live_store
import match_cache
import model
from once import asking_once
import slam_store
import util

from . import club_home
from . import live
from .family import family_guest
from .history import garmin_members
from .watch import rankings

from main import app

SEATS = 14  # of the stand on the page: the last ones that came
BENCH = 7  # and of the small one, on the page of somebody's idol
CHANT = 3  # times that they shout a name, once they are as many
LATELY = 5  # matches back, for one that is really over
SETS = 3  # columns that the set in the header has room for
KEPT = 900  # seconds that the records are in memcache
FRESH = timedelta(days=14)  # a record that a phone still rings for

# Of the records that somebody sets in one go, the one that says the most. With each is how the set
# in the header says it when its name is too long: in a word, or with a picture.
FAR, UP, TOP = 'bi-signpost-2-fill', 'bi-graph-up-arrow', 'bi-triangle-fill'
BOARDS = {
  clubs.MARATHON: {
    'marathon': '42K',
    'half': '21K',
    '10k': '10K',
    '5k': '5K',
    'farthest': FAR,
    'mile': '1 MI',
    '1k': '1K',
  },
  clubs.CYCLING: {'40k': '40K', 'climb': UP, 'farthest': FAR},
  clubs.TRAILS: {'climb': UP, 'top': TOP, 'hike': FAR, 'run': FAR},
}


class GateForm(flask_wtf.FlaskForm):
  """Only the CSRF token. The homepage of whoever only looks stays open for days."""

  class Meta:
    csrf_time_limit = 7 * 24 * 60 * 60  # seconds


###############################################################################
# The page
###############################################################################
@app.route('/fans/')
@asking_once()
def fan_club():
  user_db = live.me_db()
  fan_db, ones = fans.find(user_db), fans.everybody()
  days = fans.days_of(fan_db) if fan_db else {}
  return flask.render_template(
    'fans.html',
    html_class='fans-page',
    title='Poures Fan Club',
    og_image=flask.url_for('og_fans'),
    description=_(
      'Η κερκίδα των Πουρέδων: μία θύρα για το τένις και μία για το τρέξιμο, το ποδήλατο και το βουνό.'
    ),
    gates=[gate_of(section, user_db, fan_db, ones) for section in fans.SECTIONS],
    fan_db=fan_db,
    mine=fans.sections_of(user_db, fan_db),
    days={key: date.fromisoformat(day) for key, day in days.items() if day},
    idol_db=fans.idol_of(user_db, fan_db),
    idols=idols_for(fans.sections_of(user_db, fan_db)),
    me_db=user_db,
    # Who they are is for the members, as in the stand of a match (live.stand()).
    is_known=live_store.is_member(user_db),
  )


def seated(ones, fan_db):
  """In the order that they sit: whoever is looking, and then the last ones that came."""
  me = [one for one in ones if fan_db and one.fan.key == fan_db.key]
  return me + [one for one in reversed(ones) if one not in me]


def idols_for(mine):
  """[(section, those that they can pick)]: whoever plays as they are on the ranking, and the rest
  by name. Nobody is in it twice."""
  order = lambda db: (db.place is None, db.place or 0, (db.nickname or db.name).lower())
  left, found = sorted(model.User.members(), key=order) if mine else [], []
  for section in mine:
    theirs = [db for db in left if fans.is_inside(db, section)]
    left = [db for db in left if db not in theirs]
    found.append((section, theirs))
  return found


def gate_of(section, user_db, fan_db, ones):
  """A gate, as whoever is looking finds it. clubs: the ones that it looks at."""
  there = fans.in_stand(section, ones)
  return {
    'section': section,
    'is_in': section in fans.sections_of(user_db, fan_db),
    'is_inside': fans.is_inside(user_db, section),
    'count': len(there),
    'stand': seated(there, fan_db)[:SEATS],
    'all': there,
    'clubs': [
      (club_home.url_of(key), icon, name) for key, icon, name in clubs.CLUBS if key in section.clubs
    ],
  }


@app.route('/fans/<key>/', methods=['GET', 'POST'])
def fan_gate(key):
  """In with one tap, or out (off), and back to the page that they were on. idol: the username of
  whoever they came for, one of those behind this gate, or '' for nobody any more."""
  section, home = fans.section_of(key), flask.url_for('fan_club')
  if not section:
    flask.abort(404)
  if flask.request.method == 'GET':
    return flask.redirect('%s#%s' % (home, key))
  if not GateForm().validate_on_submit():
    flask.abort(400)
  user_db, form = live.me_db(), flask.request.form
  response = flask.redirect(util.is_trusted_url(form.get('next')) or home)
  idol_db = model.User.get_by('username', form['idol']) if form.get('idol') else None
  if form.get('idol') and not fans.is_inside(idol_db, section):
    flask.abort(404)
  # What opens a page by itself is no fan.
  if audience.is_robot() or fans.is_inside(user_db, section):
    return response
  if form.get('off'):
    fan_db = fans.leave(user_db, section)
  elif 'idol' in form and not idol_db:
    fan_db = fans.unpick(user_db)
  else:
    fan_db = fans.join(user_db, section, idol_db)
  if fan_db:
    fans.remember(response, fan_db)
  return response


fan_gate.takes_outsiders = True  # see auth.outsiders_only_watch()


def bench_of(idol_db):
  """For the page of whoever somebody can be a fan of (bit/fan_idol.html): those that came for them,
  and the gate that leads there. None when there is nobody yet and whoever is looking can't be the
  first one, and for whoever is only in the family."""
  user_db = live.me_db()
  theirs = [one for one in fans.SECTIONS if fans.is_inside(idol_db, one)]
  if not theirs or (not user_db and family_guest()):
    return None
  fan_db, ones = fans.find(user_db), fans.who_came_for(idol_db)
  ways = [one for one in theirs if not fans.is_inside(user_db, one)]
  if not ones and not ways:
    return None
  mine, seats = fans.sections_of(user_db, fan_db), seated(ones, fan_db)
  return {
    # Through the gate that they are behind already, if there is one.
    'section': next((one for one in ways if one in mine), (ways or theirs)[0]),
    'can': bool(ways),
    'is_mine': bool(seats and fan_db and seats[0].fan.key == fan_db.key),
    'fan_db': fan_db,
    'count': len(ones),
    'seats': seats[:BENCH],
    'chant': ' '.join(['%s!' % (idol_db.nickname or idol_db.name)] * min(len(ones), CHANT)),
    'is_known': live_store.is_member(user_db),
  }


def ways_in(*keys):
  """For the strip on the pages of these sections (bit/fan_strip.html): [(the section, whether
  whoever is looking is in)]. Not the ones that they are on the other side of, and none at all for
  whoever is only in the family."""
  user_db = live.me_db()
  if not user_db and family_guest():
    return []
  mine = fans.sections_of(user_db, fans.find(user_db))
  ways = [fans.section_of(key) for key in keys]
  return [(one, one in mine) for one in ways if not fans.is_inside(user_db, one)]


def my_label():
  user_db = live.me_db()
  return fans.label(user_db, fans.find(user_db))


def label_of(user_db):
  """What somebody is a fan of, for their page: '' for nothing."""
  return fans.label(user_db, fans.of_account(user_db))


def is_fan(key):
  """Whether whoever is looking is a fan of this section."""
  return bool(fans.in_section(live.me_db(), key))


app.jinja_env.globals.update(
  fan_bench=bench_of,
  fan_form=GateForm,
  fan_label=label_of,
  fan_ways=ways_in,
  is_fan=is_fan,
  my_fan_label=my_label,
)


###############################################################################
# What is new
###############################################################################
def latest(user_db):
  """The last thing that happened for the fan who is looking, or None. Nothing in here but text
  and numbers, so that the header can tell when it has changed (tv_header.on_it())."""
  mine = fans.sections_of(user_db, fans.find(user_db))
  found = [LATEST[section.key]() for section in mine]
  return max(filter(None, found), key=lambda one: one['day'], default=None)


def last_result():
  """The last match, with the games of its sets if somebody kept its score live."""
  kept = match_cache.cached('fans:result', _last_result)
  keys = [ndb.Key(model.User, side['id']) for side in kept['sides']] if kept else []
  player_dbs = ndb.get_multi(keys)
  if not player_dbs or not all(player_dbs):
    return None
  sides = [
    {**side, 'name': db.nickname, 'face': db.avatar_url_size(64)}
    for side, db in zip(kept['sides'], player_dbs)
  ]
  url = flask.url_for('match_view', match_id=kept['id'])
  return {**kept, 'sides': sides, 'url': url, 'section': fans.TENNIS}


def _last_result():
  for match_db in reversed(match_cache.matches()[-LATELY:]):
    if not match_db.is_on:
      break
  else:
    return None
  sets = [(match_db.player1_sets, match_db.player2_sets)]
  live_db = live_store.live_of(match_db)
  columns = live.columns(live_store.score_of(live_db)) if live_db else []
  if columns and len(columns) <= SETS:
    is_first = live_db.player_keys[0] == match_db.player1_key
    sets = [
      tuple(numbers) if is_first else tuple(numbers)[::-1] for numbers, _small, _side in columns
    ]
  won = match_db.player1_sets - match_db.player2_sets
  return {
    'ref': 'match-%d' % match_db.key.id(),
    'live': live_db.ref if live_db else None,  # where one could watch it
    'id': match_db.key.id(),
    'day': match_db.date.isoformat(),
    'surface': match_db.surface,
    'score': ' '.join('%d–%d' % one for one in sets),
    'sides': [
      {
        'id': key.id(),
        # (the number, whether it is the bigger one of the two)
        'sets': [(one[side], one[side] > one[1 - side]) for one in sets],
        'is_lost': won * (1 - 2 * side) < 0,
      }
      for side, key in enumerate((match_db.player1_key, match_db.player2_key))
    ],
  }


def last_record():
  one = next(iter(records()), None)
  return one and {**one, 'section': fans.GARMIN, 'what': _(one['what'])}


LATEST = {fans.TENNIS: last_result, fans.GARMIN: last_record}


def new_records():
  """Those of the last days."""
  since = (slam_store.today() - FRESH).isoformat()
  return [one for one in records() if one['day'] >= since]


def lines_of(found):
  """'Dana: 10 km 47:12, 5 km 22:50', one for each of those who have set them."""
  theirs = {}
  for one in found:
    what = '%s %s' % (_(one['what']), one['shown'])
    theirs.setdefault((one['user'], one['name']), []).append(what)
  return ['%s: %s' % (name, ', '.join(what)) for (_id, name), what in theirs.items()]


def records():
  """The records of everybody in the clubs of the watches (clubs.GARMIN), the last one first. Every
  page of a fan asks for them, so they are looked up again only every few minutes."""
  key = 'fans:records:%s' % i18n.get_lang()
  found = memcache.get(key)
  if found is None:
    found = sorted(
      _records(), key=lambda one: (one['day'], -one['place'], -one['weight']), reverse=True
    )
    memcache.set(key, found, time=KEPT)
  return found


def _records():
  for club in clubs.GARMIN:
    for board in rankings(club, garmin_members(club)):
      for place, row in enumerate(board['rows'], 1):
        if row['date']:
          yield {
            'ref': '%s-%s-%d-%s' % (club, board['key'], row['member'].key.id(), row['date']),
            'club': club,
            'day': row['date'].isoformat(),
            'user': row['member'].key.id(),
            'name': row['member'].nickname or row['member'].name,
            'face': row['member'].avatar_url_size(64),
            'what': board['name'],
            'shown': ('%s %s' % (row['shown'], row['unit'])).strip(),
            'place': place,
            'short': BOARDS[club][board['key']],
            'weight': list(BOARDS[club]).index(board['key']),
            'url': '%s#%s' % (flask.url_for('club_%s' % club), board['key']),
          }
