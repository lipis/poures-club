"""A poker night on Poures TV: what of it is on, for whom, and what whoever watches may do.
How the night goes is in poker_tv.py, and how it looks in templates/tv/night/.

It is for the Poker club, for whoever is at the table and for every founder, in the club or
not (Lipis, 2026-12-30). Everybody else has the usual programme of the channel (tv.py), and
nothing tells them that there is another one.

A night by invitation only is never on it, for nobody (poker_store.is_on_tv()), and so far every
special night is one. Such a night is only on the screens in its own room (room_screen.py), which
draw it with what is here.

There is one page, and it asks for what is new every few seconds (/tv/night/). It has no
button that does anything to the game. There is no money on it, and no real name of anybody
at the table, for no viewer: a TV can hang on a wall.

Whoever runs the club has a demo of the whole night in a few minutes (poker_tv_demo.py). It
is in their own browser's session, so nobody else sees it, and nothing of it is saved."""

from collections import namedtuple
from datetime import datetime
from datetime import timedelta
import random
import time

import flask
from google.appengine.api import memcache
from google.appengine.ext import ndb

import announcer
import bags
import clubs
from i18n import gettext as _
import model
import pie
import poker_cast
import poker_club
import poker_cookies
import poker_notify
import poker_persona
import poker_press
import poker_store
import poker_tv
import poker_tv_demo
import seasons
import slam_store

from . import live
from .club_home import url_of

from main import app

HERE = 'night'  # what the page of the channel says that it shows (live.seen_here)
NOW = 'night now'  # and what it tells a TV on any other channel, that it has to turn to it
FROM_BUTTON = (poker_tv.COUNT, poker_tv.ROOM)  # of its host, up to the last hand
DEMO = 'poker-tv'  # flask.session: the number of the demo, and when it started
PRESENT = 40  # seconds since they last asked, and somebody isn't there any more
KEPT = 14 * 60 * 60  # seconds in memcache
CAST_KEPT = 5 * 60  # seconds: a character can change hands
LOUD = 12  # seconds from one whistle of somebody to their next
HEARD = 20  # seconds that a whistle is news
WINDOW = timedelta(minutes=4)  # of the programme, in one go
HATS = ('party', 'santa', 'tophat', 'crown', 'beanie', 'fedora', 'cowboy', 'cap')


class Show(
  namedtuple('Show', 'ref times status closed players actions cast now night_db demo start')
):
  """A night as the channel sees it. night_db: None for the demo. cast: {player id: (the key
  of their character, their Elo)}. start: when the demo began."""

  @property
  def showtime(self):
    """The end of the ten minutes after the button of its host, before the first hand."""
    return self.night_db.showtime if self.night_db else None

  @property
  def act(self):
    return poker_tv.act_at(self.now, self.times, self.status, self.closed, bool(self.showtime))

  @property
  def events(self):
    return poker_tv.events(self.actions)

  @property
  def began(self):
    events = self.events
    return events[0].at if events else None

  @property
  def opened(self):
    """When its host pressed the button, with nobody at the table yet."""
    if self.act != poker_tv.ROOM:
      return None
    return self.times.starts if self.demo else self.night_db.began

  @property
  def close(self):
    """Seconds before midnight that the potato starts to come down."""
    return poker_tv_demo.CLOSE if self.demo else int(poker_tv.CLOSE.total_seconds())

  @property
  def pace(self):
    return poker_tv_demo.PACE if self.demo else 1


###############################################################################
# Which night, and for whom
###############################################################################
def times_of(night_db):
  """The change of the year that this night is about, and when its first hand is."""
  return poker_tv.Times(poker_store.midnight(night_db), night_db.begins_at)


def cast_of(night_db):
  """Who is who at the table, as characters: {player id: (key, Elo)}. A guest has none of
  their own, so they get one that nobody has, and keep it."""
  key = 'poker-tv:cast:%s:%d' % (night_db.key.id(), night_db.step)
  found = memcache.get(key)
  if found is None:
    known = {str(one.user.key.id()): one for one in poker_persona.players()}
    taken = {one.persona.key for one in known.values()}
    found = {}
    for player in night_db.players:
      one = known.get(str(player['user']))
      if one:
        found[player['id']] = (one.persona.key, one.elo)
        continue
      free = [persona.key for persona in poker_cast.CAST if persona.key not in taken]
      luck = [(poker_tv.luck(night_db.key.id(), player['id'], name), name) for name in free]
      found[player['id']] = (max(luck)[1], None)
      taken.add(found[player['id']][0])
    memcache.set(key, found, time=CAST_KEPT)
  return found


