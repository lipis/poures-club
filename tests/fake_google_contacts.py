"""A Google Contacts of our own, for the tests: whoever is in there comes in from the
button to the member, as with the real one."""

import sys
from unittest import mock
from urllib.parse import parse_qs, urlsplit


def person(
  id,
  name='',
  nickname='',
  emails=(),
  phones=(),
  birthday=None,
  country='',
  photo='',
  account='',
  labels=(),
):
  """The way Google says it. A phone is a number or (number, type), a birthday (year,
  month, day), with 0 for no year."""

  def rows(*values):
    return [{'metadata': {'primary': n == 0}, **value} for n, value in enumerate(values)]

  answer = {
    'resourceName': 'people/' + id,
    'metadata': {'sources': [{'type': 'CONTACT', 'id': id}]},
    'photos': rows({'url': photo or 'https://lh3.googleusercontent.com/a', 'default': not photo}),
    'memberships': rows(
      *({'contactGroupMembership': {'contactGroupResourceName': label}} for label in labels)
    ),
    'emailAddresses': rows(*({'value': email} for email in emails)),
    'phoneNumbers': rows(
      *(
        {'value': phone} if isinstance(phone, str) else {'value': phone[0], 'type': phone[1]}
        for phone in phones
      )
    ),
  }
  if name:
    answer['names'] = rows({'displayName': name, 'givenName': name.split()[0]})
  if nickname:
    answer['nicknames'] = rows({'value': nickname})
  if birthday:
    answer['birthdays'] = rows({'date': dict(zip(('year', 'month', 'day'), birthday))})
  if country:
    answer['addresses'] = rows({'countryCode': country})
  if account:
    answer['metadata']['sources'].append({'type': 'PROFILE', 'id': account})
  return answer


class _Answer:
  def __init__(self, data, status=200):
    self.data, self.status_code, self.ok, self.text = data, status, status == 200, str(data)

  def json(self):
    return self.data


class GoogleContacts:
  PAGE = 2  # people in an answer, so that there is always more than one

  def __init__(self, test, *people, at='/admin/user/contacts/', back='', labels=None):
    """For whoever is signed in at the client of this test, until it is over. at: the
    page the contacts are for. back: where Google sends them, when it isn't under it. labels: {id: name} of those they have at Google."""
    import google_contacts

    self.test, self.client, self.at = test, test.client, at
    self.back = back or at + 'back/'
    self.labels = labels or {}
    self.people = {row['resourceName']: row for row in people}
    self.asked = []  # the addresses Google was asked for
    self.refuses = None  # (status, what it says)
    config_db = test.config.CONFIG_DB
    config_db.google_client_id, config_db.google_client_secret = 'id', 'secret'
    test.addCleanup(setattr, config_db, 'google_client_id', '')
    test.addCleanup(setattr, config_db, 'google_client_secret', '')
    client = sys.modules['control.google_contacts'].google_contacts_app._get_client()
    client.server_metadata = {
      'authorization_endpoint': 'https://accounts.google.com/auth',
      'token_endpoint': 'https://oauth2.googleapis.com/token',
      '_loaded_at': 1,
    }
    token = lambda **kwargs: {'access_token': 'tok', 'expires_in': 3599}
    for patch in (
      mock.patch.object(google_contacts.requests, 'get', self._api),
      mock.patch.object(client, 'fetch_access_token', token),
    ):
      patch.start()
      test.addCleanup(patch.stop)

  def _api(self, url, params, headers, **kwargs):
    self.test.assertEqual(headers['Authorization'], 'Bearer tok')
    path = url.split('/v1/')[1]
    self.asked.append(path)
    if self.refuses:
      status, says = self.refuses
      return _Answer({'error': says}, status)
    if path == 'contactGroups':
      # It answers 400 to a field that it doesn't know.
      self.test.assertEqual(set(params), {'groupFields', 'pageSize'})
      rows = [{'resourceName': id, 'name': name} for id, name in self.labels.items()]
      return _Answer({'contactGroups': rows} if rows else {})
    self.test.assertIn('birthdays', params['personFields'])
    if path == 'people:batchGet':
      return _Answer(
        {
          'responses': [
            {'requestedResourceName': name, 'person': self.people[name]}
            for name in params['resourceNames']
            if name in self.people
          ]
        }
      )
    start = int(params.get('pageToken') or 0)
    page = list(self.people.values())[start : start + self.PAGE]
    more = start + self.PAGE < len(self.people)
    return _Answer(
      {'connections': page, **({'nextPageToken': str(start + self.PAGE)} if more else {})}
    )

  def ask(self, **here):
    """The button, up to Google or straight to the contacts."""
    return self.client.post(self.at + 'ask/', data={'told': 1, **here})

  def allow(self, response, **answer):
    """Google's permission, all the way back to the contacts."""
    asked = parse_qs(urlsplit(response.location).query)
    # Only to read the contacts, and back to the address that sign-in has.
    self.test.assertEqual(asked['scope'], [sys.modules['google_contacts'].SCOPE])
    self.test.assertTrue(asked['redirect_uri'][0].endswith('/api/auth/callback/google/'))
    back = self.client.get(
      '/api/auth/callback/google/',
      query_string={'state': asked['state'][0], **(answer or {'code': 'c'})},
    )
    self.test.assertIn(self.back, back.location)
    return self.client.get(back.location)

  def page(self, **here):
    return self.client.get(self.at, query_string=here).get_data(as_text=True)

  def add(self, *ids, **data):
    """The ticked ones. The answer is where the admin lands."""
    return self.client.post(self.at + 'add/', data={'id': ['people/' + id for id in ids], **data})
