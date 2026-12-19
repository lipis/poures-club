# coding: utf-8

from __future__ import absolute_import

from google.appengine.ext import ndb

from api import fields
import model


class ConfigAuth(object):
  facebook_app_id = ndb.StringProperty(default='', verbose_name='App ID')
  facebook_app_secret = ndb.StringProperty(default='', verbose_name='App Secret')
  github_client_id = ndb.StringProperty(default='', verbose_name='Client ID')
  github_client_secret = ndb.StringProperty(default='', verbose_name='Client Secret')
  google_client_id = ndb.StringProperty(default='', verbose_name='Client ID')
  google_client_secret = ndb.StringProperty(default='', verbose_name='Client Secret')

  @property
  def has_facebook(self):
    return bool(self.facebook_app_id and self.facebook_app_secret)

  @property
  def has_google(self):
    return bool(self.google_client_id and self.google_client_secret)

  @property
  def has_github(self):
    return bool(self.github_client_id and self.github_client_secret)


  FIELDS = {
    'facebook_app_id': fields.String,
    'facebook_app_secret': fields.String,
    'github_client_id': fields.String,
    'github_client_secret': fields.String,
    'google_client_id': fields.String,
    'google_client_secret': fields.String,
  }

  FIELDS.update(model.Base.FIELDS)
