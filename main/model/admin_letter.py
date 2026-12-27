from google.appengine.ext import ndb

import model


class AdminLetter(model.Base):
  """The admins' letter (letter.py). One entity, with the id 'master'."""

  text = ndb.TextProperty(default='')
  user_key = ndb.KeyProperty(kind='User', indexed=False)  # who wrote in it last
  opened = ndb.KeyProperty(kind='User', repeated=True, indexed=False)  # who broke the seal

  @classmethod
  def get_master_db(cls):
    return cls.get_by_id('master') or cls(id='master')

  def is_sealed(self, user_db):
    return bool(self.text) and user_db.key not in self.opened
