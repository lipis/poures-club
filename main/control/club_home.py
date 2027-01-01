"""Where the site opens for the members whose clubs are not tennis (Lipis,
2026-12-23): only the menu, the landing and the footer's links change, all of
tennis stays open to everyone. The one exception is the bets, which are for tennis people
(bets.can_see), but for the ones on a live match (slips.py). Their dinners are for every member, so whoever is invited to one has it on
top of theirs.

A member of one club lands on that club's page. With more of them, or none
with a page yet, the homepage lists their clubs and what is on in each. Whoever is in no
club, so every new user, lands on the lobby (lobby.py), unless they are a fan of the tennis
(fans.py): they came for that. User.tennis_first says who else opens on the ranking. Whoever is
no member, and in somebody's box from outside, lands on a page of their own too (box.py), with
the ranking next to it in the menu."""

import collections
from datetime import date, datetime

import flask

import academy_store
import auth
import bets
import birthdays
import club_elo
import clubs
import fans
from i18n import gettext as _
import meetings
import model
import outings
import poker_store
import slam_store

from main import app

# The Bootstrap icon of each club that has a page, for the phones' tab bar.
ICONS = {
  clubs.POKER: 'suit-spade-fill',
  clubs.CHESS: 'grid-3x3',
  clubs.AGENTS: 'terminal',
  clubs.MARATHON: 'stopwatch',
  clubs.CYCLING: 'bicycle',
  clubs.TRAILS: 'triangle-fill',
  clubs.SNOW: 'snow2',
  clubs.BULLDOGS: 'cup-straw',
  clubs.STUDIO: 'vinyl',
  clubs.WARCRAFT: 'controller',
}
ENDPOINTS = {key: 'club_%s' % key for key in ICONS}
ENDPOINTS[clubs.WARCRAFT] = 'club_warcraft'


def page_of(key):
  """The endpoint of a club's page: Tennis has the homepage, and the ones that are
  only a name so far are on the page of them all."""
  return 'welcome' if key == clubs.TENNIS else ENDPOINTS.get(key, 'clubs')


# The first place in the menu: a member's only club, or their homepage.
Tab = collections.namedtuple('Tab', 'endpoint name icon')
HOME = Tab('welcome', 'Αρχική', 'house')


def is_theirs(user_db):
  """Whether this member's homepage is about their clubs, not the ranking."""
  if not user_db or user_db.tennis_first:
    return False
  return bool(user_db.club_tags_keys()) or not fans.in_section(user_db, fans.TENNIS)


def go(endpoint):
  """Redirects there with the query it came with: ?all=1, or the installed
  app's ?utm_source."""
  query = flask.request.query_string.decode(errors='replace')
  return flask.redirect(flask.url_for(endpoint) + ('?' + query if query else ''))


def home_club(user_db):
  """The key of the club whose page is this member's homepage, or None."""
  keys = user_db.club_tags_keys()
  return keys[0] if len(keys) == 1 and keys[0] in ENDPOINTS else None


def tab():
  """The first place in the menu for whoever is looking, None when theirs is
  the usual menu with the ranking first."""
  user_db = auth.current_user_db()
  if not is_theirs(user_db):
    return None
  key = home_club(user_db)
  if not key:
    return HOME
  return Tab(ENDPOINTS[key], next(name for k, _icon, name in clubs.CLUBS if k == key), ICONS[key])


def ranking_url():
  """The ranking and the matches: the homepage, or their own page for the
  members whose homepage is another club's, and for whoever is from outside."""
  is_elsewhere = tab() or auth.current_outsider_db()
  return flask.url_for('club_tennis' if is_elsewhere else 'welcome')


def url_of(key):
  """The page of a club, for whoever is looking."""
  return ranking_url() if key == clubs.TENNIS else flask.url_for(page_of(key))


def birthday_rows(user_db):
  """Birthdays coming up, for whoever may see them."""
  if not birthdays.can_see(user_db):
    return []
  # Only the members with a birthday on their profile: on every homepage.
  user_dbs = model.User.query(model.User.birthday > date(1900, 1, 1))
  return birthdays.upcoming(user_dbs, slam_store.today())


def cards():
  """The homepage's own cards, for the page of a member's only club. None on
  every other page."""
  user_db = auth.current_user_db()
  if not is_theirs(user_db):
    return None
  key = home_club(user_db)
  if not key or flask.request.endpoint != ENDPOINTS[key]:
    return None
  return {
    'viewer_db': user_db,
    'birthday_rows': birthday_rows(user_db),
    'dinners': bets.dinners_of(user_db),
  }


def whats_on(user_db, key):
  """(what, when) of the next thing in one of the member's clubs, or None
  for a club that has no calendar. Without a what it is a letter for them."""
  if key in meetings.CLUBS:
    start, meeting_db = meetings.next_up(key, datetime.utcnow())
    if not meeting_db:
      return (_('Κανένα Meeting ακόμα'), '')
    return (meeting_db.topic or 'Meeting', poker_store.local_text(meetings.to_local(start)))
  if key == clubs.POKER:
    special_db = poker_store.special_night()
    if special_db and poker_store.invitation_state(user_db, special_db) == 'asked':
      return (None, _('Έχεις γράμμα!'))  # it lies on the club's page
    night_db = next(iter(poker_store.upcoming_for(user_db)), None)
    if not night_db:
      return (_('Καμία βραδιά ακόμα'), '')
    if night_db.status == 'live':
      return (poker_store.name_text(night_db) or _('Βραδιά πόκερ'), _('Παίζεται τώρα'))
    return (
      poker_store.name_text(night_db) or _('Βραδιά πόκερ'),
      poker_store.when_text(night_db),
    )
  now = datetime.utcnow()
  if academy_store.branch() and (outing_db := outings.next_up(now, key)):
    what = '%s: %s' % (_(outings.KINDS[outing_db.kind].name), outing_db.where)
    return (what, outings.when_text(outing_db, now))
  if key == clubs.BULLDOGS:
    from .bulldog import next_line  # it imports the ones that import this module

    return next_line()
  return None


def show(user_db):
  """The homepage of a member whose clubs are not tennis."""
  from .history import CLUBS  # they import this module
  from .lobby import lobby

  key = home_club(user_db)
  if key:
    return go(ENDPOINTS[key])
  if not user_db.club_tags:
    return lobby(user_db)

  details = {icon: detail for icon, _name, detail, _url in CLUBS}
  elos = club_elo.of(user_db)
  mine = [
    {
      'icon': icon,
      'name': name,
      'url': flask.url_for(ENDPOINTS[club]) if club in ENDPOINTS else None,
      'detail': details.get(icon, ''),
      'on': whats_on(user_db, club),
      'elo': elos.get(club),
    }
    for club, icon, name in user_db.club_tags
  ]
  return flask.render_template(
    'club_home.html',
    html_class='club-home',
    title='Αρχική',
    mine=mine,
    viewer_db=user_db,
    birthday_rows=birthday_rows(user_db),
    dinners=bets.dinners_of(user_db),
  )


app.jinja_env.globals.update(
  club_home_tab=tab,
  club_home_cards=cards,
  ranking_url=ranking_url,
)
