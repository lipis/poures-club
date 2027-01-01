"""The lobby: where the site opens for whoever is in no club, so for every new user
(Lipis, 2026-12-27: "just have one dashboard for the new users, and we'll decide later").
It says where they are, and has every club next to whoever is first in it, or for a closed
one the character that they are out here (poker_persona.py). All of that is on the pages of
the clubs too, for everybody.

One tap on a club asks its captain to let them in, and another takes it back, without
leaving the lobby (club_join.py). Whoever was called finds it on top (invites.py). Under the
clubs is the other way in, for whoever would sit in a player's box and not play (box.py).

User.in_lobby says who is new. A founder or an admin who is in no club lands here as
well."""

import collections
from datetime import datetime

import flask

import chess_club
import club_elo
import clubs
import i18n
import invites
import meetings
import model
from once import asking_once
import poker_persona
import poker_store
import teams

from . import club_home
from .club_join import door_of
from .history import CLUBS
from .history import garmin_members
from .watch import rankings

# Whoever is on top of a club, with the number that put them there and what it counts.
# Of a closed club it is a poker_cast.Persona, and no member.
First = collections.namedtuple('First', 'member value what persona', defaults=(None,))

# Tennis is the main event, so it shows its first three.
TOP = 3

# What the first of the watches' clubs is first in: the first of these that somebody has.
RECORDS = {
  clubs.MARATHON: ('marathon', 'half', '10k', '5k'),
  clubs.CYCLING: ('40k', 'climb', 'farthest'),
  clubs.TRAILS: ('climb', 'top', 'hike', 'run'),
}


def by_elo(rows):
  return [First(user_db, i18n.format_number(elo), 'Elo') for user_db, elo in rows if user_db]


def tennis():
  """The top of the ranking, as the ranking has it."""
  ranked = [db for db in model.User.by_rank() if db.elo > 0 and db.seen]
  return by_elo([(db, db.elo) for db in ranked])[:TOP]


def chess():
  rows = chess_club.elo_table(chess_club.handles(club_elo.chess_members()))
  return by_elo([(row['member'], row['elo']) for row in rows])[:1]


def poker():
  top = [player for player in poker_persona.players()[:1] if player.place]
  return [First(None, i18n.format_number(one.elo), 'Elo', one.persona) for one in top]


def record(club):
  """Whoever has the record that says the most about one of the watches' clubs."""
  boards = rankings(club, garmin_members(club))
  found = {board['key']: board for board in boards if board['rows']}
  for key in RECORDS[club]:
    if key in found:
      best = found[key]['rows'][0]
      value = ('%s %s' % (best['shown'], best['unit'])).strip()
      return [First(best['member'], value, found[key]['name'])]
  return []


FIRST = {
  clubs.TENNIS: tennis,
  clubs.POKER: poker,
  clubs.CHESS: chess,
  clubs.MARATHON: lambda: record(clubs.MARATHON),
  clubs.CYCLING: lambda: record(clubs.CYCLING),
  clubs.TRAILS: lambda: record(clubs.TRAILS),
}


def rows(user_db, stands):
  """The clubs that they hear of, tennis first, and how they stand with each
  (invites.stands())."""
  details = {icon: detail for icon, _name, detail, _url in CLUBS}
  return [
    {
      'key': key,
      'icon': icon,
      'name': name,
      'detail': details[icon] or 'Σύντομα',
      # Some are only a name so far, and have no page.
      'url': club_home.url_of(key) if club_home.page_of(key) != 'clubs' else None,
      'first': FIRST[key]() if key in FIRST else [],
      'how': stands[key].how,
      'again': stands[key].again and meetings.to_local(stands[key].again),
      'opens': stands[key].how == 'out' and invites.opens(user_db, key),
    }
    for key, icon, name in poker_store.known_clubs(user_db)
  ]


def called(user_db, stands):
  """[(club, icon, its door)] for whoever wants them in. Also of a club that they hear of for
  the first time."""
  return [
    (key, icon, door_of(user_db, key, stands[key]))
    for key, icon, _name in clubs.CLUBS
    if stands[key].how == 'called' and key not in clubs.BY_INVITATION
  ]


@asking_once()
def lobby(user_db):
  stands = invites.stands(user_db, datetime.utcnow())
  return flask.render_template(
    'lobby.html',
    html_class='club-home',
    title='Αρχική',
    called=called(user_db, stands),
    rows=rows(user_db, stands),
    # Not while a captain thinks about them, or waits for them: that comes first.
    can_join=teams.looks_around(user_db)
    and not any(stand.how in ('called', 'waits') for stand in stands.values()),
    viewer_db=user_db,
    birthday_rows=club_home.birthday_rows(user_db),
  )
