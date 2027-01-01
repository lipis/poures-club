from google.appengine.ext import ndb

import model


class MtvBand(model.Base):
  """A band on Poures MTV (mtv_bands.py says what a record and a song have), and in the Studio, the
  club that produces them (studio.py). The one with a file of its own (band.py) has the id 'first',
  and in here only how it is on the channel."""

  name = ndb.StringProperty(default='')
  records = ndb.JsonProperty(default=[])
  songs = ndb.JsonProperty(default=[])
  off = ndb.JsonProperty(default=[])  # the ids of the songs that somebody has turned off
  # {'by': the id of whoever wrote it down, or mtv_bands.BAND when the band has said it by itself,
  # 'at'}: the band shares its MP3s. None before that.
  yes = ndb.JsonProperty(default=None)
  is_on = ndb.BooleanProperty(default=True)  # the whole band
  # How it is on the channel, and what the channel says of it.
  look = ndb.StringProperty(default='')
  often = ndb.BooleanProperty(default=False)
  line = ndb.StringProperty(default='')
  facts = ndb.JsonProperty(default=[])
  url = ndb.StringProperty(default='')
  gone = ndb.DateTimeProperty()  # taken down, and it can still be put back
  # Its pass (control/mtv_pass.py): how many it had before the one that opens now, the last thing
  # that it has done with one, and how many of its songs were on the air when whoever runs the
  # channel heard of it (mtv_notify.py).
  passes = ndb.IntegerProperty(default=0)
  came = ndb.DateTimeProperty()
  heard = ndb.IntegerProperty(default=0)
  # In the Studio since then, or None. deal: the yes of the band to all that the Studio does with its
  # music, as `yes` above. dates: of its tour (studio.py says what one has).
  signed = ndb.DateTimeProperty()
  deal = ndb.JsonProperty(default=None)
  dates = ndb.JsonProperty(default=[])
