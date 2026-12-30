"""A Google Photos of our own, for the tests: what is picked there comes in from the
button to the last photo, as with the real one."""

import sys
from unittest import mock
from urllib.parse import parse_qs, urlsplit

VIDEO = object()


class _Answer:
  ok, status_code, text = True, 200, ''

  def __init__(self, data=None, raw=b'{}'):
    self.data, self.content = data or {}, raw

  def json(self):
    return self.data

  def iter_content(self, size):
    return [self.content]

  def __enter__(self):
    return self

  def __exit__(self, *args):
    pass


class GooglePhotos:
  def __init__(self, test):
    """For whoever is signed in at the client of this test, until it is over."""
    import google_photos

    self.test, self.client = test, test.client
    self.photos = {}  # what they pick: name: the JPEG, VIDEO, or its address elsewhere
    self.created = '2014-07-13T23:50:00Z'  # by Google, in UTC
    self.dates = {}  # the same of one of them: name: '' when Google adds nothing to what it says
    self.done = True  # with picking
    self.calls = []
    config_db = test.config.CONFIG_DB
    config_db.google_client_id, config_db.google_client_secret = 'id', 'secret'
    test.addCleanup(setattr, config_db, 'google_client_id', '')
    test.addCleanup(setattr, config_db, 'google_client_secret', '')
    client = sys.modules['control.google_photos'].google_photos_app._get_client()
    client.server_metadata = {
      'authorization_endpoint': 'https://accounts.google.com/auth',
      'token_endpoint': 'https://oauth2.googleapis.com/token',
      '_loaded_at': 1,
    }
    token = lambda **kwargs: {'access_token': 'tok', 'expires_in': 3599}
    for patch in (
      mock.patch.object(google_photos.requests, 'request', self._api),
      mock.patch.object(google_photos.requests, 'get', self._photo),
      mock.patch.object(client, 'fetch_access_token', token),
    ):
      patch.start()
      test.addCleanup(patch.stop)

  def _api(self, method, url, headers, **kwargs):
    self.test.assertEqual(headers['Authorization'], 'Bearer tok')
    self.calls.append((method, url.split('/v1/')[1], kwargs.get('json')))
    if method == 'POST':
      return _Answer({'id': 's1', 'pickerUri': 'https://photos.google.com/picker/s1'})
    if not url.endswith('mediaItems'):
      return _Answer({'mediaItemsSet': self.done})
    return _Answer(
      {
        'mediaItems': [
          {
            'id': name,
            'type': 'VIDEO' if what is VIDEO else 'PHOTO',
            'createTime': self.dates.get(name, self.created),
            'mediaFile': {
              'baseUrl': what
              if isinstance(what, str)
              else 'https://lh3.googleusercontent.com/' + name,
              'filename': name,
            },
          }
          for name, what in self.photos.items()
        ]
      }
    )

  def _photo(self, url, headers, **kwargs):
    self.test.assertEqual(headers['Authorization'], 'Bearer tok')
    return _Answer(raw=self.photos[url.rsplit('/', 1)[1].split('=')[0]])

  def ask(self, where, back='/'):
    """The button, up to Google, which sends them to `back`."""
    return self.client.post('/google-photos/', data={'where': where, 'next': back, 'told': 1})

  def allow(self, response, **answer):
    """Google's permission, all the way to the page they came from."""
    asked = parse_qs(urlsplit(response.location).query)
    # Only the photos, and back to the address that sign-in has.
    self.test.assertEqual(asked['scope'], [sys.modules['google_photos'].SCOPE])
    self.test.assertTrue(asked['redirect_uri'][0].endswith('/api/auth/callback/google/'))
    back = self.client.get(
      '/api/auth/callback/google/',
      query_string={'state': asked['state'][0], **(answer or {'code': 'c'})},
    )
    self.test.assertIn('/google-photos/back/', back.location)
    return self.client.get(back.location)

  def add(self, where, n=None):
    """What the script asks for: whether they are done, or the nth photo."""
    data = {'where': where} if n is None else {'where': where, 'n': n}
    return self.client.post('/google-photos/add/', data=data)

  def pick(self, where, photos):
    """All of it. The answer for each photo."""
    self.photos = photos
    self.allow(self.ask(where))
    total = self.add(where).get_json()['total']
    return [self.add(where, n).get_json() for n in range(total)]