def demo_of(now):
  """The demo that this browser plays, until it is over."""
  number, started = flask.session.get(DEMO) or (None, 0)
  if not number:
    return None
  start = datetime.utcfromtimestamp(started)
  if not poker_store.can_demo(live.me_db()) or now >= poker_tv_demo.ends(start):
    flask.session.pop(DEMO)
    return None
  night = poker_tv_demo.at(start, now)
  cast = {'g%d' % n: one for n, one in enumerate(poker_tv_demo.TABLE)}
  return Show('demo-%s' % number, *night[:3], *night[3:], cast, now, None, True, start)


def show_of(user_db, now):
  if not user_db:
    return None  # most of those who open a page of the site
  demo = demo_of(now)
  if demo:
    return demo
  night_db = poker_store.special_night(now)
  if not night_db or not poker_store.can_watch(user_db, night_db):
    return None
  return real(night_db, now)


def real(night_db, now):
  """That night as a show, or None when there is nothing of it on."""
  if not night_db.official or night_db.tournament:
    return None
  show = Show(
    str(night_db.key.id()), times_of(night_db), night_db.status, night_db.closed,
    night_db.players, night_db.actions, cast_of(night_db), now, night_db, False, None,
  )  # fmt: skip
  return show if show.act else None


def on_now():
  """The night that is on for whoever is looking, or None. It never breaks a page: when
  something is wrong with it, the channel has its usual programme."""
  if 'poker_show' not in flask.g:
    flask.g.poker_show = None
    try:
      flask.g.poker_show = show_of(live.me_db(), datetime.utcnow())
    except Exception:
      app.logger.exception('poker_tv.on_now failed')
  return flask.g.poker_show


###############################################################################
# Who is watching
###############################################################################
def here(show, viewer=None):
  """{member id: when they last asked}, of whoever has the page open. With `viewer`, notes
  that they do."""
  key, now = 'poker-tv:here:%s' % show.ref, time.time()
  seen = memcache.get(key) or {}
  if viewer:
    seen[viewer] = now
  seen = {who: at for who, at in seen.items() if now - at <= PRESENT}
  if viewer:
    memcache.set(key, seen, time=KEPT)
  return seen


def kept(show):
  """What the viewers did so far: {'people', 'peak', 'hats', 'picks'}."""
  if show.demo:
    return memcache.get('poker-tv:kept:%s' % show.ref) or dict(people=[], peak=0, hats={}, picks={})
  show_db = model.PokerShow.get_by_id(show.night_db.key.id())
  empty = model.PokerShow()
  show_db = show_db or empty
  return dict(people=show_db.people, peak=show_db.peak, hats=show_db.hats, picks=show_db.picks)


def keep(show, change):
  """Changes it with change(kept), which says whether it did."""
  if show.demo:
    values = kept(show)
    if change(values):
      memcache.set('poker-tv:kept:%s' % show.ref, values, time=KEPT)
    return

  @ndb.transactional()
  def save():
    key = ndb.Key(model.PokerShow, show.night_db.key.id())
    show_db = key.get() or model.PokerShow(key=key)
    values = dict(
      people=list(show_db.people), peak=show_db.peak, hats=dict(show_db.hats),
      picks={n: dict(said) for n, said in show_db.picks.items()},
    )  # fmt: skip
    if change(values):
      show_db.populate(**values)
      show_db.put()

  save()


def note(show, user_db):
  """They are watching, and maybe there were never so many. A TV where the cards are keeps no
  watch."""
  if is_theirs(show, user_db):
    return here(show), kept(show)
  who = str(user_db.key.id())
  seen = here(show, who)
  values = kept(show)
  if who in values['people'] and len(seen) <= values['peak']:
    return seen, values

  def change(values):
    if who not in values['people']:
      values['people'].append(who)
    values['peak'] = max(values['peak'], len(seen))
    return True

  keep(show, change)
  return seen, kept(show)


def whistles(show):
  """{member id: when}, of the last seconds."""
  now = time.time()
  heard = memcache.get('poker-tv:whistles:%s' % show.ref) or {}
  return {who: at for who, at in heard.items() if now - at < HEARD}


