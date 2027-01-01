"""The easter eggs (eggs.py): where script/site/eggs.ts says that a member found
one, and the hidden page that opens at half of them."""

from datetime import date
from datetime import datetime

import importlib

import flask

import athlete_pages
import auth
import clubs
import eggs
import i18n
import match_cache
import meetings
import model
import my_runs
import og_cards
import poker_gus
import poker_store
import secret_pages
import slam_store

from main import app
from .history import viewer
from .og import brand
from .og import drawn
from .og import jpg
from .rally import rally_board

app.jinja_env.globals['eggs_on'] = lambda: eggs.is_on(viewer())
app.jinja_env.globals['eggs_opened'] = eggs.has_opened


@app.route(
  '/profile/egg/<any(%s):egg>/' % ', '.join('"%s"' % egg for egg in eggs.EGGS), methods=['POST']
)
@auth.login_required
def egg_found(egg):
  user_db = auth.current_user_db()
  if egg not in eggs.OPEN_TO_ALL and not eggs.is_on(user_db):
    flask.abort(404)
  reached = eggs.found(user_db.key, egg, slam_store.today())
  if not reached:
    return flask.jsonify({})
  # Half of them or the last one: the way into the hidden page.
  return flask.jsonify(
    {
      'url': flask.url_for('egg_page'),
      'text': i18n.gettext('Τα βρήκες όλα.' if reached == 'all' else 'Βρήκες τα μισά.'),
      'button': i18n.gettext('Έλα μέσα'),
    }
  )


def pages_for(user_db):
  """The personal pages that somebody may hear of: [(page, its member, its endpoint,
  whether it is public)]. A private one only if they see it anyway."""
  secrets = importlib.import_module('control.secret_page')
  public = secrets.egg_pages()
  names = {eggs.RUNS: my_runs.OWNER, **secret_pages.members()}
  rows = []
  for page, name in names.items():
    if page not in public and not secret_pages.always_sees(page, user_db):
      continue
    if athlete_pages.is_surprise(page, user_db):
      continue
    owner_db = model.User.known(name)
    if owner_db and owner_db.active:
      rows.append((page, owner_db, secrets.endpoint_of(page), page in public))
  return rows


@app.route('/potato/')
def egg_page():
  """Nobody hears of it: for the rest there is no such page."""
  me = viewer()
  if not eggs.can_open(me):
    flask.abort(404)
  finders = [
    (user_db, slam_store.to_local(user_db.eggs_all).date())
    for user_db in eggs.finders(model.User.query().fetch())
  ]
  days = {egg: date.fromisoformat(day) for egg, day in (me.eggs or {}).items() if egg in eggs.EGGS}
  pages, found_pages = pages_for(me), eggs.pages_of(me)
  response = flask.make_response(
    flask.render_template(
      'potato.html',
      html_class='history-page',
      title='Easter eggs',
      og_image=flask.url_for('og_eggs'),
      eggs=eggs.EGGS,
      days=days,
      pages=pages,
      found_pages=found_pages,
      finders=finders,
      opened=eggs.has_opened(me),
      place=next((i for i, (db, _) in enumerate(finders, 1) if db.key == me.key), None),
    )
  )
  response.headers['X-Robots-Tag'] = 'noindex, nofollow'
  return response


@app.route('/potato/link.jpg')
def og_eggs():
  """The picture of the page, for whoever gets into it."""
  if not eggs.can_open(viewer()):
    flask.abort(404)
  line = 'Τα υπόλοιπα μένουν κρυφά μέχρι να τα βρεις. Μην το πεις πουθενά.'
  return jpg(drawn(og_cards.eggs_card, line, brand()), 86400, private=True)


def against_gus(user_dbs):
  """[(member, hands, won)] of whoever has played a hand against Gus Hansen after a
  night of theirs (poker_gus.py), the most won first. Only collected for now: nobody else
  sees these numbers (Lipis, 2026-12-27)."""
  tally = poker_gus.tally(poker_store.played())
  rows = [(db, *tally[db.key.id()]) for db in user_dbs if db.key.id() in tally]
  return sorted(rows, key=lambda row: (-row[2], row[1], row[0].name or ''))


@app.route('/admin/eggs/')
@auth.admin_required
def admin_eggs():
  """All of them on one page: how to find each, what it does, who has."""
  me = auth.current_user_db()
  pages = pages_for(me)
  found = {egg: [] for egg in eggs.EGGS}
  found_pages = {page: [] for page, *_ in pages}
  hunters = []
  user_dbs = model.User.members()
  for user_db in user_dbs:
    if not user_db.eggs:
      continue
    theirs = eggs.pages_of(user_db)
    counts = eggs.count(user_db), sum(page in found_pages for page in theirs)
    if any(counts):
      hunters.append((user_db, *counts))
    for page, day in theirs.items():
      if page in found_pages:
        found_pages[page].append((user_db, day))
    for egg, day in user_db.eggs.items():
      if egg in found:
        found[egg].append((user_db, date.fromisoformat(day)))
  for finds in [*found.values(), *found_pages.values()]:
    finds.sort(key=lambda find: find[1])
  # The most first; of two with them all, whoever got there first.
  hunters.sort(
    key=lambda one: (-one[1], -one[2], one[0].eggs_all or datetime.max, one[0].name or '')
  )
  now = datetime.utcnow()
  bagel_db = next((db for db in reversed(match_cache.matches()) if eggs.bagel(db)), None)
  return flask.render_template(
    'admin/admin_eggs.html',
    title='Easter eggs',
    html_class='admin-eggs',
    back_url_for='admin',
    eggs=eggs,
    found=found,
    pages=pages,
    found_pages=found_pages,
    hunters=hunters,
    rally_rows=rally_board(user_dbs),
    against_gus=against_gus(user_dbs),
    bagel_url=flask.url_for('match_view', match_id=bagel_db.key.id()) if bagel_db else None,
    rabbit_out=eggs.rabbit_is_out(now),
    rabbit_at=meetings.to_local(meetings.slot_start(clubs.AGENTS, now)),
  )
