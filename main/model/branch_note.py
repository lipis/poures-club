from google.appengine.ext import ndb

import model


class BranchNote(model.Base):
  """What whoever runs a branch told the one who listens, and what they heard back
  (branch_talk.py)."""

  branch = ndb.StringProperty(required=True)  # its key in branches.BRANCHES
  user_key = ndb.KeyProperty(kind=model.User, required=True)
  # The step of its training that they didn't get (training.py), and then the text may be empty.
  step = ndb.StringProperty(default='', indexed=False)
  text = ndb.TextProperty(required=True)
  answer = ndb.TextProperty(default='')
  answered = ndb.DateTimeProperty()  # None until then

  @classmethod
  def of(cls, user_key):
    """Everything they have said, in all of their branches."""
    return cls.query(cls.user_key == user_key)