def hats():
  """What there is to wear tonight: the hat of Santa only at Christmas."""
  is_christmas = seasons.christmas(slam_store.today())
  return [hat for hat in HATS if is_christmas or hat != 'santa']


def hat_of(who, worn):
  """Theirs, or the one that they were given, when nobody can have theirs any more."""
  rack = hats()
  return worn[who] if worn.get(who) in rack else rack[int(poker_tv.luck('hat', who) * len(rack))]


def lookouts(show, user_db, seen, values):
  """Everybody who keeps watch, whoever asks first. Who is in the club is for the club: a
  founder from outside knows the other founders, and the rest are potatoes to them."""
  me, heard = str(user_db.key.id()), whistles(show)
  ids = sorted(
    seen,
    key=lambda who: (who != me, values['people'].index(who) if who in values['people'] else 999),
  )
  user_dbs = ndb.get_multi([ndb.Key(model.User, int(who)) for who in ids])
  knows = poker_store.is_member(user_db)
  found = []
  for n, (who, db) in enumerate(zip(ids, user_dbs)):
    if not db:
      continue
    is_known = knows or who == me or bool(db.founder)
    found.append(
      dict(
        id=n if not is_known else who, n=n, me=who == me, hat=hat_of(who, values['hats']),
        name=db.nickname if is_known else '', photo=db.avatar_url_size(96) if is_known else '',
        whistle=int(heard[who] * 1000) if who in heard else None,
      )
    )  # fmt: skip
  if show.demo:
    # Nobody else is in it, so it gets some company.
    for n, hat in enumerate(hats()[: 7 - len(found)], start=len(found)):
      found.append(dict(id=n, n=n, me=False, hat=hat, name='', photo='', whistle=None))
  return found


def is_at_table(show, user_db):
  return bool(show.night_db and poker_store.at_table(user_db, show.night_db))


def is_theirs(show, user_db):
  """From the button of the host on every TV of the table has this night on it and nothing
  else, whatever they had put on (tv-programme.ts), and it says nothing of who watches.
  Whoever is at home goes on with what they like."""
  return show.act in FROM_BUTTON and is_at_table(show, user_db)


###############################################################################
# What the page shows
###############################################################################
def epoch(value):
  return int((value - datetime(1970, 1, 1)).total_seconds() * 1000)


def table_of(show):
  """Everybody at the table, in the order that they sat down. hero: who they are in their
  costume, None for a villain. name: what the channel calls them."""
  seats = poker_tv.seats(show.players, show.actions)
  elos = {who: elo for who, (_key, elo) in show.cast.items()}
  odds = poker_tv.line(seats, elos, show.now)
  last = {event.who: event.what for event in show.events}
  sides, stacks = poker_tv.sides(show.players), poker_tv.stacks(show.actions)
  found = []
  for n, seat in enumerate(seats):
    if seat.who not in show.cast:
      continue
    persona = poker_cast.BY_KEY[show.cast[seat.who][0]]
    is_villain = sides.get(seat.who) == poker_tv.VILLAINS
    hero = None if is_villain else persona.hero
    found.append(
      dict(
        n=n, who=seat.who, persona=persona, state=seat.state, hero=hero,
        name=hero.name if hero else persona.nick, stack=stacks.get(seat.who, 0),
        mashed=last.get(seat.who) == poker_tv.BUSTED, odds=odds.get(seat.who, ''),
        case='%04d' % (217 + int(poker_tv.luck(persona.key) * 9000)), country=persona.country,
        press=poker_press.GANG[persona.key], url=flask.url_for('persona', key=persona.key),
      )
    )  # fmt: skip
  return found


def pour(show, table):
  """What everybody at the table drinks (bags.glass()), on a night with their own drinks. In the
  demo it is all in there."""
  if show.demo:
    kinds = sorted(bags.DRINKS)
    said = {
      row['who']: kinds[int(poker_tv.luck(row['who'], 'drink') * len(kinds))] for row in table
    }
    packed = {}
  elif poker_store.has_glasses(show.night_db):
    said, packed = show.night_db.glasses or {}, show.night_db.bags or {}
  else:
    return False
  coin = None if show.demo else pie.lucky(show.night_db.slices)
  for row in table:
    row['glass'] = bags.glass(packed.get(row['who']), said.get(row['who']))
    row['coin'] = row['who'] == coin
  return True


