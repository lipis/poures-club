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


@api_v1.resource('/day/', endpoint='api.day.list')
class DayListAPI(flask_restful.Resource):
  def get(self):
    day_dbs, day_cursor = model.Day.get_dbs()
    return helpers.make_response(day_dbs, model.Day.FIELDS, day_cursor)


@api_v1.resource('/day/<string:day_key>/', endpoint='api.day')
class DayAPI(flask_restful.Resource):
  def get(self, day_key):
    day_db = ndb.Key(urlsafe=day_key).get()
    if not day_db:
      helpers.make_not_found_exception('Day %s not found' % day_key)
    return helpers.make_response(day_db, model.Day.FIELDS)


###############################################################################
# Admin
###############################################################################
@api_v1.resource('/admin/day/', endpoint='api.admin.day.list')
class AdminDayListAPI(flask_restful.Resource):
  @auth.admin_required
  def get(self):
    day_keys = util.param('day_keys', list)
    if day_keys:
      day_db_keys = [ndb.Key(urlsafe=k) for k in day_keys]
      day_dbs = ndb.get_multi(day_db_keys)
      return helpers.make_response(day_dbs, model.day.FIELDS)

    day_dbs, day_cursor = model.Day.get_dbs()
    return helpers.make_response(day_dbs, model.Day.FIELDS, day_cursor)

  @auth.admin_required
  def delete(self):
    day_keys = util.param('day_keys', list)
    if not day_keys:
      helpers.make_not_found_exception('Day(s) %s not found' % day_keys)
    day_db_keys = [ndb.Key(urlsafe=k) for k in day_keys]
    ndb.delete_multi(day_db_keys)
    return flask.jsonify({
      'result': day_keys,
      'status': 'success',
    })


@api_v1.resource('/admin/day/<string:day_key>/', endpoint='api.admin.day')
class AdminDayAPI(flask_restful.Resource):
  @auth.admin_required
  def get(self, day_key):
    day_db = ndb.Key(urlsafe=day_key).get()
    if not day_db:
      helpers.make_not_found_exception('Day %s not found' % day_key)
    return helpers.make_response(day_db, model.Day.FIELDS)

  @auth.admin_required
  def delete(self, day_key):
    day_db = ndb.Key(urlsafe=day_key).get()
    if not day_db:
      helpers.make_not_found_exception('Day %s not found' % day_key)
    day_db.key.delete()
    return helpers.make_response(day_db, model.Day.FIELDS)
