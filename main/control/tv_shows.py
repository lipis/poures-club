"""The shows of Poures TV: what is on between the ads (tv_spots.py). When, and on which channel,
is in tv_guide.py, the ones for the kids are in tv_kids.py, and tv_programme.py puts all of it
on a page.

A show is a handful of scenes, and a scene is a picture with a few words on it that stays for
some seconds, built like an ad: a template in templates/tv/show/ and its look in tv-shows.css.
Each show has a function here that takes a Viewer and gives its scenes one by one. When it
gives none it isn't on, and one that breaks is only a show that nobody sees.

Everybody watches the same shows. They are made once, as for a viewer without an account, and
kept for some minutes (tv_programme.py): so nothing that a stranger may not see can get into one,
whoever asks first. Two things differ. The bets, which some of us have no sign of on the site
either (viewer.sees_bets), and poker, which nobody outside hears of (is_closed).

Three rules for what is in them:

1. It is what the site says to everybody anyway, or a joke that nobody can take for news.
2. Where somebody is, what hurts them and why they stopped playing are only their own words.
   The paparazzi have what is on the site, and whoever is watching: them they catch on their
   own sofa, and how long they have been there is known to their browser alone.
3. Poker is New York. It is only on for us, and even then there are only characters in it
   (poker_persona.masked()): no name of ours and no money, and no night and no place either but
   the one that has a trailer (tv_reunion.py).

A trailer is a show too. Nobody of ours is named in one, unless the film is about two rivals
and their matches."""

import collections
from datetime import date
import importlib
import itertools
import random

import flask

from bet import BEST_OF
import bets
import camps
import chess_club
import club_elo
import clubs
import config
import flyers
import former
import garmin_club
import gigs
from i18n import format_date
from i18n import format_number
from i18n import gettext as _
from i18n import plural
import live_store
import match_cache
import match_photos
import match_point
import model
from once import once
import poker_persona
import poker_store
import replays
import slam_race
import slam_store
import slams
import teams
import tracks

from . import live
from . import tv_replay
from . import tv_spots
from . import tv_virtual
from .bet import bet_url
from .bet import dinner_url
from .camps import name_of as camp_name
from .flyers import about_flyer
from .gigs import about_gig
from .gigs import on_tv as gigs_on_tv
from .history import garmin_members
from .match_photo import photo_url
from .progress import elo_history
from .tracks import about_track
from .tv_spots import days_ago
from .tv_spots import h2h_url
from .tv_spots import match_line
from .tv_spots import match_show
from .tv_spots import match_url
from .tv_spots import ranked
from .watch import linked
from .welcome import rank_moves

# Days. How far back a show looks.
WEEK = 7
RESULTS = 60  # the last matches
SEEN = 60  # the paparazzi
ROWS = 5  # of a table on the screen
SAID = 4  # answers in one press conference
BILLS = 3
PLATES = 4  # bets that are on, in one show
NEXT = 4  # matches of a cup that can be played now
PLAYERS, CREW = 3, 2  # of the Finals and of everybody else, on their way to them
POSTERS = SONGS = 4  # of the band, and as many flyers
JUMPS = 5
# When the tour is on the hills (it ends before Christmas does), and on the beach.
SKI = ((12, 28), (1, 6))
BEACH = ((6, 15), (8, 31))
CLUB_NAMES = {key: name for key, _icon, name in clubs.CLUBS}

# name: in the guide. tag: what kind of a show it is, in English like everything on the boards.
# icon: of Bootstrap Icons. is_film: a trailer, which begins without the name of a show.
# is_closed: only for us, as everything about poker is.
Show = collections.namedtuple('Show', 'name title tag icon is_film is_closed build')
# kind: of its template. url: where a tap goes. line: all of it in one line, under the screen.
# show: what its template asks for.
Scene = collections.namedtuple('Scene', 'kind seconds url line show')
# A line of a table. face: the address of a picture, or a character of New York.
Row = collections.namedtuple('Row', 'mark face name value move look', defaults=(None, ''))

SHOWS = {}


def show(name, title, tag, icon, is_film=False, is_closed=False):
  """Puts a function on the list, as the show of this name."""

  def add(build):
    SHOWS[name] = Show(name, title, tag, icon, is_film, is_closed, build)
    return build

  return add


def scene(kind, seconds=9, url='', line='', **shown):
  return Scene(kind, seconds, url, line, shown)


def words(head, line='', *, top='', icon='', seconds=8, url='', **shown):
  """Nothing but words, big ones."""
  said = ' '.join(part for part in (head, line) if part)
  return scene('words', seconds, url, said, head=head, text=line, top=top, icon=icon, **shown)


def from_spot(name, viewer):
  """An ad that is news enough for a show, when there is one."""
  kind = next((kind for kind in tv_spots.KINDS if kind.name == name), None)
  one = tv_spots.spot_of(kind, viewer) if kind else None
  if one:
    yield as_scene(one)


def as_scene(one):
  """A tv_spots.Spot between the pictures of a show."""
  return Scene('spot', one.seconds, one.url, one.news, dict(one.show, spot=one.kind))


def dice_of(viewer, name):
  """The luck of the day: the same show all day, and another one tomorrow."""
  return random.Random('%s %s' % (viewer.today.isoformat(), name))


def face(user_db, size=320):
  return user_db.avatar_url_size(size)


def name_of(user_db):
  return user_db.nickname or user_db.name


###############################################################################
# What more than one show has
###############################################################################
def story(match_db, seconds=11):
  """A match the way the papers have it: its photo if somebody took one, or the two of them."""
  match = importlib.import_module('control.match')
  dbs = former.members([match_db.player1_key, match_db.player2_key])
  head, _star = match.headline_of(match_db, dbs, match.stake_of(match_db), match.sets_of(match_db))
  shown = match_show(match_db)
  photo_db = next(iter(match_photos.of(match_db)), None)
  return scene(
    'story',
    seconds,
    match_url(match_db),
    '%s: %s' % (match_line(shown), head),
    head=head,
    rows=shown['rows'],
    draw=shown['draw'],
    day=match_db.date,
    surface=match_db.surface,
    photo=photo_url(photo_db) if photo_db else '',
  )


def duel(
  first_db, second_db, head, line='', *, url='', top='', marks=('', ''), seconds=10, **shown
):
  """Two of us on the two sides of the screen. url: where it leads, when that isn't what there is
  between them."""
  return scene(
    'duel',
    seconds,
    url or h2h_url(first_db, second_db),
    '%s – %s. %s' % (name_of(first_db), name_of(second_db), head),
    dbs=[first_db, second_db],
    marks=marks,
    top=top,
    head=head,
    text=line,
    **shown,
  )


