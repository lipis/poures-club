"""The lobby of all the clubs: where the site opens for whoever is in none, so for every new user
(Lipis, 2026-12-27: "just have one dashboard for the new users, and we'll decide later"). It is
the same room that the guests of a special night come to (lounge.py), on any other day.

It has the reception, that says where they are and answers what they ask (support.py), the sofa
with whoever hangs out there (sofa.py), and a door for every club, next to whoever is first in it,
or for a closed one the character that they are out here (poker_persona.py). All of that is on the
pages of the clubs too, for everybody.

One tap on a door asks its captain to let them in, and another takes it back, without leaving the
lobby (club_join.py). Whoever was called finds it on top (invites.py). Under the doors is what
there is to do in the meantime: Poures TV, the fan club, and the other way in, for whoever would
sit in a player's box and not play (box.py).

User.in_lobby says who is new. A founder or an admin who is in no club lands here as well, and
/lobby/ is for everybody: the crew comes by to say hello, and a visitor has a look. Nobody hears
there of a closed club or of an evening that they aren't called to: whoever is on the list of a
special night has it on their own lobby, and the rest not a word."""

import collections
from datetime import datetime

import flask
import flask_wtf

import auth
import chess_club
import club_elo
import clubs
import i18n
import invites
import lounge
import meetings
import model
from once import asking_once
import poker_persona
import poker_store
import seasons
import slam_store
import sofa
import teams

from main import app
from . import club_home
from . import live
from .club_join import door_of
from .history import CLUBS
from .history import garmin_members
from .lounge import key_of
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
  ranked = [db for db in model.User.by_rank() if db.elo > 0 and db.seen and not db.needs_win]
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


def how_they_stand(user_db, key, stand):
  return {
    'how': stand.how,
    'again': stand.again and meetings.to_local(stand.again),
    'opens': stand.how == 'out' and invites.opens(user_db, key),
  }


def rows(user_db, stands):
  """The clubs that they hear of, tennis first, and how they stand with each
  (invites.stands()). A visitor stands with none: for them each door is the way to its page."""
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
      **(how_they_stand(user_db, key, stands[key]) if stands else {'how': None}),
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


###############################################################################
# The page
###############################################################################
def is_live():
  """A tap or a question of site/lounge.ts, that wants only its part of the page back."""
  return bool(flask.request.headers.get('X-Live'))


def ticket_of(user_db, now):
  """The special night that they are on the list of, for the sofa there (lounge.py): when it is
  and the number of their coat. None for everybody else, who hears nothing of it."""
  night_db = poker_store.special_night(now) if user_db else None
  if not night_db or night_db.status == 'closed' or night_db.rehearsal:
    return None
  lounge_db = lounge.of(night_db)
  guest = lounge.member(lounge.coming(lounge_db), user_db)
  if not guest or poker_store.at_table(user_db, night_db):
    return None
  return {
    'when': poker_store.when_text(night_db),
    'number': lounge.number(lounge_db, guest),
    'url': flask.url_for('lounge_page', key=key_of(night_db)),
  }


def part(user_db, now):
  """What changes while the page is open: the reception and the sofa."""
  return {
    'sofa': sofa.seen_by(user_db, now),
    'ticket': ticket_of(user_db, now),
    'can_sit': sofa.can_sit(user_db),
    'viewer_db': user_db,
  }


@asking_once()
def lobby(user_db):
  now, looks = datetime.utcnow(), seasons.shelter(slam_store.today())
  stands = invites.stands(user_db, now) if user_db else None
  return flask.render_template(
    'lobby.html',
    html_class='lounge-page lobby-page',
    title='Lobby' if not user_db or user_db.in_crew else 'Αρχική',
    description=i18n.gettext('Μια πόρτα για κάθε club, κι ένας καναπές μέχρι να ανοίξουν.'),
    og_image='/p/img/lounge/%s.jpg?v=1' % looks['season'],  # main/og/README.md
    og_image_alt=i18n.gettext('Ένα καταφύγιο στο βουνό, με καναπέ, τζάκι και τηλεόραση'),
    called=called(user_db, stands) if user_db else [],
    rows=rows(user_db, stands),
    # Not while a captain thinks about them, or waits for them: that comes first.
    can_join=bool(user_db)
    and teams.looks_around(user_db)
    and not any(stand.how in ('called', 'waits') for stand in stands.values()),
    **looks,
    birthday_rows=club_home.birthday_rows(user_db),
    **part(user_db, now),
  )


TAPS = {'sit': sofa.sit, 'stand': sofa.stand}


class SofaForm(flask_wtf.FlaskForm):
  """Only the CSRF token, for as long as the page may stay open on a phone."""

  class Meta:
    csrf_time_limit = 7 * 24 * 60 * 60  # seconds


@app.route('/lobby/', methods=['GET', 'POST'])
def lobby_page():
  user_db, now = auth.current_user_db(), datetime.utcnow()
  if auth.current_outsider_db():
    return club_home.go('box_home')  # they have a place of their own
  if flask.request.method == 'POST':
    if not user_db:
      flask.abort(401)
    do = flask.request.form.get('do')
    if do not in TAPS or not SofaForm().validate_on_submit():
      flask.abort(400)
    TAPS[do](user_db, now)
    if not is_live():
      return flask.redirect(flask.url_for('lobby_page'))
  if is_live():
    sofa.is_here(user_db)
    return live.no_store(
      flask.make_response(flask.render_template('lobby/part.html', **part(user_db, now)))
    )
  return lobby(user_db)


app.jinja_env.globals.update(
  sofa_form=SofaForm, on_the_sofa=lambda: len(sofa.seats(datetime.utcnow()))
)
