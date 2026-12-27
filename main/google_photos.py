"""Photos picked in Google Photos (Lipis, 2026-12-26): Google's own page to pick
them in, the Photos Picker API. The site never sees anything but what was picked.

https://developers.google.com/photos/picker/get-started-picker

A session is one visit to that page: open it, ask until the picking is done,
list what was picked, take the bytes, delete it. Every call needs the token of
whoever picks; it lasts an hour and only their own cookie keeps it
(control/google_photos.py).

Plain module: no App Engine imports.
"""

from datetime import datetime, timedelta
import functools
from urllib.parse import urlsplit

import requests

import photo

SCOPE = 'https://www.googleapis.com/auth/photospicker.mediaitems.readonly'
API = 'https://photospicker.googleapis.com/v1/'
TIMEOUT = 20
# The token goes to Google and to nobody else. Which of these the photos come
# from isn't in its docs.
HOSTS = ('.googleusercontent.com', '.google.com', '.googleapis.com')
GREECE = 24  # degrees east: most of them were taken here


class GooglePhotosError(Exception):
  pass


def _call(method, path, token, **kwargs):
  try:
    response = requests.request(
      method, API + path, headers={'Authorization': 'Bearer ' + token}, timeout=TIMEOUT, **kwargs
    )
    if not response.ok:
      raise GooglePhotosError('%s %s: %s' % (method, response.status_code, response.text[:300]))
    return response.json() if response.content else {}
  except (requests.RequestException, ValueError) as error:
    raise GooglePhotosError(type(error).__name__) from error


def open_session(token, most):
  """(its id, the address of the page where they pick). At most `most`."""
  session = _call('POST', 'sessions', token, json={'pickingConfig': {'maxItemCount': str(most)}})
  uri = session.get('pickerUri') or ''
  if not session.get('id') or not uri.startswith('https://'):
    raise GooglePhotosError('no session')
  # /autoclose: the page closes by itself when they are done.
  return session['id'], uri.rstrip('/') + '/autoclose'


def is_done(token, session_id):
  return bool(_call('GET', 'sessions/' + session_id, token).get('mediaItemsSet'))


def picked(token, session_id):
  """What was picked, videos left out."""
  items, page = [], None
  while True:
    params = {'sessionId': session_id, 'pageSize': 100, **({'pageToken': page} if page else {})}
    answer = _call('GET', 'mediaItems', token, params=params)
    items += answer.get('mediaItems') or []
    page = answer.get('nextPageToken')
    if not page:
      return [item for item in items if item.get('type') == 'PHOTO']


def close_session(token, session_id):
  try:
    _call('DELETE', 'sessions/' + session_id, token)
  except GooglePhotosError:
    pass  # it expires by itself


def _bytes(token, url, most):
  parts = urlsplit(url)
  if parts.scheme != 'https' or not (parts.hostname or '').endswith(HOSTS):
    raise GooglePhotosError('not Google: %s' % parts.hostname)
  try:
    # Sent on to another host, requests leaves the token out.
    with requests.get(
      url, headers={'Authorization': 'Bearer ' + token}, timeout=TIMEOUT, stream=True
    ) as response:
      if response.status_code != 200:
        raise GooglePhotosError('photo %s' % response.status_code)
      raw = b''
      for chunk in response.iter_content(64 * 1024):
        raw += chunk
        if len(raw) >= most:
          break
      return raw
  except requests.RequestException as error:
    raise GooglePhotosError(type(error).__name__) from error


class Photo:
  """One that was picked, to be had for as long as the token lasts."""

  def __init__(self, token, item):
    self.id = item['id']
    self._token = token
    self._url = item['mediaFile']['baseUrl']
    self._name = item['mediaFile'].get('filename') or ''
    self._created = item.get('createTime') or ''

  def jpeg(self):
    """Already as small as we keep it, and a JPEG whatever the phone made."""
    size = '=w%d-h%d' % (photo.FULL, photo.FULL)
    return _bytes(self._token, self._url + size, photo.MAX_UPLOAD + 1)

  @functools.cached_property
  def head(self):
    """The start of the original, with all that the camera wrote in it but the
    place, which Google takes out. b'' when it can't be had."""
    try:
      return _bytes(self._token, self._url + '=d', photo.HEAD)
    except GooglePhotosError:
      return b''

  @functools.cached_property
  def says(self):
    """photo.taken: when it was, by the photo itself."""
    return photo.taken(self.head, self._name)

  def taken(self, lon=None):
    """The same, with Google's date for one that doesn't say. That is in UTC: moved
    by where on earth it was, good enough for the day but not for the hour."""
    at, hour = self.says
    try:
      google = datetime.strptime(self._created[:19], '%Y-%m-%dT%H:%M:%S')
    except ValueError:
      return at, hour
    google += timedelta(hours=round((GREECE if lon is None else lon) / 15))
    # Another day altogether than by the camera's clock: they corrected it there.
    camera = photo.taken(self.head)[0]
    if not at or (camera and abs(camera - google) > timedelta(days=2)):
      return google, False
    return at, hour