def table(head, rows, *, sub='', url='', seconds=12):
  return scene('table', seconds, url, head, head=head, sub=sub, rows=rows)


def has_a_page(user_db):
  """Whoever was deleted has neither a page nor a head-to-head."""
  return bool(getattr(user_db, 'username', ''))


def pairs(match_dbs):
  """[((one, another), how many times)] of whoever met in these matches, the most first."""
  met = collections.Counter(
    frozenset((match_db.player1_key, match_db.player2_key)) for match_db in match_dbs
  )
  found = []
  for pair, count in met.most_common(12):
    dbs = former.members(sorted(pair, key=lambda key: key.id()))
    if len(dbs) == 2 and all(map(has_a_page, dbs)):
      found.append((dbs, count))
  return found


def since(viewer, days):
  """The matches of the last so many days, the oldest first."""
  return [db for db in match_cache.matches() if 0 <= days_ago(viewer, db.date) < days]


def is_between(today, first, last):
  """Whether today is between two days of the year, New Year's Eve in the middle or not."""
  day = (today.month, today.day)
  return first <= day <= last if first <= last else day >= first or day <= last


###############################################################################
# The news and the bets
###############################################################################
@show('news', 'Οι ειδήσεις', 'NEWS', 'megaphone-fill')
def news(viewer):
  """The last match, the ranking, the other clubs and the weather, as every evening."""
  yield from at_the_table(viewer)
  yield from from_spot('news', viewer)
  matches = match_cache.matches()
  if matches and days_ago(viewer, matches[-1].date) <= tv_spots.NEWS:
    yield story(matches[-1])
  yield from the_ranking()
  yield from in_brief(viewer)
  yield from from_spot('weather', viewer)


def the_ranking():
  top = ranked()[:ROWS]
  if len(top) < 3:
    return
  moves = rank_moves(ranked(), elo_history())
  rows = [
    Row(db.place, face(db, 96), name_of(db), format_number(db.elo), moves.get(db.username))
    for db in top
  ]
  yield table(_('Η κατάταξη σήμερα'), rows, sub='Elo', url=flask.url_for('welcome'))


def in_brief(viewer):
  """One line from each of the other clubs, out of their ads."""
  found = []
  for name in ('chess', 'run', 'ride'):
    for one in from_spot(name, viewer):
      club = next(kind.club for kind in tv_spots.KINDS if kind.name == name)
      found.append((name, CLUB_NAMES[club], one.line))
  if len(found) > 1:
    yield scene('brief', 11, line=_('Και από τα άλλα club'), rows=found)


@show('decider', 'Ένας αγώνας ακόμα', 'MATCH POINT', 'lightbulb-fill')
def decider(viewer):
  """Where every cup and every bet stands, and first of all what the next match can end
  (match_point.py): the red light in the corner is on for the same ones."""
  cups = match_point.cups_on()
  on = match_point.bets_on() if viewer.sees_bets else []
  if not cups and not on:
    return
  is_light = bool(match_point.points(viewer.sees_bets))
  if is_light:
    head = _('Άναψε το κόκκινο φως')
    line = _('Ο επόμενος αγώνας μπορεί να βγάλει νικητή. Ως τότε δεν σβήνει.')
  else:
    head, line = _('Πού βρισκόμαστε'), _('Τα κύπελλα και τα στοιχήματα, όπως είναι σήμερα.')
  yield words(head, line, icon='lightbulb-fill', seconds=7, is_light=is_light)
  for cup in cups:
    yield last_two(cup) if match_point.is_last(cup) else still_on(cup)
  for shown in on[:PLATES]:
    yield plates(shown)


def last_two(cup):
  """The final, and nothing after it."""
  final, url = slams.final(cup.rounds), flask.url_for('slam_view', ref=cup.slam.ref)
  people = slam_store.people([final['a'], final['b']])
  sets = (final['sets_a'], final['sets_b'])
  shown = duel(
    people[final['a']],
    people[final['b']],
    _('Ο επόμενος αγώνας δίνει κύπελλο'),
    cup.slam.name,
    top='Final',
    marks=sets if any(sets) else ('', ''),
    icon='trophy-fill',
    seconds=11,
    is_point=True,
  )
  return shown._replace(url=url)


def still_on(cup):
  """What can be played now, the round of each and who is in it."""
  people = slam_store.people([slot[side] for _n, slot in cup.left for side in ('a', 'b')])
  rows = []
  for n, slot in cup.left[:NEXT]:
    text, blanks = slams.round_label(cup.rounds, n)
    rows.append((_(text, **blanks), people[slot['a']], people[slot['b']]))
  left = sum(slot['state'] not in slams.FINAL_STATES for slot in slams.all_slots(cup.rounds))
  line = _('Μένει ένας αγώνας') if left == 1 else _('Μένουν {n} αγώνες', n=left)
  return scene(
    'next',
    11,
    flask.url_for('slam_view', ref=cup.slam.ref),
    '%s. %s' % (cup.slam.name, line),
    head=cup.slam.name,
    sub=line,
    rows=rows,
  )


def plates(shown):
  """A bet: every piece of food on somebody's plate is a set that they still need."""
  left, is_point = shown.now['left'], shown.now['one_match']
  if is_point:
    close = [n for n in (0, 1) if left[n] <= BEST_OF]
    head = _('Ο επόμενος αγώνας μπορεί να το κρίνει')
    line = _('Και οι δύο μυρίζουν ήδη το δείπνο.')
    if len(close) == 1:
      name, sets = name_of(shown.players[close[0]]), left[close[0]]
      line = _('Ένα σετ ακόμα, και κερνάει: {name}', name=name)
      if sets > 1:
        line = _('{n} σετ ακόμα, και κερνάει: {name}', n=sets, name=name)
  else:
    head = _('Μέρα {n}', n=shown.days)
    line = _('Όποιος αδειάσει πρώτος το πιάτο του, κερνάει το δείπνο.')
  food = tv_spots.food_show(shown)
  return scene(
    'plates',
    11,
    bet_url(shown),
    '%s. %s' % (' – '.join(map(name_of, shown.players)), head),
    top=_(food['food'].prize),
    head=head,
    text=line,
    is_point=is_point,
    rows=[
      (user_db, food['food'].pieces[n].name, shown.now['pieces'][n], left[n])
      for n, user_db in enumerate(shown.players)
    ],
  )


@show('morning', 'Καλημέρα', 'GOOD MORNING', 'cup-hot-fill')
def morning(viewer):
  """The weather, before anybody has looked out of a window."""
  dice = dice_of(viewer, 'morning')
  line = dice.choice(
    (
      _('Ο καφές είναι έτοιμος. Οι αρθρώσεις όχι.'),
      _('Σήμερα θα πάμε για τρέξιμο. Λέμε τώρα.'),
      _('Κανείς δεν έχασε Elo στον ύπνο του.'),
    )
  )
  yield words(_('Καλημέρα!'), line, icon='cup-hot-fill', seconds=6, is_clock=True)
  yield from from_spot('weather', viewer)


