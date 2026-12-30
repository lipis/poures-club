"""The pages of the characters of the Poker club (poker_persona.py), like the ATP has them for
its players.

1. /clubs/poker/players/<key>/ is for everybody: the flag, the name on the stage, the place
   and the Elo, the hand they like the most and who they look up to. Whoever is in the club
   finds there who it is as well, with their year, their career and their last nights.
2. The others get all of them without the members behind them (poker_persona.masked()), so
   nothing in what they are sent can give one away.
3. /profile/poker/ picks another one and nothing else. A tap on a face, and they are it.
   Whoever runs the club can do it for anybody (?of=<username>), as for their place.

All of them hang next to the door of the club too, the highest Elo first
(templates/poker/door.html)."""

import random

import flask

import auth
import config
from i18n import gettext as _
import model
import og_cards
import poker_career
import poker_cast
import poker_persona
import poker_stats
import poker_store
import poker_tour

from main import app
from .history import viewer
from .og import drawn
from .og import jpg
from .team import TeamTapForm
from .team import tapped_or_400

LAST = 5  # nights on the page of one of them, for the club


###############################################################################
# The page of one of them
###############################################################################
@app.route('/clubs/poker/players/<key>/')
def persona(key):
  if key not in poker_cast.BY_KEY:
    flask.abort(404)
  nights = poker_store.played()
  among = poker_persona.players(nights)
  owner = poker_persona.owner(among)
  at = next((n for n, player in enumerate(among) if player.persona.key == key), None)
  if at is None:
    return flask.redirect(flask.url_for('club_poker'))  # nobody is this one now
  me = viewer()
  career = poker_persona.careers(nights, among).get(key)
  inside = None
  if poker_store.is_member(me):
    inside = for_the_club(among[at], nights, me)
  else:
    among = poker_persona.masked(among)
  player = among[at]
  return flask.render_template(
    'poker/persona.html',
    html_class='clubs-page',
    title=player.persona.name,
    share_title=_('{name}, πόκερ στο υπόγειο', name=player.persona.name),
    description=_('Το όνομα είναι καλλιτεχνικό. Το Elo είναι αληθινό.'),
    og_image=flask.url_for('og_persona', key=key, v=2),
    og_image_alt=_('Ένας από τους χαρακτήρες του υπογείου, μπροστά στη σημαία του.'),
    player=player,
    career=career,
    hand=poker_career.hand(player.persona.hand, career),
    ranked=sum(one.place is not None for one in among),
    owner=owner,
    around=(among[at - 1] if at else None, among[at + 1] if at + 1 < len(among) else None),
    among=among,
    inside=inside,
  )


def for_the_club(player, nights, me):
  """What the page of a persona has for whoever is in the club: who it is, the table and the
  last nights."""
  year, user_id = poker_store.table_year(nights), player.user.key.id()
  rows = [
    next((row for row in poker_stats.money_table(some) if row['user'] == user_id), None)
    for some in ([n for n in nights if poker_store.year_of(n) == year], nights)
  ]
  return {
    'user': player.user,
    'is_me': player.user.key == me.key,
    'edit_url': edit_url(player.user, me),
    'year': year,
    'now': rows[0],
    'ever': rows[1],
    'nights': last_nights(user_id, nights),
  }


def last_nights(user_id, nights):
  """The last nights that a member put money in, the newest first: the night, how many they
  were, their place in a tournament, what it did to their Elo, and to their pocket."""
  found = []
  _ratings, per_night = poker_store.elo(nights)
  for night_db in reversed(nights):
    money = poker_stats.money_of(night_db)
    mine = [p['id'] for p in night_db.players or [] if p['user'] == user_id and p['id'] in money]
    if not mine:
      continue
    places = {}
    if night_db.tournament and not poker_stats.undecided(night_db):
      standings = poker_tour.standings(night_db.actions, night_db.deal)
      places = {one: place for place, ids in standings for one in ids}
    put, took = money[mine[0]]
    found.append(
      {
        'night': night_db,
        'name': poker_store.name_text(night_db),
        'day': poker_store.day_text(night_db),
        'of': len(money),
        'place': places.get(mine[0]),
        'elo': per_night.get(night_db.key.id(), {}).get(mine[0]),
        'net': took - put,
      }
    )
    if len(found) == LAST:
      break
  return found


@app.template_global('persona_url')
def persona_url(user_db):
  """The page of the persona of a member, for a link that only the club sees. None for whoever
  isn't in it, and when they have none."""
  if not poker_store.is_member(viewer()):
    return None
  player = poker_persona.of(user_db)
  return flask.url_for('persona', key=player.persona.key) if player else None


def edit_url(user_db, me):
  """Where whoever looks can change the persona of this member, None if they can't."""
  if user_db.key == me.key:
    return flask.url_for('persona_pick')
  if poker_store.runs_club(me):
    return flask.url_for('persona_pick', of=user_db.username)
  return None


@app.route('/og/poker/<key>.jpg')
def og_persona(key):
  """Everybody can see it, so it is only about the persona, whoever that is."""
  one = poker_cast.BY_KEY.get(key)
  if not one:
    flask.abort(404)
  card = drawn(og_cards.persona_card, one.key, one.short, one.nick, config.BRAND_NAME)
  return jpg(card, 86400)


###############################################################################
# Changing it
###############################################################################
def whose():
  """Whose persona it is to pick: their own, or anybody's for whoever runs the club."""
  me, username = auth.current_user_db(), flask.request.args.get('of')
  user_db = model.User.get_by('username', username) if username else me
  if not poker_store.is_member(me) or not user_db:
    flask.abort(404)
  if user_db.key != me.key and not poker_store.runs_club(me):
    flask.abort(404)
  return user_db


@app.route('/profile/poker/')
@auth.login_required
def persona_pick():
  user_db = whose()
  is_me = user_db.key == auth.current_user_key()
  among = poker_persona.players()
  mine = poker_persona.of(user_db, among)
  if not mine:
    return flask.redirect(flask.url_for('club_poker'))  # an admin who doesn't play
  taken = {player.persona.key: player.user for player in among if player is not mine}
  free = [one for one in poker_cast.CAST if one.key not in taken and one != mine.persona]
  return flask.render_template(
    'poker/persona_pick.html',
    html_class='clubs-page',
    title='Η περσόνα σου' if is_me else 'Οι περσόνες',
    user_db=user_db,
    is_me=is_me,
    of=None if is_me else user_db.username,
    player=mine,
    owner=poker_persona.owner(among),
    taken=taken,
    tables=[(flag, who, poker_cast.of(flag)) for flag, who in poker_cast.COUNTRIES.items()],
    suggested=random.choice(free) if free else None,
    tap=TeamTapForm(),
  )


@app.route('/profile/poker/save/', methods=['POST'])
@auth.login_required
def persona_save():
  tapped_or_400()
  user_db, key = whose(), flask.request.form.get('key')
  if key not in poker_cast.BY_KEY or not poker_persona.of(user_db):
    flask.abort(400)
  if poker_persona.pick(user_db, key):
    name = poker_cast.BY_KEY[key].short
    flask.flash(_('Χάρηκα, {name}.', name=name), category='success')
  else:
    flask.flash(_('Μόλις την πήρε κάποιος άλλος. Διάλεξε μία ελεύθερη.'), category='danger')
  return flask.redirect(flask.url_for('persona_pick', of=flask.request.args.get('of')))
