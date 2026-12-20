# coding: utf-8

from __future__ import absolute_import

from google.appengine.ext import ndb
import flask
import flask_restful

from api import helpers
import auth
import model
import slam_store
import task
import util

from main import api_v1


@api_v1.resource('/match/', endpoint='api.match.list')
class MatchListAPI(flask_restful.Resource):
  def get(self):
    match_dbs, match_cursor = model.Match.get_dbs()
    return helpers.make_response(match_dbs, model.Match.FIELDS, match_cursor)


@api_v1.resource('/match/<string:match_key>/', endpoint='api.match')
class MatchAPI(flask_restful.Resource):
  def get(self, match_key):
    match_db = ndb.Key(urlsafe=match_key).get()
    if not match_db:
      helpers.make_not_found_exception('Match %s not found' % match_key)
    return helpers.make_response(match_db, model.Match.FIELDS)


###############################################################################
# Admin
###############################################################################
@api_v1.resource('/admin/match/', endpoint='api.admin.match.list')
class AdminMatchListAPI(flask_restful.Resource):
  @auth.admin_required
  def get(self):
    match_keys = util.param('match_keys', list)
    if match_keys:
      match_db_keys = [ndb.Key(urlsafe=k) for k in match_keys]
      match_dbs = ndb.get_multi(match_db_keys)
      return helpers.make_response(match_dbs, model.Match.FIELDS)

    match_dbs, match_cursor = model.Match.get_dbs()
    return helpers.make_response(match_dbs, model.Match.FIELDS, match_cursor)

  @auth.admin_required
  def delete(self):
    match_keys = util.param('match_keys', list)
    if not match_keys:
      helpers.make_not_found_exception('Match(s) %s not found' % match_keys)
    match_db_keys = [ndb.Key(urlsafe=k) for k in match_keys]
    match_dbs = [match_db for match_db in ndb.get_multi(match_db_keys) if match_db]
    ndb.delete_multi(match_db_keys)
    if match_dbs:
      task.task_calculate_day(min(match_db.date for match_db in match_dbs))
    for match_db in match_dbs:
      slam_store.safely(slam_store.match_deleted, match_db.key.id())
    return flask.jsonify({
      'result': match_keys,
      'status': 'success',
    })


@api_v1.resource('/admin/match/<string:match_key>/', endpoint='api.admin.match')
class AdminMatchAPI(flask_restful.Resource):
  @auth.admin_required
  def get(self, match_key):
    match_db = ndb.Key(urlsafe=match_key).get()
    if not match_db:
      helpers.make_not_found_exception('Match %s not found' % match_key)
    return helpers.make_response(match_db, model.Match.FIELDS)

  @auth.admin_required
  def delete(self, match_key):
    match_db = ndb.Key(urlsafe=match_key).get()
    if not match_db:
      helpers.make_not_found_exception('Match %s not found' % match_key)
    match_db.key.delete()
    task.task_calculate_day(match_db.date)
    slam_store.safely(slam_store.match_deleted, match_db.key.id())
    return helpers.make_response(match_db, model.Match.FIELDS)
