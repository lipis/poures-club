from google.appengine.ext import ndb

import model


class Backstage(model.Base):
  """What a band has on Poures TV (gigs.py), all of it in one. The id is the key of the page
  that the band has (secret_pages.PAGES)."""

  # The concerts: [{'id', 'stage', 'where', 'day': '' in another universe, 'url', 'at': when it
  # was put up, and 'gone': when it was taken down, while it can still be put back}]
  gigs = ndb.JsonProperty(default=[])
  # In chalk: {'text', 'at', 'own': by whoever the page of the band is about, 'gone'}
  line = ndb.JsonProperty(default={})
  halftime = ndb.JsonProperty(default={})  # the show: {'on', 'song': the video of the song, 'at'}
