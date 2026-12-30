"""Where everybody prepares for the Poures Finals, and with whom (Lipis, 2026-12-30: "we are
on the tour, preparing for the finals, everybody with their own team").

1. The place is one of tennis_profile.CAMPS, and it is theirs to say with one tap. It is a
   joke with a picture, never an address.
2. About whoever hasn't said there is a rumour: the dice of their name and of the week, so
   next week the paparazzi find them somewhere else. Wherever it is written it says that it
   is one. Nobody is rumoured to have retired, that is for them to say.
3. Their coach is only ever on the phone (Lipis, the same day: "the call, but not his face"):
   what a coach would say about the place, the same for all of them, and nothing that anybody
   really said. A call is missed for every day without a match.
4. contenders() are the ones with a place in the Finals, and others() everybody else in the
   Tennis club: who is next in line, and in whose box they sit. The page of the Finals, the
   homepage and Poures TV all ask here, so they never say two different things about
   somebody.

Who gets a place is up to the Race (slam_store.holders)."""

import collections
import zlib

import clubs
import match_cache
import model
import slam_store
import slams
import teams
import tennis_profile

RUMOURS = [camp for camp in tennis_profile.CAMPS if camp.key != 'retired']
FORM = 5  # matches
CALLS = {
  'mountain': 'Σκι βλέπω. Ρακέτα δεν βλέπω.',
  'city': 'Εγώ στο γήπεδο είμαι. Εσύ πού παρκάρεις;',
  'academy': 'Εκατό σερβίς είπα. Μέτρησα σαράντα.',
  'village': 'Πες στη γιαγιά ότι φτάνει.',
  'couch': 'Σε βλέπω online.',
  'retired': 'Πάλι; Αύριο στις οχτώ στο γήπεδο.',
}
# To whoever hasn't said where they are.
LOST = 'Πού είσαι; Σε βρήκαν οι παπαράτσι πριν από μένα.'

# camp: a tennis_profile.Pick. rumour: they haven't said, so it is what people say.
Where = collections.namedtuple('Where', 'camp rumour')
# On the phone, job: the teams.Job of a coach, signed or still in talks. says: what they say,
# or how far the talks have come. missed: how many calls.
Call = collections.namedtuple('Call', 'job says missed')
# place, points: in the Race that leads there, None and 0 for whoever isn't in it. flag:
# teams.flag_of(). team: the teams.Job of whoever has signed, the coach first, and works
# their own ones, in somebody else's box. call: the Call of their coach, or None. form: 'win',
# 'draw' or 'loss' of the last matches, the newest first. confirmed: they have said that they
# play.
Contender = collections.namedtuple(
  'Contender', 'user_db place points flag where team works call form confirmed'
)


def where(user_db):
  said = tennis_profile.pick_of('camp', user_db.tennis_camp)
  if said:
    return Where(said, False)
  year, week, _day = slam_store.today().isocalendar()
  dice = zlib.crc32(('%s/%d/%d' % (user_db.username, year, week)).encode())
  return Where(RUMOURS[dice % len(RUMOURS)], True)


def call_of(user_db, jobs):
  """jobs: their own ones in tennis, whoever has signed first."""
  job = next((job for job in jobs if job.is_coach), None)
  if not job:
    return None
  if job.is_open:
    return Call(job, job.talks, 0)
  place, last = where(user_db), user_db.last_match
  missed = max((slam_store.today() - last).days, 0) if last else 0
  return Call(job, LOST if place.rumour else CALLS[place.camp.key], missed)


def form_of(user_db):
  return [
    match_db.player2_result if match_db.player2_key == user_db.key else match_db.player1_result
    for match_db in match_cache.player_matches(user_db.key)[:FORM]
  ]


def ids_in(slam_db):
  """Who has a place in these Finals: until the draw by the Race, and after it whoever isn't
  out yet."""
  if slam_db.status == 'open':
    return slam_store.holders(slam_db)
  if slam_db.status == 'playing':
    return slams.alive(slam_store.bracket(slam_db), slam_db.dropped)
  return slam_db.entrants


def field():
  """(the Finals that are on, the ids of whoever has a place in them). (None, ()) while the
  Race can still change it."""
  slam_db = slam_store.running_finals()
  is_sure = bool(slam_db) and slam_store.draw_ready(slam_db)
  return (slam_db, frozenset(ids_in(slam_db))) if is_sure else (None, frozenset())


def _told(user_dbs, slam_db):
  """All there is to say about each, in the order of the Race."""
  year = slam_db.finals_year
  order = slam_store.race_order(year)
  points = {entry['player'].id(): entry['points'] for entry in slam_store.race(year)}
  team, talks, works = (collections.defaultdict(list) for _kind in range(3))
  for job in teams.everyone():
    if job.is_on and job.sport == clubs.TENNIS:
      team[job.user.key].append(job)
      works[job.worker.key].append(job)
    elif job.is_open and job.sport == clubs.TENNIS:
      talks[job.user.key].append(job)
  told = []
  for user_db in user_dbs:
    user_id = user_db.key.id()
    told.append(
      Contender(
        user_db=user_db,
        place=order.index(user_id) + 1 if user_id in order else None,
        points=points.get(user_id, 0),
        flag=teams.flag_of(user_db),
        where=where(user_db),
        team=team[user_db.key],
        works=works[user_db.key],
        call=call_of(user_db, team[user_db.key] + talks[user_db.key]),
        form=form_of(user_db),
        confirmed=slam_db.status != 'open' or user_id in slam_db.signed,
      )
    )
  return sorted(told, key=lambda one: one.place or len(order) + 1)


def contenders(slam_db=None):
  """[] when no Finals are on. slam_db: these ones, and not the real ones."""
  slam_db = slam_db or slam_store.running_finals()
  if not slam_db:
    return []
  ids = ids_in(slam_db)
  found = slam_store.users(ids)
  return _told([found[user_id] for user_id in ids if user_id in found], slam_db)


def others(slam_db=None):
  """Whoever isn't in them: the next in line first, then the rest of the ranking."""
  slam_db = slam_db or slam_store.running_finals()
  if not slam_db:
    return []
  ids = ids_in(slam_db)
  return _told([db for db in model.User.by_rank() if db.active and db.key.id() not in ids], slam_db)
