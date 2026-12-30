from google.appengine.ext import ndb

import i18n
import model


class SupportTalk(model.Base):
  """What somebody and the support have told each other (support.py). The id is its number too."""

  number = ndb.IntegerProperty(required=True)
  # Whoever wrote, None without an account. Then the token opens it, in its address and in the
  # cookie of their browser.
  user_key = ndb.KeyProperty(kind=model.User)
  token = ndb.StringProperty(required=True, indexed=False)
  name = ndb.StringProperty(default='', indexed=False)  # what they called themselves
  lang = ndb.StringProperty(default=i18n.DEFAULT, indexed=False)  # of the page they write on
  about = ndb.StringProperty(default='', indexed=False)  # support.topic()
  code = ndb.IntegerProperty(indexed=False)  # of the error page that they came from
  # In the order they came: {'id', 'at', 'by': the id of a member or 0, 'desk': whether it is
  # ours} with a 'text', and 'prompt' when it is one, or with an 'event': 'solved', or 'votes'
  # with what the club said of it ('yes', 'no', 'said': [{'by', 'text'}]).
  lines = ndb.JsonProperty(default=[], compressed=True)
  made = ndb.IntegerProperty(default=0, indexed=False)  # lines ever, with those taken back
  # The last line of the other side that each of the two has read.
  seen = ndb.IntegerProperty(default=0, indexed=False)  # the desk
  read = ndb.IntegerProperty(default=0, indexed=False)  # whoever wrote
  # What comes out of the above (support.settle), for the queries.
  waits = ndb.BooleanProperty(default=False)  # for an answer
  unread = ndb.BooleanProperty(default=False)  # there is one that they haven't read
  solved = ndb.DateTimeProperty()  # None while it is open
  last = ndb.DateTimeProperty()  # when something was last said

  @property
  def ref(self):
    """What its address ends in."""
    return str(self.number) if self.user_key else '%d-%s' % (self.number, self.token)

  @classmethod
  def of(cls, user_key):
    return cls.query(cls.user_key == user_key).fetch()


class SupportDevice(ndb.Model):
  """The phone of somebody without an account, which rings when the support answers. The id is
  that of its subscription (push.subscription_id). Not one of the club's
  (model.PushSubscription): it hears of these conversations and of nothing else."""

  talks = ndb.IntegerProperty(repeated=True)  # their numbers
  lang = ndb.StringProperty(default=i18n.DEFAULT, indexed=False)
  endpoint = ndb.StringProperty(required=True, indexed=False)
  p256dh = ndb.StringProperty(required=True, indexed=False)
  auth = ndb.StringProperty(required=True, indexed=False)
  created = ndb.DateTimeProperty(auto_now_add=True, indexed=False)

  @classmethod
  def of(cls, number):
    return cls.query(cls.talks == number).fetch()
