"""The office of the chairman of the casino (Lipis, 2026-12-30): a page of their own, with their
photo as chairman on the wall. It is for the club alone (poker_store.is_member()). For everybody
else there is no such page, and the chairman is a persona with the title on its frame
(macro/persona.html).

The photo is the one of their profile, until they or an admin hang another one there, from
Google Photos (model.PokerPortrait). Whoever runs the club finds on the desk whatever they can
do for the others, all in one place."""

import uuid

import flask
from google.appengine.ext import ndb

import auth
import clubs
import model
import photo
import poker_persona
import poker_store

from main import app
from .club import captain_of
from .google_photos import Place
from .history import viewer
from .team import TeamTapForm
from .team import tapped_or_400


def chairman_or_404():
  """Whoever has the chair, for the eyes of the club."""
  user_db = captain_of(clubs.POKER) if poker_store.is_member(viewer()) else None
  if not user_db:
    flask.abort(404)
  return user_db


def can_hang(me, chairman_db):
  """Whether they may change the photo on the wall."""
  return bool(me and chairman_db) and (me.admin or me.key == chairman_db.key)


@app.route('/clubs/poker/chairman/')
def poker_chairman():
  chairman_db, me = chairman_or_404(), viewer()
  return flask.render_template(
    'poker/chairman.html',
    html_class='clubs-page',
    title='Το προεδρικό γραφείο',
    chairman_db=chairman_db,
    portrait=model.PokerPortrait.get_by_id(chairman_db.key.id()),
    can_hang=can_hang(me, chairman_db),
    player=poker_persona.of(chairman_db),
    runs=poker_store.runs_club(me),
    demo=poker_store.demo() if poker_store.can_demo(me) else None,
    tap=TeamTapForm(),
  )


@app.route('/clubs/poker/chairman/<version>.jpg')
def poker_portrait(version):
  portrait_db = model.PokerPortrait.get_by_id(chairman_or_404().key.id())
  if not portrait_db or portrait_db.version != version:
    flask.abort(404)
  response = flask.Response(portrait_db.data, mimetype='image/jpeg')
  response.headers['X-Robots-Tag'] = 'noindex, nofollow'
  # Every photo has its own address.
  response.headers['Cache-Control'] = 'private, max-age=31536000, immutable'
  return response


class PortraitOfChairman(Place, name='chairman'):
  """The photo of the chairman, in the place of the one before."""

  def may_add(self):
    return can_hang(auth.current_user_db(), captain_of(clubs.POKER))

  def add(self, picked):
    full, _thumb, (width, height) = photo.full_and_thumb(picked.jpeg())
    model.PokerPortrait(
      id=captain_of(clubs.POKER).key.id(),
      version=uuid.uuid4().hex,
      data=full,
      width=width,
      height=height,
    ).put()


@app.route('/clubs/poker/chairman/take-down/', methods=['POST'])
@auth.login_required
def poker_portrait_down():
  """Back to the photo of their profile. The other one is gone for good."""
  tapped_or_400()
  chairman_db = chairman_or_404()
  if not can_hang(auth.current_user_db(), chairman_db):
    flask.abort(404)
  ndb.Key(model.PokerPortrait, chairman_db.key.id()).delete()
  return flask.redirect(flask.url_for('poker_chairman'))