@show('press', 'Συνέντευξη Τύπου', 'PRESS', 'mic-fill')
def press_room(viewer):
  """What they really said after their matches (press.py), the last ones first. When nobody has
  said anything yet, the chair is there and the reporter waits."""
  quote_dbs = model.MatchQuote.query().order(-model.MatchQuote.created).fetch(2 * SAID)
  known = {match_db.key: match_db for match_db in match_cache.matches()}
  told = 0
  for quote_db in quote_dbs:
    match_db, user_db = known.get(quote_db.match_key), quote_db.user_key.get()
    if not match_db or not user_db or not user_db.active or told == SAID:
      continue
    told += 1
    shown = match_show(match_db)
    yield scene(
      'press',
      11,
      match_url(match_db),
      '%s: %s' % (name_of(user_db), _('«{line}»', line=quote_db.answer)),
      db=user_db,
      question=_(quote_db.question),
      answer=quote_db.answer,
      score=match_line(shown),
    )
  if not told:
    yield scene(
      'press', 10, line=_('Κανείς δεν ήρθε ακόμα. Η καρέκλα δεν κάνει δηλώσεις.'), db=None
    )


@show('dinner', 'Ο λογαριασμός', 'BETS', 'receipt')
def dinner(viewer):
  """The bets: what is on the table now, who paid, who hasn't yet, and what they ate."""
  yield from at_the_table(viewer)
  if not viewer.sees_bets:
    return
  every = bets.everything()
  yield from from_spot('bet', viewer)
  for shown in every:
    if shown.stage == 'chicken':
      other = next(db for db in shown.players if db.key != shown.turn.key)
      yield words(
        _('Κότα!'),
        _(
          'Δεν το παίζει: {name}. Το πρότεινε: {other}.',
          name=name_of(shown.turn),
          other=name_of(other),
        ),
        icon='egg-fill',
        url=bet_url(shown),
      )
      break
  # A dinner of somebody who said no to the paparazzi isn't told in any way.
  over = [one for one in every if one.stage == 'over' and bets.comment(one) is not False]
  over.sort(key=lambda shown: shown.now['day'], reverse=True)
  for shown in over[:BILLS]:
    yield from the_bill(shown)


def at_the_table(viewer, said_yes=True):
  """The dinner that is on now, or was a moment ago (dinner_news.py): with a yes everything
  that they let out, and after a no a photo of nobody. That one would look as if it said who
  next to anybody's name, so it asks to be on its own."""
  for one in from_spot('dinner_news', viewer):
    if bool(one.show.get('two')) == said_yes:
      yield one


def the_bill(shown):
  """Who pays, and the picture of what they ate. Where that was is for the ones who said yes
  to the paparazzi. When somebody else took the bill in the end, only the table knows it."""
  host_db, guest_db = bets.winner(shown), bets.loser(shown)
  first = shown.players.index(host_db)
  has_place, has_picture = bets.is_on_tv(shown), bets.is_picture_on_tv(shown)
  paid, place = shown.dinner, tv_spots.food_show(shown)['place'].name if has_place else ''
  if bets.treat_of(shown):
    return
  line = _('Κερνάει: {name}', name=name_of(host_db))
  yield scene(
    'bill',
    11,
    bet_url(shown),
    ', '.join(part for part in (line, place) if part),
    host=host_db,
    guest=guest_db,
    sets=[shown.now['sets'][first], shown.now['sets'][1 - first]],
    goals=[shown.goals[first], shown.goals[1 - first]],
    place=place,
    day=shown.now['day'],
    paid=bool(paid),
    late=0 if paid else bets.owed_days(shown),
  )
  if paid and has_picture:
    yield scene(
      'polaroid',
      10,
      bet_url(shown),
      _('Το δείπνο έγινε. Υπάρχουν αποδείξεις.'),
      photo=dinner_url(shown),
      name=place,
      day=slam_store.local_date(paid.created),
    )


###############################################################################
# The paparazzi
###############################################################################
@show('paparazzi', 'Παπαράτσι', 'EXCLUSIVE', 'camera-fill')
def paparazzi(viewer):
  """Off the court. Who was seen with whom is their matches, and whoever is watching gets
  caught as well."""
  yield from at_the_table(viewer)
  dice = dice_of(viewer, 'paparazzi')
  close = [(dbs, count) for dbs, count in pairs(since(viewer, SEEN)) if count > 1]
  if close:
    dbs, count = dice.choice(close[:3])
    names = ' & '.join(name_of(db) for db in dbs)
    yield scene(
      'snap',
      11,
      h2h_url(*dbs),
      _('{names}: πάλι μαζί', names=names),
      faces=[face(db) for db in dbs],
      top=names,
      head=_('Πάλι μαζί!'),
      text=_('{n} φορές σε δύο μήνες. «Είμαστε μόνο αντίπαλοι», λένε.', n=count),
    )
  floors = [db for db in ranked() if db.seen]
  lost = [db for db in floors if tv_spots.RUSTY <= days_ago(viewer, db.seen) < 365]
  if lost:
    user_db = dice.choice(lost)
    yield scene(
      'snap',
      11,
      flask.url_for('player_profile', username=user_db.username),
      _('Αγνοείται ρακέτα: {name}', name=name_of(user_db)),
      faces=[face(user_db)],
      top=name_of(user_db),
      head=_('Χωρίς ρακέτα!'),
      text=_('Εδώ και {n} μέρες. Η ρακέτα δεν σχολιάζει.', n=days_ago(viewer, user_db.seen)),
      is_far=True,
    )
  if floors:
    user_db = floors[0]
    yield scene(
      'snap',
      10,
      flask.url_for('player_profile', username=user_db.username),
      _('Το No. 1 στον καθρέφτη: {name}', name=name_of(user_db)),
      faces=[face(user_db)],
      top=name_of(user_db),
      head=_('Το No. 1 σε προσωπική στιγμή'),
      text=dice.choice(
        (
          _('Κοίταζε την κατάταξη. Πάλι.'),
          _('Έπλενε μόνο του τα μπλουζάκια του.'),
          _('Εξηγούσε το Elo σε έναν ταξιτζή.'),
        )
      ),
    )
  # The browser knows since when they have been sitting there, and tells nobody.
  yield scene('sofa', 11, line=_('Κι εσύ. Ναι, εσύ, στον καναπέ.'))
  yield from at_the_table(viewer, said_yes=False)