def told(show, table):
  """What has happened, the last thing first: (n, the word for it, who, when)."""
  names = {row['who']: row['name'] for row in table}
  return [
    dict(
      n=event.n, what=event.what, word=poker_tv.WORDS[event.what], who=names[event.who], at=event.at
    )
    for event in reversed(show.events)
    if event.who in names
  ]


def by_odds(table):
  """The board: who is most likely to walk out with everything comes first."""
  order = {text: n for n, (_least, text) in enumerate(poker_tv.FRACTIONS)}
  states = {'in': 0, 'due': 1, 'out': 2}
  return sorted(table, key=lambda row: (states[row['state']], order.get(row['odds'], 99)))


def cookie_of(show, user_db, values):
  """The hidden game as this viewer has it: the one that is out now, what they said to it,
  and the score once they have found one. None for whoever is at the table: they never hear
  of it."""
  if is_at_table(show, user_db) or show.act not in (poker_tv.SPOTS, poker_tv.ROOM, poker_tv.OVER):
    return None
  me, picks = str(user_db.key.id()), values['picks']
  # In the demo everything of it is faster, but for what somebody has to read.
  end = show.closed or show.now
  found = poker_cookies.rounds(show.ref, show.times, show.began, end, show.pace)
  score = poker_cookies.score(
    found, picks, show.events, show.began, show.now if not show.closed else end + timedelta(days=1)
  )
  mine = [one for one in found if me in (picks.get(str(one.n)) or {})]
  last = mine[-1] if mine else None
  now_out = found[-1] if found and found[-1].opens <= show.now < found[-1].shuts else None
  if show.act == poker_tv.OVER:
    now_out = None
  if not now_out and not mine:
    return None
  answer = last and poker_cookies.answer(last, show.events, show.began, show.now)
  return dict(
    out=now_out, said=now_out and (picks.get(str(now_out.n)) or {}).get(me), score=score if mine else None,
    last=last, mine=last and picks[str(last.n)][me], answer=answer,
  )  # fmt: skip


def scene(show, user_db=None, seen=(), values=None):
  """What the templates ask for. With nobody signed in it is for a screen in the room of the
  night (room_screen.py). The whole table sees that one, or the TV of somebody at it, so there
  is nothing on either of those who watch from home, or of what is only for them."""
  table = table_of(show)
  champion = poker_tv.champion(show.players, show.actions) if show.act == poker_tv.OVER else None
  home = dict(lookouts=[], cookie=None, watched=[], peak=0)
  theirs = not user_db or is_theirs(show, user_db)
  if not theirs:
    home = dict(
      lookouts=lookouts(show, user_db, seen, values), cookie=cookie_of(show, user_db, values),
      watched=watched(show, user_db, values), peak=values['peak'],
    )  # fmt: skip
  return dict(
    show=show, act=show.act, year=year_of(show), table=table,
    zipper=poker_press.zipper(show.now >= show.times.midnight),
    line=by_odds(table), heat=poker_tv.heat(show.actions), told=told(show, table),
    champion=next((row for row in table if row['who'] == champion), None), owner=poker_club.OWNER,
    pub=poker_club.PUB, hour=hour_of(show), demo=show.demo, in_room=not user_db, is_theirs=theirs,
    clubs=clubs_of(show), place=place_of(show), pours=pour(show, table), **home,
  )  # fmt: skip


def clubs_of(show):
  """What comes before the last seconds at the square: a few in every club, as on every other
  channel (tv_new_year.py). The demo has no time for it."""
  from . import tv_new_year  # it imports the ones that import this module

  is_ahead = show.act in (poker_tv.SQUARE, poker_tv.CHANGE) and not show.demo
  return tv_new_year.round_of(year_of(show), in_crew=True) if is_ahead else None


def place_of(show):
  """Where the fireworks of midnight are: over the place that the night is at, when it is
  somebody's. The demo has no time for them."""
  from . import tv_new_year  # it imports the ones that import this module

  is_ahead = show.act in (poker_tv.SQUARE, poker_tv.CHANGE) and not show.demo
  return tv_new_year.place_of(show.night_db) if is_ahead else None


