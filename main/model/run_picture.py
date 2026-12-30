from google.appengine.ext import ndb


class RunPicture(ndb.Model):
  """What a link to /42195/ shows in a chat (my_runs.py). It takes a few seconds
  to draw, and a chat doesn't wait for so long, so it is kept. The id is the
  member's, the version says what is on it. The one of road.py is 'road', the one
  of duo.py 'duo', with their photo in 'duo-photo'; 'rafters-photo' is that of
  rafters.py, and those that start with 'band-', 'champ-', 'foodie-', 'dj-' or 'radio-'
  are the pictures of band.py, champ.py, foodie.py, dj.py and radio.py. The story pictures
  (run_story.py and road_story.py) are here too, one for each language."""

  _use_memcache = False
  version = ndb.StringProperty(required=True, indexed=False)
  data = ndb.BlobProperty(required=True)
