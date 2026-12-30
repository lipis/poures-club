"""The runs and the rides of one member (road.py). A hidden page: only the list
in the admin and their own profile (own_pages.py) lead to it. Its address is a
secret, who gets in is in control/secret_page.py, and what is new on it comes from Garmin
by itself (control/garmin_pull.py)."""

import functools
import itertools
import uuid

import flask
from google.appengine.ext import ndb

import avatars
import config
import doors
import garmin_club
import greek
import i18n
import model
import my_runs
import og_image
import road
import road_jokes
import road_life
import road_own
import road_own_store
import seasons
import secret_pages
import slam_store

from i18n import gettext as _
from road_story import fans_story

from main import app
from . import page_files
from . import watch
from .history import viewer
from .my_runs import LINE
from .my_runs import LONG
from .my_runs import saved as saved_runs
from .my_runs import story_address
from .my_runs import story_answer
from .my_runs import story_lang
from .my_runs import story_link
from .og import brand
from .og import png
from .secret_page import TapForm
from .secret_page import page_title
from .secret_page import words_of

MOST_BYTES = 16 * 1024 * 1024  # of the file

# An entity holds 1 MB, so the runs, the rides and the photos are in many. They
# belong to one version of the file, and the one with all the rest of it says
# which: the page has either the old file or the new one, never some of each. A pull
# makes a new one of the runs and the rides, and the photos stay in the `album` of the
# version they came with.
REST = 'road'
PARTS = {'runs': model.RunLog, 'rides': model.RunLog, 'photos': model.RunFilmPart}
ROWS = 1000  # runs or rides in one, a few hundred bytes each
# Goes up with every change to what road.clean() makes of a file. The page then
# waits for the file again.
EDITION = 1

# The lines on the picture of the link, as on that of /42195/ but with less of each
# colour, because they are so many: the rides in oc-cyan-5, the runs, and the ones
# with a marathon in them. And the ground of the page, oc-gray-9 with some oc-teal-9.
WHEELS = (34, 184, 207), 0.06
FEET = LINE[0], 0.07
FAR = LONG[0], 0.3
FOREST = (24, 71, 60)
# Goes up when that picture changes, so that chat apps fetch the new one.
PICTURE = 3


def with_rider(f):
  """Hands over the member whose runs and rides they are. Without one there is no
  page."""

  @functools.wraps(f)
  def decorated_function(*args, **kwargs):
    rider_db = model.User.get_by('username', road.RIDER)
    if not rider_db or not rider_db.active:
      flask.abort(404)
    return f(rider_db, *args, **kwargs)

  return decorated_function


def album_of(rest):
  """The version of the file that its photos came with."""
  return rest.get('album', rest['version'])


def part_keys(rest, name):
  """Where the 'runs', 'rides' or 'photos' of a file are."""
  version = album_of(rest) if name == 'photos' else rest['version']
  return [
    ndb.Key(PARTS[name], '%s-%s-%s-%d' % (REST, version, name, number))
    for number in range(rest['parts'][name])
  ]


def saved():
  """What road.clean() found in the file, or None when there is none."""
  rest_db = model.RunLog.get_by_id(REST)
  if not rest_db or rest_db.data['edition'] != EDITION:
    return None
  if rest_db.data.get('doors') != doors.EDITION:
    rest_db = hide_again()
  data = dict(rest_db.data)
  for name in ('runs', 'rides'):
    parts = ndb.get_multi(part_keys(data, name))
    if not all(parts):  # a new one is just taking its place
      return None
    data[name] = [row for part in parts for row in part.data]
  return data


def page_file(rider_db):
  """The same with what came since from their watch, if it isn't a Garmin (watches.py), and
  with what they added themselves (road_own.py)."""
  data = watch.fresh(rider_db, saved())
  if data and data.get('more'):
    since = [ride for ride in data['rides'] if ride['id'] < 0]
    data['long'] = road.long_rides(since, data['trips']) + data['long']
  return road_own.put_together(data, road_own_store.saved()) if data else None


