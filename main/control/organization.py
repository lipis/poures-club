"""Who runs what, for everybody in the crew (Lipis, 2026-12-31: "show everyone the structure"),
and the statutes (statutes.py).

/organization/ is the tree of the admins (branch_tree.py) without their part of it: no contract,
and each seat leads to the page of its department, or to /jobs/ when it is an open position that
they may have. It has what everybody in the crew may know of (Branch.is_heard_by), and somebody is
on it from the moment that they run it (training.py). Whoever isn't signed in has to be first, and
in the lobby there is no such page."""

import collections

import flask

import academy_store
import auth
import branch_tree
import branches
import clubs
import hiring
import model
import statutes

from main import app
from .branch import by_name
from .club_home import url_of

# The page of a branch that is for everybody. The clubs have theirs in club_home.py.
PAGES = {
  'stoixismash': 'stoixismash',
  'academy': 'academy_home',
  'academy-tennis': 'academy_home',
  'chess-tour': 'chess_tour',
  'support': 'support_home',
  'tv': 'tv_home',
  'music': 'tv_home',
}

# A seat on the page. holder: whoever runs it, None while the admins do. url: where it leads, ''
# for nowhere.
Row = collections.namedtuple('Row', 'branch holder url')


def page_of(branch):
  if branch.key in clubs.KEYS:
    return url_of(branch.key)
  if branch.key.startswith('academy') and not academy_store.branch():
    return ''  # it is closed
  return flask.url_for(PAGES[branch.key]) if branch.key in PAGES else ''


@app.route('/organization/')
@auth.crew_required
def organization():
  me, user_dbs = auth.current_user_db(), by_name(model.User.members())
  jobs = [one.key for one in hiring.jobs_for(me)] if branches.listener() else []

  def row_of(branch):
    holder_db = branch.holder(user_dbs)
    if holder_db and branch.is_locked(holder_db):
      holder_db = None
    return Row(branch, holder_db, flask.url_for('jobs') if branch.key in jobs else page_of(branch))

  heard = [one for one in branches.BRANCHES.values() if one.is_heard_by(me)]
  return flask.render_template(
    'organization.html',
    html_class='organization-page',
    title='Οργανόγραμμα',
    tree=branch_tree.grow(list(map(row_of, heard)), user_dbs),
    jobs=jobs,
  )


@app.route('/statutes/', endpoint='statutes')
@auth.crew_required
def statutes_page():
  return flask.render_template(
    'statutes.html',
    html_class='statutes-page',
    title='Καταστατικό',
    articles=statutes.ARTICLES,
    decides=statutes.DECIDES,
    boss=branches.listener(),
  )
