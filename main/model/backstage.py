from google.appengine.ext import ndb

import model


class Backstage(model.Base):
  """What a band has on Poures TV (gigs.py), all of it in one. The id is the key of the page
  that the band has (secret_pages.PAGES). Whatever has been taken down is still in its list,
  with 'gone' for when that was, for as long as it can be put back."""

  # The concerts: [{'id', 'stage', 'where', 'day': '' in another universe, 'url', 'at': when it
  # was put up}]
  gigs = ndb.JsonProperty(default=[])
  # In chalk: {'text', 'at', 'own': by whoever the page of the band is about, 'gone'}
  line = ndb.JsonProperty(default={})
  # The show: {'on', 'song': the video of the song, or the id of one of the tracks, 'own': whoever
  # the page of the band is about has picked it, 'at'}
  halftime = ndb.JsonProperty(default={})
  tracks = ndb.JsonProperty(default=[])  # tracks.py says what each has
  flyers = ndb.JsonProperty(default=[])  # and so does flyers.py
  # Theirs from Google Photos, for the flyers: [{'name', 'at'}], the newest first
  pictures = ndb.JsonProperty(default=[])
  instagram = ndb.StringProperty(default='')  # their name there, as instagram.clean() has it


class Track(ndb.Model):
  """What only the room needs to know about a song of the band (tracks.py). The id is that of
  the song. Its MP3 is in pieces (control/pieces.py)."""

  marks = ndb.JsonProperty(compressed=True)  # the byte that each second begins at (mp3.py)
  loud = ndb.TextProperty(default='')  # how loud it is as it goes on