@show('wild', 'Άγρια ζωή', 'WILDLIFE', 'binoculars-fill')
def wild(viewer):
  """A documentary about a rare animal, with a very calm voice."""
  busy = collections.Counter(
    key for db in since(viewer, 30) for key in (db.player1_key, db.player2_key)
  ).most_common(1)
  yield scene(
    'wild',
    9,
    line=_('Ο Πουρές του καναπέ'),
    latin='Puresus sofaensis',
    head=_('Ο Πουρές του καναπέ'),
    text=_(
      'Κινείται σπάνια, και μόνο για το τηλεχειριστήριο. Αν δεν τον ενοχλήσεις, βλέπει τρία σετ.'
    ),
    icon='tv',
  )
  if busy and busy[0][1] > 1:
    [user_db] = former.members([busy[0][0]])
    if has_a_page(user_db):
      yield scene(
        'wild',
        10,
        flask.url_for('player_profile', username=user_db.username),
        name_of(user_db),
        latin='Puresus courtensis',
        head=name_of(user_db),
        text=_(
          'Στο φυσικό του περιβάλλον. Εμφανίστηκε {n} φορές σε έναν μήνα, πάντα με ρακέτα.',
          n=busy[0][1],
        ),
        face=face(user_db),
      )
  _key, _name, best = tv_spots.best_of(clubs.CYCLING, 'climb', 'farthest')
  if best and best['member']:
    yield scene(
      'wild',
      10,
      flask.url_for('club_cycling'),
      name_of(best['member']),
      latin='Puresus montanus',
      head=name_of(best['member']),
      text=_('Ανεβαίνει βουνά χωρίς λόγο. Οι επιστήμονες έχουν σταματήσει να ρωτάνε.'),
      face=face(best['member']),
    )
  yield scene(
    'wild',
    9,
    line=_('Ο νυχτόβιος Πουρές'),
    latin='Puresus nocturnus',
    head=_('Ο νυχτόβιος Πουρές'),
    text=_('Κοιμάται την ώρα που ξυπνάς. Τρέφεται με ό,τι βρει στο ψυγείο.'),
    icon='moon-fill',
  )


###############################################################################
# Tennis
###############################################################################
@show('finals', 'Ο δρόμος για τα Finals', 'ROAD TO THE FINALS', 'trophy-fill')
def finals(viewer):
  """The Race, and each of the ones who play the Finals with their own team."""
  year = slam_race.season(viewer.today) or viewer.today.year
  points = {entry['player'].id(): entry['points'] for entry in slam_store.race(year)}
  order = [user_id for user_id in slam_store.race_order(year) if points.get(user_id)]
  if len(order) < 3:
    return
  people, finals_db = slam_store.people(order), slam_store.finals(year)
  places = finals_db.places if finals_db and finals_db.places else None
  places = places or slam_race.suggested_places(len(order))
  name, url = slam_store.finals_name(year), flask.url_for('race', year=year)
  if finals_db:
    url = flask.url_for('slam_view', ref=finals_db.ref)
  yield words(name, where_it_is(viewer, finals_db, year), icon='trophy-fill', seconds=8, url=url)
  rows = [
    Row(n, face(people[user_id], 96), name_of(people[user_id]), format_number(points[user_id]))
    for n, user_id in enumerate(order, 1)
  ]
  rows = [row._replace(look='is-in' if n < places else 'is-out') for n, row in enumerate(rows)]
  # The last one in and the first one out are the ones that matter.
  start = max(0, places - ROWS + 1)
  yield table(
    _('Το Race'),
    rows[start : start + ROWS],
    sub=_('Οι {n} πρώτοι παίζουν στα Finals', n=places),
    url=flask.url_for('race', year=year),
  )
  # Two of them every day, with their people.
  chosen = list(enumerate(order[:places], 1))
  dice_of(viewer, 'finals').shuffle(chosen)
  for place, user_id in sorted(chosen[:3]):
    yield contender(people[user_id], place, points[user_id])


@show('camps', 'Πού είναι όλοι;', 'ON TOUR', 'geo-alt-fill')
def on_tour(viewer):
  """Everybody gets ready for the Finals somewhere, and with somebody (camps.py). A postcard
  from some of them, other ones every day. About whoever hasn't said where they are it is only
  what the paparazzi heard."""
  dice, chosen = dice_of(viewer, 'camps'), []
  for found, most in ((camps.contenders(), PLAYERS), (camps.others(), CREW)):
    chosen += sorted(dice.sample(found, min(most, len(found))), key=found.index)
  for one in chosen:
    # Who coaches them is for the air once it is signed.
    is_signed = bool(one.call) and not one.call.job.is_open
    place = camp_name(one.where.camp, inside=one.where.rumour)
    head = _('Μάλλον {place}', place=place) if one.where.rumour else place
    yield scene(
      'camp',
      11,
      flask.url_for('player_profile', username=one.user_db.username),
      '%s: %s' % (name_of(one.user_db), head),
      one=one,
      head=head,
      coach=one.call.job.worker if is_signed else None,
    )


def event_on():
  """The Slam that all of this is about now, for the looks of the channel: the one that is
  on or takes names, the Finals from the day that they are set up, and for two weeks the last
  one that was played. None between them."""
  return slam_store.running() or slam_store.running_finals() or slam_store.current()


def where_it_is(viewer, finals_db, year):
  """How far the Finals are, in one line."""
  if not finals_db:
    left = slam_race.days_left(year, viewer.today)
    if left:
      return _('Μένει μία μέρα') if left == 1 else _('Μένουν {n} μέρες', n=left)
    return _('Οι θέσεις έκλεισαν. Τώρα όλοι κάνουν ότι δεν προπονούνται.')
  if finals_db.status == 'finished':
    [champion_db] = former.members([finals_db.champion_key]) if finals_db.champion_key else [None]
    return _('Το κύπελλο έχει όνομα: {winner}', winner=name_of(champion_db)) if champion_db else ''
  if finals_db.status == 'playing':
    return _('Παίζονται τώρα')
  day = slam_store.local_date(finals_db.draw_at) if finals_db.draw_at else None
  if day and day >= viewer.today:
    return _('Κλήρωση: {day}', day=format_date(day, 'weekday'))
  return _('Οι θέσεις έκλεισαν. Τώρα όλοι κάνουν ότι δεν προπονούνται.')


def contender(user_db, place, points):
  """One of them, as the tour has its players: flag, points and who sits in their box."""
  jobs = [job for job in teams.box(user_db) if job.worker]
  return scene(
    'card',
    11,
    flask.url_for('player_profile', username=user_db.username),
    '#%d %s' % (place, name_of(user_db)),
    db=user_db,
    flag=teams.flag_of(user_db),
    place=place,
    points=points,
    team=[(job.role, job.worker) for job in jobs[:3]],
  )


