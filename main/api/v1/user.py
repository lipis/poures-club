from google.appengine.ext import ndb
import flask
import flask_restful
from werkzeug import exceptions

from api import helpers
import admins
import auth
import model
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
  was only theirs goes: open challenges and phone notification sign-ups."""
  admin_dbs = model.User.query(model.User.admin == True).fetch()
  refused = admins.refusal(admin_dbs, {key: (False, False) for key in user_db_keys})
  if refused:
    raise exceptions.Conflict(refused)
  delete_users(user_db_keys)
  leftover_keys = []
  for user_key in user_db_keys:
    leftover_keys += model.Challenge.query(model.Challenge.challenger_key == user_key).fetch(
      keys_only=True
    )
    leftover_keys += model.Challenge.query(model.Challenge.challenged_key == user_key).fetch(
      keys_only=True
    )
    leftover_keys += model.PushSubscription.query(
      model.PushSubscription.user_key == user_key
    ).fetch(keys_only=True)
  ndb.delete_multi(leftover_keys)


@ndb.transactional(xg=True)
def delete_users(user_db_keys):
  ndb.delete_multi(user_db_keys)
