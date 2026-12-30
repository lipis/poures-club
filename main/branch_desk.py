"""What waits for whoever runs a branch (branches.py), and what of it was seen to (Lipis,
2026-12-30: when there is something to do, "give the notification in the bar on top").

1. A branch says in waits() what there is to do. While there is anything, its sign is in the bar
   on top of every page (control/branch_desk.py) with how many they are, and leads straight to
   them. Whoever has the branch sees it and nobody else, a new one at the end of their training:
   the admins could do these things as well, but they aren't theirs.
2. What was seen to is kept by the branch, whoever did it. So it stays done when the branch goes
   to somebody else, and when an admin does it in their place.
3. On their phone they hear of a thing once, and everything that waits is in one notification,
   after the ten minutes of all such news (invites.QUIET). What comes without anybody doing
   anything waits for the morning (cron.yaml).

For another branch: the things in its waits(), the words for them in its told_of(), and a
see_to() with the key of the thing where it gets done."""

import collections
from datetime import date
from datetime import timedelta

from google.appengine.api import memcache
from google.appengine.ext import deferred
from google.appengine.ext import ndb

import branches
import club_notify
import invites
import model
import push

KEPT = timedelta(days=120)  # since something was seen to: whatever waits is newer than that
COUNTED = 2 * 60  # seconds that the number in the bar is good for, as every page asks for it

# key: what it is, the same until it is seen to. kind: for the words of it. member: whom it is
# about. told: whether they hear of it in some other way.
Thing = collections.namedtuple('Thing', 'key kind member told', defaults=(False,))


def _key(branch_key):
  return ndb.Key(model.BranchDesk, branch_key)


def _count_tag(branch_key):
  return 'branch-waits-%s' % branch_key


###############################################################################
# What was seen to
###############################################################################
def seen_to(branch_key):
  """{what: the day}"""
  desk_db = _key(branch_key).get()
  return {
    what: date.fromisoformat(day) for what, day in (desk_db.seen_to if desk_db else {}).items()
  }


@ndb.transactional()
def _change(branch_key, step):
  desk_db = _key(branch_key).get(use_cache=False) or model.BranchDesk(id=branch_key)
  step(desk_db)
  desk_db.put()


def see_to(branch_key, whats, today):
  oldest, day = (today - KEPT).isoformat(), today.isoformat()

  def step(desk_db):
    kept = {what: when for what, when in desk_db.seen_to.items() if when >= oldest}
    desk_db.seen_to = {**kept, **dict.fromkeys(whats, day)}

  _change(branch_key, step)
  count_again(branch_key)


def bring_back(branch_key, whats):
  """As if nobody had seen to them."""

  def step(desk_db):
    desk_db.seen_to = {what: day for what, day in desk_db.seen_to.items() if what not in whats}

  _change(branch_key, step)
  count_again(branch_key)


###############################################################################
# In the bar
###############################################################################
def count(branch, user_db):
  """How many things wait for user_db, who has it."""
  found = memcache.get(_count_tag(branch.key))
  if found is None:
    found = len(branch.waits(user_db))
    counted(branch.key, found)
  return found


def counted(branch_key, number):
  """Somebody just did count them, so the bar can have it right on that very page."""
  memcache.set(_count_tag(branch_key), number, time=COUNTED)


def count_again(branch_key):
  memcache.delete(_count_tag(branch_key))


###############################################################################
# On their phone
###############################################################################
def queue_tell(branch_key):
  """Something new waits. They hear of it if it still does after a while."""
  count_again(branch_key)
  deferred.defer(tell, branch_key, _countdown=int(invites.QUIET.total_seconds()))


def tell(branch_key):
  """Everything that waits, once there is something in it that they haven't heard of. Returns
  whether they heard."""
  from main import app

  club_notify.ensure_config()
  branch = branches.BRANCHES[branch_key]
  with app.app_context():  # it is a task, and the branches look for their people like a page does
    user_db = branch.holder()
  if not user_db or branch.is_locked(user_db):
    return False
  with push.in_lang(user_db):
    things = [thing for thing in branch.waits(user_db) if not thing.told]
    title, body = branch.told_of(things) if things else ('', '')
    url = branch.waits_at()
  waits, desk_db = {thing.key for thing in things}, _key(branch_key).get()
  told = set(desk_db.told if desk_db else [])
  if waits == told:
    return False

  def step(desk_db):
    desk_db.told = sorted(waits)

  _change(branch_key, step)
  if waits <= told:
    return False
  return push.send(user_db, title, body, url, tag=_count_tag(branch_key), again=True)


def tell_all():
  """Every morning. Returns how many heard."""
  return sum(tell(key) for key, branch in branches.BRANCHES.items() if branch.can_wait)