@show('courts', 'Στα γήπεδα', 'RESULTS', 'newspaper')
def courts(viewer):
  """The last matches as the papers have them, and nothing more: there is a score, and that is
  news. What can be played again has shows of its own."""
  for match_db in since(viewer, RESULTS)[-4:][::-1]:
    yield story(match_db, 10)


@show('replay', 'Πόντο πόντο', 'REPLAY', 'rewind-fill')
def replay(viewer):
  """A whole match, from the first serve to the last word of the umpire. Another one every
  day."""
  yield from again(viewer, replays.of_the_day(viewer.today, is_final=False))


@show('classics', 'Μεγάλοι τελικοί', 'REPLAY', 'trophy-fill')
def classics(viewer):
  """The same, and there is a cup at the end of it."""
  yield from again(viewer, replays.of_the_day(viewer.today, is_final=True))


@show('highlights', 'Στιγμιότυπα', 'HIGHLIGHTS', 'film')
def highlights(viewer):
  """The points that decided the last match, and the score that each of them made."""
  yield from again(viewer, replays.last(), is_short=True)


def again(viewer, one, is_short=False):
  """A replays.Replay between the two who play it and how it ended."""
  live_db = live_store.by_ref(one.ref) if one else None
  if live_db and replays.is_one(live_db):
    yield from whole(live_db, one.cup, one.day, is_short)


def whole(live_db, cup='', day=None, is_short=False):
  shown, day = live.show(live_db), day or slam_store.local_date(live_db.created)
  names, slam = ' – '.join(shown['names']), tv_replay.cup_of(shown, cup)
  dbs, url = [side['db'] for side in shown['sides']], ''
  if live_db.off_tour or not all(map(has_a_page, dbs)):
    url = live.live_url(live_db)
  if slam and slam['final']:
    top, head = slam['round'], slam['name']
  elif slam:
    top, head = slam['name'], slam['round']
  else:
    top = 'Off tour' if live_db.off_tour else _('Όπως παίχτηκε')
    head = format_date(day, 'long')
  line = (
    _('Μόνο οι πόντοι που έκριναν τον αγώνα.')
    if is_short
    else _('Όλοι οι πόντοι, από τον πρώτο ως τον τελευταίο. Αν ξέρεις ποιος κέρδισε, μην το πεις.')
  )
  yield duel(*dbs, head, line, url=url, top=top, seconds=7)
  yield scene(
    'replay',
    tv_replay.film(live_db, is_short)['length'],
    line='%s, %s' % (names, head),
    address=tv_replay.address(live_db, is_short),
    surface=live_db.surface,
    look=live_db.look,
    sign='HIGHLIGHTS' if is_short else 'REPLAY',
  )
  yield scene(
    'sets',
    9,
    live.live_url(live_db),
    names,
    sides=shown['sides'],
    columns=shown['columns'],
    surface=live_db.surface,
    look=live_db.look,
    views=live_store.crowd(live_db).views,
  )


@show('virtual', 'Αγώνας υπό κατασκευή', 'VIRTUAL', 'cone-striped')
def virtual(viewer):
  """Two potatoes on a court that isn't ready yet, for as long as there is no match of ours to play
  again, and whenever somebody puts it on (tv_virtual.py)."""
  yield scene(
    'virtual',
    tv_virtual.film(viewer.today.toordinal())['length'],
    line=_('Εικονικός. Κανείς δεν παίζει τώρα, και δεν μετράει πουθενά.'),
    address=tv_virtual.address(viewer.today.toordinal()),
  )


@show('rivals', 'Οι αιώνιοι', 'RIVALS', 'lightning-charge-fill')
def rivals(viewer):
  """Two pairs that can't stop."""
  h2h = importlib.import_module('control.h2h')
  known = [(dbs, count) for dbs, count in pairs(match_cache.matches()) if count >= tv_spots.RIVALS]
  chosen = known[:6]
  dice_of(viewer, 'rivals').shuffle(chosen)
  for (first_db, second_db), count in chosen[:2]:
    match_dbs, first, second = h2h.h2h_record(first_db, second_db)
    last = [None if db.player1_sets == db.player2_sets else db.player1_key for db in match_dbs[:5]]
    yield duel(
      first_db,
      second_db,
      _('{n} αγώνες, και κανείς δεν χόρτασε', n=count),
      top=_('Σετ μεταξύ τους'),
      marks=(first, second),
      # The last five, the oldest first, by who won: 0, 1 or None.
      form=[None if key is None else int(key == second_db.key) for key in reversed(last)],
      seconds=11,
    )


@show('archive', 'Από το αρχείο', 'ARCHIVE', 'clock-history')
def archive(viewer):
  """This day in another year, and the very first one."""
  yield from from_spot('archive', viewer)
  yield from from_spot('wanted', viewer)
  matches = match_cache.matches()
  if matches:
    first = story(matches[0], 10)
    top = _('Ο πρώτος αγώνας που γράφτηκε ποτέ')
    yield first._replace(show=dict(first.show, top=top, is_old=True))


@show('week', 'Η εβδομάδα που πέρασε', 'THE WEEK', 'calendar-week-fill')
def week(viewer):
  """For whoever can't sleep: all that happened since the last time they couldn't."""
  recent = since(viewer, WEEK)
  sets = sum((db.player1_sets or 0) + (db.player2_sets or 0) for db in recent)
  count = len(recent)
  if not count:
    line = _('Ούτε ένας αγώνας. Οι ρακέτες κοιμούνται, κοιμήσου κι εσύ.')
    yield words(_('Ησυχία'), line, icon='moon-stars-fill')
  else:
    yield words(
      '%d %s' % (count, plural(count, 'αγώνας', 'αγώνες')),
      _('{n} σετ σε μία εβδομάδα. Μερικά ήταν και ωραία.', n=sets),
      top=_('Οι τελευταίες {n} μέρες', n=WEEK),
      icon='calendar-week-fill',
    )
    rows = []
    for match_db in recent[-ROWS:][::-1]:
      shown = match_show(match_db)
      (first_db, first), (second_db, second) = shown['rows']
      rows.append((first_db, first, second_db, second, match_db.date))
    yield scene('results', 13, line=_('Τα αποτελέσματα'), rows=rows)
    yield from climber(viewer)
    yield story(recent[-1])
  yield from in_brief(viewer)


def climber(viewer):
  """Whoever won the most Elo in these days."""
  gains = collections.Counter()
  for match_db in since(viewer, WEEK):
    gains[match_db.player1_key] += match_db.elo1_diff or 0
    gains[match_db.player2_key] += match_db.elo2_diff or 0
  best = gains.most_common(1)
  if best and best[0][1] >= 1:
    [user_db] = former.members([best[0][0]])
    if has_a_page(user_db):
      yield scene(
        'hero',
        9,
        flask.url_for('player_profile', username=user_db.username),
        '%s, +%d Elo' % (name_of(user_db), round(best[0][1])),
        db=user_db,
        value='+%d' % round(best[0][1]),
        unit='Elo',
        top=_('Η άνοδος της εβδομάδας'),
      )


