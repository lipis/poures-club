"""The matches that Poures TV can play again (Lipis, 2026-12-30: "previous matches and stuff like
replays, fast forward", "finals of Slams"), and which of them is on today.

Only one that somebody counted to its last point is a replay (live_score.has_every_point()). Of
any other there is a score, and that is news: "if they don't have points, don't even mention them
as a replay" (Lipis, the same day). So there is no list of them to keep. A match becomes one by
itself the moment that it is saved, and stops being one if somebody puts its score right by hand.

The finals of the Slams and of the year come first and have an hour of their own, and the rest
are the last ones that were live. One off the tour (off_tour.py) is never saved, and can be played
again from its own page: the channel has only those of the tour. How one is played again is in
control/tv_replay.py."""

import collections
from datetime import timedelta

from google.appengine.ext import ndb

import live_score
import live_store
import match_cache
import slam_store
import slams
import tv_desk

NEW = timedelta(days=3)  # a match is on every day for so long, and then it waits for its turn

# ref: of the live match. day: when they played. cup: the Slam that it was the final of, or ''.
Replay = collections.namedtuple('Replay', 'ref day cup')


def saved(live_db):
  """The match that it became, while the two still say the same."""
  match_id = live_db.match_key.id() if live_db.match_key else None
  match_db = slam_store.matches_by_id().get(match_id)
  if not match_db or live_db.status != 'over':
    return None
  sets = live_store.sets_in(live_db, match_db)
  return match_db if sets == live_store.score_of(live_db).sets_won else None


def is_one(live_db):
  """Whether it can be played again. The demo can, for whoever may see it, before it is over:
  all of its points are there from the beginning."""

  def count():
    return live_score.has_every_point(live_score.replay(live_db.actions))

  # Once, until somebody touches it: there are many of them on a page.
  has_all = match_cache.cached('replay:' + live_db.ref, count, extra=live_db.step)
  is_off_tour = live_db.off_tour and live_db.status == 'over'
  return has_all and bool(live_db.demo or is_off_tour or saved(live_db))


def finals():
  """[(a live match, the Slam that it was the final of)], the newest first."""
  found = []
  for slam_db in slam_store.real_slams():
    if slam_db.status not in ('playing', 'finished'):
      continue
    for match_id in slams.final(slam_store.bracket(slam_db))['match_ids']:
      match_db = slam_store.matches_by_id()[match_id]
      if match_db.live_key:
        found.append((match_cache.match_order(match_db), match_db.live_key, slam_db.name))
  found.sort(key=lambda one: one[0], reverse=True)
  live_dbs = ndb.get_multi([key for _order, key, _name in found])
  return [(live_db, one[2]) for live_db, one in zip(live_dbs, found) if live_db]


def known():
  """Every replay there is, the finals first and then the last ones that were live."""
  return match_cache.cached('replays', find)


def find():
  cups = finals()
  names = {live_db.ref: name for live_db, name in cups}
  live_dbs = [live_db for live_db, _name in cups]
  live_dbs += [live_db for live_db in live_store.finished() if live_db.ref not in names]
  return [
    Replay(live_db.ref, saved(live_db).date, names.get(live_db.ref, ''))
    for live_db in live_dbs
    if is_one(live_db)
  ]


def last():
  """The newest of them all, or None."""
  return max(known(), key=lambda one: (one.day, int(one.ref)), default=None)


def of_the_day(today, is_final):
  """The final that is on today, or the other match: the one that somebody has picked, one that
  was only just played, or each of them in its turn."""
  found = [one for one in known() if bool(one.cup) == is_final]
  if not found:
    return None
  picked = next((one for one in found if one.ref == tv_desk.replay()), None)
  is_new = today - found[0].day < NEW
  return picked or found[0 if is_new else today.toordinal() % len(found)]
