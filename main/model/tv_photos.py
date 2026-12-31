from google.appengine.ext import ndb

import model


class TvPhotos(model.Base):
  """The photos that are on Poures TV (control/tv_photos.py). There is one of these, and each photo
  itself is in pieces of model.RunFilmPart."""

  # [{'version', 'size', 'wide', 'high', 'sign', 'line'}], the first one first.
  photos = ndb.JsonProperty(default=[])