def in_metres(n):
  return '%d %s' % (n, plural(n, 'μέτρο', 'μέτρα'))


@show('ski', 'Οι τέσσερις λόφοι', 'SKI JUMPING', 'snow')
def ski(viewer):
  """What every sports channel has at New Year: they jump from a hill, one after the other. A
  metre is a point of Elo that they won in the year, so nobody has to buy skis."""
  if not is_between(viewer.today, *SKI):
    return
  year = viewer.today.year if viewer.today.month == 12 else viewer.today.year - 1
  start, end = date(year, 1, 1).isoformat(), date(year, 12, 31).isoformat()
  jumps = []
  for user_db in ranked():
    days = [(day, elo) for day, elo in elo_history().get(user_db.key) or [] if day <= end]
    before = [elo for day, elo in days if day < start]
    if days and days[-1][0] >= start:
      jumps.append((round(days[-1][1] - (before[-1] if before else config.START_ELO)), user_db))
  jumps.sort(key=lambda jump: -jump[0])
  up = [jump for jump in jumps if jump[0] > 0][:JUMPS]
  if len(up) < 3:
    return
  yield words(
    _('Οι τέσσερις λόφοι'),
    _('Ένα μέτρο για κάθε Elo που κέρδισαν μέσα στο {year}. Χωρίς σκι.', year=year),
    icon='snow',
    url=flask.url_for('progress'),
  )
  best = up[0][0]
  for n, (metres, user_db) in enumerate(up[:3][::-1]):
    yield scene(
      'hill',
      9,
      flask.url_for('player_profile', username=user_db.username),
      '%s: %s' % (name_of(user_db), in_metres(metres)),
      db=user_db,
      metres=metres,
      # How far down the hill they land, out of 100.
      far=round(100 * metres / best),
      place=3 - n,
    )
  rows = [
    Row(n, face(db, 96), name_of(db), in_metres(metres)) for n, (metres, db) in enumerate(up, 1)
  ]
  yield table(_('Η κατάταξη στον λόφο'), rows, url=flask.url_for('progress'))


@show('beach', 'Στην παραλία', 'BEACH', 'sun-fill')
def beach(viewer):
  """In the summer nobody watches, so it can be on all day."""
  if not is_between(viewer.today, *BEACH):
    return
  year = viewer.today.year - 1
  months = [db for db in match_cache.matches() if db.date.year == year and 6 <= db.date.month <= 8]
  yield words(
    _('Ζωντανά από την παραλία'),
    _('Με ξύλινες ρακέτες και χωρίς κανόνες. Το Elo κάνει μπάνιο.'),
    icon='umbrella-fill',
  )
  if months:
    yield words(
      '%d %s' % (len(months), plural(len(months), 'αγώνας', 'αγώνες')),
      _('Τόσοι παίχτηκαν πέρσι το καλοκαίρι. Οι υπόλοιποι ήταν για φραπέ.'),
      icon='thermometer-sun',
    )


###############################################################################
# Late at night
###############################################################################
@show('mingles', 'Singles & Mingles', 'LATE NIGHT', 'chat-heart-fill')
def mingles(viewer):
  """Pairs who have never met. On a court, that is."""
  met = {frozenset((db.player1_key, db.player2_key)) for db in match_cache.matches()}
  active = [db for db in ranked() if db.seen and days_ago(viewer, db.seen) <= config.ACTIVE_DAYS]
  strangers = [
    (one, other)
    for n, one in enumerate(active)
    for other in active[n + 1 :]
    if frozenset((one.key, other.key)) not in met
  ]
  if not strangers:
    return
  yield words(
    'Singles & Mingles',
    _('Ζευγάρια που δεν έχουν γνωριστεί ποτέ. Σε γήπεδο, εννοούμε.'),
    icon='chat-heart-fill',
    seconds=7,
  )
  chosen = dice_of(viewer, 'mingles').sample(strangers, min(3, len(strangers)))
  for one, other in chosen:
    apart = abs(round(one.elo - other.elo))
    yield duel(
      one,
      other,
      _('Ταιριάζουν;'),
      _('Τους χωρίζουν {n} Elo και ένα φιλέ.', n=apart),
      top=_('Δεν έχουν παίξει ποτέ'),
      icon='heart-fill',
    )
  yield words(
    _('Ψάχνεις κι εσύ κάποιον για τένις;'),
    _('Εδώ είμαστε. Το Elo δεν μετράει στο πρώτο ραντεβού. Μετά μετράει.'),
    icon='envelope-heart-fill',
    url=flask.url_for('club_tour'),
  )


@show('music', 'Μουσική', 'LIVE MUSIC', 'music-note-beamed')
def music(viewer):
  """The band, wherever it plays, and only what is put on from its own room (gigs.py): the
  posters, one after the other, its songs with a flyer after each, its show at half-time and a
  line in chalk."""
  wall, dice = on_the_wall(viewer), dice_of(viewer, 'music')
  posters, songs, papers = (
    [one for one in wall if one.kind == name] for name in ('gig', 'track', 'flyer')
  )
  yield from map(as_scene, posters[:POSTERS])
  dice.shuffle(songs)
  dice.shuffle(papers)
  for pair in itertools.zip_longest(songs[:SONGS], papers[:SONGS]):
    yield from map(as_scene, filter(None, pair))
  for name in ('halftime', 'board'):
    yield from from_spot(name, viewer)


def on_the_wall(viewer):
  """All that the band has up, as ads: every concert, every song and every flyer. Between the
  shows they take turns (control/gigs.py, tracks.py and flyers.py)."""
  room_db, file = gigs_on_tv()
  if not file:
    return []
  found = [('gig', about_gig, one, file, viewer) for one in gigs.coming(room_db.gigs, viewer.today)]
  found += [('track', about_track, one, file) for one in tracks.on_air(room_db.tracks)]
  found += [('flyer', about_flyer, one, room_db, file) for one in flyers.up(room_db.flyers, file)]
  kinds, made = {kind.name: kind for kind in tv_spots.KINDS}, []
  for name, about, *what in found:
    build = lambda _viewer, about=about, what=what: about(*what)
    made.append(tv_spots.spot_of(kinds[name]._replace(build=build), viewer))
  return [one for one in made if one]


###############################################################################
# The other clubs
###############################################################################
def players_of_chess():
  members = chess_club.handles(club_elo.chess_members())
  return {handle.lower(): member for handle, _x, member in members}


