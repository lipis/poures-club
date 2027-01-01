"""Who runs what, for everybody in the crew (Lipis, 2026-12-31: "show everyone the structure"),
the statutes (statutes.py) and the wall of the founders (shares.py).

/organization/ is the tree of the admins (branch_tree.py) without their part of it: no contract,
and each seat leads to the page of its department, or to /jobs/ when it is an open position that
they may have. It has what everybody in the crew may know of (Branch.is_heard_by), and somebody is
on it from the moment that they run it (training.py). Whoever isn't signed in has to be first, and
in the lobby there are no such pages."""

import collections

import flask

import academy_store
import auth
import branch_tree
import branches
import clubs
import founders
import hiring
import model
import poker_store
import shares
import slam_store
import statutes

from main import app
from .branch import by_name
from .club_home import url_of
from .history import founder_members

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

# A share on the wall. wears: what the potato on it has on. coupons: [(year, text)].
Share = collections.namedtuple('Share', 'user_db wears coupons is_mine')


def page_of(branch):
  if branch.key in clubs.KEYS:
    return url_of(branch.key)
  if branch.key.startswith('academy') and not academy_store.branch():
    return ''  # it is closed
  if branch.key == 'mtv':
    return flask.url_for('tv_channel', address='mtv')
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


@app.route('/organization/founders/')
@auth.crew_required
def founders_wall():
  me, today = auth.current_user_db(), slam_store.today()
  founder_dbs = founder_members()
  if not founder_dbs:
    flask.abort(404)
  wears = founders.wardrobe(founder_dbs, poker_store.closed_clubs(me))
  places = sorted(db.key.id() for db in founder_dbs)  # whatever they are called

  def share_of(user_db):
    user_id = user_db.key.id()
    coupons = shares.coupons(places.index(user_id), today.year)
    return Share(user_db, wears.get(user_id, ''), coupons, user_db.key == me.key)

  return flask.render_template(
    'founders.html',
    html_class='founders-page',
    title='Ο τοίχος των ιδρυτών',
    shares=sorted(map(share_of, by_name(founder_dbs)), key=lambda one: not one.is_mine),
    last_day=(today.month, today.day) == (12, 31),
  )
