from google.appengine.ext import ndb

import model


class AcademyCall(model.Base):
  """A call to run or to ride with us, sent by hand to somebody who may not be on the site
  (academy_calls.py). Its id is the secret of their link."""

  by_key = ndb.KeyProperty(kind=model.User, required=True)
  at = ndb.DateTimeProperty(required=True)
  state = ndb.StringProperty(required=True)
  clubs = ndb.StringProperty(repeated=True, indexed=False)
  # Both go once somebody is in with it, or once it is over.
  name = ndb.StringProperty(default='', indexed=False)
  phone = ndb.StringProperty(default='', indexed=False)
  line = ndb.IntegerProperty(default=0, indexed=False)  # which of the messages it has
  who_key = ndb.KeyProperty(kind=model.User)  # whoever said yes
