# coding: utf-8

from __future__ import absolute_import

from google.appengine.ext import ndb
import flask
import flask_restful

from api import helpers
import auth
import model
import util

from main import api_v1


@api_v1.resource('/elo/', endpoint='api.elo.list')
class EloListAPI(flask_restful.Resource):
  def get(self):
    elo_dbs, elo_cursor = model.Elo.get_dbs()
    return helpers.make_response(elo_dbs, model.Elo.FIELDS, elo_cursor)


@api_v1.resource('/elo/<string:elo_key>/', endpoint='api.elo')
class EloAPI(flask_restful.Resource):
  def get(self, elo_key):
    elo_db = ndb.Key(urlsafe=elo_key).get()
    if not elo_db:
      helpers.make_not_found_exception('Elo %s not found' % elo_key)
    return helpers.make_response(elo_db, model.Elo.FIELDS)


###############################################################################
# Admin
###############################################################################
@api_v1.resource('/admin/elo/', endpoint='api.admin.elo.list')
class AdminEloListAPI(flask_restful.Resource):
  @auth.admin_required
  def get(self):
    elo_keys = util.param('elo_keys', list)
    if elo_keys:
      elo_db_keys = [ndb.Key(urlsafe=k) for k in elo_keys]
      elo_dbs = ndb.get_multi(elo_db_keys)
      return helpers.make_response(elo_dbs, model.elo.FIELDS)

    elo_dbs, elo_cursor = model.Elo.get_dbs()
    return helpers.make_response(elo_dbs, model.Elo.FIELDS, elo_cursor)

  @auth.admin_required
  def delete(self):
    elo_keys = util.param('elo_keys', list)
    if not elo_keys:
      helpers.make_not_found_exception('Elo(s) %s not found' % elo_keys)
    elo_db_keys = [ndb.Key(urlsafe=k) for k in elo_keys]
    ndb.delete_multi(elo_db_keys)
    return flask.jsonify({
      'result': elo_keys,
      'status': 'success',
    })


@api_v1.resource('/admin/elo/<string:elo_key>/', endpoint='api.admin.elo')
class AdminEloAPI(flask_restful.Resource):
  @auth.admin_required
  def get(self, elo_key):
    elo_db = ndb.Key(urlsafe=elo_key).get()
    if not elo_db:
      helpers.make_not_found_exception('Elo %s not found' % elo_key)
    return helpers.make_response(elo_db, model.Elo.FIELDS)

  @auth.admin_required
  def delete(self, elo_key):
    elo_db = ndb.Key(urlsafe=elo_key).get()
    if not elo_db:
      helpers.make_not_found_exception('Elo %s not found' % elo_key)
    elo_db.key.delete()
    return helpers.make_response(elo_db, model.Elo.FIELDS)
