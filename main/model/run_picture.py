from google.appengine.ext import ndb


class RunPicture(ndb.Model):
  """What a link to /42195/ shows in a chat (my_runs.py). It takes a few seconds
  to draw, and a chat doesn't wait for so long, so it is kept. The id is the
  member's, the version says what is on it. The one of /1/ is 'road', the one of
  /2/ 'duo', with their photo in 'duo-photo'; 'rafters-photo' is that of /3/, and
  those that start with 'band-' are the pictures of /4/. The story pictures (run_story.py) are
  here too, one for each language."""

  _use_memcache = False
  version = ndb.StringProperty(required=True, indexed=False)
  data = ndb.BlobProperty(required=True)