@ndb.transactional(xg=True)
def hide_again():
  """The file that is there goes through doors.py once more, after a change to it, unless
  a new one is just taking its place."""
  rest_db = model.RunLog.get_by_id(REST)
  rest = rest_db.data
  parts = {name: ndb.get_multi(part_keys(rest, name)) for name in ('runs', 'rides')}
  if rest.get('doors') != doors.EDITION and all(parts['runs'] + parts['rides']):
    # The rows change where they are.
    runs, rides = ([row for part in some for row in part.data] for some in parts.values())
    road.hide_doors(runs, rides, rest, config.SECRET_KEY)
    rest['doors'] = doors.EDITION
    ndb.put_multi([rest_db, *parts['runs'], *parts['rides']])
  return rest_db


def save(runs, rides, rest, jpegs=None):
  """A new file in the place of the old one, with no door on its maps (doors.py). Without
  jpegs those of the old one stay."""
  old_db = model.RunLog.get_by_id(REST)
  if old_db:  # a door keeps its circle
    rest = {'squares': old_db.data.get('squares', [])} | rest
  road.hide_doors(runs, rides, rest, config.SECRET_KEY)
  in_parts = lambda rows: list(itertools.batched(rows, ROWS, strict=False))
  parts, version = {'runs': in_parts(runs), 'rides': in_parts(rides)}, uuid.uuid4().hex
  album = version if jpegs is not None else album_of(rest)
  if jpegs is not None:
    parts['photos'] = jpegs
  rest = rest | {'edition': EDITION, 'version': version, 'album': album, 'doors': doors.EDITION}
  rest['parts'] = rest.get('parts', {}) | {name: len(some) for name, some in parts.items()}
  for name, some in parts.items():
    for key, data in zip(part_keys(rest, name), some, strict=True):
      PARTS[name](key=key, data=data).put()
  model.RunLog(id=REST, data=rest).put()
  if old_db:
    old, new = (
      {key for name in PARTS for key in part_keys(some, name)} for some in (old_db.data, rest)
    )
    ndb.delete_multi(old - new)


def take_in(rider_db, file):
  """What control/garmin_pull.py has for the page, the days since: ({the ids of what was
  there}, {of what is there now})."""
  data = saved()
  runs, rides, *rest = road.add(data, file) if data else road.clean(file)
  save(runs, rides, *rest)
  picture(rider_db, page_file(rider_db))  # ready before a chat asks for it
  before = data['runs'] + data['rides'] if data else []
  return tuple({row['id'] for row in rows} for rows in (before, runs + rides))


def picture_version(rider_db, data):
  """Changes with whatever is on the picture of the link."""
  version = data['version'] + data.get('more', '')
  return '%s-%d-%d' % (version, avatars.version(rider_db), PICTURE)


def story_version(rider_db, data):
  """The same for the story pictures, which have the address of the page on them."""
  return '%s-%s' % (picture_version(rider_db, data), words_of('road'))


def fans_version(rider_db, data):
  """The same for the one of all of it, which has a year on it, and fireworks in the
  holidays."""
  today = slam_store.today()
  party = '-party' if seasons.new_year(today) else ''
  return '%s-%d%s' % (story_version(rider_db, data), road.season(today), party)


def part_version(rider_db, data, story):
  """The same for the story of a part of the page (road_jokes.py), which may have somebody
  else on it too."""
  faces = [avatars.version(user_db) for user_db in story.who if user_db.key != rider_db.key]
  more = [story.more] if story.more else []
  return '-'.join(map(str, [story_version(rider_db, data), *more, *faces]))


def drawings(data, names):
  """The pictures of the file with those names (road_life.py), None for no name."""
  keys = part_keys(data, 'photos')
  found = ndb.get_multi([keys[data['pictures'][name]['index']] for name in names if name])
  if not all(found):  # a new file is just taking its place
    flask.abort(404)
  found = iter(found)
  return [next(found).data if name else None for name in names]


