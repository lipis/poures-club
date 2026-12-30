from google.appengine.ext import ndb

import model


class BranchNote(model.Base):
  """What whoever runs a branch, or would like to, told the one who listens, and what they heard
  back (branch_talk.py)."""

  branch = ndb.StringProperty(required=True)  # its key in branches.BRANCHES, or hiring.IDEA
  user_key = ndb.KeyProperty(kind=model.User, required=True)
  # What it is about: the step of its training that they didn't get (training.py), or one of
  # branch_talk.ABOUT. Then the text may be empty.
  step = ndb.StringProperty(default='', indexed=False)
  text = ndb.TextProperty(required=True)
  answer = ndb.TextProperty(default='')
  # None until then. Without an answer it was the contract itself (hiring.settle()).
  answered = ndb.DateTimeProperty()

  @classmethod
  def of(cls, user_key):
    """Everything they have said, in all of their branches."""
    return cls.query(cls.user_key == user_key)