def year_of(show):
  return (
    poker_store.to_local(show.times.midnight + timedelta(hours=12)).year
    if show.night_db
    else datetime.utcnow().year + (datetime.utcnow().month == 12)
  )


def hour_of(show):
  """When the first hand is, the way that they say it in New York."""
  local = poker_store.to_local(show.times.starts) if show.night_db else None
  hour, minute = (local.hour, local.minute) if local else (poker_store.NEW_YEAR_HOUR, 0)
  return '%d:%02d %s' % (hour % 12 or 12, minute, 'AM' if hour < 12 else 'PM')


def watched(show, user_db, values):
  """The names for the end: everybody who kept watch, as far as this one may know them."""
  if show.act != poker_tv.OVER:
    return []
  user_dbs = ndb.get_multi([ndb.Key(model.User, int(who)) for who in values['people']])
  knows = poker_store.is_member(user_db)
  return [db.nickname for db in user_dbs if db and (knows or db.founder or db.key == user_db.key)]


def clock_of(show):
  """What the clock in the room shows, as [[from when, how many seconds of the day]]."""
  if show.demo:
    return [
      [epoch(show.times.starts + timedelta(seconds=second)), hour * 3600 + minute * 60 + left]
      for second, (hour, minute, left) in poker_tv_demo.CHAPTERS
    ]
  local = poker_store.to_local(show.now)
  day = local.hour * 3600 + local.minute * 60 + local.second
  return [[epoch(show.now.replace(microsecond=0)), day]]


def poured(show):
  night_db = show.night_db
  return '' if show.demo else str((night_db.bags, night_db.glasses, night_db.slices))


def tag_of(show, seen, values, cookie):
  """Another one whenever something of what the page shows has changed."""
  heard = sorted(whistles(show).items())
  last = show.actions[-1]['n'] if show.actions else 0
  taken_back = sum(1 for action in show.actions if action.get('undone'))
  what = [
    show.act, show.status, len(show.players), last, taken_back, sorted(seen), heard, zero_of(show),
    sorted(values['hats'].items()), poured(show), str(cookie and (cookie['out'], cookie['said'], cookie['score'], cookie['answer'])),
  ]  # fmt: skip
  return '%012x' % int(poker_tv.luck(*what) * 2**48)


def captions(show, user_db):
  """The line under the pictures of the room, by what is on the screen (poker-tv.ts). The table
  is not one of those outside."""
  file = _('Ο φάκελος του καθενός, από την αστυνομία. Δεν βρήκαν τίποτα.')
  board = _('Πόσα προς ένα δίνει το υπόγειο στον καθένα. Κάποιος πάντα γελάει.')
  door = _('Αυτοί έξω είστε εσείς. Όποιος σφυρίζει, τον ακούτε όλοι.')
  if is_at_table(show, user_db):
    door = ''
  return {
    'soon': _('Σε λίγο μοιράζουν. Κάντε χώρο στον καναπέ.'),
    'says': _('Και τώρα, κάτω.'),
    'street': _('Η γέφυρα για το Μπρούκλιν. Αν δείτε φώτα πίσω από το ταξί, σφυρίξτε.'),
    'door': door,
    'table': _('Ήρωες εναντίον κακών. Πόσα αξίζει μια στοίβα δεν το λέει κανείς.'),
    'table-door': door,
    'table-file': file,
    'file': file,
    'table-board': board,
    'board': board,
    'five': _('Όλα την ίδια στιγμή, όπως στη σειρά.'),
    'credits': _('Για τα παλιά.'),
  }


def rows(show):
  """The programme of the night, for next to the screen: (act, when, what)."""

  def clock(value):
    return poker_store.to_local(value).strftime('%H:%M')

  times = show.times
  if show.demo:
    texts = {act: '' for act in poker_tv.ACTS}
  else:
    texts = {
      poker_tv.SQUARE: clock(times.midnight - poker_tv.EVE),
      poker_tv.CHANGE: clock(times.midnight),
      poker_tv.SPOTS: clock(poker_tv.first_spot(times)),
      poker_tv.ROOM: clock(times.starts),
      poker_tv.OVER: '…',
    }
  return [
    (poker_tv.SQUARE, texts[poker_tv.SQUARE], _('Παραμονή στη Νέα Υόρκη')),
    (poker_tv.CHANGE, texts[poker_tv.CHANGE], _('Αλλάζει ο χρόνος')),
    (poker_tv.SPOTS, texts[poker_tv.SPOTS], _('Διαφημίσεις. Πολλές.')),
    (poker_tv.ROOM, texts[poker_tv.ROOM], _('Η παλιοπαρέα, ήρωες και κακοί')),
    (poker_tv.OVER, texts[poker_tv.OVER], _('Τίτλοι τέλους')),
  ]


