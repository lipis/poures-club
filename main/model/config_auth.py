from google.appengine.ext import ndb

from api import fields
import model


class ConfigAuth:
  google_client_id = ndb.StringProperty(default='', verbose_name='Client ID')
  google_client_secret = ndb.StringProperty(default='', verbose_name='Client Secret')

  @property
  def has_google(self):
    return bool(self.google_client_id and self.google_client_secret)

  FIELDS = {
    'google_client_id': fields.String,
    'google_client_secret': fields.String,
  }

  FIELDS.update(model.Base.FIELDS)
