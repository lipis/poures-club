"""The office of whoever runs the Poker club: to the club they are the owner of the place where
it plays (Lipis, 2026-12-30), with their photo on the wall. It is for the club alone
(poker_store.is_member()). For everybody else there is no such page, and their persona has an
innocent title on its frame (macro/persona.html), as in the film.

The photo is the one of their profile, until they or an admin hang another one there, from
Google Photos (model.PokerPortrait). Whoever runs the club finds on the desk whatever they can
do for the others, all in one place.

The back door is the owner's alone, and the admins' (control/poker_news.py): who gets in, which
is the page where whoever asks finds a yes or a no (control/club.py), and what gets out, the story
of each big night with one tap. So is the bin: a night that somebody deleted comes back from there
for poker_store.KEEP_DAYS, as it does from Admin > Poker."""

from datetime import datetime
import uuid

import flask
from google.appengine.ext import ndb

import auth
import clubs
import model
import photo
import poker_club
import poker_paper
import poker_persona
import poker_store

from main import app
from .club import captain_of
from .google_photos import Place
from .history import viewer
from .poker import KIND_LABELS
from .poker_news import holds_the_door
from .team import TeamTapForm
from .team import tapped_or_400


def owner_or_404():
  """Whoever has the place, for the eyes of the club."""
  user_db = captain_of(clubs.POKER) if poker_store.is_member(viewer()) else None
  if not user_db:
    flask.abort(404)
  return user_db


def can_hang(me, owner_db):
  """Whether they may change the photo on the wall."""
  return bool(me and owner_db) and (me.admin or clubs.POKER in me.open_clubs)


STORIES = 6  # at the back door. The ones from before have it on their own page


def the_door():
  """What goes through the back door: inside, whoever is in the club, and stories, the last big
  nights with the newest first."""
  nights = poker_store.played()
  found = poker_paper.papers(nights, poker_persona.players(nights), inside=True)
  return {
    'inside': poker_club.seats(poker_store.members()),
    'stories': [paper for paper in found if paper.ref != poker_paper.PUB][:STORIES],
  }


def the_bin(me):
  """The deleted nights that they can bring back (control/poker.poker_restore). One by invitation
  only that they aren't in says nothing here either."""
  return [
    deleted_db
    for deleted_db in poker_store.deleted(datetime.utcnow())
    if poker_store.as_admin(me, deleted_db.night) and poker_store.shows_to(me, deleted_db.night)
  ]


@app.route('/clubs/poker/office/')
def poker_office():
  owner_db, me = owner_or_404(), viewer()
  return flask.render_template(
    'poker/office.html',
    html_class='clubs-page',
    title='Το πίσω δωμάτιο',
    owner_db=owner_db,
    owner=poker_club.OWNER,
    portrait=model.PokerPortrait.get_by_id(owner_db.key.id()),
    can_hang=can_hang(me, owner_db),
    player=poker_persona.of(owner_db),
    door=the_door() if holds_the_door(me) else None,
    runs=poker_store.runs_club(me),
    bin=the_bin(me) if poker_store.is_owner(me) else [],
    keep_days=poker_store.KEEP_DAYS,
    night_name=poker_store.name_text,
    night_when=poker_store.when_text,
    kind_labels=KIND_LABELS,
    demo=poker_store.demo() if poker_store.can_demo(me) else None,
    tap=TeamTapForm(),
  )


@app.route('/clubs/poker/office/<version>.jpg')
def poker_portrait(version):
  portrait_db = model.PokerPortrait.get_by_id(owner_or_404().key.id())
  if not portrait_db or portrait_db.version != version:
    flask.abort(404)
  response = flask.Response(portrait_db.data, mimetype='image/jpeg')
  response.headers['X-Robots-Tag'] = 'noindex, nofollow'
  # Every photo has its own address.
  response.headers['Cache-Control'] = 'private, max-age=31536000, immutable'
  return response


class PortraitOfOwner(Place, name='owner'):
  """The photo of the owner, in the place of the one before."""

  def may_add(self):
    return can_hang(auth.current_user_db(), captain_of(clubs.POKER))

  def about(self):
    return [captain_of(clubs.POKER).key.id()]

  def add(self, picked):
    full, _thumb, (width, height) = photo.full_and_thumb(picked.jpeg())
    model.PokerPortrait(
      id=captain_of(clubs.POKER).key.id(),
      version=uuid.uuid4().hex,
      data=full,
      width=width,
      height=height,
    ).put()


@app.route('/clubs/poker/office/take-down/', methods=['POST'])
@auth.login_required
def poker_portrait_down():
  """Back to the photo of their profile. The other one is gone for good."""
  tapped_or_400()
  owner_db = owner_or_404()
  if not can_hang(auth.current_user_db(), owner_db):
    flask.abort(404)
  ndb.Key(model.PokerPortrait, owner_db.key.id()).delete()
  return flask.redirect(flask.url_for('poker_office'))