def wishes(show):
  """What runs over the show of the first minute."""
  names = [one['name'] for one in show['lookouts'] if one['name']]
  return [_('Καλή χρονιά, {name}', name=name) for name in names[:9]] + [_('Και του χρόνου')]


def opened_of(show):
  return epoch(show.opened) if show.opened else None


def zero_of(show):
  """When the ten minutes are over."""
  return epoch(show.showtime) if show.act == poker_tv.COUNT else None


def settings_of(show, whys, deal=None):
  """What the script of the page needs to know (site/poker-tv.ts). deal: the announcer who
  comes before the table (announcer.py), None for a screen that is in the room with it."""
  return dict(
    now=epoch(show.now), midnight=epoch(show.times.midnight), starts=epoch(show.times.starts),
    close=show.close, minute=int(poker_tv.MINUTE.total_seconds()), clock=clock_of(show),
    demo=show.demo, act=show.act, ref=show.ref, whys=whys, deal=deal, opened=opened_of(show),
    zero=zero_of(show), ten=int(poker_notify.TEN.total_seconds()),
  )  # fmt: skip


###############################################################################
# The pages
###############################################################################
def page(show, user_db):
  """The page of the channel while a night is on, instead of the usual one (tv.py)."""
  flask.g.on_air = HERE
  seen, values = note(show, user_db)
  view = scene(show, user_db, seen, values)
  return flask.render_template(
    'tv/night/home.html',
    html_class='tv-page nt-page',
    title='Poures TV',
    og_image=flask.url_for('og_tv'),
    show=view,
    tag=tag_of(show, seen, values, view['cookie']),
    settings=settings_of(show, captions(show, user_db), announcer.settings()),
    announcer=announcer,
    rows=rows(show),
    wishes=wishes(view),
    form=live.LiveForm(),
  )


def stage_of(act):
  """The change of the year is on the same stage as the square: it is all there already when
  the clock gets to midnight, and nobody has to ask for it at the same second. The ten minutes
  before the first hand are in the room."""
  same = {poker_tv.CHANGE: poker_tv.SQUARE, poker_tv.COUNT: poker_tv.ROOM}
  return same.get(act, act)


def news(show, view, tag, **more):
  """Nothing new (204), or the parts of the page that are. The page says which it has already:
  its tag, and the act on its stage."""
  if flask.request.args.get('tag') == tag:
    return live.no_store(('', 204))
  if show.act == poker_tv.COUNT and 'ten' not in flask.request.args:
    return live.no_store('')  # a script from before there was a countdown: it loads the page again
  is_same = stage_of(flask.request.args.get('act')) == stage_of(show.act)
  return live.no_store(
    flask.render_template(
      'tv/night/part.html', show=view, tag=tag, now=epoch(show.now), clock=clock_of(show),
      opened=opened_of(show), zero=zero_of(show), wishes=wishes(view),
      # The square is big and never changes: once is enough.
      has_stage=not is_same or show.act in (poker_tv.COUNT, poker_tv.ROOM, poker_tv.OVER),
      **more,
    )
  )  # fmt: skip


@app.route('/tv/night/')
def tv_night():
  """What there is now, for a page that stays open. Empty when there is no night on any
  more."""
  user_db, show = live.me_db(), on_now()
  if not show or not user_db:
    return live.no_store('')
  seen, values = note(show, user_db)
  view = scene(show, user_db, seen, values)
  return news(show, view, tag_of(show, seen, values, view['cookie']), rows=rows(show))


@app.route('/tv/night/spots/')
def tv_night_spots():
  """The next minutes of the programme, each with the moment that it starts."""
  show = on_now()
  return spots(show, urls()) if show else live.no_store('')


