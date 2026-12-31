"""The sign in the bar on top of every page, for whoever runs a branch where something waits for
them (branch_desk.py), and the job of every morning that tells them. A phone has room for one
sign, so bit/header.html shows this one when nobody is at the door of a club of theirs and there
is no contract to sign.

The same job forgets the calls to run or to ride whose time is over (academy_calls.py), and says
once more what an athlete did on this day (control/athlete_page.py)."""

import collections
from datetime import datetime

import academy_calls
import auth
import branch_desk
import branches
import i18n

from i18n import gettext as _

from main import app
from .athlete_page import on_this_day
from .history import viewer

Waiting = collections.namedtuple('Waiting', 'branch count url text')


@app.template_global('header_waits')
def header_waits():
  """The Waiting of the first branch of theirs that has something, None for everybody else and
  for the admins too. Never breaks a page."""
  try:
    me = viewer()
    for branch in branches.BRANCHES.values() if me else ():
      if not (branch.can_wait and branch.has(me)) or branch.is_locked(me):
        continue
      if count := branch_desk.count(branch, me):
        text = i18n.plural(count, 'Κάτι σε περιμένει', '{n} πράγματα σε περιμένουν')
        label = '%s: %s' % (_(branch.name), text.format(n=count))
        return Waiting(branch, count, branch.waits_at(), label)
  except Exception:
    app.logger.exception('branch.header failed')
  return None


@app.route('/admin/cron/branches/')
@auth.cron_required
def admin_cron_branches():
  over = academy_calls.forget_old(datetime.utcnow())
  told = branch_desk.tell_all(), over, on_this_day()
  line = 'cron.branches told=%d calls_over=%d years_ago=%d' % told
  app.logger.info(line)
  return line
