from google.appengine.ext import ndb
import flask
import flask_restful
from werkzeug import exceptions

from api import helpers
import academy_calls
import academy_friends
import admins
import auth
import bet
import bets
import blackboard
import branch_talk
import invites
import match_photos
import model
import outings
import pacts
import poker_address
import poker_house
import poker_persona
import press
import sauna
import secret_pages
import stream_store
import support
import teams
import thoughts
import util

from main import api_v1


@api_v1.resource('/admin/user/', endpoint='api.admin.user.list')
class AdminUserListAPI(flask_restful.Resource):
  @auth.admin_required
  def get(self):
    user_keys = util.param('user_keys', list)
    if user_keys:
      user_db_keys = [ndb.Key(urlsafe=k) for k in user_keys]
      user_dbs = ndb.get_multi(user_db_keys)
      return helpers.make_response(user_dbs, model.User.FIELDS)

    user_dbs, cursors = model.User.get_dbs(prev_cursor=True)
    return helpers.make_response(user_dbs, model.User.FIELDS, cursors)

  @auth.admin_required
  def delete(self):
    user_keys = util.param('user_keys', list)
    if not user_keys:
      helpers.make_not_found_exception('User(s) %s not found' % user_keys)
    user_db_keys = [ndb.Key(urlsafe=k) for k in user_keys]
    delete_user_dbs(user_db_keys)
    return flask.jsonify(
      {
        'result': user_keys,
        'status': 'success',
      }
    )


@api_v1.resource('/admin/user/<string:user_key>/', endpoint='api.admin.user')
class AdminUserAPI(flask_restful.Resource):
  @auth.admin_required
  def get(self, user_key):
    user_db = ndb.Key(urlsafe=user_key).get()
    if not user_db:
      helpers.make_not_found_exception('User %s not found' % user_key)
    return helpers.make_response(user_db, model.User.FIELDS)

  @auth.admin_required
  def delete(self, user_key):
    user_db = ndb.Key(urlsafe=user_key).get()
    if not user_db:
      helpers.make_not_found_exception('User %s not found' % user_key)
    delete_user_dbs([user_db.key])
    return helpers.make_response(user_db, model.User.FIELDS)


###############################################################################
# Helpers
###############################################################################
def delete_user_dbs(user_db_keys):
  """Deletes members. Their matches, Elo and records stay (other players'
  history needs them; the pages show "Former member", see former.py). What
  was only theirs goes: their bets, invitations, team and phone notification
  sign-ups, and what they brought from their watch."""
  admin_dbs = model.User.query(model.User.admin == True).fetch()
  refused = admins.refusal(admin_dbs, {key: (False, False) for key in user_db_keys})
  if refused:
    raise exceptions.Conflict(refused)
  names = {user_db.known_as for user_db in ndb.get_multi(user_db_keys) if user_db}
  delete_users(user_db_keys)
  match_photos.forget(user_db_keys)  # the matches stay, without their faces
  press.forget(user_db_keys)  # and without their words
  leftover_keys = []
  if names & {side.username for side in bet.SIDES}:
    leftover_keys += bets.dinner_keys(bets.FIRST)
  for user_key in user_db_keys:
    for bet_key in (
      *model.Bet.query(model.Bet.challenger_key == user_key).fetch(keys_only=True),
      *model.Bet.query(model.Bet.challenged_key == user_key).fetch(keys_only=True),
    ):
      leftover_keys += [bet_key, *bets.dinner_keys(str(bet_key.id()))]
    leftover_keys += model.Slip.keys_of(user_key)
    leftover_keys += model.ChipBet.keys_of(user_key)
    for kind in (model.PushSubscription, model.TvFollower):
      leftover_keys += kind.query(kind.user_key == user_key).fetch(keys_only=True)
    leftover_keys += model.Watch.keys_of(user_key.id())
    leftover_keys.append(ndb.Key(model.PokerPortrait, user_key.id()))
  ndb.delete_multi(leftover_keys)
  # And their poker place, whose cards go back in the deck, where that is, and their persona.
  poker_house.forget([user_key.id() for user_key in user_db_keys])
  poker_address.forget([user_key.id() for user_key in user_db_keys])
  poker_persona.forget([user_key.id() for user_key in user_db_keys])
  invites.forget([user_key.id() for user_key in user_db_keys])
  teams.forget(user_db_keys)
  academy_calls.forget(user_db_keys)
  outings.forget(user_db_keys)
  sauna.forget(user_db_keys)
  blackboard.forget(user_db_keys)
  academy_friends.forget(user_db_keys)
  secret_pages.forget(user_db_keys)
  bets.forget_guests([user_key.id() for user_key in user_db_keys])
  branch_talk.forget(user_db_keys)
  support.forget(user_db_keys)
  thoughts.forget(user_db_keys)
  pacts.forget(user_db_keys)
  model.Backstage.forget(user_db_keys)
  stream_store.forget([user_key.id() for user_key in user_db_keys])


@ndb.transactional(xg=True)
def delete_users(user_db_keys):
  ndb.delete_multi(user_db_keys)