@show('chess', 'Σκάκι: το τέλος', 'CHESS', 'grid-3x3-gap-fill')
def chess(viewer):
  """How the last three games ended, move by move, and who is on top."""
  known = players_of_chess()
  for game in chess_club.recent(list(known), 3):
    end = chess_club.ending(game['moves'], tv_spots.CHESS_MOVES)
    if not end:
      continue
    dbs = [known[game['white']], known[game['black']]]
    yield Scene(
      'spot',
      14,
      flask.url_for('club_chess'),
      ' – '.join(map(name_of, dbs)),
      dict(
        spot='chess',
        dbs=dbs,
        won={'1-0': 0, '0-1': 1}.get(game['result']),
        day=game['date'],
        end=end,
      ),
    )
  rows = chess_club.elo_table(chess_club.handles(club_elo.chess_members()))[:ROWS]
  if len(rows) > 2:
    yield table(
      _('Οι πρώτοι στο σκάκι'),
      [
        Row(n, face(row['member'], 96), name_of(row['member']), format_number(row['elo']))
        for n, row in enumerate(rows, 1)
      ],
      sub='Elo',
      url=flask.url_for('club_chess'),
    )


@show('champion', 'Ο τίτλος στο σκάκι', 'CHAMPIONSHIP', 'award-fill')
def champion(viewer):
  """The champion of chess and the match for the title, for as long as there is one."""
  for name in ('champion', 'title_match'):
    yield from from_spot(name, viewer)


@show('running', 'Ο τελικός του μαραθωνίου', 'RUNNING', 'stopwatch-fill')
def running(viewer):
  """The best times of everybody, all of them at the same start. They never ran it together."""
  boards = garmin_club.rankings(clubs.MARATHON, *linked(garmin_members(clubs.MARATHON)))
  board = next((board for board in boards if len(board['rows']) > 1), None)
  if board:
    rows = board['rows'][:ROWS]
    best = rows[0]['value']
    yield scene(
      'dash',
      15,
      flask.url_for('club_marathon'),
      _('Ο καλύτερος χρόνος του καθενός, όλοι μαζί στην εκκίνηση.'),
      head=_(board['name']),
      text=_('Ο καλύτερος χρόνος του καθενός, όλοι μαζί στην εκκίνηση.'),
      # How long each takes for the screen, next to the fastest.
      rows=[(row['member'], row['shown'], round(row['value'] / best, 3)) for row in rows],
    )
  yield from from_spot('run', viewer)


@show('riding', 'Ο γύρος', 'CYCLING', 'bicycle')
def riding(viewer):
  boards = garmin_club.rankings(clubs.CYCLING, *linked(garmin_members(clubs.CYCLING)))
  yield from from_spot('ride', viewer)
  for board in boards:
    if board['key'] not in ('climb', 'farthest') or len(board['rows']) < 2:
      continue
    # A climb is in metres already, and a distance on the screen needs no centimetres.
    part = 1 if board['key'] == 'climb' else 1000
    yield table(
      _(board['name']),
      [
        Row(
          n,
          face(row['member'], 96),
          name_of(row['member']),
          '%s %s' % (format_number(round(row['value'] / part)), row['unit']),
        )
        for n, row in enumerate(board['rows'][:ROWS], 1)
      ],
      url=flask.url_for('club_cycling'),
    )


@show('vhs', 'Από το ντουλάπι', 'VHS', 'cassette-fill')
def vhs(viewer):
  """The tape of the summer when it all began, and what is written on the box."""
  yield from from_spot('vhs', viewer)
  yield words(
    'WARCRAFT III',
    _('Η κασέτα γράφει «μία ώρα». Είναι {n} χρόνια.', n=viewer.today.year - config.FOUNDED_YEAR),
    icon='cassette-fill',
    url=flask.url_for('club_warcraft'),
  )


###############################################################################
# New York
###############################################################################
@once
def the_gang():
  """The characters of the Poker club, and nothing about whoever they are."""
  return poker_persona.masked(poker_persona.players(poker_store.played()))


def persona_url(persona):
  return flask.url_for('persona', key=persona.key)


@show('street', 'Avenue P', 'NEW YORK', 'taxi-front-fill', is_closed=True)
def street(viewer):
  """What goes on up there, as far as anybody saw anything."""
  yield scene(
    'city',
    10,
    flask.url_for('club_poker'),
    _('Νέα Υόρκη. Κανείς δεν είδε τίποτα.'),
    head='New York',
    text=dice_of(viewer, 'street').choice(
      (
        _('Μια πόρτα κλείνει. Κάποιος ανακατεύει. Κανείς δεν είδε τίποτα.'),
        _('Τα ταξί περιμένουν. Οι οδηγοί λένε ότι δεν ξέρουν γιατί.'),
        _('Από έναν υπόνομο βγαίνει ατμός. Μυρίζει τηγανητή πατάτα.'),
      )
    ),
  )
  yield from from_spot('pub', viewer)


@show('faces', 'Τα πρόσωπα', 'WHO IS WHO', 'incognito', is_closed=True)
def faces(viewer):
  """Four of the characters, other ones every day."""
  gang = the_gang()
  chosen = dice_of(viewer, 'faces').sample(gang, min(4, len(gang)))
  for player in chosen:
    persona = player.persona
    yield scene(
      'who',
      9,
      persona_url(persona),
      persona.hero.name,
      persona=persona,
      elo=player.elo,
      place=player.place,
    )


@show('table', 'Το τραπέζι', 'UNDERGROUND', 'suit-spade-fill', is_closed=True)
def the_table(viewer):
  """Who is on top down there."""
  top = [player for player in the_gang() if player.place][: ROWS + 1]
  if len(top) < 3:
    return
  rows = [
    Row(player.place, player.persona, player.persona.hero.name, format_number(player.elo))
    for player in top[:ROWS]
  ]
  yield table(_('Οι πρώτοι στο υπόγειο'), rows, sub='Elo', url=flask.url_for('club_poker'))
  first = top[0].persona
  yield scene(
    'who',
    9,
    persona_url(first),
    first.hero.name,
    persona=first,
    elo=top[0].elo,
    place=1,
    top=_('Στην κορυφή του υπογείου'),
  )


###############################################################################
# Coming soon
###############################################################################
def film(title, *cards, soon, when='', url='', art='', look=None):
  """A trailer: the seal, some sentences in the dark, and the name of the film. when: over the
  name, for one that isn't only coming. look: of the event that it is about."""
  when = when or _('Σύντομα')
  yield scene(
    'seal', 4, line=when, text=_('Κατάλληλο για όλους. Και για όσους έχουν τραβήξει κάτι.')
  )
  for text in cards:
    yield scene('reel', 5, url, when, text=text, art=art)
  yield scene('film', 9, url, when, title=title, when=when, soon=soon, art=art, look=look)


