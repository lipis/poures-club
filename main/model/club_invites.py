from google.appengine.ext import ndb

import model


class ClubInvites(model.Base):
  """Who is at a club's door, invited or on their own (invites.py), all of them in
  one place: its id is the club's key."""

  # {member id: {'by': member id, their own if they knocked, 'state', 'at': since
  # when, 'told': whether whoever had to hear of it has}}
  people = ndb.JsonProperty(default={})