def layers(runs, rides):
  """The routes for a map of them all, the ones with a marathon on top."""
  routes = lambda rows: (piece for row in rows for piece in my_runs.pieces(row))
  is_long = lambda run: run['m'] >= my_runs.MARATHON
  return [
    (routes(rides), *WHEELS),
    (routes(run for run in runs if not is_long(run)), *FEET),
    (routes(run for run in runs if is_long(run)), *FAR),
  ]


def picture(rider_db, data):
  """The picture of a link to the page, kept like the one of /42195/: whose they
  are, all the lines and what they add up to. In Greek, like the others."""
  version = picture_version(rider_db, data)
  picture_db = model.RunPicture.get_by_id(REST)
  if picture_db and picture_db.version == version:
    return picture_db.data
  runs, rides, photo = data['runs'], data['rides'], avatars.one(rider_db)
  number = lambda value: f'{round(value):,}'.replace(',', '.')
  drawn = og_image.routes_card(
    layers(runs, rides),
    data['box'] or [0, 0, 1, 1],
    name=rider_db.name,
    big=number(road.km(runs) + road.km(rides)),
    unit='χλμ.',
    line='%s τρεξίματα, %s ποδηλατάδες' % (number(len(runs)), number(len(rides))),
    stats=[
      ('Με τα πόδια', number(road.km(runs))),
      ('Με το ποδήλατο', number(road.km(rides))),
      ('Έβερεστ', number(sum(row['up'] for row in runs + rides) / my_runs.EVEREST)),
    ],
    photo=photo,
    founder=rider_db.founder,
    ground=FOREST,
    crowded=True,
    brand=brand(),
  )
  if photo:  # else its place has initials, for this time
    model.RunPicture(id=REST, version=version, data=drawn).put()
  return drawn


def draw_story(rider_db, data, photo):
  """All the routes, and to the fans that they were only the warm-up."""
  runs, rides, number = data['runs'], data['rides'], i18n.format_number
  return fans_story(
    layers(runs, rides),
    data['box'] or [0, 0, 1, 1],
    FOREST,
    name=rider_db.name,
    line=_(
      '{runs} τρεξίματα, {rides} ποδηλατάδες', runs=number(len(runs)), rides=number(len(rides))
    ),
    title=[_('{n} χλμ.', n=number(road.km(runs) + road.km(rides))), _('ήταν το ζέσταμα')],
    ready=_('Ετοιμαστείτε για το'),
    year=road.season(slam_store.today()),
    first=road_jokes.first_name(rider_db),
    party=bool(seasons.new_year(slam_store.today())),
    photo=photo,
    brand=brand(),
    link=story_address('/' + words_of('road')),
  )


def hidden(response):
  response = flask.make_response(response)
  response.headers['X-Robots-Tag'] = 'noindex, nofollow'
  response.headers['Cache-Control'] = 'private, no-cache'
  return response


def friend_runs():
  """The runs on /42195/: (whose they are, the runs, the last day that is in), or
  (None, [], None)."""
  friend_db = model.User.get_by('username', my_runs.OWNER)
  data = friend_db and saved_runs(friend_db)
  if not data:
    return None, [], None
  return friend_db, data['runs'], my_runs.date.fromisoformat(data['until'])


def places(mountain_days, life):
  """The parts of the page for the photos of their days, as road.album() wants them: each of
  the mountains and each of the steps."""
  days = [my_runs.day_of(row['run']) for row in mountain_days]
  steps = life['steps']['rows'] if 'steps' in life else []
  return [('day-%d' % n, day, day) for n, day in enumerate(days)] + [
    ('step-%d' % n, *step['days']) for n, step in enumerate(steps) if step['days']
  ]