def stars_of(slots, user_db):
  """The ads of No. 1 that are among these, and the numbers of the night, as whoever watches
  gets them on every other channel: {what it is called: the ad}. One that the control room took
  out isn't here, nor one that has nobody to be about."""
  from . import tv_spots  # it imports the ones that import this module

  names = {slot.key for slot in slots if slot.kind in poker_press.BORROWED}
  viewer = tv_spots.Viewer(user_db)
  found = [tv_spots.spot_of(kind, viewer) for kind in tv_spots.KINDS if kind.name in names]
  return {one.kind: one for one in found if one}


def spots(show, links):
  """links: where the ads lead, None for a screen that nobody goes anywhere from."""
  from . import tv_photos  # it imports the ones that import this module

  user_db = live.me_db() if links is not None else None
  # Where the cards are nobody needs a club: from the button on they laugh in the breaks.
  is_theirs = show.act in FROM_BUTTON and (links is None or is_at_table(show, user_db))
  photos = {} if show.demo else {one['version']: one for one in tv_photos.on_air()}
  if show.demo:
    slots = poker_tv_demo.programme(show.times)
  else:
    tonight = [key for key, _elo in show.cast.values()]
    slots = poker_press.programme(
      show.ref, show.times.midnight - poker_tv.EVE, show.times.midnight, show.times.starts,
      show.now + WINDOW, tonight, order=poker_press.TABLE if is_theirs else None,
    )  # fmt: skip
    slots = poker_press.with_photos(slots, list(photos), every=1 if is_theirs else 2)
  slots = [
    slot for slot in slots
    if show.now - timedelta(seconds=slot.seconds) < slot.at < show.now + WINDOW
  ]  # fmt: skip
  stars = stars_of(slots, user_db)
  # What stands in for one that isn't there needs nothing but the stage.
  plain = {True: poker_press.SQUARE, False: poker_press.SPLIT}
  slots = [
    slot._replace(kind=plain[slot.at < show.times.midnight], key='')
    if slot.kind in poker_press.BORROWED and slot.key not in stars
    else slot
    for slot in slots
  ]
  return live.no_store(
    flask.render_template(
      'tv/night/spots.html', slots=slots, epoch=epoch, press=poker_press, cast=poker_cast.BY_KEY,
      whys=whys() | {name: one.why for name, one in stars.items()}, urls=links, stars=stars,
      pub=poker_club.PUB, photos=photos,
    )
  )  # fmt: skip


def urls():
  """Where the ads of the clubs lead. The rest sell nothing."""
  places = {
    'tennis': clubs.TENNIS, 'open': clubs.TENNIS, 'chess': clubs.CHESS, 'park': clubs.CHESS,
    'marathon': clubs.MARATHON, 'warcraft': clubs.WARCRAFT,
  }  # fmt: skip
  return {key: url_of(club) for key, club in places.items()}


def whys():
  """What each of the ads was about, for whoever wasn't born yet."""
  young = _('Για τους μικρότερους:')
  return {
    'phone': '%s %s' % (young, _('ήταν κινητό, και έκανε τηλεφωνήματα.')),
    'online': '%s %s' % (young, _('το ίντερνετ έκανε θόρυβο, και έπεφτε μόλις σήκωνε κάποιος το τηλέφωνο.')),
    'video': '%s %s' % (young, _('τις ταινίες τις πήγαινες πίσω. Με τα πόδια, ως τη Δευτέρα.')),
    'masher': '%s %s' % (young, _('στις τρεις το πρωί αγόραζες από την τηλεόραση ό,τι να ’ναι.')),
    'musical': '%s %s' % (young, _('είναι σαν σειρά, αλλά δεν έχει παύση.')),
    'camera': '%s %s' % (young, _('οι φωτογραφίες έβγαιναν σε μία εβδομάδα. Πλήρωνες και τις κουνημένες.')),
    'pet': '%s %s' % (young, _('ζητούσε προσοχή όλη μέρα, όπως οι ειδοποιήσεις σας, αλλά αυτό πέθαινε.')),
    'player': '%s %s' % (young, _('χίλια τραγούδια, και τα είχες διαλέξει ένα ένα.')),
    'taxi': _('Αυτή δεν έχει ηλικία: απόψε γυρνάμε με ταξί.'),
    'pub': _('Μια παμπ στη γωνία. Υπόγειο δεν έχει.'),
    'tennis': _('Τένις: ένας απέναντι, και μια βαθμολογία που δεν ξεχνάει. Εδώ είναι όλοι.'),
    'open': _('Ο τελευταίος τελικός τους, τον Σεπτέμβριο του 2002. Εμείς παίζουμε ακόμη.'),
    'chess': _('Σκάκι: πέντε λεπτά η παρτίδα, και παίζεται και με παντόφλες.'),
    'park': _('Σκάκι: στα παγκάκια της πλατείας παίζουν με όποιον κάτσει. Εμείς το ίδιο.'),
    'marathon': _('Ο Μαραθώνιος της Νέας Υόρκης έχει πέντε συνοικίες. Στο club τρέχουμε και λιγότερα.'),
    'live': _('Όταν παίζει κάποιος από εμάς τένις, το κανάλι γυρίζει εκεί μόνο του.'),
    'warcraft': _('Το καλοκαίρι του 2002 σε ένα ίντερνετ καφέ. Έτσι αρχίσαμε.'),
    poker_press.SQUARE: _('Παραμονή Πρωτοχρονιάς στη Νέα Υόρκη, αρχές της δεκαετίας του 2000.'),
    poker_press.SPLIT: _('Όλα την ίδια στιγμή. Έτσι μια σειρά έκανε την τηλεόραση σινεμά.'),
    poker_press.PAGE: _('Τα κουτσομπολιά τα διάβαζες στο περίπτερο, και το πρωί ήταν ήδη χθεσινά.'),
    poker_press.POST: _('Το Chipper βγήκε το 2006. Απόψε κάνουμε πως δεν το ξέρουμε.'),
    poker_press.VOICE: _('Όποιος ήταν ξύπνιος έγραφε κάτι. Αυτό δεν άλλαξε.'),
    poker_press.PAPER: _('Εφημερίδα: τα νέα της προηγούμενης μέρας, και λέρωνε τα δάχτυλα.'),
  }  # fmt: skip


