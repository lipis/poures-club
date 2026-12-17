# coding: utf-8

from __future__ import absolute_import

import flask
import flask_restful

from api import helpers
import auth
import model
import util

from main import api_v1


@api_v1.resource('/auth/signin/', endpoint='api.auth.signin')
class AuthAPI(flask_restful.Resource):
  def post(self):
    handler = util.param('username') or util.param('email')
    password = util.param('password')
    if not handler or not password:
      return flask.abort(400)

    user_db = model.User.get_by(
      'email' if '@' in handler else 'username', handler.lower()
    )

    if user_db and user_db.password_hash == util.password_hash(user_db, password):
      auth.signin_user_db(user_db)
      return helpers.make_response(user_db, model.User.FIELDS)
    return flask.abort(401)
