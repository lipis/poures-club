"""The pages of the Poures Fan Club (fans.py): /fans/ with a gate for each of its sections, the tap
that leads through one of them, and the last thing that happened behind it, for the set in the
header (tv_header.py) and for the phones (tv_bells.py).

Whoever isn't a member sees all of the fans in one stand, and how many they are together. Who has
come through which gate is only for the members, as is who they are."""

from datetime import date
from datetime import timedelta

import flask
import flask_wtf
from google.appengine.api import memcache
from google.appengine.ext import ndb

import audience
import clubs
import fans
import gigs
import i18n
from i18n import gettext as _
import live_store
import match_cache
import model
from once import asking_once
import slam_store
import studio
import util

from . import club_home
from . import live
from . import mtv_acts
from .family import family_guest
from .history import garmin_members
from .watch import rankings

from main import app

SEATS = 24  # of the stand on the page: the last ones that came
BENCH = 7  # and of the small one, on the page of somebody's idol
CHANT = 3  # times that they shout a name, once they are as many
LATELY = 5  # matches back, for one that is really over
SETS = 3  # columns that the set in the header has room for
KEPT = 900  # seconds that the records are in memcache
FRESH = timedelta(days=14)  # a record that a phone still rings for
SOON = timedelta(days=7)  # before a concert that it says so

# What a band does, and the picture of one that has none.
RECORD, CONCERT = 'record', 'concert'
NO_COVER = '/p/img/clubs/studio.svg'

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
  crowd, my_bands = fans.crowd(ones), fans.bands_of(user_db, fan_db)
  return flask.render_template(
    'fans.html',
    html_class='fans-page',
    title='Poures Fan Club',
    og_image=flask.url_for('og_fans'),
    description=_(
      'Η κερκίδα των Πουρέδων, με τρεις θύρες: για το τένις, για όσους τρέχουν, και για τις μπάντες.'
    ),
    gates=[gate_of(section, user_db, fan_db, ones) for section in fans.SECTIONS],
    stand=seated(crowd, fan_db)[:SEATS],
    count=len(crowd),
    scarf_of=scarf_of,
    fan_db=fan_db,
    mine=fans.sections_of(user_db, fan_db),
    days={key: date.fromisoformat(day) for key, day in days.items() if day},
    idol_db=fans.idol_of(user_db, fan_db),
    idols=idols_for(fans.sections_of(user_db, fan_db)),
    bands=bands_for(user_db, fan_db),
    my_bands=my_bands,
    picked_bands={row.key.id() for row in my_bands},
    me_db=user_db,
    # Who they are is for the members, as in the stand of a match (live.stand()).
    is_known=live_store.is_member(user_db),
  )


def seated(ones, fan_db):
  """In the order that they sit: whoever is looking, and then the last ones that came."""
  me = [one for one in ones if fan_db and one.fan.key == fan_db.key]
  return me + [one for one in reversed(ones) if one not in me]


def scarf_of(one):
  """The colours of a fan: those of the section that they are in. Whoever is in more of them has one
  of each."""
  mine = [section.key for section in fans.sections_of(one.user, one.fan)]
  return 'fan-%s' % mine[0] + (' fan-and-%s' % mine[-1] if mine[1:] else '') if mine else ''


def out():
  """The bands of the Studio that everybody can see."""
  return [row for row in mtv_acts.rows() if studio.is_out(row)]


def cover_of(row, record=None):
  """The picture of a band: of this record, or the newest one that there is."""
  ref, shelf = row.key.id(), studio.discography(row.records, row.songs)
  records = [record] if record else [one for one, _songs in shelf]
  return next(filter(None, (mtv_acts.cover_url(ref, one) for one in records)), NO_COVER)


def bands_for(user_db, fan_db):
  """[(ref, name, picture)] of the bands that they can come for, once they are through that gate."""
  if fans.section_of(fans.STUDIO) not in fans.sections_of(user_db, fan_db):
    return []
  return [(row.key.id(), row.name, cover_of(row)) for row in out()]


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
  return {
    'section': section,
    'is_in': section in fans.sections_of(user_db, fan_db),
    'is_inside': fans.is_inside(user_db, section),
    'all': fans.in_stand(section, ones),
    'clubs': [
      (club_home.url_of(key), icon, name) for key, icon, name in clubs.CLUBS if key in section.clubs
    ],
  }


@app.route('/fans/<key>/', methods=['GET', 'POST'])
def fan_gate(key):
  """In with one tap, or out (off), and back to the page that they were on. idol: the username of
  whoever they came for, one of those behind this gate, or '' for nobody any more. band: the ref of
  a band that they came for, and no_band of one that they don't any more."""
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
  band = band_or_404(section, form.get('band') or form.get('no_band'))
  # What opens a page by itself is no fan.
  if audience.is_robot() or fans.is_inside(user_db, section):
    return response
  if form.get('off'):
    fan_db = fans.leave(user_db, section)
  elif 'idol' in form and not idol_db:
    fan_db = fans.unpick(user_db)
  elif form.get('no_band'):
    fan_db = fans.drop_band(user_db, band)
  else:
    fan_db = fans.join(user_db, section, idol_db, band)
  if fan_db:
    fans.remember(response, fan_db)
  return response