@app.route('/tv/night/hat/', methods=['POST'])
def tv_night_hat():
  """A tap on themselves gives them another hat."""
  user_db, show = live.me_db(), on_now()
  if show and user_db and live.LiveForm().validate_on_submit():
    who = str(user_db.key.id())

    def change(values):
      rack = hats()
      at = rack.index(hat_of(who, values['hats']))
      values['hats'][who] = rack[(at + 1) % len(rack)]
      return True

    keep(show, change)
  return tv_night()


@app.route('/tv/night/whistle/', methods=['POST'])
def tv_night_whistle():
  """Everybody outside hears it, and nobody at the table."""
  user_db, show = live.me_db(), on_now()
  if show and user_db and live.LiveForm().validate_on_submit():
    who, now = str(user_db.key.id()), time.time()
    heard = whistles(show)
    if now - heard.get(who, 0) >= LOUD:
      heard[who] = now
      memcache.set('poker-tv:whistles:%s' % show.ref, heard, time=2 * HEARD)
  return tv_night()


@app.route('/tv/night/cookie/<int:n>/', methods=['POST'])
def tv_night_cookie(n):
  """DA or NYET to the one who is out right now, once."""
  user_db, show = live.me_db(), on_now()
  said = flask.request.form.get('say')
  if (
    show
    and user_db
    and said in (poker_cookies.DA, poker_cookies.NYET)
    and live.LiveForm().validate_on_submit()
  ):
    cookie = cookie_of(show, user_db, kept(show))
    if cookie and cookie['out'] and cookie['out'].n == n and not cookie['said']:

      def change(values):
        values['picks'].setdefault(str(n), {})[str(user_db.key.id())] = said
        return True

      keep(show, change)
  return tv_night()


@app.route('/tv/night/demo/', methods=['POST'])
def tv_night_demo():
  """Starts the demo, or jumps to another act of it. act=stop ends it."""
  now = datetime.utcnow()
  if not poker_store.can_demo(live.me_db()) or not live.LiveForm().validate_on_submit():
    flask.abort(403)
  act = flask.request.form.get('act') or poker_tv.SQUARE
  number, _started = flask.session.get(DEMO) or (None, 0)
  if act == 'stop':
    flask.session.pop(DEMO, None)
  elif act in poker_tv.ACTS:
    start = poker_tv_demo.start_of(act, now)
    flask.session[DEMO] = (number or random.randrange(10**6, 10**7), epoch(start) / 1000)
  return flask.redirect(flask.url_for('tv_home'))


app.jinja_env.globals['can_demo_night'] = lambda: poker_store.can_demo(live.me_db())
