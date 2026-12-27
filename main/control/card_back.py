"""The back of a member's deck of cards (card_backs.py): the picture, that browsers keep
until something on it changes, and the words for what is on it. It is next to their
photo on their page, where a tap opens the words (macro/card_back.html), and on the felt
of their place if they have a deck there (macro/poker_house.html).

Their page is public and has all of it already. Nothing that isn't may get in here."""

from collections import namedtuple
from datetime import date
import zlib

import flask

from i18n import gettext as _
import achievements
import captains
import card_backs
import clubs
import match_cache
import model

from main import app
from .slam import slam_titles

METALS = list(card_backs.METALS)  # first, second and third

# url is where the picture is. titles are [(metal, what it is for)], the best first.
Deck = namedtuple('Deck', 'user back svg url titles')


def _colours():
  """Everybody's two colours, once for each request."""
  if 'deck_colours' not in flask.g:
    keys = model.User.query().order(model.User.created).fetch(keys_only=True)
    flask.g.deck_colours = card_backs.colours([key.id() for key in keys])
  return flask.g.deck_colours


def _year_ends():
  """{year: [players, by the Elo they ended it with]} for the years that are over."""
  this_year = date.today().year

  def work_out():
    _stats, totals, start = achievements.player_stats(match_cache.rows())
    return achievements.year_end_ranks(totals, start, this_year)

  return match_cache.cached('year_ends', work_out, extra=this_year)


def _titles(user_db):
  """The Slams they won, and the years they ended first, second or third."""
  titles = [(METALS[0], slam_db.name) for slam_db in slam_titles(user_db)]
  for year, players in sorted(_year_ends().items(), reverse=True):
    if user_db.key in players[: len(METALS)]:
      place = players.index(user_db.key) + 1
      titles.append((METALS[place - 1], _('No. {place} του {year}', place=place, year=year)))
  return sorted(titles, key=lambda title: METALS.index(title[0]))


def deck_of(user_db):
  user_id, race, titles = user_db.key.id(), user_db.wc3_race, _titles(user_db)
  back = card_backs.Back(
    name=card_backs.spelled(user_db.username),
    colours=_colours()[user_id],
    cut=card_backs.pattern(user_id),
    signs=card_backs.signs(user_db.club_tags_keys(), race and race[0]),
    stars=[metal for metal, _words in titles],
    pearls=len(match_cache.player_matches(user_db.key)) // card_backs.PEARL,
    crown=bool(user_db.owned_clubs),
    potato=user_db.founder,
  )
  svg = card_backs.draw(back)
  url = flask.url_for(
    'card_back', username=user_db.username, v='%x' % zlib.crc32(svg.encode('utf-8'))
  )
  return Deck(user_db, back, svg, url, titles)


def deck_story(deck, tennis_profile=False):
  """What is on the card, a line for each kind: [[(its picture, its words)]]. A tennis
  player's page says nothing of the founders (bit/user_tags.html), so the potato stays
  unexplained there."""
  user_db, back = deck.user, deck.back
  race, pearls = user_db.wc3_race, back.pearls
  signs = [
    (race[0], '%s: %s' % (name, race[2])) if race and key == clubs.WARCRAFT else (key, _(name))
    for key, _icon, name in user_db.club_tags
  ] or [(back.signs[0], _('Μια απλή τράπουλα, ώσπου να έρθει το πρώτο club'))]
  crowns = [
    ('crown', '%s · %s' % (captains.title(key), _(name)))
    for key, _icon, name in user_db.owned_clubs
  ]
  lines = [
    [('colours', _('Δύο χρώματα που μαζί δεν τα έχει κανείς άλλος'))],
    signs,
    deck.titles,
    [('pearls', _('Πέρλες: {n}, μία για κάθε {m} αγώνες', n=pearls, m=card_backs.PEARL))]
    if pearls
    else [],
    crowns,
    [('potato', _('Ιδρυτής των Πουρέδων'))] if back.potato and not tennis_profile else [],
    [('morse', _('Γύρω γύρω κάτι γράφει, σε Μορς'))],
  ]
  return [[(card_backs.tile(back, part), words) for part, words in line] for line in lines if line]


app.jinja_env.globals.update(deck_of=deck_of, deck_story=deck_story)


@app.route('/deck/<username>.svg')
def card_back(username):
  user_db = model.User.get_by('username', username)
  if not user_db:
    flask.abort(404)
  deck = deck_of(user_db)
  response = flask.make_response(deck.svg)
  response.headers['Content-Type'] = 'image/svg+xml'
  # The address changes together with the drawing, so what is at it can stay for good.
  response.headers['Cache-Control'] = (
    'public, max-age=31536000, immutable'
    if flask.request.full_path == deck.url
    else 'public, max-age=300'
  )
  return response
