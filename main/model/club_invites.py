from google.appengine.ext import ndb

import model


class ClubInvites(model.Base):
  """The invitations to a club that nobody joins by themselves (invites.py), all
  of them in one place: its id is the club's key."""

  # {member id: {'by': member id, 'state', 'at': since when, 'told': whether
  # whoever had to hear of it has}}
  people = ndb.JsonProperty(default={})
