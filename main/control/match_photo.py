"""The photos of a match (match_photos.py): how they come in, their addresses, and their
end."""

import flask

import auth
import match_photos
import model
import photo

from main import app
from .google_photos import PickForm
from .google_photos import Place


class PhotoOfMatch(Place, name='match'):
  """In the place of their one before. ref is the id of the match."""

  def __init__(self, ref):
    super().__init__(ref)
    self.match_db = match_photos.by_ref(ref)

  def may_add(self):
    return match_photos.may_add(self.match_db, auth.current_user_db())

  def about(self):
    return [key.id() for key in (self.match_db.player1_key, self.match_db.player2_key)]

  def add(self, picked):
    full, thumb, size = photo.full_and_thumb(picked.jpeg())
    images = full, thumb, photo.smaller(thumb, match_photos.SMALL)
    match_photos.save(self.match_db.key.id(), auth.current_user_key(), images, size)


def photo_url(photo_db, size='full'):
  """Every photo has its own address."""
  return flask.url_for(
    'match_photo', match_id=photo_db.match_key.id(), version=photo_db.version, size=size
  )


app.jinja_env.globals.update(match_photos=match_photos, match_photo_url=photo_url)


@app.route('/match/<int:match_id>/photo/<version>-<any(full, thumb, small):size>.jpg')
def match_photo(match_id, version, size):
  photo_db = match_photos.with_version(match_id, version)
  image_db = photo_db and model.MatchImage.get_by_id('%s-%s' % (photo_db.key.id(), size))
  if not image_db:
    flask.abort(404)
  response = flask.Response(image_db.data, mimetype='image/jpeg')
  response.headers['X-Robots-Tag'] = 'noindex, nofollow'
  response.headers['Cache-Control'] = 'private, max-age=31536000, immutable'
  return response


@app.route('/match/<int:match_id>/photo/<version>/delete/', methods=['POST'])
@auth.login_required
def match_photo_delete(match_id, version):
  if not PickForm().validate_on_submit():
    flask.abort(400)
  photo_db = match_photos.with_version(match_id, version)
  if not match_photos.may_delete(photo_db, auth.current_user_db()):
    flask.abort(404)
  match_photos.delete([photo_db])
  return flask.redirect(flask.url_for('match_view', match_id=match_id))