fan_gate.takes_outsiders = True  # see auth.outsiders_only_watch()


def band_or_404(section, ref):
  """The band of the Studio that somebody has picked at its gate, or None when they haven't."""
  if not ref:
    return None
  row = mtv_acts.row_of(ref) if section.key == fans.STUDIO else None
  return row if row and studio.is_out(row) else flask.abort(404)


def bench_of(idol_db):
  """For the page of whoever somebody can be a fan of (bit/fan_idol.html): those that came for them,
  and the gate that leads there. None when there is nobody yet and whoever is looking can't be the
  first one, and for whoever is only in the family."""
  theirs = [one for one in fans.SECTIONS if fans.is_inside(idol_db, one)]
  pick = {'on': ('idol', idol_db.username), 'off': ('idol', '')}
  return bench(theirs, fans.who_came_for(idol_db), idol_db.nickname or idol_db.name, pick)


def bench_of_band(row):
  """The same for the page of a band (a model.MtvBand)."""
  if not studio.is_out(row):
    return None
  ref = row.key.id()
  pick = {'on': ('band', ref), 'off': ('no_band', ref)}
  return bench([fans.section_of(fans.STUDIO)], fans.who_came_to_hear(row), row.name, pick)


def bench(theirs, ones, name, pick):
  """theirs: the sections that they belong to. ones: whoever came for them. pick: what the two taps
  send, {'on', 'off': (name, value)}."""
  user_db = live.me_db()
  if not theirs or (not user_db and family_guest()):
    return None
  fan_db = fans.find(user_db)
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
    'chant': ' '.join(['%s!' % name] * min(len(ones), CHANT)),
    'pick': pick,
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
  band_bench=bench_of_band,
  fan_bench=bench_of,
  fan_form=GateForm,
  fan_label=label_of,
  fan_names=fans.names_of,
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
  fan_db = fans.find(user_db)
  found = [LATEST[section.key](fan_db) for section in fans.sections_of(user_db, fan_db)]
  return max(filter(None, found), key=lambda one: one['day'], default=None)


def last_result(_fan_db):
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


def last_record(_fan_db):
  one = next(iter(records()), None)
  return one and {**one, 'section': fans.GARMIN, 'what': _(one['what'])}


def last_music(fan_db):
  """The last record that came, or the last night that they played, tonight too."""
  today = slam_store.today().isoformat()
  one = next((one for one in music(fan_db) if one['day'] <= today), None)
  return one and {**one, 'section': fans.STUDIO}


LATEST = {fans.TENNIS: last_result, fans.GARMIN: last_record, fans.STUDIO: last_music}


def new_music(fan_db):
  """The records of the last days, and the concerts of the next ones."""
  today = slam_store.today()
  since = {RECORD: today - FRESH, CONCERT: today}
  until = (today + SOON).isoformat()
  return [one for one in music(fan_db) if since[one['kind']].isoformat() <= one['day'] <= until]


def music_lines(found):
  """'Dana and the Lions: «Roar», 4 Ιαν Κύτταρο', one for each band, the first thing first."""
  theirs = {}
  for one in found:
    what = '«%s»' % one['shown']
    if one['kind'] == CONCERT:
      what = '%s %s' % (i18n.format_date(date.fromisoformat(one['day']), 'tiny'), one['shown'])
    theirs.setdefault((one['band'], one['name']), []).append(what)
  return ['%s: %s' % (name, ', '.join(what)) for (_ref, name), what in theirs.items()]


def music(fan_db):
  """What the bands of this fan have brought, and where they play and have played, the last day
  first, and a concert before a record of the same day. Those of all of them for whoever has picked
  none."""
  found = memcache.get(fans.MUSIC)
  if found is None:
    found = sorted(_music(), key=lambda one: (one['day'], one['kind'] == CONCERT), reverse=True)
    memcache.set(fans.MUSIC, found, time=KEPT)
  refs = [key.id() for key in fan_db.bands]
  return [one for one in found if not refs or one['band'] in refs]


def _music():
  for row in out():
    about = {'band': row.key.id(), 'name': row.name}
    url = flask.url_for('studio_band', ref=row.key.id())
    for day, record in studio.arrivals(row.records, row.songs)[:LATELY]:
      yield {
        **about,
        'ref': '%s-%s' % (row.key.id(), day),
        'kind': RECORD,
        'day': day,
        'face': cover_of(row, record),
        'shown': record['title'],
        'short': 'bi-vinyl-fill',
        'url': url,
      }
    today = slam_store.today()
    for one in [*gigs.past(row.dates, today)[:1], *gigs.coming(row.dates, today)[:LATELY]]:
      yield {
        **about,
        'ref': one['id'],
        'kind': CONCERT,
        'day': one['day'],
        'face': cover_of(row),
        'shown': one['where'],
        'short': 'bi-ticket-perforated-fill',
        'url': url + '#tour',
      }


def new_records(_fan_db=None):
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