def page_data(rider_db, data):
  runs, rides, trips, photos = (data[key] for key in ('runs', 'rides', 'trips', 'photos'))
  until = my_runs.date.fromisoformat(data['until'])
  friend = friend_runs()
  friend_db, others = friend[:2]
  lang = i18n.get_lang()
  both, races = road.together(runs, others), road.same_races(runs, others)
  climbed = sum(run['up'] for run in runs)
  rows = sorted(runs + rides, key=lambda row: row['at'])
  by_id = {ride['id']: ride for ride in rides}
  life, stories = road_life.tell(data, slam_store.today()), {}
  for which, story in road_jokes.tell_all(data, rider_db, lambda: friend, life).items():
    version = part_version(rider_db, data, story)
    link = story_link('road_part_story', version, '%s.jpg' % which, which=which)
    box = {**link, 'id': 'story-%s' % which, 'title': story.title, 'spot': story.spots[0]}
    box['who'] = list(story.who)
    stories |= dict.fromkeys(story.spots, box)  # both ways of a journey have the same
  mountain_days = road.mountain_days(runs, data['heights'])
  for row in mountain_days:
    row['name'] = greek.shown(row['name'], lang)
  of_shop = [n for n, one in enumerate(photos) if 'shop' in life and road_own.is_of_shop(one)]
  of_parts, album = road.album(photos, of_shop, trips, rows, places(mountain_days, life))
  of_parts['shop'] = [(index, None) for index in of_shop]
  for n, row in enumerate(mountain_days):
    row['photos'] = of_parts.get('day-%d' % n, [])
  for row in both + races:
    row['photo'] = road.photo_of(album, row['run'])
  shown = {row['photo'] for row in both + races}
  told = [road.tell_trip(trip, rides, lang) for trip in trips]
  for trip, one in zip(trips, told, strict=True):
    after = road.day_after(trip, trips, rides)
    one['after'] = after and dict(after, name=greek.shown(after['name'], lang))
  long = [(by_id[ride_id], route) for ride_id, route in data['long']]
  return {
    'share': story_link('road_story', fans_version(rider_db, data), '1.jpg'),
    'stories': stories,  # by the id of the part of the page that they are about
    'version': album_of(data),  # in the addresses of the photos
    'season': road.season(slam_store.today()),
    'life': life,
    'pictures': data.get('pictures', {}),
    'photos': photos,
    'of_parts': of_parts,
    'album': [one for one in album if one[0] not in shown],
    'friend': friend_db,
    'until': until,
    'watch': data['watch'],
    'first': min(my_runs.day_of(rows[0]) for rows in (runs, rides) if rows),
    'last': max(my_runs.day_of(rows[-1]) for rows in (runs, rides) if rows),
    'runs': len(runs),
    'rides': len(rides),
    'run_km': road.km(runs),
    'ride_km': road.km(rides),
    'hours': road.hours(runs) + road.hours(rides),
    'indoors': road.indoors(rides),
    'climbed': climbed,
    'climbed_all': climbed + sum(ride['up'] for ride in rides),
    'steep': sum(run['up'] >= road.STEEP for run in runs),
    'mountains': road.mountains(runs, data['heights']),
    'mountain_days': mountain_days,
    'trips': told,
    'long_rides': long,
    'series': road.series([ride for ride, _route in long]),
    'races': races,
    'together': both,
    'wins': sum(row['first'] == 'run' for row in both),
    'losses': sum(row['first'] == 'other' for row in both),
    'years': road.years(runs, rides),
    'marathons': my_runs.wall(runs),
    'run_week': road.best_week(runs),
    'streak': my_runs.streak(rows),
    'every_day': road.calendar(runs) == road.EVERY_DAY,
    # [(what was done on this day, whether it was on wheels)], without what went nowhere
    'today': [
      (row, row['id'] in by_id)
      for row in my_runs.on_this_day([row for row in rows if row['m'] >= 1000], slam_store.today())
    ],
    'burned': sum(row['kcal'] for row in runs + rides),
  }


