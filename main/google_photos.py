"""Photos picked in Google Photos (Lipis, 2026-12-26): Google's own page to pick
them in, the Photos Picker API. The site never sees anything but what was picked.

https://developers.google.com/photos/picker/get-started-picker

A session is one visit to that page: open it, ask until the picking is done,
list what was picked, take the bytes, delete it. Every call needs the token of
whoever picks; it lasts an hour and only their own cookie keeps it
(control/summit_google.py).

Plain module: no App Engine imports.
"""

from datetime import datetime, timedelta
from urllib.parse import urlsplit

import requests

import photo

SCOPE = 'https://www.googleapis.com/auth/photospicker.mediaitems.readonly'
API = 'https://photospicker.googleapis.com/v1/'
TIMEOUT = 20
# The token goes to Google and to nobody else. Which of these the photos come
# from isn't in its docs.
HOSTS = ('.googleusercontent.com', '.google.com', '.googleapis.com')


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


def download(token, item):
  """The photo, already as small as we keep it: a JPEG whatever the phone made."""
  url = item['mediaFile']['baseUrl'] + '=w%d-h%d' % (photo.FULL, photo.FULL)
  return _bytes(token, url, photo.MAX_UPLOAD + 1)


def taken(token, item, lon=None):
  """photo.taken of a picked one. The camera's own date is in the original, of
  which the start is enough. Google's is in UTC: moved by where on earth the
  summit was, good enough for the day but not for the hour."""
  media = item['mediaFile']
  try:
    head = _bytes(token, media['baseUrl'] + '=d', photo.HEAD)
  except GooglePhotosError:
    head = b''
  at, hour = photo.taken(head, media.get('filename') or '')
  if at:
    return at, hour
  try:
    at = datetime.strptime((item.get('createTime') or '')[:19], '%Y-%m-%dT%H:%M:%S')
  except ValueError:
    return None, False
  return at + timedelta(hours=round((lon or 0) / 15)), False
