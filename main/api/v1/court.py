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


@api_v1.resource('/court/', endpoint='api.court.list')
class CourtListAPI(flask_restful.Resource):
  def get(self):
    court_dbs, court_cursor = model.Court.get_dbs()
    return helpers.make_response(court_dbs, model.Court.FIELDS, court_cursor)


@api_v1.resource('/court/<string:court_key>/', endpoint='api.court')
class CourtAPI(flask_restful.Resource):
  def get(self, court_key):
    court_db = ndb.Key(urlsafe=court_key).get()
    if not court_db:
      helpers.make_not_found_exception('Court %s not found' % court_key)
    return helpers.make_response(court_db, model.Court.FIELDS)


###############################################################################
# Admin
###############################################################################
@api_v1.resource('/admin/court/', endpoint='api.admin.court.list')
class AdminCourtListAPI(flask_restful.Resource):
  @auth.admin_required
  def get(self):
    court_keys = util.param('court_keys', list)
    if court_keys:
      court_db_keys = [ndb.Key(urlsafe=k) for k in court_keys]
      court_dbs = ndb.get_multi(court_db_keys)
      return helpers.make_response(court_dbs, model.Court.FIELDS)

    court_dbs, court_cursor = model.Court.get_dbs()
    return helpers.make_response(court_dbs, model.Court.FIELDS, court_cursor)

  @auth.admin_required
  def delete(self):
    court_keys = util.param('court_keys', list)
    if not court_keys:
      helpers.make_not_found_exception('Court(s) %s not found' % court_keys)
    court_db_keys = [ndb.Key(urlsafe=k) for k in court_keys]
    ndb.delete_multi(court_db_keys)
    return flask.jsonify({
      'result': court_keys,
      'status': 'success',
    })


@api_v1.resource('/admin/court/<string:court_key>/', endpoint='api.admin.court')
class AdminCourtAPI(flask_restful.Resource):
  @auth.admin_required
  def get(self, court_key):
    court_db = ndb.Key(urlsafe=court_key).get()
    if not court_db:
      helpers.make_not_found_exception('Court %s not found' % court_key)
    return helpers.make_response(court_db, model.Court.FIELDS)

  @auth.admin_required
  def delete(self, court_key):
    court_db = ndb.Key(urlsafe=court_key).get()
    if not court_db:
      helpers.make_not_found_exception('Court %s not found' % court_key)
    court_db.key.delete()
    return helpers.make_response(court_db, model.Court.FIELDS)