@app.route('/@road/')
@with_rider
def road_page(rider_db):
  data = page_file(rider_db)
  if not data:
    flask.abort(404)
  theirs = secret_pages.always_sees('road', viewer())
  page = page_data(rider_db, data)
  return hidden(
    flask.render_template(
      'road.html',
      html_class='road-page',
      title=page_title('road'),
      share_title=_(
        '{name}: {km} χλμ. με τα πόδια και με το ποδήλατο',
        name=rider_db.name,
        km=i18n.format_number(page['run_km'] + page['ride_km']),
      ),
      description=_(
        '{runs} τρεξίματα και {rides} ποδηλατάδες από τις {date}, σε έναν χάρτη.',
        runs=i18n.format_number(page['runs']),
        rides=i18n.format_number(page['rides']),
        date=i18n.format_date(page['first']),
      ),
      og_image=flask.url_for('og_road', v=picture_version(rider_db, data)),
      og_image_alt=_('Όλες οι διαδρομές σε έναν χάρτη.'),
      rider=rider_db,
      sees_doors=theirs,
      own=road_own_store.saved() if theirs else None,
      today=slam_store.today(),
      tap=TapForm(),
      log=my_runs,
      road=road,
      garmin=garmin_club,
      page=page,
    )
  )


@app.route('/@road/link.png')
@with_rider
def og_road(rider_db):
  data = page_file(rider_db)
  if not data:  # that of their profile, until the page has its file
    return flask.redirect(flask.url_for('og_player', username=road.RIDER))
  response = png(picture(rider_db, data), 86400)
  response.headers['X-Robots-Tag'] = 'noindex'
  return response


@app.route('/@road/story.jpg')
@with_rider
def road_story(rider_db):
  data = page_file(rider_db)
  if not data:
    flask.abort(404)
  photo = avatars.one(rider_db)
  version = fans_version(rider_db, data)
  return story_answer(REST, version, photo, lambda: draw_story(rider_db, data, photo), '1.jpg')


@app.route('/@road/story-<which>.jpg')
@with_rider
def road_part_story(rider_db, which):
  """The special one of a part of the page (road_jokes.py)."""
  story_lang()  # before the words
  data = page_file(rider_db)
  if not data:
    flask.abort(404)
  life = road_life.tell(data, slam_store.today())
  story = road_jokes.tell(which, data, rider_db, friend_runs, life)
  if not story:
    flask.abort(404)
  photos = [avatars.one(user_db) for user_db in story.who]
  link = story_address('/' + words_of('road'))
  return story_answer(
    '%s-%s' % (REST, which),
    part_version(rider_db, data, story),
    all(photos),
    lambda: story.draw(photos + drawings(data, story.pictures), brand=brand(), link=link),
    '%s.jpg' % which,
  )


@app.route('/@road/replay.json')
@with_rider
def road_replay(rider_db):
  data = page_file(rider_db)
  if not data:
    flask.abort(404)
  return hidden(flask.jsonify(road.replay(data['runs'], data['rides'], data['trips'], data['box'])))


@app.route('/@road/<int:index>-<version>.<any(%s):kind>' % ', '.join(road_life.KINDS))
@with_rider
def road_photo(rider_db, index, version, kind):
  part_db = model.RunFilmPart.get_by_id('%s-%s-photos-%d' % (REST, version, index))
  if not part_db or road_life.kind_of(part_db.data) != kind:
    flask.abort(404)
  response = hidden(flask.Response(part_db.data, mimetype=road_life.KINDS[kind][0]))
  # Every file has its own addresses.
  response.headers['Cache-Control'] = 'private, max-age=31536000, immutable'
  return response


@page_files.takes('road', my_runs.is_owner, MOST_BYTES, 'This is not a file of runs and rides.')
@with_rider
def put_road(rider_db, file):
  """A whole file, for other words or photos. The page has no form for it, as nobody has to
  bring the runs."""
  runs, rides, rest, jpegs = road.renew(saved(), file)
  save(runs, rides, rest, jpegs)
  picture(rider_db, page_file(rider_db))  # ready before a chat asks for it
  return '%d runs and %d rides are in.' % (len(runs), len(rides))