@show('never', 'Ποτέ ξανά', 'TRAILER', 'camera-reels-fill', is_film=True)
def never(viewer):
  """Whoever swore at the finish line that this was the last one."""
  yield from film(
    _('Ποτέ ξανά'),
    _('Κάποιος είπε: «δεν ξανατρέχω ποτέ».'),
    _('Το είπε στον τερματισμό. Όλοι το λένε εκεί.'),
    _('Τα παπούτσια το πίστεψαν. Για έξι μέρες.'),
    soon=_('{year}: ένα ρεκόρ ακόμα.', year=viewer.today.year + (viewer.today.month > 6)),
    url=flask.url_for('club_marathon'),
    art='shoes',
  )


@show('comeback', 'Η επιστροφή', 'TRAILER', 'camera-reels-fill', is_film=True)
def comeback(viewer):
  """The one who retired. Until somebody called."""
  yield from film(
    _('Η επιστροφή'),
    _('Κρέμασε τη ρακέτα. Έδωσε και συνέντευξη.'),
    _('Είπε ότι θέλει χρόνο για τον κήπο του. Δεν έχει κήπο.'),
    _('Και μετά, κάποιος έγραψε στο γκρουπ: «Παίζουμε;»'),
    soon=_('Μία ακόμα. Η τελευταία. Μάλλον.'),
    url=flask.url_for('welcome'),
    art='racket',
  )


@show('off-season', 'Εκτός σεζόν', 'TRAILER', 'camera-reels-fill', is_film=True)
def off_season(viewer):
  """What hurts, when nobody has to play."""
  yield from film(
    _('Εκτός σεζόν'),
    _('Κανείς δεν προπονείται. Όλοι το αρνούνται.'),
    _('Τραυματίες: ένα backhand, δύο δικαιολογίες και ένα τάπερ.'),
    _('Ο φυσικοθεραπευτής αλλάζει τηλέφωνο.'),
    soon=_('Πονάει μόνο όταν χάνεις.'),
    url=flask.url_for('rules'),
    art='ice',
  )


# What is said in the dark before each of them, by what they look like (slam_store.look_of()).
EVENTS = {
  'finals': (
    'Όλη τη χρονιά μάζευαν πόντους. Και δικαιολογίες.',
    'Τώρα έμειναν μόνο οι πρώτοι.',
    'Το κύπελλο πάει σε έναν. Ο λογαριασμός, σε όλους.',
  ),
  'melbourne': (
    'Στη Μελβούρνη έχει 40 βαθμούς.',
    'Εδώ έχει 4. Το τρέιλερ γυρίστηκε με μπουφάν.',
    'Κάποιος θα βγάλει το κασκόλ. Και θα το μετανιώσει.',
  ),
  'paris': (
    'Χώμα στα παπούτσια. Χώμα στο αυτοκίνητο.',
    'Ένας πόντος κρατάει όσο μια σειρά.',
    'Τον Αύγουστο ακόμα θα βρίσκουν χώμα στις κάλτσες.',
  ),
  'london': (
    'Όλοι στα λευκά. Για πέντε λεπτά.',
    'Φράουλες, κρέμα και ένα διπλό λάθος.',
    'Το γρασίδι τα ακούει όλα.',
  ),
  'new-york': (
    'Φώτα. Φασαρία. Νύχτα.',
    'Στη Νέα Υόρκη δεν κοιμάται κανείς. Ούτε το σερβίς.',
    'Ένας φεύγει με το κύπελλο. Οι άλλοι με ταξί.',
  ),
}


@show('event', 'Το επόμενο κύπελλο', 'TRAILER', 'camera-reels-fill', is_film=True)
def event(viewer):
  """The Slam or the Finals that everybody waits for."""
  slam_db = event_on()
  if not slam_db or slam_db.status == 'finished':
    return
  look = slam_store.look_of(slam_db)
  day = slam_store.local_date(slam_db.draw_at) if slam_db.draw_at else None
  when, soon = '', _('Σύντομα στα γήπεδα')
  if slam_db.status == 'playing':
    when, soon = _('Παίζεται τώρα'), _('Ως τον τελικό.')
  elif day and day >= viewer.today:
    soon = _('Κλήρωση: {day}', day=format_date(day, 'weekday'))
  yield from film(
    slam_db.name,
    *(_(text) for text in EVENTS[look]),
    soon=soon,
    when=when,
    url=flask.url_for('slam_view', ref=slam_db.ref),
    art='cup',
    look=look,
  )


@show('sequel', 'Το σίκουελ', 'TRAILER', 'camera-reels-fill', is_film=True)
def sequel(viewer):
  """The next part of the longest story there is: the only film with real names in it."""
  yield from from_spot('movie', viewer)


@show('gang', 'Η παλιά συμμορία', 'TRAILER', 'camera-reels-fill', is_film=True, is_closed=True)
def gang(viewer):
  """New York, for whoever hasn't been down there."""
  yield from film(
    _('Η παλιά συμμορία'),
    _('Στην επιφάνεια σερβίρουν μπίρες.'),
    _('Από κάτω, κάποιος μόλις είπε «all in».'),
    _('Κανείς δεν έχει όνομα. Όλοι έχουν παρατσούκλι.'),
    soon=_('Μην πεις ότι σε στείλαμε εμείς.'),
    url=flask.url_for('club_poker'),
    art='cards',
  )


@show('chips', 'Οι μάρκες', 'TRAILER', 'camera-reels-fill', is_film=True, is_closed=True)
def chips(viewer):
  """Chips of our own (Lipis, 2026-12-30: "coming soon in the TV, our own chips"), and at the
  end the picture of their page. How many they are is for the ones who play."""
  *before, last = film(
    _('Οι μάρκες'),
    _('Τόσα χρόνια παίζαμε με δανεικές.'),
    _('Αυτές έχουν βάρος. Και μια πατάτα επάνω.'),
    _('Μην τις δαγκώνεις. Σοβαρά.'),
    soon=_('Οι δικές μας, για πρώτη φορά.'),
    url=flask.url_for('poures_chips'),
    art='chips',
  )
  yield from before
  yield last._replace(kind='bags')


@show('bagel', 'Το κουλούρι', 'TRAILER', 'camera-reels-fill', is_film=True)
def bagel(viewer):
  """The only horror film about tennis: six games to none."""
  yield from film(
    _('Το κουλούρι'),
    _('Ήταν ένα συνηθισμένο απόγευμα.'),
    _('0–1. 0–2. Ακόμα γελούσε.'),
    _('0–5. Κανείς δεν γελάει πια.'),
    soon=_('6–0. Μπορεί να συμβεί στον καθένα.'),
    url=flask.url_for('rules'),
    art='bagel',
  )
