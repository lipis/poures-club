"""The page of Poures Radio (station.py), and the news that the voice of it reads out.

It is made for nobody in particular: everybody hears the same thing at the same moment, and a radio
plays out loud where others are. So the news is the one that a visitor sees on Poures TV
(tv_spots.py), without what is only for the club, and of that a few kinds: what somebody can
understand with their hands in the sink. What is on right now comes before all of it.

The bands of the Studio (control/studio.py) have a few songs in every hour. Those come with the news
too, so a song that a band takes back is off every radio within a few minutes.

A GET never changes anything here. Nobody counts who listens."""

import flask
from google.appengine.api import memcache

import config
import i18n
from i18n import get_lang
from i18n import gettext as _
import live_store
import match_cache
import mtv_bands
from once import asking_once
import slam_store
import station

from . import live
from . import tv_spots
from .studio import guests
from .studio import out
from .tv_shows import CLUB_NAMES

from main import app

# The ads of the TV that have news in them which needs no picture, the ones that change first. Poker
# is not one of them, and neither is anything else of a club that is closed.
KINDS = (
  'news',
  'title_match',
  'wanted',
  'chess',
  'weather',
  'run',
  'movie',
  'champion',
  'ride',
  'archive',
  'air',
  'studio',
)
KEPT = 300  # seconds that the news is in memcache


###############################################################################
# What the voice says
###############################################################################
def in_words(say):
  """[(language, line)], the best one first: that of the page, and English for a phone that has no
  voice for it. say: makes the line, in the language that is on at that moment."""
  found = []
  for lang in dict.fromkeys((get_lang(), 'en')):
    with i18n.speaking(lang):
      found.append((lang, station.read_out(say(), lang)))
  return found


def said(text):
  return in_words(lambda: _(text))


def of_match(show):
  """The last match, as somebody would say it. Nobody can hear a dash, so it has a place for
  the words that a picture doesn't need."""
  (first_db, mine), (second_db, theirs) = show['rows']
  score = '%d–%d' % (mine, theirs)
  if show['draw']:
    names = '%s – %s' % (first_db.nickname, second_db.nickname)
    return _('Ισοπαλία, {names}, {score}.', names=names, score=score)
  name, other = first_db.nickname, second_db.nickname
  return _('Κέρδισε {name}, με {other}, {score}.', name=name, other=other, score=score)


def line_of(kind):
  """What a kind of ad has to say now, with the club that it is about in front, or nothing. To a
  viewer of its own every time: to the same one it says it again in the same language (once.py)."""
  one = tv_spots.spot_of(kind, tv_spots.Viewer())
  if not one or not one.news:
    return ''
  line = of_match(one.show) if 'rows' in one.show and kind.name == 'news' else one.news
  club = _(CLUB_NAMES[one.club])
  line = line if line.startswith(club) else '%s. %s' % (club, line)
  return line if line[-1] in '.!;?' else line + '.'


def news():
  """The news for everybody: [the same as in_words() gives], the newest first. A kind that has
  nothing to say now is left out in every language."""
  key = 'station:news:%s:%s:%s:%s' % (
    config.CURRENT_VERSION_ID,
    match_cache.generation(),
    slam_store.today().isoformat(),
    get_lang(),
  )
  found = memcache.get(key)
  if found is None:
    kinds = {kind.name: kind for kind in tv_spots.KINDS}
    told = [in_words(lambda kind=kinds[name]: line_of(kind)) for name in KINDS if name in kinds]
    found = [lines for lines in told if all(line for _lang, line in lines)]
    memcache.set(key, found, time=KEPT)
  return found


def on_court():
  """The match that is on, with its score at this moment, or None. One off the tour says so first."""
  live_db = live_store.on_channel()
  if not live_db or live_db.demo:
    return None
  seen = live.show(live_db)
  score = ', '.join('%d–%d' % tuple(numbers) for numbers, _small, _won in seen['columns'])
  names = ' – '.join(seen['names'])

  def say():
    first = '%s. ' % _('Εκτός tour') if live_db.off_tour else ''
    if not score or not any(sum(numbers) for numbers, _small, _won in seen['columns']):
      return first + _('Στο γήπεδο τώρα, {names}. Μόλις ξεκίνησαν.', names=names)
    return first + _('Στο γήπεδο τώρα, {names}. Το σκορ, {score}.', names=names, score=score)

  return in_words(say)


def of_bands():
  """The songs of the bands of the Studio, that come in between the ones of the station."""
  return [song | {'says': in_words(say)} for song, say in guests()]


###############################################################################
# The page
###############################################################################
def programme():
  """All that site/station.ts needs: it has this from the page that somebody turned the radio on,
  and goes on with it on every other."""
  files = station.files()

  def file_of(name):
    return {'key': name, 's': files[name]['s'], 'url': station.address(name)}

  return {
    'songs': [
      dict(
        file_of(name),
        title=_(song.title),
        by=_(song.by),
        now=_(song.now),
        pace=files[name]['pace'],
        loud=files[name]['loud'],
        says=said(song.says),
      )
      for name, song in station.SONGS.items()
    ],
    'guests': of_bands(),
    'news': dict(file_of(station.NEWS), pips=station.PIPS),
    'rests': [file_of(name) for name in station.RESTS],
    'hello': said(station.HELLO),
    'quiet': said(station.NO_NEWS),
    'talk': [said(line) for line in station.TALK],
    'told': flask.url_for('station_news'),
    'words': {
      'song': _('Τώρα στον αέρα'),
      'rest': _('Από το στούντιο'),
      'news': _('Τα νέα'),
      'next': _('Έρχεται: {title}', title='{title}'),
      'tuning': _('Πιάνουμε σήμα'),
      'lost': _('Χάσαμε το σήμα. Το ξαναψάχνουμε.'),
      'play': _('Άκου'),
      'stop': _('Κλείσ’ το'),
      'on': _('Τώρα'),
    },
  }


@app.route('/radio/')
@asking_once()
def station_page():
  return flask.render_template(
    'station.html',
    html_class='station-page',
    title='Poures Radio',
    og_image=flask.url_for('og_station'),
    description=_(
      'Το ραδιόφωνο των Πουρέδων: τραγούδια άνω των εκατό ετών σε δικά μας remix, και τα νέα στις ακριβώς.'
    ),
    programme=programme(),
    songs=[(name, song, station.year_of(song)) for name, song in station.SONGS.items()],
    bands=[(row.key.id(), row.name) for row in out() if has_mp3s(row)],
  )


def has_mp3s(row):
  return any(one['mp3'] for one in mtv_bands.songs_out(row.records, row.songs))


@app.route('/radio/news/')
@asking_once()
def station_news():
  """What there is to say now, for a radio that is on, and whose songs come next. on: the match that
  is being played."""
  return live.no_store(flask.jsonify(on=on_court(), news=news(), guests=of_bands()))
