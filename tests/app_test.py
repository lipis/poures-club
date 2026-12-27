"""End-to-end tests on Python 3 with the App Engine datastore stubs.

pip install -r test-requirements.txt
python -m unittest discover -s tests -p '*_test.py'
"""

import importlib
import json
import os
import re
import struct
import sys
import tempfile
import unittest
import warnings
from collections import namedtuple
from datetime import datetime
from datetime import date
from datetime import time
from datetime import timedelta

warnings.simplefilter('ignore')
os.environ['POURES_TESTING'] = '1'
os.environ.setdefault('GOOGLE_CLOUD_PROJECT', 'poures-test')
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

from google.appengine.ext import deferred  # noqa: E402
from google.appengine.ext import ndb  # noqa: E402
from google.appengine.ext import testbed  # noqa: E402

from fake_google_contacts import GoogleContacts  # noqa: E402
from fake_google_contacts import person  # noqa: E402
from fake_google_photos import VIDEO  # noqa: E402
from fake_google_photos import GooglePhotos  # noqa: E402


def base64_decode(value):
  import base64

  return base64.urlsafe_b64decode(value + '=' * (-len(value) % 4))


# Who heard what on their phone (AppTest.heard).
Heard = namedtuple('Heard', 'to title body url')


class AppTest(unittest.TestCase):
  def setUp(self):
    self.testbed = testbed.Testbed()
    self.testbed.activate()
    self.testbed.init_datastore_v3_stub()
    self.testbed.init_memcache_stub()
    self.testbed.init_taskqueue_stub(
      root_path=os.path.join(os.path.dirname(__file__), '..', 'main')
    )
    # No mail stub: the site sends no email, so a try to send one fails the test.
    self.testbed.init_user_stub()
    self.taskqueue = self.testbed.get_stub(testbed.TASKQUEUE_SERVICE_NAME)
    ndb.get_context().clear_cache()

    import match_cache

    match_cache._local.clear()
    import config
    import main
    import model

    self.config = config
    self.model = model
    config.CONFIG_DB_LOADED = False
    self.app = main.app
    self.app.config['WTF_CSRF_ENABLED'] = False
    self.client = self.app.test_client()
    main.load_config_db()
    # Never ask chess.com from the tests.
    import chess_club
    from unittest import mock

    running = mock.patch.object(chess_club, 'running', return_value=[])
    running.start()
    self.addCleanup(running.stop)
    # Nor Google or Gravatar for a picture: nobody has one unless a test says so.
    import avatars

    self.real_fetch = avatars.fetch
    fetching = mock.patch.object(avatars, 'fetch', return_value=b'')
    self.fetch = fetching.start()
    self.addCleanup(fetching.stop)
    # Every notification to a member, whether or not they have a device on.
    import push

    self.heard = []
    real_send = push.send

    def send(user_db, title, body='', url='/', **how):
      if user_db and user_db.active:
        self.heard.append(Heard(user_db.username, title, body, url))
      return real_send(user_db, title, body, url, **how)

    sending = mock.patch.object(push, 'send', side_effect=send)
    sending.start()
    self.addCleanup(sending.stop)

    self.admin = self.make_user('admin', admin=True)
    self.alice = self.make_user('alice')
    self.bob = self.make_user('bob')
    self.carol = self.make_user('carol')

  def tearDown(self):
    self.testbed.deactivate()

  def make_user(self, username, admin=False):
    user_db = self.model.User(
      name=username.title(),
      nickname=username.title(),
      username=username,
      email='%s@example.com' % username,
      admin=admin,
      active=True,
      verified=True,
      auth_ids=['google_%s' % username],
      clubs=['tennis'],
    )
    user_db.put()
    return user_db

  def not_signed_in(self, *user_dbs):
    """Members the admin added who haven't signed in with Google yet."""
    for user_db in user_dbs:
      user_db.auth_ids = []
      user_db.put()

  def member_of(self, username, *club_keys, **values):
    """An active member with these clubs who has never played tennis."""
    user_db = self.make_user(username)
    user_db.clubs = list(club_keys)
    user_db.elo = float(self.config.START_ELO)
    for name, value in values.items():
      setattr(user_db, name, value)
    user_db.put()
    return user_db

  def test_tennis_first(self):
    first = lambda *club_keys, **values: self.member_of('neo', *club_keys, **values).tennis_first
    self.assertTrue(self.alice.tennis_first)
    self.assertFalse(first('agents'))
    self.assertFalse(first())
    # Once a tennis player, always one: a set, or an Elo that has moved.
    self.assertTrue(first('agents', sets_lost=1))
    self.assertTrue(first('agents', elo=1488.0))
    self.assertFalse(first('agents', elo=0.0))
    # A Prospect is one for tennis until they pick another club.
    self.assertTrue(first(prospect=True))
    self.assertFalse(first('agents', prospect=True))

  def menu(self, html):
    nav = html[html.index('class="tabbar"') :]
    return re.findall(r'href="([^"]+)"', nav[: nav.index('</nav>')])

  def test_the_only_club_is_the_homepage(self):
    import slam_store

    neo = self.member_of('neo', 'agents')
    self.alice.birthday = slam_store.today()
    self.alice.put()
    self.login(neo)
    response = self.client.get('/')
    self.assertEqual(response.status_code, 302)
    self.assertEqual(response.location, '/clubs/agents/')
    # The installed app says where the visit came from.
    response = self.client.get('/?utm_source=app')
    self.assertEqual(response.location, '/clubs/agents/?utm_source=app')
    html = self.client.get('/clubs/agents/').get_data(as_text=True)
    self.assertEqual(self.menu(html), ['/clubs/agents/', '/clubs/', '/clubs/tennis/', '/history/'])
    self.assertIn('bday-card', html)
    self.assertIn('data-tour-card', html)
    # Those cards are on their homepage only.
    self.assertNotIn('bday-card', self.client.get('/clubs/chess/').get_data(as_text=True))
    # Every club with a page of its own can be the homepage.
    import importlib

    pages = [url for _, _, _, url in importlib.import_module('control.history').CLUBS if url]
    keys = [url.split('/')[2] for url in pages if url.startswith('/clubs/')]
    self.assertEqual(len(keys), 6)
    for key in keys:
      neo.clubs = [key]
      neo.put()
      response = self.client.get('/', follow_redirects=True)
      self.assertEqual(response.status_code, 200)
      self.assertEqual(response.request.path, '/clubs/%s/' % key)

  def test_home_of_more_clubs(self):
    neo = self.member_of('neo', 'agents', 'poker', 'padel')
    self.login(neo)
    html = self.client.get('/').get_data(as_text=True)
    self.assertEqual(self.menu(html), ['/', '/clubs/', '/clubs/tennis/', '/history/'])
    self.assertIn('Κανένα Meeting ακόμα', html)
    self.assertIn('Καμία βραδιά ακόμα', html)
    self.assertIn('Padel', html)
    self.assertNotIn('class="season ', html)
    self.client.post('/clubs/agents/meetings/ask/', data={'topic': 'Red pills'})
    self.assertIn('Red pills', self.client.get('/').get_data(as_text=True))
    # The next poker night, but never one that isn't theirs to know about.
    night = dict(user_key=self.alice.key, starts_at=datetime.utcnow() + timedelta(days=2))
    self.model.PokerNight(private=True, **night).put()
    self.assertIn('Καμία βραδιά ακόμα', self.client.get('/').get_data(as_text=True))
    self.model.PokerNight(**night).put()
    html = self.client.get('/').get_data(as_text=True)
    self.assertNotIn('Καμία βραδιά ακόμα', html)
    self.assertIn('Βραδιά πόκερ', html)
    # One club with no page yet, or no club at all: the same homepage.
    neo.clubs = ['padel']
    neo.put()
    html = self.client.get('/').get_data(as_text=True)
    self.assertIn('Σύντομα', html)
    self.assertNotIn('my-club-pick', html)
    neo.clubs = []
    neo.put()
    self.assertIn('my-club-pick', self.client.get('/').get_data(as_text=True))

  def test_tennis_stays_open_to_every_club(self):
    self.submit(self.alice, self.alice, self.bob, 2, 1)
    neo = self.member_of('neo', 'agents')
    self.login(neo)
    html = self.client.get('/clubs/tennis/').get_data(as_text=True)
    self.assertIn('home-ranking', html)
    self.assertIn('/alice/', html)
    # Their footer has no bets, Slam or Race, an admin's neither.
    links = ('href="/bets/"', 'href="/slams/"', 'href="/race/"')
    footer = lambda page: page.split('<footer')[1]
    for admin in (False, True):
      neo.admin = admin
      neo.put()
      foot = footer(self.client.get('/clubs/tennis/').get_data(as_text=True))
      for link in links:
        self.assertNotIn(link, foot)
      self.assertIn('href="/rules/"', foot)
      self.assertIn('href="/tour/"', foot)
    neo.admin = False
    neo.put()
    for path in ('/alice/', '/alice/bob/', '/records/', '/rules/', '/history/', '/race/'):
      self.assertEqual(self.client.get(path).status_code, 200, path)
    # One place of the menu is lit: Tennis on its pages, and theirs at home.
    for path, lit in (
      ('/clubs/tennis/', '/clubs/tennis/'),
      ('/race/', '/clubs/tennis/'),
      ('/rules/', '/clubs/tennis/'),
      ('/clubs/agents/', '/clubs/agents/'),
      ('/clubs/chess/', '/clubs/'),
      ('/history/', '/history/'),
    ):
      html = self.client.get(path).get_data(as_text=True)
      nav = html[html.index('class="tabbar"') :]
      found = re.findall(r'<a class="active" href="([^"]+)"', nav[: nav.index('</nav>')])
      self.assertEqual(found, [lit], path)
    self.assertIn('/clubs/tennis/', self.client.get('/clubs/').get_data(as_text=True))
    # Players and visitors keep the homepage and the menu they had.
    self.login(self.alice)
    self.assertEqual(self.client.get('/clubs/tennis/').location, '/')
    self.assertEqual(self.client.get('/clubs/tennis/?all=1').location, '/?all=1')
    html = self.client.get('/').get_data(as_text=True)
    self.assertEqual(self.menu(html)[0], '/')
    for link in links:
      self.assertIn(link, footer(html))
    self.assertIn('/rules/', self.menu(self.client.get('/').get_data(as_text=True)))
    with self.client.session_transaction() as session:
      session.clear()
    self.assertEqual(self.client.get('/clubs/tennis/').location, '/')
    html = self.client.get('/').get_data(as_text=True)
    self.assertIn('home-ranking', html)
    for link in links:
      self.assertIn(link, footer(html))

  def test_admin_home_warns_about_a_lone_admin(self):
    self.login(self.admin)
    self.assertIn('only admin', self.client.get('/admin/').get_data(as_text=True))
    self.bob.admin = True
    self.bob.put()
    self.assertNotIn('only admin', self.client.get('/admin/').get_data(as_text=True))
    self.bob.admin = False
    self.bob.put()
    for db in (self.bob, self.carol):  # just the admin and one more
      db.active = False
      db.put()
    self.assertNotIn('only admin', self.client.get('/admin/').get_data(as_text=True))

  def test_there_are_always_two_admins(self):
    import admins

    self.login(self.admin)
    delete = '/api/v1/admin/user/?user_keys=%s' % self.bob.key.urlsafe().decode()
    self.save_member(self.bob, admin='y')
    self.assertTrue(self.stored(self.bob).admin)
    # Not by the switches, not by a delete.
    page = self.save_member(self.bob).get_data(as_text=True)
    self.assertIn(admins.TOO_FEW, page)
    page = self.save_member(self.bob, admin='y', active='').get_data(as_text=True)
    self.assertIn(admins.TOO_FEW, page)
    response = self.client.delete(delete)
    self.assertEqual(response.status_code, 409)
    self.assertEqual(response.get_json()['description'], admins.TOO_FEW)
    # Nor by a merge of the two.
    keys = [u.key.urlsafe().decode() for u in (self.admin, self.bob)]
    data = {'user_keys': ','.join(keys), 'user_key': keys[0], 'name': 'Admin'}
    data.update(username='admin', email='admin@example.com')
    self.assertIn('view=admins', self.client.post('/admin/user/merge/', data=data).location)
    bob = self.stored(self.bob)
    self.assertTrue(bob.admin and bob.active)
    # Anything else about them can change.
    self.save_member(self.bob, admin='y', nickname='Bobby')
    self.assertEqual(self.stored(self.bob).nickname, 'Bobby')
    # A third who has never signed in can't step in for anybody.
    self.not_signed_in(self.carol)
    self.save_member(self.carol, admin='y', email='carol@example.com')
    self.assertTrue(self.stored(self.carol).admin)
    self.assertEqual(self.client.delete(delete).status_code, 409)
    carol = self.stored(self.carol)
    carol.auth_ids = ['google_carol']
    carol.put()
    self.assertEqual(self.client.delete(delete).status_code, 200)

  def test_there_are_never_more_than_three_admins(self):
    import admins

    self.login(self.admin)
    for user_db in (self.bob, self.carol):
      self.save_member(user_db, admin='y')
    page = self.save_member(self.alice, admin='y').get_data(as_text=True)
    self.assertIn(admins.TOO_MANY, page)
    self.assertFalse(self.stored(self.alice).admin)
    new = {'name': 'Dan', 'nickname': 'Dan', 'username': 'dan', 'active': 'y', 'admin': 'y'}
    page = self.client.post('/admin/user/create/', data=new).get_data(as_text=True)
    self.assertIn(admins.TOO_MANY, page)
    # A site that already has four keeps them until somebody decides.
    alice = self.stored(self.alice)
    alice.admin = True
    alice.put()
    self.assertIn('There are 4 admins.', self.client.get('/admin/').get_data(as_text=True))
    self.save_member(self.alice, admin='y', nickname='Ali')
    self.assertEqual(self.stored(self.alice).nickname, 'Ali')
    self.save_member(self.alice)
    self.assertFalse(self.stored(self.alice).admin)
    self.assertNotIn('admin-note', self.client.get('/admin/').get_data(as_text=True))

  def test_the_admin_home_asks_for_a_second_who_can_get_in(self):
    self.login(self.admin)
    self.bob.admin = True
    self.not_signed_in(self.bob)
    page = self.client.get('/admin/').get_data(as_text=True)
    self.assertIn('Ask Bob to sign in with Google', page)

  def test_google_project_owners_become_admins_while_there_is_room(self):
    from auth import gae
    from unittest import mock

    with mock.patch.object(gae.users, 'is_current_user_admin', return_value=True):
      with self.app.test_request_context('/'):
        self.assertTrue(gae.is_new_admin())
        for user_db in (self.bob, self.carol):
          user_db.admin = True
          user_db.put()
        self.assertFalse(gae.is_new_admin())

  def test_homepage_matches_come_in_whole_days(self):
    from types import SimpleNamespace

    import control.welcome  # noqa: F401

    match_batches = sys.modules['control.welcome'].match_batches
    days = [5, 5, 4, 4, 4, 3, 2, 1]
    batches = match_batches([SimpleNamespace(date=d) for d in days], size=3)
    self.assertEqual([[m.date for m in b] for b in batches], [[5, 5, 4, 4, 4], [3, 2, 1]])
    self.assertEqual(match_batches([]), [])

  def test_homepage_puts_each_day_under_its_own_header(self):
    for day in (date(2024, 5, 1), date(2024, 5, 1), date(2024, 5, 3)):
      self.model.Match(
        user_key=self.alice.key,
        player1_key=self.alice.key,
        player2_key=self.bob.key,
        player1_sets=2,
        player2_sets=1,
        surface='hard',
        date=day,
      ).put()
    page = self.client.get('/').get_data(as_text=True)
    days = page.split('<section class="match-day">')[1:]
    self.assertEqual([d.split('</section>')[0].count('class="score-h2h"') for d in days], [1, 2])

  def test_player_results_group_long_streaks(self):
    from control.player import row_groups

    streaks = {2: {'count': 7}, 9: {'count': 8}}
    groups = [(bool(run), rows) for run, rows in row_groups(list(range(20)), streaks)]
    self.assertEqual(
      groups,
      [
        (False, [0, 1]),
        (True, list(range(2, 9))),
        (True, list(range(9, 17))),
        (False, [17, 18, 19]),
      ],
    )
    self.assertEqual(row_groups([], {}), [])

  def test_homepage_loads_the_rest_and_marks_the_end(self):
    start = date(2024, 5, 1)
    for n in range(70):
      self.model.Match(
        user_key=self.alice.key,
        player1_key=self.alice.key,
        player2_key=self.bob.key,
        player1_sets=2,
        player2_sets=1,
        surface='hard',
        date=start + timedelta(n),
      ).put()
    page = self.client.get('/').get_data(as_text=True)
    self.assertEqual(page.count('class="score-h2h"'), 30)
    self.assertIn('data-matches-more', page)
    self.assertNotIn('data-matches-end', page)
    page = self.client.get('/?all=1').get_data(as_text=True)
    self.assertEqual(page.count('class="score-h2h"'), 70)
    self.assertEqual(page.count('class="match-list"'), 3)
    self.assertNotIn('data-matches-more', page)
    self.assertIn('data-matches-end', page)
    self.assertIn('1 Μαΐου 2024', page)

  def test_any_admin_fixes_any_match_from_the_site(self):
    # No admin pages for matches, days and Elo: the pencil on the match does it.
    self.submit(self.alice, self.alice, self.bob, 2, 0, day=date(2024, 5, 1))
    match_db = self.model.Match.query().get()
    self.bob.key.delete()  # not a member any more: still on the match
    url = '/%d/update/' % match_db.key.id()
    self.login(self.admin)
    self.assertIn('href="%s"' % url, self.client.get('/').get_data(as_text=True))
    for gone in ('/admin/match/', '/admin/day/', '/admin/elo/'):
      self.assertEqual(self.client.get(gone).status_code, 404, gone)
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('data-key="%s"' % match_db.player2_key.urlsafe().decode(), page)
    self.submit(
      self.admin, self.alice, self.bob, 2, 1, day=date(2024, 5, 1), match_id=match_db.key.id()
    )
    match_db = self.fresh(match_db)
    self.assertEqual((match_db.player1_sets, match_db.player2_sets), (2, 1))
    self.assertEqual(match_db.player2_key, self.bob.key)

  def test_the_full_list_follows_every_change(self):
    import match_cache

    def match(player1_db, player2_db, day):
      match_db = self.model.Match(
        user_key=player1_db.key,
        player1_key=player1_db.key,
        player2_key=player2_db.key,
        player1_sets=2,
        date=day,
      )
      match_db.put()
      return match_db

    # The first list is all today's. Yesterday's match is in the second one
    # and Bob can still change it; the rest are old.
    today = date.today()
    for _ in range(30):
      match(self.alice, self.carol, today)
    match(self.alice, self.bob, today - timedelta(1))
    old_dbs = [match(self.alice, self.bob, today - timedelta(100 + n)) for n in range(65)]

    def full(user_db=None, lang='el'):
      with self.client.session_transaction() as session:
        session.clear()
      if user_db:
        self.login(user_db)
      self.client.get('/lang/%s/' % lang)
      return self.client.get('/?all=1').get_data(as_text=True)

    def edits(page):
      return page.count('class="match-edit"')

    # The older lists are kept ready made: whoever asks first, everybody gets
    # their own buttons and language.
    self.assertEqual(edits(full(self.admin)), 96)
    page = full()
    self.assertEqual((page.count('class="match-card'), edits(page)), (96, 0))
    self.assertEqual(edits(full(self.bob)), 1)
    self.assertIn('>Αγώνας <', page)
    english = full(lang='en')
    self.assertIn('>Match <', english)
    self.assertNotIn('>Αγώνας <', english)
    # A new instance gets the copy in memcache.
    match_cache._local.clear()
    self.assertEqual(full(), page)

    # A new name, a match that goes and a member who goes all show at once.
    self.assertEqual(page.count('<span class="player">Bob</span>'), 66)
    bob = self.bob.key.get()
    bob.nickname = 'Bobby'
    bob.put()
    page = full()
    self.assertEqual(page.count('<span class="player">Bobby</span>'), 66)
    self.assertNotIn('<span class="player">Bob</span>', page)
    old_dbs[-1].key.delete()
    self.assertEqual(full().count('class="match-card'), 95)
    bob.key.delete()
    self.assertNotIn('<span class="player">Bobby</span>', full())

  def test_admin_members_views(self):
    self.carol.active = False
    self.carol.put()
    self.bob.founder = True
    self.bob.put()
    self.login(self.admin)
    page = self.client.get('/admin/user/').get_data(as_text=True)
    self.assertIn('Founders', page)
    self.assertIn('view=inactive', page)
    self.assertNotIn('view=no-google', page)  # nobody is, so the chip stays away
    self.assertNotIn('erified', page)
    page = self.client.get('/admin/user/?view=founders').get_data(as_text=True)
    self.assertIn('1 member', page)
    self.assertIn('@bob', page)
    self.assertNotIn('@alice', page)
    # Old links still land on the right view.
    page = self.client.get('/admin/user/?active=False').get_data(as_text=True)
    self.assertIn('@carol', page)
    self.assertNotIn('@alice', page)

  def make_chess_members(self, skip=()):
    """The six who play each other on chess.com, as chess club members."""
    out = {}
    for handle, name in [
      ('Lipis', 'Lipis'),
      ('samanat', 'Stavros'),
      ('trooper8', 'Kostas'),
      ('Chris-Top', 'Christos'),
      ('itsouk', 'Ioannis'),
      ('Dr_S_prime', 'Stefanos'),
    ]:
      if handle.lower() in skip:
        continue
      user_db = self.model.User(
        name=name,
        nickname=name,
        username='chess-' + handle.lower().replace('_', '-'),
        active=True,
        clubs=['chess'],
        chess=handle,
      )
      user_db.put()
      out[handle.lower()] = user_db
    return out

  def at(self, key):
    """The secret address of a personal page."""
    import control.secret_page

    return '/%s/' % control.secret_page.words_of(key)

  def share(self, key, opened=True):
    self.model.SecretPage(id=key, open=opened).put()

  def login(self, user_db):
    with self.client.session_transaction() as session:
      session['_user_id'] = user_db.key.urlsafe()
      session['_fresh'] = True

  def run_tasks(self):
    for _ in range(500):
      tasks = self.taskqueue.get_filtered_tasks()
      if not tasks:
        return
      self.taskqueue.FlushQueue('default')
      for task in tasks:
        deferred.run(task.payload)
    self.fail('tasks never finished')

  def submit(
    self, user_db, player1, player2, sets1, sets2, day=None, match_id=None, surface='hard', **more
  ):
    self.login(user_db)
    url = '/%d/update/' % match_id if match_id else '/submit/'
    data = {
      'date': (day or date.today()).isoformat(),
      'player1_key': player1.key.urlsafe(),
      'player2_key': player2.key.urlsafe(),
      'surface': surface,
      'player1_sets': sets1,
      'player2_sets': sets2,
      'comments': '',
    }
    data.update(more)
    response = self.client.post(url, data=data)
    self.assertIn(response.status_code, (200, 302))
    self.run_tasks()
    return response

  def fresh(self, match_db):
    return match_db.key.get(use_cache=False, use_memcache=False)

  def elos(self):
    return dict((u.username, round(u.elo, 3)) for u in self.model.User.query())

  # Old site (poures.club/old/) ----------------------------------------------
  def old_get(self, url):
    return self.client.get('/old' + url)

  def test_old_site_asks_htmx_for_a_full_load(self):
    # Swapped in place it would show with the live site's styles.
    response = self.client.get('/old/%CE%B1/?a=1', headers={'HX-Request': 'true'})
    self.assertEqual(response.status_code, 204)
    self.assertEqual(response.headers['HX-Redirect'], '/old/%CE%B1/?a=1')
    self.assertNotIn('HX-Redirect', self.old_get('/').headers)

  def test_old_site_is_read_only_with_current_data(self):
    self.submit(self.alice, self.alice, self.bob, 2, 1, day=date(2026, 12, 1))
    self.submit(self.alice, self.carol, self.alice, 1, 0, day=date(2026, 12, 2))
    import old

    self.addCleanup(setattr, old, 'today', old.today)
    old.today = lambda: date(2026, 12, 20)
    page = self.old_get('/').get_data(as_text=True)
    self.assertIn('παλιά έκδοση', page)
    self.assertIn('μετά παγώνουν', page)
    self.assertIn('href="/old/alice/"', page)
    self.assertNotIn('/submit/', page)
    self.assertNotIn('signin', page)
    for user_db in self.model.User.query():  # same Elo and rank as the live site
      if user_db.elo:
        self.assertAlmostEqual(old.data()['players'][user_db.username].elo, user_db.elo)
        self.assertEqual(old.data()['players'][user_db.username].rank, user_db.rank)
    for url in ('/rules/', '/alice/', '/alice/bob/'):
      self.assertEqual(self.old_get(url).status_code, 200, url)
    self.assertEqual(self.old_get('/nobody/').status_code, 404)
    self.assertEqual(self.client.post('/old/submit/').status_code, 405)
    self.assertEqual(self.old_get('/admin/config/').status_code, 404)
    self.assertEqual(self.client.get('/old').status_code, 301)
    # Each old page links to the same page on the new site.
    for url in ('/', '/rules/', '/alice/', '/alice/bob/'):
      self.assertIn(
        'href="%s">\n          Δες αυτή τη σελίδα' % url,
        self.old_get(url).get_data(as_text=True),
        url,
      )
      self.assertEqual(self.client.get(url).status_code, 200, url)
    self.assertNotIn('Δες αυτή τη σελίδα', self.old_get('/nobody/').get_data(as_text=True))
    self.assertIn('noindex', page)
    # The live site is untouched.
    self.assertNotIn('παλιά έκδοση', self.client.get('/').get_data(as_text=True))
    self.assertEqual(self.client.get('/alice/').status_code, 200)

  def test_old_site_freezes_after_the_last_day(self):
    import old

    for name in ('today', 'FREEZE_DATE'):
      self.addCleanup(setattr, old, name, getattr(old, name))
    old.FREEZE_DATE = date(2026, 11, 10)
    self.submit(self.alice, self.alice, self.bob, 2, 0, day=date(2026, 11, 5))
    self.submit(self.alice, self.bob, self.carol, 2, 0, day=date(2026, 11, 15))
    from datetime import datetime

    for match_db in self.model.Match.query():  # logged on the day it was played
      match_db.created = datetime.combine(match_db.date, datetime.min.time()) + timedelta(hours=18)
      match_db.put()
    self.submit(
      self.alice, self.alice, self.carol, 1, 0, day=date(2026, 11, 9)
    )  # logged after the freeze
    old.today = lambda: date(2026, 11, 20)
    page = self.old_get('/').get_data(as_text=True)
    self.assertIn('πάγωσαν', page)
    self.assertIn('10 Νοεμβρίου 2026', page)
    self.assertNotIn('href="/old/carol/"', page)  # carol only played after the freeze
    self.assertEqual(self.old_get('/bob/carol/').status_code, 404)
    bob = old.data()['players']['bob']
    self.assertEqual((bob.sets_won, bob.sets_lost, bob.streak), (0, 2, -1))
    self.assertEqual(old.data()['players']['alice'].sets_won, 2)

  # Pages ---------------------------------------------------------------------
  def test_pages_render(self):
    for url in ['/', '/rules/', '/history/', '/signin/']:
      response = self.client.get(url)
      self.assertIn(response.status_code, (200, 302, 404), url)
    self.assertEqual(self.client.get('/').status_code, 200)
    self.assertEqual(self.client.get('/history/').status_code, 200)
    self.login(self.admin)
    for url in [
      '/admin/',
      '/admin/auth/',
      '/admin/check/',
      '/admin/hidden/',
      '/api/v1/admin/match/?limit=-1',
      '/api/v1/admin/user/?limit=-1',
      '/submit/',
    ]:
      self.assertEqual(self.client.get(url).status_code, 200, url)

  def test_the_admins_letter(self):
    url = '/admin/letter/'
    self.assertNotEqual(self.client.get(url).status_code, 200)
    self.login(self.alice)
    self.assertNotEqual(self.client.get(url).status_code, 200)
    self.assertNotEqual(self.client.post(url, data={'text': 'Mine'}).status_code, 200)
    self.assertIsNone(self.model.AdminLetter.get_by_id('master'))

    # Whoever writes it has read it.
    self.login(self.admin)
    self.assertNotIn('letter-envelope', self.client.get('/admin/').text)
    self.assertIn('**bold** and `code`.</p>', self.client.get(url).text)
    self.client.post(url, data={'text': '# Quiet\n- The <b>key</b> is\n  under the **mat**'})
    page = self.client.get(url).text
    self.assertIn('<h2>Quiet</h2><ul><li>The &lt;b&gt;key', page)
    self.assertNotIn('letter-envelope', self.client.get('/admin/').text)

    # The next admin finds it sealed, and can't write over it before reading it.
    self.bob.admin = True
    self.bob.put()
    self.login(self.bob)
    self.assertIn('letter-envelope', self.client.get('/admin/').text)
    page = self.client.post(url, data={'text': 'Gone'}).text
    self.assertIn('letter-envelope', page)
    self.assertNotIn('Quiet', page)
    self.assertEqual(self.client.post('/admin/letter/open/').location, url)
    self.assertIn('Quiet', self.client.get(url).text)
    self.assertNotIn('letter-envelope', self.client.get('/admin/').text)

  def test_poker_rules_page(self):
    self.poker_players()
    self.login(self.alice)
    page = self.client.get('/rules/poker/').get_data(as_text=True)
    self.assertIn('Κανόνες πόκερ', page)
    self.assertIn('Bounty στο 7-2', page)
    self.assertIn('Rebuy μόνο αν οι μάρκες σου είναι κάτω από το big blind', page)
    self.assertIn('Show one, show all, στα τουρνουά', page)
    self.assertIn('+16', page)  # the Elo example: 8 equal players, the winner
    self.assertIn('href="/rules/poker/"', self.client.get('/rules/').get_data(as_text=True))
    self.client.set_cookie('lang', 'en')
    page = self.client.get('/rules/poker/').get_data(as_text=True)
    self.assertIn('Poker rules', page)
    self.assertIn('Run it up to 3 times', page)
    self.assertIn('only rebuy with fewer chips than the big blind', page)
    self.assertIn('Like gentlemen (mostly)', page)

  def test_poker_rules_are_only_for_the_club(self):
    self.poker_players()
    night_db = self.new_night()
    night = '/poker/%d/' % night_db.key.id()
    dave = self.make_user('dave')
    founder = self.make_user('founder')
    founder.founder = True
    founder.put()
    gone = self.make_user('gone')
    gone.populate(clubs=['tennis', 'poker'], founder=True, active=False)
    gone.put()
    self.carol.populate(clubs=['tennis', 'poker'], prospect=True)
    self.carol.put()
    live = '/rules/poker/changes/live/'
    pages = ['/', '/rules/', '/clubs/', '/clubs/poker/', '/whats-new/', '/tour/']

    def visitor():
      with self.client.session_transaction() as session:
        session.clear()

    def sees(*urls):
      for url in urls:
        text = self.client.get(url).get_data(as_text=True)
        self.assertNotIn('/rules/poker/', text, url)

    # A visitor goes to sign in, and finds no trace of them anywhere.
    visitor()
    response = self.client.get('/rules/poker/')
    self.assertEqual(response.status_code, 302)
    self.assertIn('/signin/?next=', response.headers['Location'])
    self.assertNotIn('7-2', self.client.get(response.headers['Location']).get_data(as_text=True))
    self.assertEqual(self.client.get(live).status_code, 403)
    self.assertEqual(self.client.get('/og/page/poker-rules-page.png').status_code, 404)
    sees('/sitemap.xml', *pages)
    # Only how the poker Elo moves is for everybody.
    self.assertIn('id="elo-poker"', self.client.get('/rules/').get_data(as_text=True))
    # A guest with the table's link has them from there and nowhere else
    # (test_poker_rules_for_everyone_in_a_game).
    self.assertEqual(self.client.get('%s?k=%s' % (night, night_db.token)).status_code, 302)
    self.assertIn('data-poker-live', self.client.get(night).get_data(as_text=True))
    self.assertEqual(self.client.get('/rules/poker/').status_code, 302)
    sees('/sitemap.xml', *pages)

    # For a member of other clubs the page doesn't exist.
    self.login(dave)
    self.assertEqual(self.client.get('/rules/poker/').status_code, 404)
    self.assertEqual(self.client.get(live).status_code, 403)
    self.assertEqual(self.client.get('%s?k=%s' % (night, night_db.token)).status_code, 302)
    self.assertEqual(self.client.get('/rules/poker/').status_code, 404)
    sees(*pages)
    visitor()
    self.login(gone)
    self.assertNotEqual(self.client.get('/rules/poker/').status_code, 200)

    # The club, its Prospects, the board and the admins have them, with the links.
    for user_db in (self.alice, self.carol, founder, self.admin):
      visitor()
      self.login(user_db)
      self.assertEqual(self.client.get('/rules/poker/').status_code, 200, user_db.username)
      self.assertEqual(self.client.get(live).status_code, 200, user_db.username)
      for url in ('/rules/', '/clubs/poker/'):
        self.assertIn('href="/rules/poker/"', self.client.get(url).text, user_db.username)
    self.login(self.alice)
    self.assertIn('href="/rules/poker/?night=', self.client.get(night).get_data(as_text=True))
    self.assertIn('id="elo-poker"', self.client.get('/rules/').get_data(as_text=True))

  def test_poker_rules_for_everyone_in_a_game(self):
    self.poker_players()
    night_db = self.new_night()
    other_db = self.new_night()
    dave = self.make_user('dave')
    night = '/poker/%d/' % night_db.key.id()
    rules = '/rules/poker/?night=%d' % night_db.key.id()
    link = 'href="%s"' % rules

    def visitor(with_link=True):
      with self.client.session_transaction() as session:
        session.clear()
      if with_link:
        self.client.get('%s?k=%s' % (night, night_db.token))

    def play(*players):
      self.login(self.alice)
      for player in players:
        self.act(night, do='buy', player=player, amount='20')

    # Whoever isn't signed in and opens the table's link hears about them once,
    # in one line, before they say who they are.
    note = 'Για όλα τα άλλα ρώτα έναν άνθρωπο.'
    self.assertNotIn(note, self.client.get(night).text)  # the host
    visitor()
    page = self.client.get(night).text
    self.assertIn(note, page)
    self.assertEqual(page.count(link), 2)  # there and the button
    page = self.act(night, do='guest', name='Yannis')
    self.assertNotIn(note, page)
    self.assertIn(link, self.client.get(night).text)
    self.client.set_cookie('lang', 'en')
    visitor()
    self.assertIn('For anything else, ask a human.', self.client.get(night).text)
    self.client.set_cookie('lang', 'el')

    # Until the night closes they have them, without the ideas for changing
    # them.
    play('g1', 'u%d' % self.alice.key.id())
    visitor()
    self.assertIn(link, self.client.get(night).text)
    page = self.client.get(rules).text
    self.assertIn('Bounty στο 7-2', page)
    self.assertIn('Πίσω στο παιχνίδι', page)
    self.assertIn('href="%s"' % night, page)
    self.assertNotIn('changes', page.split('class="rules-hero"')[1].split('</main>')[0])
    self.assertEqual(self.client.get('/rules/poker/changes/live/').status_code, 403)
    # Only from that table: not on their own, nor from another one.
    for url in ('/rules/poker/', '/rules/poker/?night=%d' % other_db.key.id()):
      self.assertIn('/signin/', self.client.get(url).headers['Location'], url)
    # The game's number alone, without the table's link, opens nothing.
    visitor(with_link=False)
    self.assertIn('/signin/', self.client.get(rules).headers['Location'])
    # A member of other clubs who came with the link plays too.
    self.login(dave)
    self.assertEqual(self.client.get(rules).status_code, 404)
    self.client.get('%s?k=%s' % (night, night_db.token))
    self.assertIn(link, self.client.get(night).text)
    self.assertEqual(self.client.get(rules).status_code, 200)
    self.assertEqual(self.client.get('/rules/poker/').status_code, 404)

    # The club has the ideas as well, and the way back to the game.
    self.login(self.alice)
    self.assertIn(link, self.client.get(night).text)
    page = self.client.get(rules).text
    self.assertIn('id="changes"', page)
    self.assertIn('Πίσω στο παιχνίδι', page)
    self.assertNotIn('Πίσω στο παιχνίδι', self.client.get('/rules/poker/').text)

    # Once the night closes they are the club's again.
    self.act(night, do='out', player='g1', custom='40')
    self.act(night, do='out', player='u%d' % self.alice.key.id(), custom='0')
    self.act(night, do='close')
    self.assertEqual(night_db.key.get().status, 'closed')
    page = self.client.get(night).text
    self.assertIn('href="/rules/poker/"', page)
    visitor()
    self.assertNotIn('/rules/poker/', self.client.get(night).text)
    self.assertIn('/signin/', self.client.get(rules).headers['Location'])

  def test_poker_rule_changes(self):
    from unittest import mock

    import i18n
    import rule_changes

    url = '/rules/poker/changes/'
    dave = self.make_user('dave')
    founder = self.make_user('founder')
    founder.founder = True
    founder.put()
    for user_db in (self.alice, self.bob, self.carol):
      user_db.clubs = ['tennis', 'poker']
      user_db.prospect = user_db is self.carol
      user_db.put()
    self.client.set_cookie('lang', 'en')

    def page():
      return self.client.get('/rules/poker/').get_data(as_text=True)

    def post(path='', status=302, **data):
      self.assertEqual(self.client.post(url + path, data=data).status_code, status)
      dbs = self.model.RuleChange.query().fetch()
      return dbs[0] if dbs else None

    post(text='No')  # to the sign-in page
    # Not in the club.
    self.login(dave)
    post(status=403, text='No')
    self.assertIsNone(self.model.RuleChange.query().get())

    # One idea a member; after that only edits.
    self.login(self.alice)
    self.assertIn('Ask the board', page())
    self.assertNotIn('The board:', page())  # nobody is listed
    self.assertNotIn('founders', page().split('id="changes"')[1].split('</section>')[0])
    change_db = post(text='  Straddles up\n to 2 ')
    self.assertEqual(change_db.text, 'Straddles up to 2')
    post(text='Another')
    self.assertEqual(self.model.RuleChange.query().count(), 1)
    ref = '%d/' % change_db.key.id()
    self.assertNotIn('id="rc-new"', page())
    self.assertEqual(post(ref + 'comment/', text='Me again').comments, [])

    # Before a founder answers, the others vote but don't comment.
    self.login(self.bob)
    self.assertNotIn('class="rc-comment"', page())
    self.assertEqual(post(ref + 'comment/', text='No way').comments, [])
    self.assertEqual(post(ref, text='Hacked').text, 'Straddles up to 2')
    self.assertEqual(post(ref + 'vote/', vote='yes').votes, {str(self.bob.key.id()): 1})
    self.assertEqual(post(ref + 'vote/', vote='no').votes, {str(self.bob.key.id()): -1})
    self.assertEqual(post(ref + 'vote/', vote='no').votes, {})
    post(ref + 'vote/', vote='yes')

    # A Prospect of the club has a vote too.
    self.login(self.carol)
    self.assertEqual(len(post(ref + 'vote/', vote='yes').votes), 2)
    self.assertEqual(len(post(ref + 'vote/', vote='yes').votes), 1)

    # New words, new votes. Nobody votes for themselves.
    self.login(self.alice)
    self.assertEqual(post(ref + 'vote/', vote='yes').votes, {str(self.bob.key.id()): 1})
    self.assertEqual(post(ref, text='Straddles up to 3').votes, {})

    self.login(founder)
    post(ref + 'comment/', text='Why?')

    self.assertIn('<span class="rc-board">Board</span>', page())

    self.assertNotIn('rc-admin', page())
    self.login(self.admin)
    post(ref + 'comment/', text='Noted')
    self.assertIn('rc-admin', page())

    # Now the others can, once each; a second time changes it.
    self.login(self.bob)
    self.assertIn('class="rc-comment"', page())
    post(ref + 'comment/', text='Four is fine')
    comments = post(ref + 'comment/', text='Four is <b>great</b>').comments
    self.assertEqual([c['text'] for c in comments], ['Why?', 'Noted', 'Four is <b>great</b>'])
    self.assertIn('Four is &lt;b&gt;great', page())
    post(ref + 'vote/', vote='no', comment=self.bob.key.id())
    comments = post(ref + 'vote/', vote='no', comment=founder.key.id()).comments
    self.assertEqual([c['votes'] for c in comments], [{str(self.bob.key.id()): -1}, {}, {}])

    # An open page hears only when something changed.
    def live():
      step = rule_changes.for_page(self.bob)['step']
      return lambda: self.client.get(url + 'live/?step=' + step)

    ask = live()
    self.assertEqual(ask().status_code, 204)
    post(ref + 'vote/', vote='yes')
    self.assertIn('Four is &lt;b&gt;great', ask().get_data(as_text=True))
    # Nobody is told: no emails and no notifications.
    self.assertEqual(self.taskqueue.get_filtered_tasks(), [])

    # The Poker page points members to it.
    self.login(founder)
    link = 'class="rule-changes-link"'
    self.assertIn('1 idea for the rules is waiting', self.client.get('/clubs/poker/').text)
    self.login(dave)
    self.assertNotIn(link, self.client.get('/clubs/poker/').text)

    # The best liked comments show, the rest are folded.
    comments = [{'user': n, 'votes': {'1': v}} for n, v in [(1, -1), (2, 1), (3, 0), (4, 1)]]
    order = [c['user'] for c in rule_changes.sort_comments(comments, 3)]
    self.assertEqual(order, [1, 3, 2, 4])

    # Only admins decide, and that closes it.
    self.login(self.bob)
    post(ref + 'vote/', vote='yes')  # taken back
    post(ref + 'decide/', status=403, decision='accept')
    self.login(self.admin)
    self.assertEqual(post(ref + 'decide/', decision='accept').status, 'accepted')
    self.assertIn('It goes into the next change of the rules', page())
    self.login(self.bob)
    self.assertEqual(post(ref + 'vote/', vote='no').votes, {})
    self.assertNotIn('class="rc-comment"', page())

    # Two days after the decision it is gone, votes and comments too, also
    # from a page left open. An open idea stays, however old.
    self.login(self.alice)
    self.assertIn('Within two days the discussion is deleted', page())
    post(text='Still open')

    def decided(ago):
      change_db = self.model.RuleChange.get_by_id(int(ref[:-1]))
      change_db.decided = datetime.utcnow() - ago
      change_db.put()

    def texts():
      return [db.text for db in self.model.RuleChange.query()]

    decided(timedelta(days=2, minutes=-1))
    self.assertIn('Straddles up to 3', page())
    ask = live()
    decided(timedelta(days=2))
    self.assertNotIn('Straddles up to 3', ask().get_data(as_text=True))
    self.assertNotIn('Four is', page())
    self.assertIn('Still open', page())
    self.assertEqual(texts(), ['Still open'])

    # The cron does it when nobody opens the page, and the next edition of the
    # rules doesn't wait for the two days.
    def old(**kw):
      self.model.RuleChange(
        club='poker', user_key=self.bob.key, text='Old', status='declined', **kw
      ).put()

    def cron():
      return self.client.get('/admin/cron/poker/', headers={'X-Appengine-Cron': 'true'}).text

    old(edition=rule_changes.EDITION, decided=datetime.utcnow() - timedelta(days=3))
    self.assertIn('forgotten=1', cron())
    self.assertEqual(texts(), ['Still open'])
    old(edition=rule_changes.EDITION)  # without its time: as old as its last write
    self.assertIn('forgotten=0', cron())
    with mock.patch.object(rule_changes, 'EDITION', rule_changes.EDITION + 1):
      self.assertNotIn('Old', [db.text for db in rule_changes.current()])
    self.assertEqual(texts(), ['Still open'])

    # Every Greek text has its English.
    root = os.path.join(os.path.dirname(__file__), '..', 'main')
    for name in ('templates/macro/rule_changes.html', 'control/rule_change.py'):
      with open(os.path.join(root, name), encoding='utf-8') as source:
        for text in re.findall(r"_\('([^']+)'", source.read()):
          self.assertIn(text, i18n.EN)

  def test_history_founders_by_username(self):
    for user_db in (self.carol, self.alice):
      user_db.founder = True
      user_db.put()
    self.bob.founder = True
    self.bob.active = False
    self.bob.put()
    page = self.client.get('/history/').get_data(as_text=True)
    box = page[page.index('id="founders"') : page.index('id="clubs"')]
    self.assertIn(
      'founders-card', page[page.index('id="founders"') - 60 : page.index('id="founders"')]
    )
    self.assertLess(box.index('/alice/'), box.index('/carol/'))
    self.assertNotIn('/bob/', box)

  def test_clubs_page(self):
    page = self.client.get('/clubs/').get_data(as_text=True)
    self.assertIn('clubs-home', page)
    # Tennis first, and its card goes to the ranking.
    # Lipis's order (issue 244): the four first, Warcraft III last of
    # the open ones, and the clubs still to come at the end.
    grid = page[page.index('id="clubs"') :]
    self.assertEqual(
      re.findall(r'class="club-icon" src="/p/img/clubs/([\w-]+)\.svg"', grid),
      ['tennis', 'poker', 'chess', 'agents', 'marathon', 'cycling', 'warcraft']
      + ['padel', 'beach-volley', '3on3'],
    )
    self.assertIn('class="club active" href="/"', page)
    self.assertIn('class="club active" href="/clubs/chess/"', page)
    # History keeps a short clubs part: small cards, and a link here.
    history = self.client.get('/history/').get_data(as_text=True)
    self.assertIn('class="club-mini" href="/clubs/chess/"', history)
    self.assertIn('class="club-mini pending"', history)
    self.assertIn('class="clubs-more" href="/clubs/"', history)
    self.assertNotIn('class="club active"', history)
    # Club pages light up Clubs in the menu, not History.
    chess = self.client.get('/clubs/chess/').get_data(as_text=True)
    self.assertIn('<a class="active" href="/clubs/"', chess)
    self.assertNotIn('<a class="active" href="/history/"', chess)

  def test_tour_of_the_clubs(self):
    # Anyone can take it; the founders' version is only for founders.
    page = self.client.get('/tour/').get_data(as_text=True)
    self.assertIn('data-tour-slide="tennis-cover"', page)
    self.assertIn('data-tour-slide="warcraft3-race"', page)
    self.assertNotIn('data-tour-slide="agents-cover"', page)  # nobody in it yet
    self.assertNotIn('data-tour-slide="dec"', page)
    # Everyone hears about the summits; only who can see them gets the way in.
    self.assertIn('data-tour-slide="summits-map"', page)
    self.assertNotIn('href="/summits/"', page)
    self.assertIn('href="/tour/"', self.client.get('/clubs/').get_data(as_text=True))
    home = self.client.get('/').get_data(as_text=True)
    self.assertNotIn('data-tour-card', home)
    self.assertIn('href="/tour/"', home.split('<footer')[1])
    self.assertNotEqual(self.client.post('/tour/seen/').status_code, 200)

    self.alice.clubs = ['tennis', 'agents']
    self.alice.founder = True
    self.alice.put()
    self.login(self.bob)
    page = self.client.get('/tour/').get_data(as_text=True)
    self.assertIn('data-tour-slide="agents-cover"', page)
    self.assertIn('<b>Bob</b>', page)
    self.assertNotIn('data-tour-slide="dec"', page)
    self.assertNotIn('href="/summits/"', page)
    self.model.Summit(id='porto', name='Porto', year=2012, user_keys=[self.bob.key]).put()
    self.assertIn('href="/summits/"', self.client.get('/tour/').get_data(as_text=True))

    self.login(self.alice)
    self.client.get('/lang/en/')
    page = self.client.get('/tour/').get_data(as_text=True)
    self.assertIn('Alice, this one’s for you', page)
    self.assertIn('data-tour-slide="dec"', page)
    self.assertIn('data-tour-slide="perks"', page)

    # The homepage offers it until they start it or say no; a look doesn't count.
    home = self.client.get('/').get_data(as_text=True)
    self.assertIn('data-tour-card', home)
    self.assertIn('The founders’ tour', home)
    self.assertEqual(self.client.post('/tour/seen/').status_code, 200)
    self.assertNotIn('data-tour-card', self.client.get('/').get_data(as_text=True))
    self.assertEqual(self.alice.key.get().tour_seen, date.today())
    # Saying no takes the card away too, and isn't seeing it.
    self.login(self.bob)
    self.assertIn('data-tour-card="/tour/no/"', self.client.get('/').get_data(as_text=True))
    self.assertEqual(self.client.post('/tour/no/').status_code, 200)
    self.assertNotIn('data-tour-card', self.client.get('/').get_data(as_text=True))
    self.assertIsNone(self.bob.key.get().tour_seen)
    # The admins see who took it, until the end of 2026.
    self.login(self.admin)
    for day, marks in ((date(2026, 12, 31), 1), (date(2027, 1, 1), 0)):
      with self.on_day(day):
        members = self.client.get('/admin/user/').get_data(as_text=True)
        self.assertEqual(members.count('title="Saw the tour of the clubs"'), marks)

  def test_old_club_urls_redirect(self):
    for old, new in [
      ('/history/chess/', '/clubs/chess/'),
      ('/history/chess/poures.pgn', '/clubs/chess/poures.pgn'),
      ('/history/chess/usernames.json', '/clubs/chess/usernames.json'),
      ('/history/warcraft3/', '/clubs/warcraft3/'),
      ('/history/agents/', '/clubs/agents/'),
      ('/history/poker/?x=1', '/clubs/poker/?x=1'),
      ('/history/marathon/', '/clubs/marathon/'),
      ('/history/cycling/', '/clubs/cycling/'),
      ('/history/garmin/ids.json', '/clubs/garmin/ids.json'),
      ('/club/poker/', '/clubs/poker/manage/'),
    ]:
      response = self.client.get(old)
      self.assertEqual(response.status_code, 301, old)
      self.assertTrue(response.headers['Location'].endswith(new), old)
    self.assertEqual(self.client.get('/history/nope/').status_code, 404)

  def test_phone_tabbar(self):
    page = self.client.get('/').get_data(as_text=True)
    tabbar = page[page.index('<nav class="tabbar"') :]
    tabbar = tabbar[: tabbar.index('</nav>')]
    # Clubs sits in the middle and History at the end.
    self.assertEqual(self.menu(page), ['/', '/race/', '/clubs/', '/rules/', '/history/'])
    self.assertEqual(tabbar.count('<a '), 5)
    # Rules is also in the top bar and in the footer.
    self.assertIn('<a class="" href="/rules/"', page)
    self.assertIn('bi-list-ul"></span> Κανόνες', page)

  def test_new_match_remembers_last_surface(self):
    def checked():
      self.login(self.alice)
      page = self.client.get('/submit/').get_data(as_text=True)
      return re.search(r'name="surface" value="(\w+)" checked', page).group(1)

    self.assertEqual(checked(), 'hard')
    self.submit(self.alice, self.alice, self.bob, 2, 0, surface='clay')
    self.assertEqual(checked(), 'clay')
    self.submit(self.alice, self.alice, self.bob, 2, 0, surface='hard')
    self.assertEqual(checked(), 'hard')
    self.submit(self.alice, self.alice, self.bob, 2, 0, surface='grass')
    self.assertEqual(checked(), 'grass')
    self.assertEqual(self.model.Match.query(self.model.Match.surface == 'grass').count(), 1)
    self.assertIn('Γρασίδι', self.client.get('/').get_data(as_text=True))

  def test_greek_by_default_and_english_on_request(self):
    self.assertIn('Κανόνες', self.client.get('/rules/').get_data(as_text=True))
    response = self.client.get('/lang/en/?next=/rules/')
    self.assertEqual(response.status_code, 302)
    self.assertTrue(response.headers['Location'].endswith('/rules/'))
    page = self.client.get('/rules/').get_data(as_text=True)
    self.assertIn('lang="en"', page)
    self.assertIn('On court', page)
    self.client.get('/lang/el/')
    self.assertIn('lang="el"', self.client.get('/').get_data(as_text=True))
    # Never redirect off-site.
    response = self.client.get('/lang/en/?next=https://example.com/x')
    self.assertNotIn('example.com', response.headers['Location'])

  def test_numbers_follow_the_language(self):
    import i18n

    with self.app.test_request_context('/'):
      self.assertEqual(i18n.format_number(1504.4), '1.504')
      self.assertEqual(i18n.format_number(-21.44, 1), '-21,4')
      self.assertEqual(i18n.format_number(-0.04, 1), '0,0')
      self.assertEqual(i18n.format_number(1234567.891, 2), '1.234.567,89')
    with self.app.test_request_context('/', headers={'Cookie': 'lang=en'}):
      self.assertEqual(i18n.format_number(1504.4), '1,504')
      self.assertEqual(i18n.format_number(21.44, 1), '21.4')
    self.submit(self.alice, self.alice, self.bob, 1, 0)
    self.assertIn('1.516', self.client.get('/').get_data(as_text=True))
    self.client.get('/lang/en/')
    self.assertIn('1,516', self.client.get('/').get_data(as_text=True))

  def test_ranking_shows_recent_moves(self):
    from datetime import timedelta
    import importlib

    welcome = importlib.import_module('control.welcome')
    old = date.today() - timedelta(60)
    self.submit(self.alice, self.alice, self.bob, 2, 0, day=old)
    self.submit(self.alice, self.alice, self.carol, 2, 0, day=old)
    # Recently Carol beats both and climbs to No. 1.
    self.submit(self.carol, self.carol, self.alice, 3, 0)
    self.submit(self.carol, self.carol, self.bob, 3, 0)
    players = self.model.User.by_rank()
    players = [p for p in players if p.elo > 0]
    history = importlib.import_module('control.progress').elo_history()
    moves = welcome.rank_moves(players, history)
    self.assertGreater(moves['carol'], 0)
    self.assertLess(moves['alice'], 0)
    page = self.client.get('/').get_data(as_text=True)
    self.assertIn('move-up', page)
    self.assertIn('move-down', page)

  def test_every_simple_get_route_works(self):
    self.submit(self.alice, self.alice, self.bob, 2, 1)
    match_db = self.model.Match.query().get()
    self.login(self.admin)
    skip = ('/signout/', '/signin/', '/_ah/', '/api/auth/callback/', '/admin/cron/')
    ids = {
      'match_id': match_db.key.id(),
      'user_id': self.alice.key.id(),
      'match_key': match_db.key.urlsafe().decode(),
      'user_key': self.alice.key.urlsafe().decode(),
      'username': 'alice',
    }
    checked = 0
    for rule in self.app.url_map.iter_rules():
      if 'GET' not in rule.methods or rule.rule.startswith(skip) or rule.endpoint == 'static':
        continue
      if rule.arguments - set(ids):
        continue
      url = rule.rule
      for name in rule.arguments:
        url = (
          url.replace('<int:%s>' % name, str(ids[name]))
          .replace('<string:%s>' % name, str(ids[name]))
          .replace('<%s>' % name, str(ids[name]))
        )
      response = self.client.get(url)
      self.assertLess(response.status_code, 500, url)
      checked += 1
    self.assertGreater(checked, 30)

  def test_deleting_a_member_with_matches_keeps_pages_working(self):
    self.submit(self.alice, self.alice, self.bob, 2, 1)
    self.submit(self.bob, self.bob, self.carol, 2, 0)
    self.submit(self.alice, self.alice, self.carol, 2, 1)
    match_db = self.model.Match.query(self.model.Match.player2_key == self.bob.key).get()
    import bets

    for challenger_db in (self.bob, self.alice):
      self.offer(challenger_db, self.carol)
    for bet_db in self.saved_bets():
      bets.save_dinner(bets.ref_of(bet_db), self.carol, (b'1', b'2'), (3, 2))
    elos = self.elos()
    self.login(self.admin)
    response = self.client.delete(
      '/api/v1/admin/user/?user_keys=%s' % self.bob.key.urlsafe().decode()
    )
    self.assertEqual(response.status_code, 200)
    self.assertIsNone(self.bob.key.get(use_cache=False, use_memcache=False))
    self.run_tasks()
    # Their matches and Elo stay; their name becomes "Former member".
    # Their bets go, the others stay.
    self.assertEqual(self.model.Match.query().count(), 3)
    self.assertEqual(self.model.Bet.query().count(), 1)
    self.assertEqual(self.dinners(), (1, 2))
    # A later recalculation still counts their matches: nobody's Elo moves.
    self.submit(self.admin, self.alice, self.carol, 1, 1, day=date.today() - timedelta(days=30))
    self.assertEqual(self.model.Match.query().count(), 4)
    del elos['bob']
    later = self.elos()
    self.assertEqual(later['carol'] - elos['carol'], -(later['alice'] - elos['alice']))
    for user_db in (None, self.alice, self.carol, self.admin):
      with self.client.session_transaction() as session:
        session.clear()
      if user_db:
        self.login(user_db)
      for url in [
        '/',
        '/alice/',
        '/carol/',
        '/match/',
        '/match/%d/' % match_db.key.id(),
        '/records/',
        '/history/',
        '/progress/',
        '/alice/carol/',
        '/%s/' % date.today().strftime('%Y'),
      ]:
        response = self.client.get(url)
        self.assertLess(response.status_code, 500, '%s %s' % (url, user_db and user_db.username))
    self.assertEqual(self.client.get('/bob/').status_code, 404)
    for url in ['/', '/alice/', '/carol/', '/match/%d/' % match_db.key.id()]:
      html = self.client.get(url).get_data(as_text=True)
      self.assertIn('Πρώην μέλος', html, url)
      self.assertNotIn('href="/bob/', html, url)
    self.client.get('/lang/en/')
    self.assertIn('Former member', self.client.get('/alice/').get_data(as_text=True))
    # Every simple page, as an admin, still works.
    ids = {
      'match_id': match_db.key.id(),
      'user_id': self.alice.key.id(),
      'match_key': match_db.key.urlsafe().decode(),
      'user_key': self.alice.key.urlsafe().decode(),
      'username': 'alice',
    }
    skip = ('/signout/', '/signin/', '/_ah/', '/api/auth/callback/')
    for rule in self.app.url_map.iter_rules():
      if 'GET' not in rule.methods or rule.rule.startswith(skip) or rule.endpoint == 'static':
        continue
      if rule.arguments - set(ids):
        continue
      url = rule.rule
      for name in rule.arguments:
        url = (
          url.replace('<int:%s>' % name, str(ids[name]))
          .replace('<string:%s>' % name, str(ids[name]))
          .replace('<%s>' % name, str(ids[name]))
        )
      self.assertLess(self.client.get(url).status_code, 500, url)

  # Elo -----------------------------------------------------------------------
  def test_matches_rate_like_before(self):
    yesterday = date.today() - timedelta(days=1)
    self.submit(self.admin, self.alice, self.bob, 1, 0, day=yesterday)
    self.submit(self.alice, self.alice, self.carol, 2, 1)
    elos = self.elos()
    # K 32: a set between two equal players moves 16 points.
    self.assertEqual(elos['bob'], 1484.0)
    self.assertEqual(self.model.Day.query().count(), 2)
    self.assertEqual(self.model.Elo.query().count(), 2 + 3)
    match_dbs = self.model.Match.query(self.model.Match.date == date.today()).fetch()
    self.assertEqual(match_dbs[0].elo1, 1516.0)

  def test_a_member_has_an_elo_in_each_club_that_keeps_one(self):
    from unittest import mock

    import chess_club
    import club_elo
    import og_image
    import poker_store

    def fresh(user_db):
      return user_db.key.get(use_cache=False)

    def tag_elos(url):
      page = self.client.get(url).get_data(as_text=True)
      return re.findall(r'<b class="tag-elo" title="Elo">([^<]+)</b>', page)

    # Nobody has played anything: no Elo anywhere.
    self.assertEqual(tag_elos('/alice/'), [])
    with self.app.test_request_context('/'):
      self.assertEqual(club_elo.of(fresh(self.alice)), {})

    # Tennis: one match.
    self.submit(self.alice, self.alice, self.bob, 1, 0)
    self.assertEqual(tag_elos('/alice/'), ['1.516'])

    # Chess: the daily games between us, once both are in the club.
    for user_db, handle in ((self.alice, 'trooper8'), (self.bob, 'samanat')):
      user_db = fresh(user_db)
      user_db.clubs = ['tennis', 'chess', 'poker']
      user_db.chess = handle
      user_db.put()
    rows = chess_club.elo_table(chess_club.handles(club_elo.chess_members()))
    chess = dict((row['member'].key, row['elo']) for row in rows)
    self.assertNotEqual(round(chess[self.alice.key]), 1500)
    # Poker: the closed tournaments. Bob sat one out and is back at 1500 sharp.
    poker = {'u%d' % self.alice.key.id(): 1532, 'u%d' % self.bob.key.id(): 1500}
    with mock.patch.object(poker_store, 'elo', return_value=(poker, {})):
      with self.app.test_request_context('/'):
        alice = fresh(self.alice)
        self.assertEqual(
          club_elo.of(alice), {'tennis': 1516.0, 'chess': chess[self.alice.key], 'poker': 1532}
        )
        self.assertEqual([key for key, _ in club_elo.moved(alice)], ['tennis', 'poker', 'chess'])
      with self.app.test_request_context('/'):
        # An Elo back at its start is still his Elo, but nothing to show off.
        bob = fresh(self.bob)
        self.assertEqual(club_elo.of(bob)['poker'], 1500)
        self.assertEqual([key for key, _ in club_elo.moved(bob)], ['tennis', 'chess'])
      with self.app.test_request_context('/'):
        number = self.app.jinja_env.filters['num']
        shown = ['1.516', '1.532', number(chess[self.alice.key])]
      # Her page: each club's tag carries its Elo, in the clubs' order.
      self.assertEqual(tag_elos('/alice/'), shown)
      self.login(self.alice)
      self.assertEqual(tag_elos('/profile/'), shown)
      # The picture of her page: the three Elos lead, each with its club, and
      # its address changes with them.
      page = self.client.get('/alice/').get_data(as_text=True)
      address = re.search(r'/og/player/alice.png\?v=([^"]+)', page).group(1)
      self.assertTrue(address.endswith('-1532.%d' % round(chess[self.alice.key])), address)
      with mock.patch.object(og_image, 'player_card', wraps=og_image.player_card) as card:
        response = self.client.get('/og/player/alice.png')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data[:4], b'\x89PNG')
        self.assertEqual(
          [label for label, _ in card.call_args.kwargs['stats']],
          ['Elo τένις', 'Elo πόκερ', 'Elo σκάκι', 'Σετ', 'Σερί'],
        )
        # Bob's poker Elo is at its start: it stays off his picture.
        self.client.get('/og/player/bob.png')
        self.assertEqual(
          [label for label, _ in card.call_args.kwargs['stats']],
          ['Elo τένις', 'Elo σκάκι', 'Σετ', 'Σερί'],
        )
    # Out of the poker club and with no tournament played: tennis and chess.
    self.assertEqual(len(tag_elos('/alice/')), 2)
    # Tennis alone is just "Elo" on the picture, as ever.
    with mock.patch.object(og_image, 'player_card', wraps=og_image.player_card) as card:
      self.carol.clubs = ['tennis']
      self.submit(self.carol, self.carol, self.bob, 1, 0)
      self.client.get('/og/player/carol.png')
      self.assertEqual(
        [label for label, _ in card.call_args.kwargs['stats']], ['Elo', 'Σετ', 'Σερί']
      )

  def test_the_rules_page_calls_our_elo_pourelo(self):
    page = self.client.get('/rules/').get_data(as_text=True)
    self.assertIn('id="pourelo"', page)
    self.assertIn('<strong>PourElo</strong>', page)
    self.assertIn('K = <strong>32</strong>', page)
    self.assertIn('αθροίζουν πάντα <strong>32 πόντους</strong>', page)
    # Only there: every other page keeps saying Elo.
    self.submit(self.alice, self.alice, self.bob, 1, 0)
    for url in (
      '/',
      '/alice/',
      '/alice/bob/',
      '/progress/',
      '/records/',
      '/race/',
      '/clubs/chess/',
    ):
      self.assertNotIn('PourElo', self.client.get(url).get_data(as_text=True), url)
    self.client.get('/lang/en/')
    page = self.client.get('/rules/').get_data(as_text=True)
    self.assertIn('<strong>PourElo</strong>', page)
    self.assertIn('K factor of <strong>32</strong>', page)

  def test_moving_a_match_recalculates_both_days(self):
    today = date.today()
    self.submit(self.alice, self.alice, self.bob, 1, 0, day=today - timedelta(days=2))
    self.submit(self.alice, self.alice, self.carol, 1, 0, day=today - timedelta(days=2))
    self.submit(self.alice, self.bob, self.carol, 1, 0, day=today - timedelta(days=1))
    match_db = self.model.Match.query(
      self.model.Match.player2_key == self.carol.key, self.model.Match.player1_key == self.alice.key
    ).get()
    self.login(self.admin)
    self.submit(self.admin, self.alice, self.carol, 1, 0, day=today, match_id=match_db.key.id())
    # Same result as entering the matches on their final dates from scratch.
    from rating import replay

    rated, final = replay(
      [
        dict(date=1, player1='alice', player2='bob', sets1=1, sets2=0),
        dict(date=2, player1='bob', player2='carol', sets1=1, sets2=0),
        dict(date=3, player1='alice', player2='carol', sets1=1, sets2=0),
      ],
      32,
      1500,
    )
    elos = self.elos()
    for name in ('alice', 'bob', 'carol'):
      self.assertAlmostEqual(elos[name], final[name], places=3)
    self.assertEqual(self.model.Day.query().count(), 3)

  def test_deleting_the_only_match_of_a_day_updates_later_days(self):
    today = date.today()
    self.submit(self.alice, self.alice, self.bob, 1, 0, day=today - timedelta(days=1))
    self.submit(self.alice, self.alice, self.bob, 1, 0)
    match_db = self.model.Match.query(self.model.Match.date < today).get()
    self.login(self.admin)
    self.client.post('/%d/delete/' % match_db.key.id())
    self.run_tasks()
    self.assertEqual(self.elos()['alice'], 1516.0)
    self.assertEqual(self.model.Day.query().count(), 1)

  def test_a_match_is_best_of_five_at_most(self):
    for sets1, sets2 in ((4, 0), (5, 3), (2, 4), (3, 3)):
      for user_db in (self.alice, self.admin):
        page = self.submit(user_db, self.alice, self.bob, sets1, sets2).get_data(as_text=True)
        self.assertIn('Το πολύ best of five', page.split('<script>')[0], (sets1, sets2))
    self.assertEqual(self.model.Match.query().count(), 0)
    for sets1, sets2 in ((3, 2), (0, 3), (2, 2), (1, 0)):
      self.assertEqual(self.submit(self.alice, self.alice, self.bob, sets1, sets2).status_code, 302)
    match_db = self.model.Match.query().get()
    self.submit(self.admin, self.alice, self.bob, 4, 1, match_id=match_db.key.id())
    self.assertLessEqual(self.fresh(match_db).player1_sets, 3)
    self.assertEqual(self.client.get('/admin/match/split/').status_code, 404)

  def test_records_page(self):
    self.assertEqual(self.client.get('/records/').status_code, 200)  # no matches yet
    self.submit(self.alice, self.alice, self.bob, 2, 0, day=date.today() - timedelta(days=3))
    self.submit(self.bob, self.bob, self.carol, 3, 2)
    self.run_tasks()
    page = self.client.get('/records/').get_data(as_text=True)
    for key in ('no1_days', 'matches', 'upset', 'longest', 'rivalry', 'busiest_day', 'losses'):
      self.assertIn('id="%s"' % key, page)
    match_db = self.model.Match.query(self.model.Match.player1_sets == 3).get()
    self.assertIn('/match/%d/' % match_db.key.id(), page)  # the longest match links to its page
    self.assertIn('href="/records/"', self.client.get('/history/').get_data(as_text=True))
    self.client.set_cookie('lang', 'en')
    self.assertIn('All-time records', self.client.get('/records/').get_data(as_text=True))

  def test_chess_page(self):
    self.make_chess_members()
    # A seventh player is only in the Elo ranking, not in the head-to-head.
    import chess_club
    from unittest import mock

    extra = [
      {
        'White': 'seventh',
        'Black': 'lipis',
        'Result': '1-0',
        'EndDate': '2026.01.01',
        'TimeControl': '1/259200',
      }
    ]
    self.model.User(
      name='Seven',
      nickname='Seven',
      username='seven',
      active=True,
      clubs=['chess'],
      chess='seventh',
    ).put()
    chess_club.load()
    mock.patch.object(chess_club, '_games', chess_club._games + extra).start()
    self.addCleanup(mock.patch.stopall)
    chess_club._summaries.clear()
    page = self.client.get('/clubs/chess/').get_data(as_text=True)
    self.assertIn('Seven', page)
    self.assertEqual(page.count('class="chess-col"'), 6)
    self.assertIn('Οι 6 πρώτοι στο Elo.', page)
    self.assertIn('<b>7</b>', page)
    mock.patch.stopall()
    chess_club._summaries.clear()
    page = self.client.get('/clubs/chess/').get_data(as_text=True)
    self.assertIn('chess-h2h', page)
    self.assertIn('<span>68</span><i>&ndash;</i><span>66</span>', page)  # samanat against trooper8
    self.assertIn('href="/clubs/chess/"', self.client.get('/history/').get_data(as_text=True))
    pgn = self.client.get('/clubs/chess/poures.pgn')
    self.assertEqual(pgn.status_code, 200)
    self.assertIn(b'[White ', pgn.get_data())
    pgn.close()
    self.client.set_cookie('lang', 'en')
    page = self.client.get('/clubs/chess/').get_data(as_text=True)
    self.assertIn('Stavros', page)
    self.assertIn('href="https://www.chess.com/member/Dr_S_prime"', page)
    self.assertIn('As of ', page)  # when the games were last refreshed
    self.assertIn('Latest games', page)
    self.assertIn('href="/clubs/chess/"', self.client.get('/whats-new/').get_data(as_text=True))
    self.assertEqual(page.count('class="chess-board"'), 3)
    self.assertEqual(page.count(' moved"'), 6)  # last move: from and to, on each board
    self.assertEqual(page.count('<em class="pt">'), 6)  # a point for both players on each board
    self.assertEqual(
      page.count('<em class="pt">1</em>') + page.count('<em class="pt">½</em>') // 2, 3
    )

  def test_shared_match_cache_follows_changes(self):
    import match_cache

    self.submit(self.alice, self.alice, self.bob, 2, 0)
    self.assertEqual(len(match_cache.matches()), 1)
    self.assertEqual(self.client.get('/alice/').status_code, 200)
    self.assertEqual(self.client.get('/history/').status_code, 200)
    # A new match shows up everywhere, without a stale copy.
    self.submit(self.bob, self.bob, self.carol, 2, 1)
    self.assertEqual(len(match_cache.matches()), 2)
    self.assertIn('carol', self.client.get('/').get_data(as_text=True))
    self.assertEqual([m.date for m in match_cache.player_matches(self.bob.key)], [date.today()] * 2)
    # Elo updates written by the rating tasks reach the cache too.
    stored = sorted((m.elo1_diff, m.elo2_diff) for m in self.model.Match.query())
    self.assertEqual(sorted((m.elo1_diff, m.elo2_diff) for m in match_cache.matches()), stored)
    # So does a delete.
    match_db = self.model.Match.query(self.model.Match.player2_key == self.carol.key).get()
    self.login(self.admin)
    self.client.post('/%d/delete/' % match_db.key.id())
    self.run_tasks()
    self.assertEqual(len(match_cache.matches()), 1)
    self.assertEqual(match_cache.player_matches(self.carol.key), [])
    # Also after memcache loses everything.
    from google.appengine.api import memcache

    memcache.flush_all()
    self.assertEqual(self.client.get('/_ah/warmup').status_code, 200)
    self.assertEqual(len(match_cache.matches()), 1)

  # Permissions ---------------------------------------------------------------
  def test_other_players_cannot_delete_or_edit(self):
    self.submit(self.alice, self.alice, self.bob, 1, 0)
    match_db = self.model.Match.query().get()
    self.login(self.carol)
    self.client.post('/%d/delete/' % match_db.key.id())
    self.assertIsNotNone(match_db.key.get())
    self.submit(self.carol, self.carol, self.bob, 3, 0, match_id=match_db.key.id())
    self.assertEqual(match_db.key.get().player1_key, self.alice.key)
    self.login(self.bob)
    self.client.post('/%d/delete/' % match_db.key.id())
    self.assertIsNone(match_db.key.get())

  def test_players_can_fix_matches_for_a_few_days(self):
    today = date.today()
    self.assertEqual(self.config.EDIT_DAYS, 3)
    self.submit(self.alice, self.alice, self.bob, 1, 0, day=today - timedelta(days=2))
    match_db = self.model.Match.query().get()
    # Bob played it two days ago: he can still fix it, and it's on his homepage.
    self.login(self.bob)
    page = self.client.get('/').get_data(as_text=True)
    self.assertIn('home-mine', page)
    self.assertIn('/%d/update/' % match_db.key.id(), page)
    self.submit(self.bob, self.alice, self.bob, 1, 2, match_id=match_db.key.id())
    self.assertEqual(self.fresh(match_db).player1_key, self.bob.key)  # winner goes first
    self.assertLess(self.elos()['alice'], 1500)
    # Carol didn't play it: no edit links for her.
    self.login(self.carol)
    page = self.client.get('/').get_data(as_text=True)
    self.assertNotIn('home-mine', page)
    self.assertNotIn('/%d/update/' % match_db.key.id(), page)

  def test_player_results_table(self):
    today = date.today()
    self.submit(self.admin, self.alice, self.bob, 2, 1, day=today - timedelta(days=30))
    self.submit(self.admin, self.alice, self.bob, 0, 2, day=today)
    old_db, new_db = sorted(self.model.Match.query().fetch(), key=lambda m: m.date)
    self.client.get('/signout/')
    # A row per match, newest first, linked to the head to head and the match.
    page = self.client.get('/alice/').get_data(as_text=True)
    self.assertEqual(page.count('class="row-link'), 2)
    self.assertEqual(page.count('data-href="/alice/bob/"'), 2)
    self.assertLess(
      page.index('href="/match/%d/"' % new_db.key.id()),
      page.index('href="/match/%d/"' % old_db.key.id()),
    )
    # Her own sets come first: a 2-1 win and a 0-2 loss.
    rows = ' '.join(page.split())
    self.assertIn('2 &ndash; 1', rows)
    self.assertIn('0 &ndash; 2', rows)
    self.assertIn('href="/bob/"', page)
    self.assertNotIn('result-edit', page)
    # Bob's page shows the same matches from his side.
    rows = ' '.join(self.client.get('/bob/').get_data(as_text=True).split())
    self.assertIn('1 &ndash; 2', rows)
    self.assertIn('2 &ndash; 0', rows)
    # Alice can fix today's match, not last month's; Carol neither; an admin both.
    self.login(self.alice)
    page = self.client.get('/alice/').get_data(as_text=True)
    self.assertEqual(page.count('result-edit'), 1)
    self.assertIn('href="/%d/update/"' % new_db.key.id(), page)
    self.login(self.carol)
    self.assertNotIn('result-edit', self.client.get('/alice/').get_data(as_text=True))
    self.login(self.admin)
    self.assertEqual(self.client.get('/alice/').get_data(as_text=True).count('result-edit'), 2)
    # A new match shows up at once: nothing stale is kept between requests.
    self.submit(self.admin, self.alice, self.carol, 2, 0, day=today)
    page = self.client.get('/alice/').get_data(as_text=True)
    self.assertEqual(page.count('class="row-link'), 3)
    self.assertIn('data-href="/alice/carol/"', page)

  def test_recent_elo_chart_only_for_active_players(self):
    today = date.today()
    long_ago = today - timedelta(days=self.config.ACTIVE_DAYS + 1)
    self.submit(self.admin, self.alice, self.carol, 2, 0, day=long_ago)
    self.submit(self.admin, self.alice, self.bob, 2, 1, day=today)
    for username in ('alice', 'bob'):
      self.assertIn('recent-chart', self.client.get('/%s/' % username).get_data(as_text=True))
    # Carol hasn't played for too long: her results stay, the chart goes.
    page = self.client.get('/carol/').get_data(as_text=True)
    self.assertNotIn('recent-chart', page)
    self.assertIn('data-href="/carol/alice/"', page)

  def test_matches_older_than_two_days_are_admin_only(self):
    today = date.today()
    old_day = today - timedelta(days=3)
    match_db = self.model.Match(
      user_key=self.alice.key,
      player1_key=self.alice.key,
      player2_key=self.bob.key,
      player1_sets=1,
      player2_sets=0,
      surface='hard',
      date=old_day,
    )
    match_db.put()
    # Played 3 days ago, even if logged just now: locked for players.
    self.submit(self.alice, self.alice, self.bob, 3, 0, day=old_day, match_id=match_db.key.id())
    self.assertEqual(self.fresh(match_db).player1_sets, 1)
    self.login(self.alice)
    self.assertNotIn('home-mine', self.client.get('/').get_data(as_text=True))
    self.client.post('/%d/delete/' % match_db.key.id())
    self.assertIsNotNone(self.fresh(match_db))
    self.submit(self.admin, self.alice, self.bob, 3, 0, day=old_day, match_id=match_db.key.id())
    self.assertEqual(self.fresh(match_db).player1_sets, 3)

  def test_edit_window_is_configurable(self):
    yesterday = date.today() - timedelta(days=1)
    from datetime import datetime

    match_db = self.model.Match(
      user_key=self.alice.key,
      player1_key=self.alice.key,
      player2_key=self.bob.key,
      player1_sets=1,
      player2_sets=0,
      surface='hard',
      date=yesterday,
      created=datetime.now() - timedelta(days=1),
    )
    match_db.put()
    self.addCleanup(setattr, self.config, 'EDIT_DAYS', self.config.EDIT_DAYS)
    self.config.EDIT_DAYS = 1
    self.submit(self.alice, self.alice, self.bob, 3, 0, day=yesterday, match_id=match_db.key.id())
    self.assertEqual(self.fresh(match_db).player1_sets, 1)
    self.config.EDIT_DAYS = 2
    self.submit(self.alice, self.alice, self.bob, 3, 0, day=yesterday, match_id=match_db.key.id())
    self.assertEqual(self.fresh(match_db).player1_sets, 3)

  def test_new_sign_ups_are_users_not_players(self):
    import auth

    with self.app.test_request_context('/'):
      user_db = auth.create_user_db(
        'google_123', 'Dave', 'dave@example.com', 'dave@example.com', True
      )
    self.assertFalse(user_db.is_player)
    self.assertEqual(user_db.elo, self.config.START_ELO)
    self.assertNotIn(user_db.key, [u.key for u in self.model.User.players()])

  def test_google_sign_in_uses_oauth_when_configured(self):
    # Without a client the button falls back to the App Engine login.
    html = self.client.get('/signin/').get_data(as_text=True)
    self.assertIn('/signin/gae/', html)
    self.config.CONFIG_DB.google_client_id = 'id'
    self.config.CONFIG_DB.google_client_secret = 'secret'
    try:
      html = self.client.get('/signin/').get_data(as_text=True)
      self.assertIn('/signin/google/', html)
      self.assertNotIn('/signin/gae/', html)
      self.assertNotIn('Google OAuth', html)
    finally:
      self.config.CONFIG_DB.google_client_id = ''
      self.config.CONFIG_DB.google_client_secret = ''

  def test_google_is_the_only_sign_in(self):
    html = self.client.get('/signin/').get_data(as_text=True)
    self.assertEqual(html.count('class="auth-provider '), 1)
    for path in ('/signin/facebook/', '/signin/github/', '/api/auth/callback/facebook/'):
      self.assertEqual(self.client.get(path).status_code, 404, path)
    # The admin sees who only ever signed in with the ones that are gone.
    self.bob.auth_ids = ['facebook_1']
    self.bob.put()
    self.carol.auth_ids = ['github_2', 'federated_3']
    self.carol.put()
    self.assertTrue(self.bob.lost_sign_in)
    self.assertFalse(self.carol.lost_sign_in)
    self.assertFalse(self.alice.lost_sign_in)  # never signed in
    self.login(self.admin)
    page = self.client.get('/admin/user/?view=no-google').get_data(as_text=True)
    self.assertIn('No Google sign-in', page)
    self.assertIn('@bob', page)
    self.assertNotIn('@carol', page)
    self.assertIn('Facebook: no longer signs in', page)
    page = self.client.get('/admin/auth/').get_data(as_text=True)
    self.assertIn('google_client_id', page)
    self.assertNotIn('facebook', page)

  def test_member_details_in_plain_words(self):
    import task

    # No matches: no made-up date is saved, and an old one never shows.
    task.calculate_sets(self.bob)
    self.assertIsNone(self.bob.seen)
    self.bob.seen = date(2020, 1, 1)
    self.bob.auth_ids = ['federated_111', 'google_222']
    self.bob.put()
    self.login(self.admin)
    path = '/admin/user/%d/update/' % self.bob.key.id()
    page = self.client.get(path).get_data(as_text=True)
    self.assertIn('<dt>Last match</dt><dd>None yet</dd>', page)
    self.assertIn('2 Google accounts', page)
    for raw in ('Last seen', '1 Jan 2020', 'federated_', 'google_222'):
      self.assertNotIn(raw, page)
    self.assertNotIn('1 Jan 2020', self.client.get('/admin/user/').get_data(as_text=True))

    # Outside tennis there's no match to speak of.
    self.bob.clubs = ['poker']
    self.bob.auth_ids = ['federated_111', 'google_111']
    self.bob.put()
    page = self.client.get(path).get_data(as_text=True)
    self.assertNotIn('Last match', page)
    self.assertNotIn('Google accounts', page)

    self.bob.seen = date(2026, 5, 2)
    self.bob.auth_ids = []
    self.bob.put()
    page = self.client.get(path).get_data(as_text=True)
    self.assertIn('<dt>Last match</dt><dd>2 May 2026</dd>', page)
    self.assertIn('Not signed in yet', page)

  def test_privacy_page(self):
    # Google's sign-in setup links to it as privacy policy and terms.
    res = self.client.get('/privacy/')
    self.assertEqual(res.status_code, 200)
    self.assertIn('Απόρρητο', res.get_data(as_text=True))
    self.assertEqual(self.client.get('/privacy').status_code, 308)
    # Lipis wants no link to it in the footer.
    self.assertNotIn('href="/privacy/"', self.client.get('/').get_data(as_text=True))

  def test_google_openid_claims_join_the_member_with_that_email(self):
    import auth

    claims = {'sub': '1077', 'email': 'eve@example.com', 'email_verified': True, 'name': 'Eve'}
    with self.app.test_request_context('/'):
      member = self.model.User(
        name='Eve',
        nickname='Eve',
        username='eve',
        email='eve@example.com',
        verified=True,
        auth_ids=['federated_42'],
      )
      member.put()
      user_db = auth.retrieve_user_from_google(claims)
      self.assertEqual(user_db.key, member.key)
      self.assertIn('google_1077', user_db.auth_ids)
      # Same Google id next time, found directly.
      self.assertEqual(auth.retrieve_user_from_google(claims).key, member.key)
      # An address Google didn't verify never joins someone else's account.
      other = auth.retrieve_user_from_google(
        {'sub': '2088', 'email': 'eve@example.com', 'email_verified': False, 'name': 'X'}
      )
      self.assertNotEqual(other.key, member.key)

  def test_google_photo_is_the_avatar_before_gravatar(self):
    import auth
    from model.user import google_photo_url

    pic = 'https://lh3.googleusercontent.com/a/ACg8ocAbc=s96-c'
    self.assertEqual(auth.google_picture({'picture': pic}), pic)
    self.assertEqual(auth.google_picture({}), '')
    self.assertEqual(auth.google_picture({'picture': 'http://x/y.jpg'}), '')
    self.assertEqual(
      google_photo_url(pic, 200), 'https://lh3.googleusercontent.com/a/ACg8ocAbc=s200-c'
    )
    self.assertEqual(google_photo_url(pic), pic)
    self.assertEqual(
      google_photo_url('https://lh3.googleusercontent.com/a/x', 64),
      'https://lh3.googleusercontent.com/a/x',
    )
    with self.app.test_request_context('/'):
      user_db = auth.create_user_db('google_321', 'Gus', 'gus@example.com', 'gus@example.com', True)
    self.assertIn('gravatar.com', user_db.avatar_url)
    self.assertFalse(user_db.has_photo())
    user_db.google_photo = pic
    self.assertEqual(
      user_db.avatar_url_size(48), 'https://lh3.googleusercontent.com/a/ACg8ocAbc=s48-c'
    )
    self.assertTrue(user_db.has_photo())
    # An uploaded photo always wins.
    user_db.photo = 123
    self.assertTrue(user_db.avatar_url.startswith('/photo/'))

  def test_new_sign_ups_land_on_their_page(self):
    import auth

    with self.app.test_request_context('/'):
      user_db = auth.create_user_db(
        'google_456', 'Erin', 'erin@example.com', 'erin@example.com', True
      )
      # The tour of the clubs first, and closing it goes to their page.
      response = auth.signin_user_db(user_db)
      tour_url = response.headers['Location']
      self.assertIn('/tour/?first=1', tour_url)
      # Signing in again goes back to where they were.
      response = auth.signin_user_db(user_db)
      self.assertNotIn('/erin/', response.headers['Location'])
      self.assertNotIn('/tour/', response.headers['Location'])
    self.login(user_db)
    page = self.client.get(tour_url).get_data(as_text=True)
    self.assertIn('Καλώς ήρθες, Erin', page)
    self.assertRegex(page, r'href="[^"]*/erin/" data-tour-close')
    # Never off to another site.
    page = self.client.get('/tour/?first=1&next=https://evil.example/').get_data(as_text=True)
    self.assertNotIn('evil.example/" data-tour-close', page)

  def test_a_member_the_admin_added_gets_the_tour_once(self):
    import auth

    self.model.User(name='Gina', nickname='Gina', username='gina', email='gina@example.com').put()
    for auth_id, first in (('google_g1', True), ('google_g2', False)):
      with self.app.test_request_context('/'):
        user_db = auth.create_user_db(auth_id, 'Gina', 'gina@example.com', 'gina@example.com', True)
        self.assertEqual(user_db.username, 'gina')
        response = auth.signin_user_db(user_db)
        self.assertEqual('/tour/?first=1' in response.headers['Location'], first)

  def test_club_tour_for_players_without_matches(self):
    import auth

    with self.app.test_request_context('/'):
      user_db = auth.create_user_db(
        'google_789', 'Finn', 'finn@example.com', 'finn@example.com', True
      )
    self.login(user_db)
    page = self.client.get('/finn/').get_data(as_text=True)
    self.assertIn('club-tour', page)
    self.assertIn('Καλώς ήρθες στους Πουρέδες!', page)
    self.submit(self.alice, self.alice, self.bob, 1, 0)
    self.run_tasks()
    self.assertNotIn('club-tour', self.client.get('/alice/').get_data(as_text=True))

  def test_recalibration_flag(self):
    self.submit(self.alice, self.alice, self.bob, 1, 0)
    self.login(self.admin)
    self.client.post('/admin/recalculate/')
    self.assertEqual(self.model.Config.get_master_db().elo_recalculate_status, 'running')
    self.run_tasks()
    self.assertEqual(self.model.Config.get_master_db().elo_recalculate_status, 'done')
    self.assertIn(b'Done', self.client.get('/admin/').data)

  def test_long_streak_header(self):
    for days in range(8, 0, -1):
      self.submit(self.alice, self.alice, self.bob, 2, 0, day=date.today() - timedelta(days=days))
    self.submit(self.alice, self.alice, self.bob, 0, 1)
    self.run_tasks()
    page = self.client.get('/alice/').get_data(as_text=True)
    self.assertIn('8 νίκες στη σειρά', page)
    self.assertNotIn('ήττες στη σειρά', page)  # a single loss gets no header
    self.submit(self.alice, self.alice, self.carol, 1, 0, day=date.today() - timedelta(days=20))
    self.assertEqual(self.client.get('/bob/').get_data(as_text=True).count('streak-head'), 1)

  def test_h2h_highlights(self):
    for days, sets in ((400, (2, 0)), (30, (2, 1)), (20, (0, 2)), (10, (1, 2))):
      self.submit(
        self.alice, self.alice, self.bob, sets[0], sets[1], day=date.today() - timedelta(days=days)
      )
    self.run_tasks()
    page = self.client.get('/alice/bob/').get_data(as_text=True)
    self.assertIn('Τρέχον σερί', page)
    self.assertIn('2 νίκες στη σειρά', page)
    self.assertIn('Μεγαλύτερη νίκη', page)
    self.assertIn('Αγώνες που κέρδισε', page)
    self.assertEqual(page.count('<span class="h2h-form-tile'), 4)
    self.assertIn('Ανά χρονιά', page)
    self.assertIn('data-h2h-pick', page)
    self.assertIn('href="/bob/alice/"', page)  # swap
    self.assertIn('class="h2h-row h2h-row-link', page)
    self.assertIn('href="/match/', page)
    home = self.client.get('/').get_data(as_text=True)
    self.assertIn('class="score-h2h" href="/match/', home)
    self.assertIn('class="gap-h2h" href="/', home)
    self.assertIn('data-href="/alice/bob/"', self.client.get('/alice/').get_data(as_text=True))
    self.assertTrue(
      self.client.get('/h2h/?p1=bob&p2=alice').headers['Location'].endswith('/bob/alice/')
    )
    self.assertTrue(self.client.get('/h2h/').headers['Location'].endswith('/alice/bob/'))
    never = self.client.get('/alice/carol/').get_data(as_text=True)
    self.assertNotIn('Τρέχον σερί', never)

  def test_admin_elo_check(self):
    self.submit(self.alice, self.alice, self.bob, 2, 1)
    self.submit(self.bob, self.bob, self.carol, 1, 0)
    self.run_tasks()
    self.login(self.admin)
    self.assertIn(b'Everything adds up', self.client.get('/admin/check/').data)
    # Tamper with a stored Elo: the check finds it, the recalibration fixes it.
    alice = self.fresh(self.alice)
    alice.elo += 50
    alice.put()
    match_db = self.model.Match.query().get()
    match_db.elo1_diff += 5
    match_db.put()
    page = self.client.get('/admin/check/').get_data(as_text=True)
    self.assertIn('2 issues found', page)
    self.client.post('/admin/recalculate/')
    self.run_tasks()
    self.assertIn(b'Everything adds up', self.client.get('/admin/check/').data)

  def test_admin_rank_now(self):
    self.submit(self.alice, self.alice, self.bob, 1, 0)
    self.run_tasks()
    self.login(self.admin)
    self.assertEqual(self.client.post('/admin/rank/').status_code, 302)
    self.run_tasks()
    self.assertIsNotNone(self.model.Config.get_master_db().rank_calculated)
    self.assertIn(b'Recent activity', self.client.get('/admin/').data)

  def test_recent_activity_is_what_members_did(self):
    from datetime import datetime, timedelta

    now = datetime.utcnow()
    self.not_signed_in(self.admin, self.bob, self.carol)
    self.submit(self.alice, self.alice, self.bob, 2, 1)
    slam = dict(user_key=self.alice.key, draw_at=now)
    self.model.Slam(name='Winter Slam', signed=[self.bob.key.id()], **slam).put()
    self.model.Slam(
      name='Autumn Slam', finished=now, champion_key=self.bob.key, status='finished', **slam
    ).put()
    self.model.Slam(name='Pretend Slam', demo=True, **slam).put()
    night = dict(user_key=self.alice.key, starts_at=now + timedelta(days=3))
    self.model.PokerNight(place='Kitchen', **night).put()
    self.model.PokerNight(place='Nowhere', demo=True, **night).put()
    pair = dict(challenger_key=self.alice.key, challenged_key=self.bob.key, turn_key=self.bob.key)
    for status in ('on', 'chicken'):
      self.model.Bet(
        status=status,
        sets=[3, 3],
        goals=[3, 3] if status == 'on' else [],
        place='tsuru',
        offered=now,
        answered=now,
        put_on=now + timedelta(minutes=5) if status == 'on' else None,
        **pair,
      ).put()
    self.login(self.admin)
    page = self.client.get('/admin/').get_data(as_text=True)
    rows = page[page.index('id="activity"') : page.index('id="activity-none"')]
    for text in (
      'Match logged by Alice',
      'Joined · @alice',
      'New tournament by Alice · 1 signed up',
      'Won by Bob',
      'Kitchen',
      'New bet',
      'Agreed, waits to be set',
      'The bet is on',
      'Chicken',
    ):
      self.assertIn(text, rows)
    # No admin changes, no demos, and nobody who never signed in.
    for text in ('Config', 'Pretend Slam', 'Nowhere', '@bob', '@admin'):
      self.assertNotIn(text, rows)

  def test_admin_home_is_about_the_whole_club(self):
    now = datetime.utcnow()
    self.not_signed_in(self.bob, self.carol)
    self.member_of('dora', 'poker', owns=['poker'])
    gone = self.member_of('gone', 'chess')
    gone.active = False
    gone.put()
    night = dict(user_key=self.alice.key, place='Kitchen')
    self.model.PokerNight(starts_at=now - timedelta(days=4), status='closed', **night).put()
    self.model.PokerNight(starts_at=now - timedelta(days=9), **night).put()  # never played
    self.login(self.admin)
    page = self.client.get('/admin/').get_data(as_text=True)
    self.assertIn('nothing planned', page)
    self.assertIn('1 poker night<', page)
    self.assertIn('Last 4 days ago', page)

    def tile(page, label):
      text = page[page.index('</span> %s</span>' % label) :]
      return re.search(r'class="value">([^<]*)<.*?class="note">([^<]*)<', text, re.S).groups()

    self.assertEqual(tile(page, 'Members'), ('5', '5 new in 30 days'))
    self.assertEqual(tile(page, 'Never signed in')[0], '2')
    clubs = page[page.index('id="clubs"') : page.index('</section>', page.index('id="clubs"'))]
    self.assertIn('/clubs/poker/manage/', clubs)
    self.assertIn('Dora', clubs)
    self.assertNotIn('/clubs/chess/manage/', clubs)  # only somebody inactive

    # A Slam that is being played for weeks doesn't hide the next night.
    self.model.Slam(
      name='Winter Slam', user_key=self.alice.key, status='playing', draw_at=now
    ).put()
    import slam_store

    slam_store.forget()
    page = self.client.get('/admin/').get_data(as_text=True)
    self.assertEqual(tile(page, 'Coming up'), ('Now', 'Winter Slam'))
    self.model.PokerNight(starts_at=now + timedelta(days=2), **night).put()
    page = self.client.get('/admin/').get_data(as_text=True)
    self.assertIn('Cash game, ', tile(page, 'Coming up')[1])
    self.assertIn('Winter Slam', page)

  def test_admin_home_with_a_meeting(self):
    import meetings

    now = datetime.utcnow()
    dora = self.member_of('dora', 'agents')
    meetings.ask('agents', dora, now, topic='Pixels')
    self.login(self.admin)
    page = self.client.get('/admin/').get_data(as_text=True)
    self.assertIn('asked by Dora', page)
    self.assertIn('<b>Meeting</b> · Pixels', page)

  # Sharing, SEO and the app -------------------------------------------------
  def test_share_images_and_meta(self):
    self.submit(self.alice, self.alice, self.bob, 2, 1)
    self.run_tasks()
    match_db = self.model.Match.query().get()
    for url in [
      '/og/home.png',
      '/og/page/rules.png',
      '/og/page/default.png',
      '/og/player/alice.png',
      '/og/h2h/alice/bob.png',
      '/og/match/%d.png' % match_db.key.id(),
    ]:
      response = self.client.get(url)
      self.assertEqual(response.status_code, 200, url)
      self.assertEqual(response.content_type, 'image/png', url)
      self.assertTrue(response.data.startswith(b'\x89PNG'), url)
    self.assertEqual(self.client.get('/og/player/nobody.png').status_code, 404)
    self.assertEqual(self.client.get('/og/page/nope.png').status_code, 404)

    html = self.client.get('/alice/').get_data(as_text=True)
    self.assertIn('<link rel="canonical" href="http://localhost/alice/">', html)
    self.assertIn('/og/player/alice.png?v=', html)
    self.assertIn('twitter:card', html)
    self.assertIn('/og/page/rules.png', self.client.get('/rules/').get_data(as_text=True))

    sitemap = self.client.get('/sitemap.xml').get_data(as_text=True)
    self.assertIn('http://localhost/alice/', sitemap)
    self.assertIn(
      'Sitemap: http://localhost/sitemap.xml', self.client.get('/robots.txt').get_data(as_text=True)
    )

  def test_a_picture_is_drawn_once(self):
    from unittest import mock

    import og_cards

    draw = mock.patch.object(
      og_cards, 'teapot_card', autospec=True, side_effect=og_cards.teapot_card
    )
    with draw as card:
      first = self.client.get('/og/teapot.jpg')
      self.assertEqual(self.client.get('/og/teapot.jpg').data, first.data)
      self.assertEqual(card.call_count, 1)
      # Another one, as soon as there is something else on it.
      with mock.patch.object(self.config, 'BRAND_NAME', 'Another Club'):
        self.assertNotEqual(self.client.get('/og/teapot.jpg').data, first.data)
      # And for each version of the site, that may draw it in another way.
      with mock.patch.object(self.config, 'CURRENT_VERSION_ID', 'next'):
        self.client.get('/og/teapot.jpg')
      self.assertEqual(card.call_count, 3)
    self.assertEqual(first.mimetype, 'image/jpeg')
    self.assertIn('public', first.headers['Cache-Control'])
    page = self.client.get('/privacy/').get_data(as_text=True)
    self.assertIn('og:image" content="http://localhost/og/privacy.jpg"', page)
    self.assertIn('og:image:type" content="image/jpeg"', page)

  def test_club_share_images_and_titles(self):
    self.submit(self.alice, self.alice, self.bob, 2, 1)
    self.run_tasks()
    self.make_chess_members()
    self.alice.founder = True
    self.alice.put()
    member = self.model.User(
      name='Dora', nickname='Dora', username='dora', active=True, clubs=['poker', 'chess']
    )
    member.put()
    for url in [
      '/og/history.png',
      '/og/chess.png',
      '/og/agents.png',
      '/og/records.png',
      '/og/page/bets-page.png',
      '/og/page/app-page.png',
      '/og/player/dora.png',
      '/og/player/alice.png',
    ]:
      response = self.client.get(url)
      self.assertEqual(response.status_code, 200, url)
      self.assertTrue(response.data.startswith(b'\x89PNG'), url)

    def meta(html, name):
      return re.search(
        r'<meta (?:property|name)="%s" content="([^"]*)"' % re.escape(name), html
      ).group(1)

    for page, image in [
      ('/history/', '/og/history.png?v='),
      ('/clubs/chess/', '/og/chess.png?v='),
      ('/clubs/agents/', '/og/agents.png?v='),
      ('/records/', '/og/records.png?v='),
    ]:
      html = self.client.get(page).get_data(as_text=True)
      self.assertIn(image, meta(html, 'og:image'), page)
    html = self.client.get('/').get_data(as_text=True)
    self.assertIn(str(self.config.FOUNDED_YEAR), meta(html, 'og:title'))
    self.assertIn('foundingDate', html)
    self.assertNotIn(
      str(self.config.FOUNDED_YEAR),
      meta(self.client.get('/alice/').get_data(as_text=True), 'og:description'),
    )
    self.assertIn('Πόκερ', meta(self.client.get('/dora/').get_data(as_text=True), 'og:description'))

  def test_each_club_page_shares_its_own_scene(self):
    from unittest import mock

    import og_image

    for page, image in [
      ('/clubs/poker/', '/og/poker.png'),
      ('/clubs/agents/', '/og/agents.png'),
      ('/clubs/warcraft3/', '/og/warcraft3.png'),
      ('/clubs/marathon/', '/og/marathon.png'),
      ('/clubs/cycling/', '/og/cycling.png'),
    ]:
      html = self.client.get(page).get_data(as_text=True)
      shown = re.search(r'<meta property="og:image" content="([^"]*)"', html).group(1)
      self.assertIn(image + '?v=', shown, page)
      with mock.patch.object(og_image, 'render', wraps=og_image.render) as render:
        response = self.client.get(image)
      self.assertEqual(response.status_code, 200, image)
      self.assertTrue(response.data.startswith(b'\x89PNG'), image)
      # The scene is the club's own, never the tennis court.
      self.assertEqual(render.call_args.kwargs['theme'], page.split('/')[2], page)
    # Chess keeps its podium, on the board.
    self.make_chess_members()
    with mock.patch.object(og_image, 'podium_card', wraps=og_image.podium_card) as card:
      self.client.get('/og/chess.png')
    self.assertEqual(card.call_args.kwargs['theme'], 'chess')

  def test_a_page_of_a_club_shares_the_scene_of_the_club(self):
    from unittest import mock

    import og_image

    def shared(page):
      html = self.client.get(page).get_data(as_text=True)
      return re.search(r'<meta property="og:image" content="([^"]*)"', html).group(1)

    for page, name, club in [
      ('/rules/', 'rules', 'tennis'),
      ('/slams/', 'slam-list', 'tennis'),
      ('/race/', 'race-page', 'tennis'),
      # The link of a poker night, for whoever isn't signed in.
      ('/signin/?next=/poker/123/', 'poker-night-page', 'poker'),
      ('/signin/', 'default', None),
    ]:
      response = self.client.get(page)
      if response.status_code == 302:
        page = response.headers['Location']
      self.assertIn('/og/page/%s.png?v=' % name, shared(page), page)
      with mock.patch.object(og_image, 'render', wraps=og_image.render) as render:
        self.assertEqual(self.client.get('/og/page/%s.png' % name).status_code, 200)
      self.assertEqual(render.call_args.kwargs['theme'], club, page)
    # The Clubs page has a piece of every scene, tennis first.
    with mock.patch.object(og_image, 'render', wraps=og_image.render) as render:
      self.client.get('/og/page/clubs-page.png')
    self.assertEqual(render.call_args.kwargs['tiles'][0], 'tennis')
    self.assertEqual(len(render.call_args.kwargs['tiles']), 7)

  def test_the_homepage_shares_all_the_clubs(self):
    from unittest import mock

    import og_image

    html = self.client.get('/').get_data(as_text=True)
    self.assertIn('/og/page/default.png?v=', html)
    title = re.search(r'<meta property="og:title" content="([^"]*)"', html).group(1)
    self.assertIn('πόκερ', title)
    # The old address of the picture is still in the chats.
    for url in ('/og/page/default.png', '/og/home.png'):
      with mock.patch.object(og_image, 'render', wraps=og_image.render) as render:
        self.assertEqual(self.client.get(url).status_code, 200)
      self.assertIsNone(render.call_args.kwargs['theme'], url)
      self.assertEqual(len(render.call_args.kwargs['around']), 7, url)

  def test_the_link_of_the_vote_shares_the_faces_of_the_founders(self):
    from unittest import mock

    import og_image

    # Without founders there is nobody to show.
    self.assertEqual(self.client.get('/og/vote.png').status_code, 200)
    self.alice.founder = True
    self.alice.put()
    page = self.client.get('/summits/vote/').headers['Location']
    html = self.client.get(page).get_data(as_text=True)
    self.assertIn('/og/vote.png?v=', html)
    with mock.patch.object(og_image, 'render', wraps=og_image.render) as render:
      self.assertEqual(self.client.get('/og/vote.png').status_code, 200)
    self.assertEqual([face['name'] for face in render.call_args.kwargs['faces']], ['Alice'])
    # Only the vote. The link of a summit doesn't say what it is.
    self.model.Summit(id='a-name', name='A name', year=2021).put()
    for link in ('/summits/', '/summits/a-name/'):
      html = self.client.get(self.client.get(link).location).get_data(as_text=True)
      self.assertIn('/og/peaks.jpg?v=', html)
      self.assertNotIn('A name', html)
    self.assertEqual(self.client.get('/og/peaks.jpg').mimetype, 'image/jpeg')

  def test_warcraft_share_image_counts_the_races(self):
    from unittest import mock

    import og_image

    for name, race in (('Dora', 'orc'), ('Eve', 'orc'), ('Fay', 'human'), ('Gus', '')):
      self.model.User(
        name=name,
        nickname=name,
        username=name.lower(),
        active=True,
        clubs=['warcraft3'],
        race=race,
      ).put()
    with mock.patch.object(og_image, 'render', wraps=og_image.render) as render:
      self.client.get('/og/warcraft3.png')
    self.assertEqual(render.call_args.kwargs['stats'], [('Human', '1'), ('Orc', '2')])
    # A new race on a card is a new picture for the chat apps.
    before = re.search(
      r'/og/warcraft3.png\?v=([^"]+)', self.client.get('/clubs/warcraft3/').get_data(as_text=True)
    ).group(1)
    gus = self.model.User.get_by('username', 'gus')
    gus.race = 'undead'
    gus.put()
    after = re.search(
      r'/og/warcraft3.png\?v=([^"]+)', self.client.get('/clubs/warcraft3/').get_data(as_text=True)
    ).group(1)
    self.assertNotEqual(before, after)

  def test_poker_share_image_keeps_quiet_until_the_first_night(self):
    from unittest import mock

    import og_image

    self.model.User(
      name='Dora', nickname='Dora', username='dora', active=True, clubs=['poker']
    ).put()
    with mock.patch.object(og_image, 'render', wraps=og_image.render) as render:
      self.client.get('/og/poker.png')
    # Nobody has played: no numbers, and nothing about who is in.
    self.assertIsNone(render.call_args.kwargs['stats'])
    self.assertIn('Έρχεται σύντομα', render.call_args.kwargs['subtitle'])

  def test_member_share_image_takes_the_look_of_their_first_club(self):
    from unittest import mock

    import og_image

    self.submit(self.alice, self.alice, self.bob, 2, 1)
    self.run_tasks()
    self.alice.clubs = ['tennis', 'poker', 'chess']
    self.alice.put()
    for name, keys, race in (
      ('Dora', ['chess', 'poker', 'warcraft3'], 'orc'),
      ('Eve', ['padel', 'agents'], ''),
      ('Fay', ['padel'], ''),
    ):
      self.model.User(
        name=name, nickname=name, username=name.lower(), active=True, clubs=keys, race=race
      ).put()

    def card(username):
      with mock.patch.object(og_image, 'player_card', wraps=og_image.player_card) as drawn:
        response = self.client.get('/og/player/%s.png' % username)
      self.assertEqual(response.status_code, 200, username)
      return drawn.call_args.kwargs

    # A tennis player keeps the tennis card, with their other clubs as icons.
    alice = card('alice')
    self.assertIsNone(alice['theme'])
    self.assertEqual(alice['icons'], ['poker', 'chess'])
    self.assertEqual(alice['kicker'], 'Παίκτης')
    self.assertTrue(alice['form'])
    # Anyone else: the first of their clubs in club order, icons for the rest.
    dora = card('dora')
    self.assertEqual(dora['theme'], 'poker')
    self.assertEqual(dora['kicker'], 'Πόκερ')
    self.assertEqual(dora['icons'], ['chess', 'warcraft'])
    self.assertIn(('Φυλή', 'Orc'), dora['stats'])
    eve = card('eve')
    self.assertEqual((eve['theme'], eve['icons']), ('agents', ['padel']))
    # A club with no scene of its own stays on the court, with all its icons.
    fay = card('fay')
    self.assertEqual((fay['theme'], fay['kicker'], fay['icons']), (None, 'Μέλος', ['padel']))
    # Joining a club is a new picture for the chat apps.
    before = re.search(
      r'/og/player/fay.png\?v=([^"]+)', self.client.get('/fay/').get_data(as_text=True)
    ).group(1)
    fay_db = self.model.User.get_by('username', 'fay')
    fay_db.clubs = ['padel', 'cycling']
    fay_db.put()
    after = re.search(
      r'/og/player/fay.png\?v=([^"]+)', self.client.get('/fay/').get_data(as_text=True)
    ).group(1)
    self.assertNotEqual(before, after)
    self.assertEqual(card('fay')['theme'], 'cycling')

  def test_every_club_icon_has_a_share_png(self):
    import clubs
    import og_image

    for _key, icon, _name in clubs.CLUBS:
      self.assertIsNotNone(og_image.club_icon(icon, 80), icon)
    self.assertIsNotNone(og_image.club_icon('everything', 80))

  def test_year_in_review(self):
    from unittest import mock

    import slam_store

    self.submit(self.alice, self.alice, self.bob, 2, 1)
    self.submit(self.bob, self.bob, self.carol, 2, 0)
    self.run_tasks()
    year = date.today().year
    self.login(self.alice)
    # "Your year" jumps to your card, and from Christmas Day opens your own year.
    with mock.patch.object(slam_store, 'today', return_value=date(year, 12, 25)):
      html = self.client.get('/%d/' % year).get_data(as_text=True)
    self.assertIn('yr-btn-me" href="/%d/mine/"' % year, html)
    with mock.patch.object(slam_store, 'today', return_value=date(year, 12, 24)):
      html = self.client.get('/%d/' % year).get_data(as_text=True)
    self.assertIn('Ανασκόπηση %d' % year, html)
    self.assertIn('id="p-alice"', html)
    self.assertIn('href="#p-alice"', html)
    self.assertIn('/og/review/%d.png' % year, html)
    self.assertIn('/%d/' % year, self.client.get('/history/').get_data(as_text=True))
    response = self.client.get('/og/review/%d.png' % year)
    self.assertEqual(response.status_code, 200)
    self.assertTrue(response.data.startswith(b'\x89PNG'))
    self.assertEqual(self.client.get('/%d/' % (year - 30)).status_code, 404)
    self.assertEqual(self.client.get('/og/review/%d.png' % (year - 30)).status_code, 404)
    self.client.set_cookie('lang', 'en')
    self.assertIn('Awards of the year', self.client.get('/%d/' % year).get_data(as_text=True))

  def test_share_titles_descriptions_and_photo_cards(self):
    self.submit(self.alice, self.alice, self.bob, 2, 1)
    self.run_tasks()
    match_db = self.model.Match.query().get()

    def meta(html, prop):
      found = re.search(r'<meta (?:property|name)="%s" content="([^"]*)"' % re.escape(prop), html)
      return found.group(1) if found else None

    html = self.client.get('/alice/').get_data(as_text=True)
    self.assertIn('#1', meta(html, 'og:title'))
    self.assertIn('Elo', meta(html, 'og:description'))
    self.assertEqual(meta(html, 'og:type'), 'profile')
    self.assertEqual(meta(html, 'profile:username'), 'alice')

    html = self.client.get('/alice/bob/').get_data(as_text=True)
    self.assertIn('2-1', meta(html, 'og:title'))
    self.assertIn('%', meta(html, 'og:description'))

    html = self.client.get('/match/%d/' % match_db.key.id()).get_data(as_text=True)
    self.assertIn('2-1', meta(html, 'og:title'))
    self.assertNotIn('hard', meta(html, 'og:title'))

    html = self.client.get('/').get_data(as_text=True)
    self.assertEqual(meta(html, 'og:locale'), 'el_GR')
    self.assertTrue(meta(html, 'og:image:alt'))

    # A new photo changes the share image URL, so chat apps fetch the new card.
    before = re.search(
      r'/og/player/alice.png\?v=[^"]+', self.client.get('/alice/').get_data(as_text=True)
    ).group(0)
    self.login(self.alice)
    self.client.post(
      '/profile/photo/',
      data={'photo': (self._image(), 'me.jpg')},
      content_type='multipart/form-data',
    )
    after = re.search(
      r'/og/player/alice.png\?v=[^"]+', self.client.get('/alice/').get_data(as_text=True)
    ).group(0)
    self.assertNotEqual(before, after)
    for url in [
      '/og/player/alice.png',
      '/og/h2h/alice/bob.png',
      '/og/h2h/alice/carol.png',
      '/og/match/%d.png' % match_db.key.id(),
    ]:
      response = self.client.get(url)
      self.assertEqual(response.status_code, 200, url)
      self.assertTrue(response.data.startswith(b'\x89PNG'), url)

  def test_share_images_show_the_avatar_of_the_site(self):
    import io
    from PIL import Image

    def corner(url):
      image = Image.open(io.BytesIO(self.client.get(url).data)).convert('RGB')
      return image.getpixel((130, 250))  # inside the photo, clear of initials

    def address():
      page = self.client.get('/alice/').get_data(as_text=True)
      return re.search(r'/og/player/alice.png\?v=[^"]+', page).group(0)

    red = io.BytesIO()
    Image.new('RGB', (60, 60), (250, 0, 0)).save(red, 'JPEG')
    card = '/og/player/alice.png'

    # Unreachable: initials, and not asked for again on the next request.
    plain = corner(card)
    self.assertEqual(corner(card), plain)
    self.assertEqual(self.fetch.call_count, 1)
    self.assertIn('gravatar.com', self.fetch.call_args.args[0])

    # Google's picture: a new address for the card, and the picture on it.
    before = address()
    self.fetch.return_value = red.getvalue()
    self.alice.google_photo = 'https://lh3.googleusercontent.com/a/x=s96-c'
    self.alice.put()
    self.assertNotEqual(address(), before)
    self.assertNotEqual(corner(card), plain)
    self.assertGreater(corner(card)[0], 200)
    self.assertEqual(self.fetch.call_count, 2)
    self.assertIn('=s512-c', self.fetch.call_args.args[0])

    # An upload comes first and nothing is fetched for it.
    self.login(self.alice)
    self.client.post(
      '/profile/photo/',
      data={'photo': (self._image(), 'me.jpg')},
      content_type='multipart/form-data',
    )
    self.assertLess(corner(card)[0], 240)
    self.assertEqual(self.fetch.call_count, 2)

  def test_avatar_fetch_survives_a_bad_answer(self):
    from unittest import mock
    import avatars
    import requests

    real = self.real_fetch
    for answer in (
      mock.Mock(status_code=404, content=b''),
      mock.Mock(status_code=200, content=b'<html>'),
    ):
      with mock.patch.object(avatars.requests, 'get', return_value=answer):
        self.assertEqual(real('https://gravatar.com/avatar/x'), b'')
    with mock.patch.object(avatars.requests, 'get', side_effect=requests.Timeout):
      self.assertEqual(real('https://gravatar.com/avatar/x'), b'')

  def test_no_number_for_a_player_off_the_ranking(self):
    self.alice.elo = 1388
    self.alice.rank = self.config.MAX_PLAYERS + 2  # task.calculate_rank: inactive
    self.alice.sets_won, self.alice.sets_lost = 10, 56
    self.alice.put()
    page = self.client.get('/alice/').get_data(as_text=True)
    self.assertNotIn('1002', page)
    self.assertIn('Elo 1.388, σετ 10-56', page)
    import og_image
    from unittest import mock

    with mock.patch.object(og_image, 'player_card', return_value=b'') as card:
      self.client.get('/og/player/alice.png')
    self.assertIsNone(card.call_args.kwargs['rank'])
    self.alice.rank = 3
    self.alice.put()
    self.assertIn('Alice · #3', self.client.get('/alice/').get_data(as_text=True))
    with mock.patch.object(og_image, 'player_card', return_value=b'') as card:
      self.client.get('/og/player/alice.png')
    self.assertEqual(card.call_args.kwargs['rank'], 3)

  def test_whats_new(self):
    from datetime import date
    import importlib

    whats_new = importlib.import_module('control.whats_new')
    self.submit(self.alice, self.alice, self.bob, 2, 1)
    page = self.client.get('/whats-new/').get_data(as_text=True)
    self.assertIn('/match/', page)
    self.assertIn('href="/history/#founders"', page)
    self.assertLess(
      page.index('href="/old/"'), page.index('class="wn-review"')
    )  # old site comes first
    self.assertIn(
      'class="wn-review" href="/%d/"' % date.today().year, page
    )  # links the Year in review
    cards = page[page.index('<div class="wn-list">') :]
    # One list, no titles, by subject: tournaments, tennis, general, then the crew and its clubs.
    order = [
      cards.index(mark)
      for mark in (
        '<h2>Slam</h2>',
        '<h2>Race</h2>',
        '<h2>Poures Finals</h2>',
        'href="/rules/#elo"',
        'href="/bets/"',
        'href="/profile/"',
        'href="/birthdays/"',
        'href="/clubs/poker/"',
        'href="/clubs/chess/"',
        'href="/clubs/marathon/"',
      )
    ]
    self.assertEqual(order, sorted(order))
    self.assertIn('Δες ποιοι προκρίνονται', cards)
    # Every card has a link and is clickable all over.
    self.assertEqual(cards.count('wn-linked'), cards.count('class="wn-try"'))
    self.assertEqual(cards.count('wn-linked'), cards.count('<article'))
    self.assertNotIn('href="/courts/"', cards)
    self.assertTrue(whats_new.show_whats_new(date(2026, 12, 31)))
    self.assertFalse(whats_new.show_whats_new(date(2027, 1, 1)))
    original = whats_new.show_whats_new
    try:
      self.app.jinja_env.globals['show_whats_new'] = lambda: True
      self.assertIn('whats-new-chip', self.client.get('/').get_data(as_text=True))
      self.app.jinja_env.globals['show_whats_new'] = lambda: False
      self.assertNotIn('whats-new-chip', self.client.get('/').get_data(as_text=True))
    finally:
      self.app.jinja_env.globals['show_whats_new'] = original
    self.client.get('/lang/en/')
    page = self.client.get('/whats-new/').get_data(as_text=True)
    self.assertIn('A page for every match', page)
    self.assertIn('Slams, photos, match pages', page)  # the description names them too
    self.assertIn('Sign up, watch the draw live', page)
    self.assertIn('The best of the Race, 4 or 8 of them, play from December 1', page)
    self.assertIn(
      'Every set you win during the year earns points, and every Slam a bonus. Your Elo is not affected.',
      page,
    )

  def test_only_admins_share_the_page_from_the_bottom_bar(self):
    self.assertNotIn('data-share-page', self.client.get('/').get_data(as_text=True))
    self.login(self.alice)
    self.assertNotIn('data-share-page', self.client.get('/').get_data(as_text=True))
    self.login(self.admin)
    for path in ('/', '/clubs/', '/admin/'):
      self.assertIn('data-share-page', self.client.get(path).get_data(as_text=True))

  def test_page_qr_code_is_for_admins(self):
    url = '/admin/page-qr.svg?page=/clubs/poker/'
    self.assertEqual(self.client.get(url).status_code, 302)
    self.login(self.alice)
    self.assertEqual(self.client.get(url).status_code, 403)
    self.assertNotIn('id="page-qr"', self.client.get('/').get_data(as_text=True))
    self.login(self.admin)
    response = self.client.get(url)
    self.assertEqual(response.headers['Content-Type'], 'image/svg+xml')
    # Our own pages only, and short enough to scan.
    for page in ('', 'https://evil.example/', '/' + 'a' * 600):
      response = self.client.get('/admin/page-qr.svg', query_string={'page': page})
      self.assertEqual(response.status_code, 404, page)

  def test_page_qr_screen_wears_the_club_of_the_page(self):
    self.login(self.admin)
    for path, world in (
      ('/', ''),
      ('/clubs/', ''),
      ('/clubs/poker/', 'poker'),
      ('/clubs/agents/', 'agents'),
      ('/rules/', 'tennis'),
      ('/rules/poker/', 'poker'),
      ('/magnus/', 'chess'),
      ('/%s/' % self.alice.username, self.alice.club_tags_keys()[0]),
    ):
      page = self.client.get(path).get_data(as_text=True)
      self.assertIn('id="page-qr" data-world="%s"' % world, page, path)

  def test_new_sign_ups_badge(self):
    now = datetime.utcnow()
    old = now - timedelta(days=30)

    def badge():
      page = self.client.get('/').get_data(as_text=True)
      found = re.search(r'class="sign-ups-badge".*?</span> (\d+)</a>', page)
      return int(found.group(1)) if found else None

    def member(name, **props):
      self.model.User(name=name, nickname=name, username=name, **props).put()

    for user_db in self.model.User.query():
      user_db.created = old
      user_db.put()
    self.login(self.admin)
    self.assertIsNone(badge())  # nobody new, no badge

    member('signed-up', auth_ids=['google_901'])
    member('added-only')  # by the admin, never came in
    member('gone', auth_ids=['google_902'], active=False)
    member('regular', auth_ids=['google_903'], created=old)
    member('added-then-in', auth_ids=['google_904'], created=old, connected=now)
    self.assertEqual(badge(), 2)
    page = self.client.get('/admin/user/?view=new&order=-created').get_data(as_text=True)
    self.assertIn('data-total="2"', page)
    self.assertIn('@signed-up', page)
    self.assertIn('@added-then-in', page)

    # Only the admins see it.
    self.login(self.bob)
    self.assertIsNone(badge())
    self.client.get('/signout/')
    self.assertIsNone(badge())

  def test_legends(self):
    import legends

    self.assertEqual(legends.SLAM_TITLES, {'rafa': 22, 'roger': 20, 'nole': 24})
    won = [final[3] for final in legends.FEDAL_FINALS]
    self.assertEqual((won.count('Rafa'), won.count('Roger')), (6, 3))
    for side in (0, 1):
      total = sum(surface[2 + side] for surface in legends.FEDAL_SURFACES)
      self.assertEqual(total, legends.FEDAL_SCORE[side])
    names = {
      'rafa': ('nadal', 'rafa', 'ναδάλ'),
      'roger': ('federer', 'roger', 'φέντερερ'),
      'nole': ('djokovic', 'nole', 'τζόκοβιτς'),
      'magnus': ('carlsen', 'magnus', 'κάρλσεν'),
      'kasparov': ('kasparov', 'garry', 'κασπάροφ'),
      'gus': ('hansen', 'negreanu', 'χάνσεν'),
    }
    for lang in ('el', 'en'):
      self.client.get('/lang/%s/' % lang)
      for key, one in legends.ALL.items():
        response = self.client.get('/%s/' % key)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['X-Robots-Tag'], 'noindex, nofollow')
        page = response.get_data(as_text=True)
        self.assertIn('content="noindex, nofollow"', page)
        self.assertIn('/og/legend/%s.jpg' % key, page)
        self.assertTrue(one.photos)
        for photo in one.photos:  # their licences ask for it
          self.assertIn(photo.author, page)
          self.assertIn(legends.LICENCES[photo.licence], page)
          path = os.path.join(os.path.dirname(legends.__file__), 'static/img/legends', photo.file)
          self.assertTrue(os.path.exists(path), path)
        # A player's page is his own story (Lipis).
        for other in names:
          both = {key, other} == {'magnus', 'kasparov'}  # these two may (Lipis)
          if key != 'fedal' and other != key and not both:
            for name in names[other]:
              self.assertNotIn(name, page.lower(), '%s on /%s/' % (name, key))
        main = page[page.index('class="row legend') : page.index('class="footer"')]
        if lang == 'en':
          self.assertNotRegex(main, '[α-ωά-ώ]')  # all of it has its English
    self.assertIn('undisputed GOAT', self.client.get('/nole/').get_data(as_text=True))
    self.assertIn('undisputed GOAT', self.client.get('/magnus/').get_data(as_text=True))
    self.assertTrue(self.client.get('/carlsen/').headers['Location'].endswith('/magnus/'))
    self.assertTrue(self.client.get('/garry/').headers['Location'].endswith('/kasparov/'))
    self.assertTrue(self.client.get('/novak/').headers['Location'].endswith('/nole/'))
    self.assertTrue(self.client.get('/hansen/').headers['Location'].endswith('/gus/'))
    for key in legends.ALL:
      self.assert_old_picture('/og/legend/%s' % key)

  def assert_old_picture(self, address):
    """It is a photo now, and the links that are already in a chat find it too."""
    shown = self.client.get(address + '.jpg')
    self.assertEqual(shown.mimetype, 'image/jpeg')
    self.assertEqual(self.client.get(address + '.png').data, shown.data)

  def test_legend_games(self):
    import legends

    self.assertEqual(legends.titles(legends.MAGNUS), 21)
    page = self.client.get('/magnus/').get_data(as_text=True)
    self.assertEqual(page.count('"legend-medal"'), legends.medals(legends.MAGNUS))
    self.assertNotIn('legend-medal', self.client.get('/kasparov/').get_data(as_text=True))
    ends = {}
    for legend in legends.CHESS:
      self.assertEqual(len(legend.games), 2)
      page = self.client.get('/%s/' % legend.key).get_data(as_text=True)
      boards = 3 + bool(legend.trolling)  # with the one of the crossover
      self.assertEqual(page.count('data-replay data-at'), boards)
      self.assertIn('href="/clubs/chess/"', page)
      # What the two did together, with the way to the other and his photo.
      other = legends.KASPAROV if legend is legends.MAGNUS else legends.MAGNUS
      self.assertIn('href="/%s/"' % other.key, page)
      self.assertNotIn('href="/%s/"' % legend.key, page)
      self.assertIn(other.photos[1].author, page)
      king = 'K' if legend is legends.MAGNUS else 'k'
      start = legends.replay(legends.crossover(legend))[0]['board']
      self.assertGreaterEqual(start.index(king), 56)
      for game in legend.games:
        self.assertIn(legend.name, (game.white, game.black))
        positions = legends.replay(game)  # refuses a move that isn't legal
        self.assertEqual(sum(bool(one['text']) for one in positions), len(game.said))
        self.assertTrue(positions[legends.shown(game)]['text'])
        # It opens with moves still to come: Play goes on from there.
        self.assertLess(legends.shown(game), len(positions) - 1)
        self.assertEqual(sum(one['good'] for one in positions), len(game.brilliant))
        # Stockfish looked at all of them (bin/legend_evals.py), and he won.
        self.assertEqual(len(legends.evals()[game.key]), len(positions))
        share = positions[-1]['white']
        self.assertGreater(share if game.side == 'w' else 100 - share, 80)
        ends[game.name] = positions[-1]
        # His own king starts at the bottom.
        king = 'K' if game.side == 'w' else 'k'
        self.assertGreaterEqual(positions[0]['board'].index(king), 56)
    end = legends.replay(legends.CROSSOVER.revenge)[-1]
    self.assertEqual(end['move'], '32. Re3')
    self.assertIsNotNone(end['fell'])
    self.assertGreater(end['white'], 70)
    for game in (legends.CROSSOVER.game, legends.MAGNUS.trolling.game):
      positions = legends.replay(game)
      self.assertEqual(len(legends.evals()[game.key]), len(positions))
      self.assertEqual(sum(bool(one['text']) for one in positions), len(game.said))
      self.assertIsNone(positions[-1]['fell'])  # nobody lost
      self.assertTrue(35 < positions[-1]['white'] < 65)
    self.assertEqual(ends['Το δώρο γενεθλίων']['move'], '50. Qh6+')
    self.assertEqual(ends['Στα 13 του']['move'], '29. Qd7#')
    self.assertEqual(ends['Η αθάνατη']['move'], '44. Qa7')
    self.assertEqual(ends['Το χταπόδι']['move'], '40... Re1+')

  def test_gus_hand(self):
    import legends

    hand = legends.GUS.hand
    cards = [*hand.his[1], *hand.other[1], *hand.board]
    self.assertEqual(len(set(cards)), 9)  # nobody deals the same card twice
    self.assertEqual([street[1] for street in hand.streets], [0, 3, 4, 5])
    pots = [street[2] for street in hand.streets]
    self.assertEqual(pots, sorted(pots))
    self.assertLess(hand.shown, len(hand.streets) - 1)  # the best is still to come
    page = self.client.get('/gus/').get_data(as_text=True)
    self.assertEqual(page.count('is-down'), 2)
    self.assertIn('href="/clubs/poker/"', page)
    self.assertNotIn('data-hand', self.client.get('/kasparov/').get_data(as_text=True))

  def test_gus_with_one_of_us(self):
    from PIL import Image

    exif = Image.Exif()
    exif[0x010E] = 'Some bar <b>'
    exif.get_ifd(0x8769)[0x9003] = '2001:02:03 12:00:00'
    raw = self.jpeg((60, 40), exif=exif)
    google = GooglePhotos(self)
    google.created = '2001-02-03T10:00:00Z'

    def page():
      return self.client.get('/gus/').get_data(as_text=True)

    # Only an admin sees the button and may add it.
    for user_db in (None, self.alice):
      if user_db:
        self.login(user_db)
      self.assertNotIn('value="gus"', page())
      self.assertEqual(google.ask('gus').status_code, 404 if user_db else 302)
      self.assertEqual(self.client.post('/gus/').status_code, 405)
    self.login(self.admin)
    self.assertIn('value="gus"', page())
    self.assertNotIn('legend-ours', page())
    google.pick('gus', {'one': b'not a photo'})
    self.assertIn('Δεν έγινε. Δοκίμασε ξανά.', page())
    self.assertEqual(self.model.LegendPhoto.query().count(), 0)
    google.pick('gus', {'one': raw})
    # Everyone who opens the page sees it, with what the photo says about itself.
    self.client.get('/signout/')
    self.assertIn('legend-ours', page())
    self.assertIn('Some bar &lt;b&gt;', page())
    self.assertIn('2001', page())
    self.assertNotIn('legend-ours', self.client.get('/rafa/').get_data(as_text=True))
    url = re.search(r'/gus/\w+\.jpg', page())[0]
    image = self.client.get(url)
    self.assertEqual((image.status_code, image.mimetype), (200, 'image/jpeg'))
    self.assertNotIn(b'Some bar', image.data)
    # A new one takes its place.
    self.login(self.admin)
    google.pick('gus', {'one': raw})
    self.assertEqual(self.model.LegendPhoto.query().count(), 1)
    self.assertEqual(self.client.get(url).status_code, 404)

  def test_big3_our_two_of_the_year(self):
    from unittest import mock
    import slam_store

    with mock.patch.object(slam_store, 'today', return_value=date(2024, 6, 1)):
      page = self.client.get('/big3/').get_data(as_text=True)
      self.assertIn('Η σειρά σας', page)
      self.assertNotIn('b3-ours', page)
      # Last year's sets don't count, and the order of the match doesn't matter.
      self.submit(self.alice, self.alice, self.bob, 3, 0, day=date(2023, 3, 1))
      self.submit(self.alice, self.alice, self.bob, 3, 1, day=date(2024, 3, 1))
      self.submit(self.bob, self.bob, self.alice, 2, 1, day=date(2024, 3, 2))
      self.submit(self.bob, self.bob, self.carol, 1, 0, day=date(2024, 3, 3))
      two = [entry['player'].id() for entry in slam_store.race(2024)][:2]
      self.assertEqual(set(two), {self.alice.key.id(), self.bob.key.id()})
      page = self.client.get('/big3/').get_data(as_text=True)
      self.assertIn('Big\u00a02 του 2024', page)
      self.assertIn('<b>4–3</b>', page)
      # Whoever is ahead comes first.
      self.submit(self.bob, self.bob, self.alice, 2, 0, day=date(2024, 3, 4))
      self.assertIn('<b>5–4</b>', self.client.get('/big3/').get_data(as_text=True))

  def test_crossover(self):
    for lang in ('el', 'en'):
      self.client.get('/lang/%s/' % lang)
      response = self.client.get('/crossover/')
      self.assertEqual(response.headers['X-Robots-Tag'], 'noindex, nofollow')
      page = response.get_data(as_text=True)
      self.assertIn('content="noindex, nofollow"', page)
      self.assertEqual(page.count('data-replay data-at'), 2)
      main = page[page.index('class="row legend') : page.index('class="footer"')]
      self.assertNotIn('href="/', main)  # no way out either
      if lang == 'en':
        self.assertNotRegex(main, '[α-ωά-ώ]')
    self.assert_old_picture('/og/legend/crossover')
    for path in ('/magnus/', '/kasparov/', '/tour/'):
      self.assertNotIn('href="/crossover/', self.client.get(path).get_data(as_text=True))

  def hidden_links(self, path='/admin/hidden/'):
    """The hidden pages in the list, or on the Admin home, of whoever is signed in."""
    page = self.client.get(path).get_data(as_text=True)
    if path == '/admin/hidden/':
      return re.findall(r'class="hidden-page">\s*<a href="([^"]+)"', page)
    card = page[page.index('id="hidden"') :]
    return re.findall(r'class="admin-cloud-link" href="([^"]+)"', card[: card.index('</section>')])

  def test_admin_hidden_pages(self):
    import legends
    import my_runs

    self.make_user(my_runs.OWNER, admin=True)
    self.login(self.alice)
    self.assertNotEqual(self.client.get('/admin/hidden/').status_code, 200)
    self.login(self.admin)
    page = self.client.get('/admin/hidden/').get_data(as_text=True)
    for key in (*legends.ALL, 'crossover', 'big3'):
      self.assertIn('href="/%s/"' % key, page)
      self.assertIn('/og/legend/%s.jpg' % key, page)
    self.assertIn('href="/42195/"', page)
    self.assertIn('/og/42195.png', page)
    for path in ('/418/', '/potato/', '/privacy/', '/summits/'):
      self.assertIn('href="%s"' % path, page)
    self.assertIn('Also from the easter egg word big3<', page)
    # All of them are one tap away from the admin home too, but not in the menu.
    self.assertEqual(self.hidden_links('/admin/'), [*self.hidden_links(), '/admin/hidden/#years'])
    self.assertNotIn('/admin/hidden/', self.client.get('/admin/user/').get_data(as_text=True))

  def test_everybodys_year_is_in_the_hidden_pages(self):
    self.submit(self.alice, self.alice, self.bob, 2, 1, day=date(2025, 5, 4))
    self.login(self.admin)
    for today, year in (
      (date(2025, 12, 1), 2025),
      (date(2026, 1, 7), 2025),
      (date(2026, 7, 1), 2025),
    ):
      with self.on_day(today):
        page = self.client.get('/admin/hidden/').get_data(as_text=True)
        years = page[page.index('id="years"') :]
        for name in ('alice', 'bob'):
          self.assertEqual(years.count('href="/%d/%s/?from=hidden"' % (year, name)), 1, today)
        self.assertNotIn('/%d/admin/' % year, years)  # didn't play
        # And back to the list.
        slides = self.client.get('/%d/bob/?from=hidden' % year).get_data(as_text=True)
        self.assertIn('href="/admin/hidden/" data-tour-close', slides)
        self.login(self.alice)
        slides = self.client.get('/%d/bob/?from=hidden' % year).get_data(as_text=True)
        self.assertNotIn('/admin/hidden/', slides)
        self.login(self.admin)

  def private_pages(self):
    """Everything that only some of us may open, made up: (who may open all of it, the
    addresses that not even the other admins hear of)."""
    import secret_pages

    maker = self.start_family()
    maker.founder = True
    maker.put()
    people = {name: self.make_user(name) for name in filter(None, secret_pages.PAGES.values())}
    for user_db in people.values():
      self.submit(maker, maker, user_db, 2, 1)
    self.login(maker)
    self.put_band(self.band_file(2))
    self.new_year_night(maker)
    self.model.Summit(id='race', name='Race', year=2021, apart=True, user_keys=[maker.key]).put()
    personal = [self.at(key) for key in secret_pages.PAGES]
    return maker, ['/family/', '/summits/vote/', '/poker/2026/', *personal]

  def test_hidden_pages_only_for_whoever_may_open_them(self):
    maker, private = self.private_pages()
    shared = [self.at('band') + 'bus/', '/summits/', '/summits/race/', '/42195/', '/potato/']
    for path in ('/admin/', '/admin/hidden/'):
      self.login(maker)
      links = self.hidden_links(path)
      for url in (*private, *shared):
        self.assertEqual(links.count(url), 1, (path, url))
      # Nothing tells another admin that there is more.
      self.login(self.admin)
      links = self.hidden_links(path)
      for url in shared:
        self.assertEqual(links.count(url), 1, (path, url))
      page = self.client.get(path).get_data(as_text=True)
      for url in private:
        self.assertNotIn('"%s"' % url, page, (path, url))
      for word in (
        'family',
        'vote',
        'the band',
        'New Year',
        'Πρωτοχρονιάτικη',
        'bi-lock-fill" role',
      ):
        self.assertNotIn(word, page, (path, word))
    # A founder votes, and whoever a page is about knows of it.
    self.admin.founder = True
    self.admin.put()
    self.assertIn('/summits/vote/', self.hidden_links('/admin/'))

  def hidden_pictures(self):
    """{the address of a page: the one of its picture} in the list of whoever is signed in."""
    page = self.client.get('/admin/hidden/').get_data(as_text=True)
    found = re.findall(r'class="hidden-page">\s*<a href="([^"]+)">\s*(?:<img src="([^"]+)")?', page)
    self.assertEqual([url for url, _ in found], self.hidden_links())
    return dict(found)

  def test_every_hidden_page_has_a_picture(self):
    """The same one in the list and in the tags of its link, as big as a chat wants it and
    light enough to be shown."""
    import io

    import eggs
    from PIL import Image

    maker, _private = self.private_pages()
    self.put_runs(self.a_run(1, '2026-06-01', 5000))
    self.put_duo(json.dumps(self.duo_file()).encode())
    self.put_rafters(json.dumps(self.rafters_file()).encode())
    self.make_slam(self.slam_players(4), demo=True, name='Demo Open')
    self.new_night(maker, demo='y')
    self.login(maker)
    pictures = self.hidden_pictures()
    self.assertEqual(len([url for url in pictures if '/demo-' in url]), 2)
    self.assertEqual([url for url, picture in pictures.items() if not picture], [])
    for url, picture in pictures.items():
      with self.subTest(url):
        response = self.client.get(picture, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        image = Image.open(io.BytesIO(response.data))
        self.assertEqual(response.mimetype, 'image/%s' % image.format.lower())
        self.assertLess(len(response.data), 600 * 1024)
        if 'share-' not in picture:  # that one came in the file of the page
          self.assertEqual(image.size, (1200, 630))
        page = self.client.get(url).get_data(as_text=True)
        shown = re.search('og:image" content="http://localhost([^"?]+)', page)[1]
        self.assertEqual(shown, picture.partition('?')[0])

    # Whoever can't open a page has no picture of it, and who can does. Those under /og/
    # are for everybody: they say nothing.
    seeker = self.make_user('seeker')
    seeker.eggs = {egg: '2026-01-01' for egg in list(eggs.EGGS)[: eggs.OPENS_AT]}
    seeker.put()
    pictures = {url: one for url, one in pictures.items() if not one.startswith('/og/')}
    self.assertGreater(len(pictures), 8)
    opened = set()
    for user_db in (self.admin, seeker, None):
      self.client.get('/signout/')
      if user_db:
        self.login(user_db)
      for url, picture in pictures.items():
        opens = self.client.get(url).status_code == 200
        sees = self.client.get(picture, follow_redirects=True).mimetype.startswith('image/')
        self.assertEqual(opens, sees, (user_db and user_db.username, url))
        if opens:
          opened.add((user_db.username, url))
    bus = self.at('band') + 'bus/'
    self.assertEqual(
      opened,
      {
        *(('admin', url) for url in (bus, '/summits/', '/summits/race/', '/potato/')),
        ('seeker', '/potato/'),
      },
    )

  def test_hidden_pages_say_who_gets_in(self):
    import road

    maker, _private = self.private_pages()
    rider = self.model.User.get_by('username', road.RIDER)
    rider.admin = True
    rider.put()

    def about_road(user_db):
      self.login(user_db)
      page = self.client.get('/admin/hidden/').get_data(as_text=True)
      card = page.split('class="hidden-page"')
      return next((one for one in card if 'href="%s"' % self.at('road') in one), '')

    names = maker.nickname, rider.nickname
    who = 'Only {1}, you and whoever was sent a link, until {1} makes it public<'.format(*names)
    self.assertIn(who, about_road(maker))
    who = 'Only {}, you and whoever was sent a link, until you make it public<'.format(*names)
    self.assertIn(who, about_road(rider))
    self.assertEqual(about_road(self.admin), '')
    self.share('road')
    for user_db in (maker, rider, self.admin):
      card = about_road(user_db)
      self.assertIn('Public, on the profile of %s<' % names[1], card)
      self.assertIn('Also from three taps on the photo of %s<' % names[1], card)
      self.assertNotIn('bi-lock', card)
    # The one about somebody without an account is their maker's to open.
    self.login(maker)
    page = lambda: self.client.get('/admin/hidden/').get_data(as_text=True)
    self.assertIn('Only you and whoever was sent a link, until you make it public<', page())
    self.share('band')
    self.assertIn('Public, for whoever has the address<', page())
    # And their own has no switch, only the egg.
    self.assertIn('Also from three taps on the photo of %s' % names[0], page())
    # Without its member there is no page either.
    rider.active = False
    rider.put()
    self.assertEqual(about_road(maker), '')

  def test_every_link_to_a_hidden_page_opens(self):
    maker, _private = self.private_pages()
    self.put_runs(self.a_run(1, '2026-06-01', 5000))
    for user_db in (maker, self.admin):
      self.login(user_db)
      for url in self.hidden_links():
        status = self.client.get(url).status_code
        self.assertEqual(status, 418 if url == '/418/' else 200, url)
    # Nobody gets on the bus before the band has its file.
    self.model.RunLog.get_by_id('band').key.delete()
    self.assertNotIn(self.at('band') + 'bus/', self.hidden_links())
    self.login(maker)
    self.assertIn(self.at('band') + 'bus/', self.hidden_links())  # leads to its form

  def walk(self):
    """{the rule of a page: (its address, what it says)} for one page of each kind that a
    member of every club gets to from the homepage, one link after the other."""
    import html

    import flask

    import clubs

    self.alice.clubs = [key for key, *_more in clubs.CLUBS]
    self.alice.put()

    def rule_of(path):
      with self.app.test_request_context(path):
        return flask.request.url_rule

    self.login(self.alice)
    # Not to be opened: they sign out, or change the language.
    found, todo = {'/signout/': ('', ''), '/lang/<code>/': ('', '')}, ['/']
    while todo:
      path = todo.pop()
      rule = rule_of(path)
      if not rule or rule.rule in found:
        continue
      response = self.client.get(path)
      text = response.get_data(as_text=True) if response.mimetype == 'text/html' else ''
      found[rule.rule] = path, text
      if response.location:
        todo.append(response.location)
      else:
        todo += [html.unescape(link) for link in re.findall(r'href="(/[^"#]*)', text)]
    return found

  def test_no_hidden_page_is_forgotten(self):
    """A page that nobody gets to by walking around the site has to be in Admin > Hidden
    pages (control/hidden_page.py)."""
    import flask

    maker, _private = self.private_pages()
    self.submit(maker, self.alice, self.bob, 2, 1, day=date(2025, 5, 4))  # a year to look back at
    found = self.walk()

    self.login(maker)
    listed, forgotten = self.hidden_links(), set()
    for rule in self.app.url_map.iter_rules():
      values = rule.defaults or {}
      if rule.rule in found or 'GET' not in rule.methods or rule.arguments - set(values):
        continue
      # Not a page of the site: the admin, the API, what only a program asks for.
      if rule.rule.startswith(('/admin/', '/api/', '/_ah/')) or not rule.rule.endswith('/'):
        continue
      with self.app.test_request_context('/'):
        url = flask.url_for(rule.endpoint, **values)
      response = self.client.get(url)
      is_page = response.status_code in (200, 418) and '<html' in response.text
      if is_page and url not in listed:
        forgotten.add(url)
    # Nobody needs the one once they are in, and whoever runs the Slams finds the other.
    self.assertEqual(forgotten, {'/signin/', '/slam/new/'})

  # Every run of one member -----------------------------------------------------
  def a_run(self, id, day, meters, pace=300, laps=True, **more):
    """A made-up run in the middle of the sea, as bin/my_runs.js has it."""
    parts = [1000] * (meters // 1000) + ([meters % 1000] if meters % 1000 else [])
    return {
      'id': id,
      'at': '%s 05:00' % day,
      'm': meters,
      's': meters * pace // 1000,
      'up': 40,
      'hr': 150,
      'kcal': 300,
      'steps': 5000,
      'place': 'The sea',
      'name': "Swim & 'run' <%d>" % id,
      'best': {'1000': 250},
      # Four spots around 36.5, 18.5.
      'path': 'oa}~EoemoBowFozM_yFgdKf~Hc|T',
      'laps': [[m, pace * m / 1000, pace * m / 1000 + 20, 150, 3, 1] for m in parts]
      if laps and meters >= 42195
      else [],
      **more,
    }

  def put_runs(self, *runs, mp4=None, **more):
    """The form with a file of runs and what else it has, with an mp4 or both."""
    import io

    files = []
    if runs:
      more = {'until': '2026-06-30', 'runs': runs, **more}
    if more:
      files.append((io.BytesIO(json.dumps(more).encode()), 'runs.json'))
    if mp4:
      files.append((io.BytesIO(mp4), 'film.mp4'))
    return self.client.post(
      '/42195/',
      data={'runs': files},
      content_type='multipart/form-data',
      follow_redirects=True,
    )

  # A made-up film: the middle of it is on a photo with a medal.
  FILM = {
    'frames': 100,
    'seconds': 42.195,
    'width': 80,
    'height': 100,
    'photos': [['2026-01-01 05:10', 0], ['2026-06-10 08:10', 10], ['2026-06-20 11:00', 50]],
    'stops': [
      {'photo': 1, 'frame': 10, 'frames': 40, 'medal': 0, 'name': 'The <gold> one'},
      {'photo': 2, 'frame': 50, 'frames': 40},
    ],
    'cover': '/9j/4AAQ',
    'medals': '/9j/4AAR',
  }
  MP4 = b'\0\0\0\x20ftypisom' + bytes(range(256)) * 10000

  def test_my_runs_are_there_for_whoever_finds_them(self):
    import my_runs

    urls = ['/42195/', '/42195/replay.json', '/og/42195.png']
    urls += ['/42195/film.mp4', '/42195/cover.jpg', '/42195/medals.jpg']
    for url in urls:
      self.assertEqual(self.client.get(url).status_code, 404, url)  # nobody runs
    owner = self.make_user(my_runs.OWNER, admin=True)
    for url in urls:
      self.assertEqual(self.client.get(url).status_code, 404, url)  # no runs yet
    self.login(owner)
    self.put_runs(self.a_run(1, '2026-06-01', 5000), film=self.FILM, mp4=self.MP4)
    for url in urls:
      self.assertEqual(self.client.get(url).status_code, 200, url)
    self.assertIn('name="runs"', self.client.get('/42195/').get_data(as_text=True))

    # Everybody else sees the same, but the form is only for the one who runs.
    self.client.get('/signout/')
    for user_db in (None, self.alice, self.admin):
      if user_db:
        self.login(user_db)
      for url in urls:
        self.assertEqual(self.client.get(url).status_code, 200, url)
      page = self.client.get('/42195/').get_data(as_text=True)
      self.assertIn('class="run-owner" href="/%s/"' % my_runs.OWNER, page)
      self.assertNotIn('name="runs"', page)
      response = self.put_runs(self.a_run(2, '2026-06-02', 5000))
      self.assertEqual(response.status_code, 404 if user_db else 200)  # 200: the sign-in
    [log_db] = self.model.RunLog.query().fetch()
    self.assertEqual([run['id'] for run in log_db.data['runs']], [1])

    # Nothing says that it is there, except the list in the admin.
    self.assertIn('/42195/', self.hidden_links())
    for url in ('/', '/history/', '/clubs/', '/clubs/marathon/', '/whats-new/'):
      self.assertNotIn('42195', self.client.get(url).get_data(as_text=True), url)
    self.assertNotIn('42195', self.client.get('/sitemap.xml').get_data(as_text=True))
    # And the name alone isn't enough to have such a page.
    owner.admin = False
    owner.put()
    self.assertEqual(self.client.get('/42195/').status_code, 404)

  def test_my_runs_open_from_the_sub_3(self):
    import garmin_club
    import my_runs

    self.addCleanup(garmin_club._cache.clear)
    people = {'fast-g': {'6': {'value': 10700}, '5': {'value': 5200}}, 'bob-g': {}}
    garmin_club._cache[garmin_club.RECORDS_PATH] = {'updated': '2026-12-19', 'people': people}
    owner = self.make_user(my_runs.OWNER, admin=True)
    for user_db, garmin in ((owner, 'fast-g'), (self.bob, 'bob-g')):
      user_db.garmin, user_db.clubs = garmin, ['marathon', 'cycling']
      user_db.put()

    def egg():
      """The board with the egg in it, on a page that has it once or not at all."""
      page = self.client.get('/clubs/marathon/').get_data(as_text=True)
      self.assertLessEqual(page.count('data-sub3'), 1)
      boards = re.split(r'garmin-board garmin-\w+" id="', page)[1:]
      return [board.split('"')[0] for board in boards if 'data-sub3' in board]

    self.assertEqual(egg(), ['marathon'])
    self.assertNotIn('data-sub3', self.client.get('/clubs/cycling/').get_data(as_text=True))
    # Second in the ranking, it is still theirs and not the face at the top.
    people['bob-g'] = {'6': {'value': 10000}}
    self.assertEqual(egg(), ['marathon'])
    page = self.client.get('/clubs/marathon/').get_data(as_text=True)
    self.assertIn('data-sub3', page[page.index('garmin-rows') :])
    # It goes by the rule of all the eggs, and there is none over three hours.
    people['fast-g'] = {'6': {'value': 10900}}
    self.assertEqual(egg(), [])
    people['fast-g'] = {'6': {'value': 10700}}
    self.eggs_for_admins_only()
    self.assertEqual(egg(), [])
    self.login(owner)
    self.assertEqual(egg(), ['marathon'])
    self.assertEqual(self.client.post('/profile/egg/sub3/').get_json(), {})

  def test_my_runs(self):
    import my_runs

    self.login(self.make_user(my_runs.OWNER, admin=True))
    page = self.client.get('/42195/').get_data(as_text=True)
    self.assertIn('name="runs"', page)
    self.assertNotIn('data-run-replay', page)
    self.assertEqual(self.client.get('/42195/replay.json').status_code, 404)

    # A short one, a half and a marathon in 3:30: nothing under three hours yet.
    page = self.put_runs(
      self.a_run(1, '2025-06-01', 5000),
      self.a_run(2, '2025-07-01', 21100),
      self.a_run(3, '2026-06-01', 42200),
    ).get_data(as_text=True)
    self.assertIn('3 new runs, 3 in all.', page)
    self.assertNotIn('run-three', page)
    self.assertIn('run-long', page)
    # Then two more, and one of those again with another name.
    page = self.put_runs(
      self.a_run(3, '2026-06-01', 42200, name='The first'),
      self.a_run(4, '2026-06-10', 42200, pace=250),
      self.a_run(5, '2026-06-20', 90000),
    ).get_data(as_text=True)
    self.assertIn('2 new runs, 5 in all.', page)
    [log_db] = self.model.RunLog.query().fetch()
    self.assertEqual([run['id'] for run in log_db.data['runs']], [1, 2, 3, 4, 5])
    self.assertEqual(log_db.data['until'], '2026-06-30')

    for lang in ('el', 'en'):
      self.client.get('/lang/%s/' % lang)
      response = self.client.get('/42195/')
      self.assertEqual(response.headers['X-Robots-Tag'], 'noindex, nofollow')
      self.assertEqual(response.headers['Cache-Control'], 'private, no-cache')
      page = response.get_data(as_text=True)
      main = page[page.index('data-my-runs') : page.index('class="footer"')]
      # Halves: 1 + 2 + 2 + 4. Marathons: 1 + 1 + 2.
      counters = re.findall(r'<b>(\d+)</b>\s*<h2>(\w+)', main)
      self.assertEqual(counters, [('9', 'Half'), ('4', 'Full'), ('1', 'Ultra')])
      self.assertEqual(main.count('class="run-medal '), 3)
      self.assertEqual(main.count('data-run-stage '), 2)
      self.assertIn('2:55:50', main)
      self.assertIn('Swim &amp; &#39;run&#39; &lt;4&gt;', main)
      self.assertNotIn('<4>', main)
      # What the scripts read is whole, with a tip for every lap.
      for name in ('laps', 'ys', 'tips', 'months', 'run-years'):
        for value in re.findall(r"data-%s='([^']*)'" % name, main):
          self.assertTrue(json.loads(value), name)
      laps = [json.loads(value) for value in re.findall(r"data-laps='([^']*)'", main)]
      tips = [json.loads(value) for value in re.findall(r"data-tips='([^']*)'", main)]
      self.assertEqual([len(one) for one in laps], [43, 90])
      self.assertEqual([len(one) for one in tips], [43, 90])
      if lang == 'en':
        self.assertNotRegex(main, '[α-ωά-ώ]')
        self.assertIn('21.1 km', main)
      else:
        self.assertIn('21,1 χλμ.', main)

    replay = self.client.get('/42195/replay.json')
    self.assertEqual(replay.headers['Cache-Control'], 'private, no-cache')
    self.assertEqual([run['special'] for run in replay.json['runs']], [False] * 3 + [True] * 2)

  def test_a_link_to_my_runs_shows_all_the_routes(self):
    import io
    from unittest import mock
    from PIL import Image
    import my_runs
    import og_image

    def meta(name):
      page = self.client.get('/42195/').get_data(as_text=True)
      return re.search(r'<meta property="%s" content="([^"]*)"' % name, page).group(1)

    def picture():
      response = self.client.get('/og/42195.png')
      self.assertTrue(response.data.startswith(b'\x89PNG'))
      self.assertEqual(response.headers['X-Robots-Tag'], 'noindex')
      return response.data

    drawing = mock.patch.object(og_image, 'routes_card', wraps=og_image.routes_card)
    card = drawing.start()
    self.addCleanup(drawing.stop)
    owner = self.make_user(my_runs.OWNER, admin=True)
    self.assertEqual(self.client.get('/og/42195.png').status_code, 404)  # no runs yet
    self.login(owner)
    self.put_runs(self.a_run(1, '2026-04-01', 5000))
    self.assertIn('/og/42195.png?v=', meta('og:image'))

    # Without the face it is good only for this time.
    card.reset_mock()
    picture()
    picture()
    self.assertEqual(card.call_count, 2)
    red, before = io.BytesIO(), meta('og:image')
    Image.new('RGB', (60, 60), (250, 0, 0)).save(red, 'JPEG')
    self.fetch.return_value = red.getvalue()
    owner.google_photo = 'https://lh3.googleusercontent.com/a/x=s96-c'
    owner.put()
    self.assertNotEqual(meta('og:image'), before)
    kept = picture()
    self.assertEqual(picture(), kept)
    self.assertEqual(card.call_count, 3)

    # Drawn again as soon as there are more runs, before anybody asks for it, and in
    # Greek also when they come from a page in English.
    self.client.get('/lang/en/')
    before = meta('og:image')
    self.put_runs(*[self.a_run(day, '2026-05-%02d' % day, 300000) for day in range(2, 7)])
    self.assertEqual(card.call_count, 4)
    self.assertNotEqual(meta('og:image'), before)
    self.assertNotEqual(picture(), kept)
    self.assertEqual(card.call_count, 4)
    words = card.call_args.kwargs
    self.assertEqual((words['big'], words['unit']), ('1.505', 'χλμ.'))
    self.assertEqual(words['line'], '6 τρεξίματα')
    self.assertEqual(words['stats'], [('Half', '70'), ('Full', '35'), ('Ultra', '5')])
    self.assertTrue(words['photo'])
    self.assertEqual(self.model.RunPicture.query().count(), 1)

    # The words next to it are for whoever opens the page.
    self.assertEqual(meta('og:title'), 'Lipis: 1,505 km on foot')
    self.assertEqual(meta('og:image:alt'), 'All the routes on one map.')
    self.client.get('/lang/el/')
    self.assertEqual(meta('og:title'), 'Lipis: 1.505 χλμ. με τα πόδια')
    self.assertTrue(meta('og:description').startswith('6 τρεξίματα από τις 1 Απριλίου 2026.'))

  def test_my_runs_take_only_a_file_of_runs(self):
    import io

    import my_runs

    self.login(self.make_user(my_runs.OWNER, admin=True))
    self.put_runs(self.a_run(1, '2026-06-01', 5000))
    for raw in (b'', b'not json', b'[]', b'{"runs": []}', b'\xff\xfe'):
      page = self.client.post(
        '/42195/',
        data={'runs': (io.BytesIO(raw), 'runs.json')},
        content_type='multipart/form-data',
        follow_redirects=True,
      ).get_data(as_text=True)
      self.assertIn('This is not a file of runs.', page, raw)
    page = self.client.post('/42195/', follow_redirects=True).get_data(as_text=True)
    self.assertIn('This is not a file of runs.', page)
    [log_db] = self.model.RunLog.query().fetch()
    self.assertEqual(len(log_db.data['runs']), 1)

  def test_my_runs_have_a_film(self):
    import my_runs

    self.login(self.make_user(my_runs.OWNER, admin=True))
    page = self.put_runs(
      self.a_run(4, '2026-06-10', 42200, pace=250),
      self.a_run(5, '2026-06-20', 90000),
      mp4=self.MP4,
    ).get_data(as_text=True)
    # The mp4 says nothing about what is in it.
    self.assertIn('The film is not whole yet, a file is missing.', page)
    self.assertNotIn('data-run-film', page)
    self.assertEqual(self.client.get('/42195/film.mp4').status_code, 404)
    page = self.put_runs(film={'frames': 100}).get_data(as_text=True)
    self.assertIn('This is not a file of runs.', page)
    self.assertNotIn('data-run-film', page)
    page = self.put_runs(film=self.FILM).get_data(as_text=True)
    self.assertIn('The film is in.', page)
    self.assertNotIn('new runs', page)

    for lang in ('el', 'en'):
      self.client.get('/lang/%s/' % lang)
      page = self.client.get('/42195/').get_data(as_text=True)
      film = page[page.index('data-run-film') : page.index('data-run-stage ')]
      stops = json.loads(re.search(r"data-stops='([^']*)'", film)[1])
      photos = json.loads(re.search(r"data-photos='([^']*)'", film)[1])
      self.assertEqual(stops, [[10, 40, 0], [50, 40, 1]])
      self.assertEqual(photos, [[0, '2026-01', 0], [10, '2026-06', 42], [50, '2026-06', 132]])
      # A medal with its name and time, and the longest run that gave none.
      self.assertEqual(film.count('data-film-stop'), 2)
      self.assertIn('The &lt;gold&gt; one', film)
      self.assertIn('2:55:50', film)
      self.assertEqual(film.count('is-empty'), 1)
      self.assertIn({'el': '42,195 δευτερόλεπτα', 'en': '42.195 seconds'}[lang], film)
      if lang == 'en':
        self.assertNotRegex(film, '[α-ωά-ώ]')

  def test_my_runs_send_the_film_in_parts(self):
    import importlib
    from unittest import mock

    import my_runs

    self.login(self.make_user(my_runs.OWNER, admin=True))
    self.put_runs(self.a_run(1, '2026-06-01', 5000), film=self.FILM, mp4=self.MP4)
    size = len(self.MP4)
    self.assertEqual(self.model.RunFilmPart.query().count(), 3 + 2)

    def ask(bytes_range=None, name='film.mp4'):
      headers = {'Range': bytes_range} if bytes_range else {}
      return self.client.get('/42195/' + name, headers=headers)

    whole = ask()
    self.assertEqual((whole.status_code, whole.data), (200, self.MP4))
    self.assertEqual((whole.mimetype, whole.headers['Accept-Ranges']), ('video/mp4', 'bytes'))
    self.assertEqual(whole.headers['Cache-Control'], 'private, max-age=31536000, immutable')
    self.assertEqual(whole.headers['X-Robots-Tag'], 'noindex, nofollow')
    self.assertNotIn('Vary', whole.headers)
    # What each browser asks for: two bytes to see if it can, a piece across two
    # parts, the end, and whatever is left.
    for asked, first, end in (
      ('bytes=0-1', 0, 2),
      ('bytes=999990-1000009', 999990, 1000010),
      ('bytes=1000000-1999999', 1000000, 2000000),
      ('bytes=-5', size - 5, size),
      ('bytes=0-%d' % (size - 1), 0, size),
      ('bytes=2000001-', 2000001, size),
      ('bytes=2000001-99999999', 2000001, size),
    ):
      part = ask(asked)
      self.assertEqual((part.status_code, part.data), (206, self.MP4[first:end]), asked)
      self.assertEqual(part.headers['Content-Range'], 'bytes %d-%d/%d' % (first, end - 1, size))
      self.assertEqual(part.headers['Content-Length'], str(end - first))
    self.assertEqual(ask('bytes=%d-' % size).status_code, 416)
    # All the rest of a long one comes a few seconds at a time.
    with mock.patch.object(importlib.import_module('control.my_runs'), 'SIP', 1500000):
      part = ask('bytes=500000-')
    self.assertEqual(part.data, self.MP4[500000:2000000])
    self.assertEqual(part.headers['Content-Range'], 'bytes 500000-1999999/%d' % size)
    self.assertEqual(ask(name='cover.jpg').data, b'\xff\xd8\xff\xe0\x00\x10')
    self.assertEqual(ask(name='medals.jpg').mimetype, 'image/jpeg')

    # A new one takes its place and leaves nothing of the old behind.
    tag = whole.headers['ETag']
    self.put_runs(mp4=self.MP4[:1500000])
    self.assertEqual(ask().data, self.MP4[:1500000])
    self.assertNotEqual(ask().headers['ETag'], tag)
    self.assertEqual(self.model.RunFilmPart.query().count(), 2 + 2)
    self.put_runs(film=self.FILM)
    self.assertEqual(self.model.RunFilmPart.query().count(), 2 + 2)

  def test_my_runs_have_the_rest_of_the_road(self):
    import my_runs

    self.login(self.make_user(my_runs.OWNER, admin=True))
    race = self.a_run(4, '2026-06-10', 42200, pace=250)
    page = self.put_runs(race).get_data(as_text=True)
    self.assertNotIn('run-more', page)
    self.assertNotIn('youtube', page)
    race.update(official=10875, extra=600, video='a-Video_123')
    self.put_runs(race)
    for lang in ('el', 'en'):
      self.client.get('/lang/%s/' % lang)
      page = self.client.get('/42195/').get_data(as_text=True)
      stage = page[page.index('run-three') : page.index('run-long')]
      self.assertIn('href="https://www.youtube.com/watch?v=a-Video_123"', stage)
      self.assertIn('2:55:50', stage)
      self.assertIn('3:01:15', stage)
      self.assertIn('−75″', stage)
      [laps] = [json.loads(value) for value in re.findall(r"data-laps='([^']*)'", stage)]
      [tips] = [json.loads(value) for value in re.findall(r"data-tips='([^']*)'", stage)]
      self.assertEqual((len(laps), len(tips), laps[-1]), (44, 44, [600, 325, 325]))
      self.assertEqual(tips[-1], {'el': '+600 μ.|−75″|9:02/km', 'en': '+600 m|−75″|9:02/km'}[lang])
      if lang == 'en':
        self.assertNotRegex(stage, '[α-ωά-ώ]')

  # The runs and the rides of one, next to those of the other ------------------
  def put_road(self, runs, rides=(), **more):
    """The form of that page, with a file of runs and rides."""
    import io

    words = {
      lang: {'kicker': 'Kicker %s' % lang, 'letter': '%s <b> {n}' % lang, 'sign': 'Sign'}
      for lang in ('el', 'en')
    }
    data = {'until': '2026-06-30', 'runs': runs, 'rides': rides, 'words': words, **more}
    return self.client.post(
      self.at('road'),
      data={'road': (io.BytesIO(json.dumps(data).encode()), 'road.json')},
      content_type='multipart/form-data',
      follow_redirects=True,
    )

  def a_ride(self, id, day, meters, **more):
    return dict(self.a_run(id, day, meters, pace=150, laps=False), name='Ride <%d>' % id, **more)

  def a_trip(self, id, day):
    """Two days on the bike around the made-up sea."""
    path = 'oa}~EoemoBowFozM_yFgdKf~Hc|T'
    return {
      'id': id,
      'days': [
        {'at': '%s 06:00' % day, 'end': '%s 19:00' % day, 'm': meters, 'path': path}
        for meters in (100000, 203000)
      ],
      'names': [['Αρχή', 'Start'], ['Μέση', 'Middle'], ['Τέλος', 'End']],
      'heights': [[0, 5], [1000, 900], [2000, 3]],
      'land': [path],
    }

  ROAD_PHOTO = {'at': '2025-06-01 05:10', 'width': 30, 'height': 40, 'jpeg': '/9j/4AAQ'}

  def road_parts(self):
    """What the page has in the datastore, but for the one that knows the rest."""
    names = [key.id() for key in self.model.RunLog.query().fetch(keys_only=True)]
    names += [key.id() for key in self.model.RunFilmPart.query().fetch(keys_only=True)]
    return sorted(name for name in names if str(name).startswith('road-'))

  def test_who_finds_an_own_page_on_the_profile(self):
    import flask
    import control.secret_page
    import my_runs
    import own_pages
    import secret_pages

    owners = {name: self.make_user(name, admin=True) for name in own_pages.PAGES}
    alone, everybody = 'Οι άλλοι δεν τη βλέπουν εδώ.', 'Τη βλέπουν όλοι.'
    for username, own in ((name, own) for name, some in own_pages.PAGES.items() for own in some):
      with self.app.test_request_context():
        page = flask.url_for(own)
      key = control.secret_page.key_of(own)
      for public in (False, True) if key else (None,):
        if key:
          self.share(key, public)
        for user_db in (None, self.alice, self.admin, *owners.values()):
          self.client.get('/signout/')
          if user_db:
            self.login(user_db)
          html = self.client.get('/%s/' % username).get_data(as_text=True)
          mine = bool(user_db) and user_db.username == username
          if own in own_pages.UNTOLD:
            may = mine
          elif public:
            may = True
          elif public is None:  # without a switch
            may = bool(user_db) and user_db.admin
          else:  # the other admins don't hear of it
            may = mine or user_db == owners[my_runs.OWNER]
          with self.subTest(own=own, public=public, who=user_db and user_db.username):
            seen = re.search(r'class="own-page" href="%s">(.*?)</a>' % page, html, re.S)
            self.assertEqual(bool(seen), may)
            if not may:
              self.assertNotIn(page, html)
              continue
            told = public and own not in own_pages.UNTOLD
            self.assertEqual(alone in seen[1], not told)
            self.assertEqual(everybody in seen[1], bool(told and mine))
    self.assertLessEqual(set(secret_pages.PAGES.values()) - {None}, set(owners))
    # Whoever has no page yet sees nothing about it.
    self.login(self.alice)
    self.assertNotIn('own-page', self.client.get('/alice/').get_data(as_text=True))

  def test_a_public_page_is_new_for_a_week(self):
    import road

    self.fill_the_pages()
    rider = self.model.User.get_by('username', road.RIDER)
    page_db = lambda: self.model.SecretPage.get_by_id('road')

    def flip(public):
      self.login(rider)
      self.client.post('/profile/page/road/', data={'open': int(public)})

    def is_new():
      """On the profile, for a visitor and for its member."""
      seen = []
      for user_db in (None, rider):
        self.client.get('/signout/')
        if user_db:
          self.login(user_db)
        html = self.client.get('/%s/' % road.RIDER).get_data(as_text=True)
        seen.append('<span class="own-page-new">Νέα</span>' in html)
      return seen

    def later(**some):
      changed_db = page_db()
      changed_db.opened -= timedelta(**some)
      changed_db.put()

    self.assertEqual(is_new(), [False, False])
    flip(True)
    self.assertEqual(is_new(), [True, True])
    later(days=6, hours=23)
    self.assertEqual(is_new(), [True, True])
    # The same tap again, in a tab from before.
    opened = page_db().opened
    flip(True)
    self.assertEqual(page_db().opened, opened)
    later(hours=1)
    self.assertEqual(is_new(), [False, False])
    # Private for a while, it is new again for whoever finds it.
    flip(False)
    self.assertEqual(is_new(), [False, False])
    flip(True)
    self.assertEqual(is_new(), [True, True])

  def test_a_public_page_is_only_on_the_profile_of_its_member(self):
    """Nothing else on the site says where it is."""
    import secret_pages

    self.fill_the_pages()
    addresses = {self.at(key): name for key, name in secret_pages.PAGES.items()}
    for key in secret_pages.PAGES:
      self.share(key)
    seen = [*self.walk().values(), ('/sitemap.xml', self.client.get('/sitemap.xml').text)]
    self.assertGreater(len(seen), 30)
    for path, text in seen:
      for page, name in addresses.items():
        if not path.startswith(page) and path != '/%s/' % name:
          self.assertNotIn(page, text, path)

  def test_secret_words(self):
    import control.secret_page
    import secret_pages
    import util

    words = secret_pages.all_words(b'one')
    self.assertEqual(words, secret_pages.all_words(b'one'))
    self.assertEqual(len(set(words.values())), len(secret_pages.PAGES))
    self.assertNotEqual(words, secret_pages.all_words(b'two'))
    for some in (secret_pages.FIRST, secret_pages.SECOND):
      self.assertEqual(len(set(some)), len(some))
      self.assertGreater(len(some), 90)
      self.assertTrue(all(re.fullmatch('[a-z]+', word) for word in some))
    self.assertTrue(all(re.fullmatch('[a-z]+-[a-z]+', some) for some in secret_pages.some_words(9)))
    # Each part of a page has a seal of its own, and other words another.
    seals = set()
    for how in (
      (b'one', '/@road/', 'sleepy-potato'),
      (b'two', '/@road/', 'sleepy-potato'),
      (b'one', '/@duo/', 'sleepy-potato'),
      (b'one', '/@road/', 'sleepy-tomato'),
    ):
      words, _dash, seal = secret_pages.sealed(*how).rpartition('-')
      self.assertEqual(words, how[-1])
      self.assertRegex(seal, '^[a-z2-9]{8}$')
      self.assertEqual(secret_pages.sealed(*how), '%s-%s' % (words, seal))
      seals.add(seal)
    self.assertEqual(len(seals), 4)
    # Nobody takes the address of a page as their username.
    self.assertFalse(util.is_valid_username(self.at('road').strip('/')))
    self.assertEqual(util.to_username('some-potato@example.com'.split('@')[0]), 'some.potato')
    self.assertIsNone(control.secret_page.key_of('welcome'))

  def test_a_member_makes_their_page_public(self):
    from unittest import mock

    import my_runs
    import road
    import secret_pages

    maker = self.make_user(my_runs.OWNER, admin=True)
    rider = self.make_user(road.RIDER)
    self.login(maker)
    self.put_road([self.a_run(1, '2025-06-01', 5000)])
    page = self.at('road')
    everything = [page, page + 'replay.json', page + 'link.png', page + 'story.jpg']
    save = '/profile/page/road/'

    def status(user_db, url=page):
      self.client.get('/signout/')
      if user_db:
        self.login(user_db)
      return self.client.get(url).status_code

    # Private: the two of them only. The address as it is in the code is nobody's.
    for user_db in (None, self.alice, self.admin):
      for url in everything:
        self.assertEqual(status(user_db, url), 404, url)
    for user_db in (maker, rider):
      for url in everything:
        self.assertEqual(status(user_db, url), 200, url)
      for url in ('/@road/', '/@road/link.png', '/1/'):
        self.assertEqual(status(user_db, url), 404, url)
      self.assertEqual(status(user_db, page.rstrip('/')), 308)
      self.assertTrue(self.client.get(page.rstrip('/')).location.endswith(page))
    for other in (page.upper(), page + '/', '/' + page):
      self.assertIn(status(rider, other), (200, 308), other)

    # Only whoever it is about has the switch, to and fro.
    for user_db in (self.alice, self.admin, maker):
      self.login(user_db)
      self.assertEqual(self.client.post(save, data={'open': '1'}).status_code, 404)
    self.assertEqual(status(None), 404)
    self.login(maker)
    html = self.client.get(page).get_data(as_text=True)
    self.assertIn('Ιδιωτική, μέχρι να την κάνει δημόσια', html)
    self.assertNotIn('role="switch"', html)
    self.assertNotIn('story-box', html)  # its story has the address on it
    self.login(rider)

    def flip():
      """What the switch says, and then a tap on it."""
      html = self.client.get(page).get_data(as_text=True)
      [form] = re.findall(r'<form method="POST" action="%s".*?</form>' % save, html, re.S)
      name, value = re.search(r'name="(\w+)" value="(\w+)" role="switch"', form).groups()
      response = self.client.post(save, data={name: value})
      self.assertEqual((response.status_code, response.location), (302, page))
      return re.search('aria-checked="([a-z]+)"', form)[1], 'story-box' in html

    with mock.patch.dict(self.app.config, WTF_CSRF_ENABLED=True):
      self.assertEqual(self.client.post(save, data={'open': '1'}).status_code, 400)
    self.assertEqual(status(None), 404)
    self.login(rider)
    self.assertEqual(flip(), ('false', False))
    self.assertIn('Δημόσια: την ανοίγει όποιος θέλει.', self.client.get(page).text)
    for user_db in (None, self.alice, self.admin):
      for url in everything:
        self.assertEqual(status(user_db, url), 200, url)
        cached = self.client.get(url).headers['Cache-Control']
        self.assertIn('private', cached)
        self.assertNotIn('public', cached)
      self.assertNotIn('secret-bar', self.client.get(page).get_data(as_text=True))
    # What a chat finds has the address of the page, never the one in the code.
    self.assertNotIn('/@', self.client.get(page).get_data(as_text=True))
    self.assertIn('og:url" content="http://localhost%s"' % page, self.client.get(page).text)
    self.login(maker)
    html = self.client.get(page).get_data(as_text=True)
    self.assertIn('Δημόσια: την έβαλε στο προφίλ', html)
    self.assertNotIn('role="switch"', html)
    self.login(rider)
    self.assertEqual(flip(), ('true', True))
    self.assertEqual(status(None), 404)

    # Without an account whoever made it has the switch.
    with mock.patch.dict(secret_pages.PAGES, {'road': None}):
      self.assertTrue(secret_pages.has_switch('road', maker))
      self.assertFalse(secret_pages.has_switch('road', rider))
      self.assertFalse(secret_pages.is_about('road', None))

  def test_an_admin_changes_a_secret_address(self):
    from unittest import mock

    import my_runs
    import road
    import secret_pages

    maker = self.make_user(my_runs.OWNER, admin=True)
    people = {name: self.make_user(name) for name in filter(None, secret_pages.PAGES.values())}
    rider = people[road.RIDER]
    self.login(maker)
    self.put_road([self.a_run(1, '2025-06-01', 5000)])
    old, move = self.at('road'), '/admin/hidden/road/'
    status = lambda url: self.client.get(url, follow_redirects=True).status_code

    def change(words):
      page = self.client.post(move, data={'words': words}, follow_redirects=True)
      self.assertEqual(page.status_code, 200)
      return page.get_data(as_text=True)

    # Not a member, whoever it is about neither, nor an admin who can't open it.
    for user_db in (None, self.alice, rider, self.admin):
      self.client.get('/signout/')
      if user_db:
        self.login(user_db)
      self.assertNotEqual(self.client.post(move, data={'words': 'fluffy-moose'}).status_code, 200)
      self.assertNotIn(move, self.client.get('/admin/hidden/').get_data(as_text=True))
      self.assertEqual(self.at('road'), old)
    self.login(maker)
    with mock.patch.dict(self.app.config, WTF_CSRF_ENABLED=True):
      self.assertEqual(self.client.post(move, data={'words': 'fluffy-moose'}).status_code, 400)
    page = self.client.get('/admin/hidden/').get_data(as_text=True)
    self.assertIn('value="%s"' % old.strip('/'), page)
    self.assertEqual(page.count('name="words"'), len(secret_pages.PAGES))

    # What it can't be: easy to guess, too long, or some other page, now or from the start.
    band = self.at('band')
    self.model.SecretPage(id='band', words='loud-llama').put()
    for words in ('', 'potato', '42', 'x-' * 30 + 'x', 'whats-new', 'The Bet', band, 'loud-llama'):
      self.assertIn('alert-danger', change(words), words)
      self.assertEqual(self.at('road'), old, words)

    # However they type it. The old one is gone for all, with everything under it.
    self.assertIn('/fluffy-moose/', change(' Fluffy  Moose! '))
    self.assertEqual(self.at('road'), '/fluffy-moose/')
    self.assertIn('Fluffy moose |', self.client.get('/fluffy-moose/').text)
    for user_db in (maker, rider):
      self.login(user_db)
      for file in ('', 'replay.json', 'link.png', 'story.jpg'):
        self.assertEqual(status('/fluffy-moose/' + file), 200, file)
        self.assertEqual(status(old + file), 404, file)
    self.assertIn('href="/fluffy-moose/"', self.client.get('/%s/' % road.RIDER).text)

    # Still private, and the switch leaves the address as it is.
    self.login(self.admin)
    self.assertEqual(status('/fluffy-moose/'), 404)
    self.login(rider)
    response = self.client.post('/profile/page/road/', data={'open': '1'})
    self.assertEqual(response.location, '/fluffy-moose/')
    self.login(self.admin)
    self.assertEqual(status('/fluffy-moose/'), 200)
    # Public, it is any admin's to change, and it stays public. Greek will do too.
    self.assertIn('/patata-me-lemoni/', change('Πατάτα με λεμόνι'))
    self.client.get('/signout/')
    self.assertEqual(status('/patata-me-lemoni/'), 200)
    self.assertEqual(status('/fluffy-moose/'), 404)
    tapped = self.client.post('/profile/photo/%s/' % road.RIDER).json
    self.assertEqual(tapped, {'url': '/patata-me-lemoni/'})

  def fill_the_pages(self):
    """Something on each of the personal pages. Whoever made them is signed in."""
    import champ

    maker, _private = self.private_pages()
    champion = self.model.User.get_by('username', champ.CHAMP)
    self.submit(maker, champion, self.alice, 3, 1, day=date(2026, 3, 8))
    match_db = self.model.Match.query(self.model.Match.date == date(2026, 3, 8)).get()
    rides, trips = [self.a_ride(5, '2025-08-05', 303000)], [self.a_trip(5, '2025-08-05')]
    self.login(maker)
    self.put_road([self.a_run(1, '2025-06-01', 5000)], rides, trips=trips)
    self.put_duo(json.dumps(self.duo_file()).encode())
    self.put_rafters(json.dumps(self.rafters_file()).encode())
    self.put_band(self.band_file(2, photos=2))
    self.put_champ(json.dumps(self.champ_file(match_db.key.id())).encode())
    return maker

  def sent_links(self):
    """{the name of a page: what its Share sends}, in the list of whoever is signed in."""
    page = self.client.get('/admin/hidden/').get_data(as_text=True)
    found = re.findall(r'data-send-link="http://localhost([^"]+)" data-title="([^"]+)"', page)
    self.assertEqual(len(found), page.count('data-send-link'))
    return {name: link for link, name in found}

  def links_to_the_pages(self):
    """{the key of a personal page: the link to it} of whoever is signed in."""
    from control.hidden_page import ABOUT
    import secret_pages

    sent = self.sent_links()
    return {key: sent[ABOUT[key][0]] for key in secret_pages.PAGES if ABOUT[key][0] in sent}

  def as_everybody_else(self):
    """Signed out, and then as a member and as another admin."""
    self.client.get('/signout/')
    yield 'nobody'
    for user_db in (self.alice, self.admin):
      self.login(user_db)
      yield user_db.username

  def test_an_admin_sends_a_private_page(self):
    """Whoever gets the link sees all of that page, and a chat its picture. It stays private
    for the rest."""
    import html
    from unittest import mock

    import run_story
    import secret_pages

    self.fill_the_pages()
    links = self.links_to_the_pages()
    self.assertEqual(set(links), set(secret_pages.PAGES))
    for who in self.as_everybody_else():
      for key, link in links.items():
        with self.subTest(who=who, key=key):
          plain = self.at(key)
          self.assertRegex(link, '^%s-[a-z2-9]{8}/$' % plain.rstrip('/'))
          self.assertEqual(self.client.get(plain).status_code, 404)
          response = self.client.get(link)
          self.assertEqual(response.status_code, 200)
          self.assertIn('noindex', response.headers['X-Robots-Tag'])
          page = response.get_data(as_text=True)
          # All of it is behind the same link, and nothing says another address.
          self.assertIn('og:url" content="http://localhost%s"' % link, page)
          self.assertRegex(page, 'og:image" content="http://localhost%s[^"]+' % link)
          under = {
            html.unescape(url.replace('\\/', '/'))
            for url in re.findall(
              r'(?<=[^\w/])%s[^"\'()\\ ]+' % link, page.replace('http://localhost', '')
            )
          }
          self.assertTrue(under)
          for url in {link, *under}:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 200, url)
            self.assertIn('private', response.headers['Cache-Control'], url)
            if not response.mimetype.startswith('image/'):
              for other in (plain, '/@'):
                self.assertNotIn(other, response.get_data(as_text=True), url)
          # It is theirs to look at: they don't make it public, fill it or send it on.
          for tap in ('secret-bar', 'data-share-link', 'data-share-page', 'type="file"'):
            self.assertNotIn(tap, page)
          self.assertEqual(self.client.post(link).status_code, 404)
    # A picture to post has the address of the page on it, not the link to it.
    with mock.patch.object(run_story, 'runs_story', wraps=run_story.runs_story) as story:
      self.assertEqual(self.client.get(links['road'] + 'story.jpg').status_code, 200)
    self.assertEqual(story.call_args.kwargs['link'], 'localhost' + self.at('road')[:-1])

  def test_a_link_opens_only_its_page(self):
    self.fill_the_pages()
    links, bus = self.links_to_the_pages(), self.sent_links()['Inside the bus']
    road, duo, band = links['road'], links['duo'], links['band']
    seal = lambda link: link.rstrip('/').rpartition('-')[2]
    status = lambda url: self.client.get(url).status_code
    cover = re.search(
      band + r'(cover0-[0-9a-f]{32}\.jpg)',
      self.client.get(band, follow_redirects=True).text.replace(self.at('band'), band),
    )[1]
    for _who in self.as_everybody_else():
      for wrong in (
        '/@road/',
        *('%s-%s/' % (self.at('road')[:-1], one) for one in ('', 'a' * 8, 'ά' * 8, seal(duo))),
        '%s-%s/' % (self.at('duo')[:-1], seal(road)),
        road[:-2] + '/',
        road[:-1] + 'a/',
        road[:-1] + '-/',
      ):
        self.assertEqual(status(wrong), 404, wrong)
      # However it is typed.
      self.assertEqual(status(road.upper()), 200)
      self.assertEqual(self.client.get(road[:-1]).location, 'http://localhost' + road)
      self.assertEqual(status(band + cover), 200)

    # The bus, and not whose it is.
    stage = bus.removesuffix('bus/')
    self.assertNotEqual(stage, band)
    self.client.get('/signout/')
    for user_db in (None, self.alice):
      if user_db:
        self.login(user_db)
      self.assertEqual(status(self.at('band') + 'bus/'), 404)
      page = self.client.get(bus).get_data(as_text=True)
      photos = re.findall(bus + r'photo\d-[0-9a-f]{32}\.jpg', page)
      self.assertEqual(len(photos), 2)
      for url in (*photos, bus + 'link.jpg'):
        self.assertEqual(self.client.get(url).mimetype, 'image/jpeg', url)
      for url in (stage, stage + 'link.jpg', stage + cover, bus + cover):
        self.assertEqual(status(url), 404, url)
      self.assertNotIn('href="%s"' % stage, page)
      self.assertNotIn('A &lt;Name&gt;', page)
      # From the page of the band they get on it too, and back.
      whole = self.client.get(band).text
      self.assertIn('data-bus="%sbus/"' % band, whole)
      self.assertIn('href="%s"' % band, self.client.get(band + 'bus/').text)
      for one in (page, whole):  # nor who sent it
        self.assertNotIn('Lipis', one)

  def test_a_link_leads_whoever_is_in_to_the_address_of_the_page(self):
    import road

    maker = self.fill_the_pages()
    rider = self.model.User.get_by('username', road.RIDER)
    links, bus = self.links_to_the_pages(), self.sent_links()['Inside the bus']
    page, link = self.at('road'), links['road']
    for user_db in (maker, rider):
      self.login(user_db)
      for rest in ('', 'replay.json', 'link.png?v=1&w=%CE%B1'):
        response = self.client.get(link + rest)
        self.assertEqual((response.status_code, response.location), (302, page + rest))
    # The bus is open to the admins. With the link to the page of the band they stay on
    # that one, or they couldn't get back.
    self.login(self.admin)
    self.assertEqual(self.client.get(bus).location, self.at('band') + 'bus/')
    self.assertEqual(self.client.get(links['band'] + 'bus/').status_code, 200)

    # Once it is public, so is everybody, and the links that were sent still lead there.
    self.share('road')
    for who in self.as_everybody_else():
      self.assertEqual(self.client.get(link).location, page, who)
      self.assertEqual(self.client.get(page).status_code, 200)
    self.share('road', False)
    for who in self.as_everybody_else():
      self.assertEqual(self.client.get(link).status_code, 200, who)
      self.assertEqual(self.client.get(page).status_code, 404)

  def test_another_address_takes_back_every_link(self):
    maker = self.fill_the_pages()
    old = self.links_to_the_pages()
    self.client.post('/admin/hidden/road/', data={'words': 'fluffy-moose'})
    self.client.post('/admin/hidden/band/', data={'words': 'loud-llama'})
    new = self.links_to_the_pages()
    self.assertTrue(new['road'].startswith('/fluffy-moose-'))
    for who in self.as_everybody_else():
      for key in old:
        moved = key in ('road', 'band')
        self.assertEqual(self.client.get(old[key]).status_code, 404 if moved else 200, (who, key))
        self.assertEqual(self.client.get(new[key]).status_code, 200, (who, key))
    self.login(maker)
    self.assertEqual(self.client.get(old['road']).status_code, 404)

  def test_who_sends_a_hidden_page(self):
    import road

    maker = self.fill_the_pages()
    rider = self.model.User.get_by('username', road.RIDER)
    rider.admin = True
    rider.put()
    page, sent = self.at('road'), self.sent_links()
    link = sent['Runs and rides']

    def share_of(user_db, url):
      """What the Share of the phones' bottom bar sends from there, None without one."""
      self.login(user_db)
      html = self.client.get(url).get_data(as_text=True)
      found = re.search(r'data-share-page (?:data-share-link="http://localhost([^"]+)" )?', html)
      return found and (found[1] or url)

    self.assertEqual(share_of(maker, page), link)
    self.assertEqual(share_of(maker, self.at('band') + 'bus/'), sent['Inside the bus'])
    self.assertEqual(share_of(maker, '/42195/'), '/42195/')
    self.assertEqual(share_of(maker, '/'), '/')
    # So does an admin it is about, and the other admins don't hear of it.
    self.assertEqual(share_of(rider, page), link)
    for user_db, theirs in ((rider, {'road': link}), (self.admin, {})):
      self.login(user_db)
      sent = self.sent_links()
      self.assertEqual(self.links_to_the_pages(), theirs)
      self.assertRegex(sent['Inside the bus'], '^%s-[a-z2-9]{8}/bus/$' % self.at('band')[:-1])
      self.assertEqual(share_of(user_db, sent['Inside the bus']), None)

    # Public, its address does for everybody.
    self.share('road')
    for user_db in (maker, rider, self.admin):
      self.assertEqual(share_of(user_db, page), page)
      self.assertEqual(self.links_to_the_pages()['road'], page)
    self.login(self.alice)
    self.assertNotIn('data-share-page', self.client.get(page).text)

    # There is nobody to send these to, or they have invitations of their own.
    self.login(maker)
    listed = re.findall(
      r'class="hidden-page">.*?<b>([^<]+?) *<', self.client.get('/admin/hidden/').text, re.S
    )
    alone = ['The family', 'The family tour', 'Η Πρωτοχρονιάτικη Πόκα 2026', 'Easter eggs']
    self.assertEqual([name for name in listed if name not in self.sent_links()], alone)

  def test_every_link_an_admin_sends_has_a_picture(self):
    """In a chat, which isn't signed in: not the one that every page has."""
    import html
    import io

    from PIL import Image

    maker = self.fill_the_pages()
    self.put_runs(self.a_run(1, '2026-06-01', 5000))
    self.make_slam(self.slam_players(4), demo=True, name='Demo Open')
    self.new_night(maker, demo='y')
    self.login(maker)
    sent = self.sent_links()
    self.assertGreater(len(sent), 20)
    self.client.get('/signout/')
    chat = {'User-Agent': 'WhatsApp/2.26.10.5 A'}
    pictures = set()
    for name, link in sent.items():
      with self.subTest(name):
        response = self.client.get(link, headers=chat, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        picture = re.search('og:image" content="http://localhost([^"]+)', response.text)[1]
        self.assertNotIn('/og/page/default', picture)
        response = self.client.get(html.unescape(picture), headers=chat)
        self.assertEqual(response.status_code, 200)
        self.assertLess(len(response.data), 600 * 1024)
        Image.open(io.BytesIO(response.data)).verify()
        pictures.add(picture)
    self.assertEqual(len(pictures), len(sent) - 1)  # the summits have one for all

  def test_the_photo_of_a_member_opens_their_page(self):
    import eggs
    import my_runs
    import road

    maker = self.make_user(my_runs.OWNER, admin=True)
    rider = self.make_user(road.RIDER)
    tap = lambda user_db: self.client.post('/profile/photo/%s/' % user_db.username).json

    self.assertIn('data-photo', self.client.get('/%s/' % road.RIDER).get_data(as_text=True))
    # Nothing for a private page, for who sees it too, nor for whoever has none.
    for user_db in (None, self.alice, maker, rider):
      if user_db:
        self.login(user_db)
      self.assertEqual(tap(rider), {})
      self.assertEqual(tap(self.bob), {})
    self.share('road')
    self.client.get('/signout/')
    self.assertEqual(tap(rider), {'url': self.at('road')})
    self.assertEqual(tap(maker), {'url': '/42195/'})
    self.login(self.alice)
    for _ in range(2):
      self.assertEqual(tap(rider), {'url': self.at('road')})
    alice = self.alice.key.get()
    self.assertEqual(list(eggs.pages_of(alice)), ['road'])
    self.assertEqual(eggs.count(alice), 0)  # they have their own count
    self.assertEqual(eggs.found_by(alice), [])
    self.login(rider)
    tap(rider)
    self.assertEqual(eggs.pages_of(rider.key.get()), {})  # their own is no find
    # Who found the sub-3 has been to /42195/.
    eggs.found(self.bob.key, 'sub3', date(2026, 12, 27))
    self.assertEqual(list(eggs.pages_of(self.bob.key.get())), [eggs.RUNS])

    self.login(self.admin)
    page = self.client.get('/admin/eggs/').get_data(as_text=True)
    self.assertIn('0 of %d, 1 of 2 pages' % len(eggs.EGGS), page)
    self.assertIn('1 of %d, 1 of 2 pages' % len(eggs.EGGS), page)
    self.assertNotIn('Private:', page)
    self.login(maker)
    self.assertNotIn(self.at('road'), self.client.get('/potato/').get_data(as_text=True))
    tap(rider)
    page = self.client.get('/potato/').get_data(as_text=True)
    self.assertIn('Βρήκες 1 από τις 2', page)
    self.assertIn(self.at('road'), page)

    # Private again, it leads nowhere and the other admins don't hear of it.
    self.share('road', False)
    self.login(self.alice)
    self.assertEqual(tap(rider), {})
    self.login(self.admin)
    self.assertNotIn(self.at('road'), self.client.get('/potato/').get_data(as_text=True))
    self.assertIn('of 1 pages', self.client.get('/admin/eggs/').get_data(as_text=True))
    self.login(maker)
    self.assertIn('Private:', self.client.get('/admin/eggs/').get_data(as_text=True))
    self.eggs_for_admins_only()
    self.login(self.alice)
    self.assertEqual(self.client.post('/profile/photo/lipis/').status_code, 404)

  def test_the_bet(self):
    from unittest import mock

    import bet

    urls = ['/the-bet/', '/og/the-bet.png']
    first = self.make_user(bet.SIDES[0].username)
    for url in urls:
      self.assertEqual(self.client.get(url).status_code, 404, url)  # nobody to play
    second = self.make_user(bet.SIDES[1].username)

    def play(one, two, sets1, sets2, day):
      self.model.Match(
        player1_key=one.key,
        player2_key=two.key,
        player1_sets=sets1,
        player2_sets=sets2,
        date=day,
        surface='hard',
        user_key=one.key,
      ).put()

    def score():
      html = self.client.get('/the-bet/').get_data(as_text=True)
      return re.findall(r'<b>(\d+)</b>', html), html

    self.assertEqual(score()[0], ['0', '0'])
    play(first, second, 3, 1, date(2026, 1, 1))
    play(second, first, 3, 2, date(2026, 1, 2))
    play(first, self.alice, 3, 0, date(2026, 1, 3))  # not part of it
    numbers, html = score()
    self.assertEqual(numbers, ['5', '4'])
    self.assertIn('Πληρώνει όποιος χάσει', html)
    self.assertIn('noindex', html)
    self.assertEqual(self.client.get(urls[1]).mimetype, 'image/png')
    for side in bet.SIDES:
      self.assertIn('data-bet-flag="/%s/"' % side.legend, html)
      self.assertEqual(self.client.get('/%s/' % side.legend).status_code, 200)
    with mock.patch('slam_store.today', return_value=bet.STARTED + timedelta(4)):
      for url in ('/bets/', '/the-bet/'):
        self.assertIn('Μέρα 5', self.client.get(url).get_data(as_text=True), url)

    sides = tuple(side._replace(goal=goal) for side, goal in zip(bet.SIDES, (50, 6)))
    with mock.patch.object(bet, 'SIDES', sides):
      self.assertIn('Ο επόμενος αγώνας μπορεί', score()[1])
      play(second, first, 3, 0, date(2026, 1, 4))
      self.assertIn('Πληρώνει: %s' % first.nickname, score()[1])
      self.assertIn('4 Ιανουαρίου 2026', self.client.get('/bets/').get_data(as_text=True))

    import slam_store

    pages = ('/clubs/', '/clubs/tennis/', '/whats-new/', '/sitemap.xml')
    neo = self.member_of('neo', 'agents')
    on = lambda day: mock.patch.object(slam_store, 'today', return_value=day)
    home = lambda url='/': self.client.get(url).get_data(as_text=True)
    with on(bet.HOMEPAGE_DAY):
      self.assertIn('bet-home', home())  # a visitor
      self.login(self.alice)
      self.assertIn('bet-home', home())
      self.login(neo)  # no tennis
      self.assertNotIn('the-bet', home('/clubs/agents/'))
      self.assertNotIn('the-bet', home('/clubs/tennis/'))
      self.login(self.admin)
      self.assertIn('href="/the-bet/"', self.client.get('/admin/hidden/').get_data(as_text=True))
      for url in pages:
        self.assertNotIn('the-bet', self.client.get(url).get_data(as_text=True), url)
    with on(bet.HOMEPAGE_DAY + timedelta(1)):
      self.assertNotIn('the-bet', home())

  def test_road_opens_for_everybody(self):
    import my_runs
    import road

    urls = [
      self.at('road'),
      self.at('road') + 'replay.json',
      self.at('road') + '0-abc.jpg',
      self.at('road') + 'link.png',
    ]
    for url in urls:
      self.assertEqual(self.client.get(url).status_code, 404, url)  # nobody rides
    friend = self.make_user(my_runs.OWNER, admin=True)
    rider = self.make_user(road.RIDER)
    for url in urls:
      self.assertEqual(self.client.get(url).status_code, 404, url)  # nothing there yet
    self.login(friend)
    page = self.client.get(self.at('road')).get_data(as_text=True)
    self.assertIn('name="road"', page)
    self.assertNotIn('data-run-replay', page)
    page = self.put_road([self.a_run(1, '2025-06-01', 5000)], photos=[self.ROAD_PHOTO])
    self.assertIn('1 runs and 0 rides are in.', page.get_data(as_text=True))
    [photo] = [name for name in self.road_parts() if '-photos-' in name]
    urls[2] = self.at('road') + '0-%s.jpg' % photo.split('-')[1]
    self.assertIn('name="road"', self.client.get(self.at('road')).get_data(as_text=True))

    # Once shared everybody looks, and nobody else adds to it: not an admin and not the rider.
    self.share('road')
    self.client.get('/signout/')
    for user_db in (None, self.alice, self.admin, rider):
      if user_db:
        self.login(user_db)
      for url in urls:
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, url)
        self.assertIn('noindex', response.headers['X-Robots-Tag'], url)
      page = self.client.get(self.at('road')).get_data(as_text=True)
      self.assertIn('class="run-owner" href="/%s/"' % road.RIDER, page)
      self.assertNotIn('name="road"', page)
      response = self.put_road([self.a_run(2, '2026-06-01', 5000)])
      self.assertEqual(response.status_code, 404 if user_db else 200)  # 200: the sign-in
    self.assertEqual(len(self.client.get(self.at('road') + 'replay.json').json['runs']), 1)

    # Nothing leads to it but the list in the admin and their profile.
    self.login(self.admin)
    self.assertIn(self.at('road'), self.hidden_links())
    for url in ('/', '/history/', '/clubs/', '/whats-new/'):
      self.assertNotIn(self.at('road'), self.client.get(url).get_data(as_text=True), url)
    self.assertNotIn(self.at('road'), self.client.get('/sitemap.xml').get_data(as_text=True))

    # It goes with the one whose runs they are.
    rider.active = False
    rider.put()
    for url in urls:
      self.assertEqual(self.client.get(url).status_code, 404, url)

  def test_road(self):
    import my_runs
    import road

    friend = self.make_user(my_runs.OWNER, admin=True)
    rider = self.make_user(road.RIDER)
    self.login(friend)
    hill = {'up': 1200, 'heights': [[0, 100], [2000, 1300], [4000, 100]]}
    file = dict(
      runs=[
        self.a_run(1, '2015-06-01', 60000),
        self.a_run(2, '2025-06-01', 10000, pace=280),
        self.a_run(3, '2025-08-01', 10000, **hill),
        self.a_run(4, '2025-08-02', 10000, **hill),
      ],
      rides=[
        self.a_ride(5, '2025-08-05', 303000),
        self.a_ride(6, '2025-09-01', 210000),
        self.a_ride(7, '2025-09-02', 0, s=3600, path=''),
      ],
      trips=[self.a_trip(5, '2025-08-05')],
      photos=[
        dict(self.ROAD_PHOTO, at=at)
        # Side by side, on the trip, on another ride and on a day with nothing.
        for at in ('2025-06-01 05:10', '2025-08-05 12:00', '2025-09-01 12:00', '2024-03-03 12:00')
      ],
    )
    # Without the runs of the other there is nothing to say about the two.
    page = self.put_road(**file).get_data(as_text=True)
    self.assertIn('4 runs and 3 rides are in.', page)
    main = page[page.index('data-road') : page.index('class="footer"')]
    for part in ('road-letter', 'road-races', 'road-together'):
      self.assertNotIn(part, main)
    self.assertIn('Λείπουν τα δικά σου τρεξίματα', main)

    self.put_runs(
      self.a_run(11, '2025-06-01', 10000),
      self.a_run(12, '2025-06-10', 42200, pace=250, name='The same race'),
    )
    self.login(rider)
    for lang in ('el', 'en'):
      self.client.get('/lang/%s/' % lang)
      page = self.client.get(self.at('road')).get_data(as_text=True)
      main = page[page.index('data-road') : page.index('class="footer"')]
      self.assertIn('Kicker %s' % lang, main)
      # They had run once before the first run of the other.
      self.assertIn('%s &lt;b&gt; 1<' % lang, main)
      self.assertNotIn('<b> 1', main)
      for part, count in (
        ('class="road-ridges"', 1),
        ('class="road-days"', 1),
        ('class="road-trip"', 1),
        ('data-trip-line', 2),
        ('class="road-races"', 1),
        ('class="road-together"', 1),
        ('class="road-photo"', 4),
        ('class="road-album"', 2),
        ('class="run-medal"', 2),
      ):
        self.assertEqual(main.count(part), count, part)
      self.assertIn('<b>1–0</b>', main)
      self.assertIn('The same race', main)
      self.assertIn('Ride &lt;6&gt;', main)
      self.assertNotIn('<6>', main)
      self.assertEqual(json.loads(re.search(r"data-days='([^']*)'", main)[1]), [100000, 203000])
      if lang == 'en':
        self.assertNotRegex(main, '[α-ωά-ώ]')
        self.assertIn('Start – End', main)
        # Only the letter speaks to the one who rides, all the rest is for anybody.
        self.assertNotRegex(main[main.index('road-sign') :], r'(?i)\byour?\b')
        self.assertIn('At this pace I catch up with you in 2028.', main)
      else:
        self.assertIn('Αρχή – Τέλος', main)
    replay = self.client.get(self.at('road') + 'replay.json').json
    self.assertEqual(
      [(run['name'][:4], run['ride'], run['special']) for run in replay['runs']],
      [('Swim', False, False)] * 4 + [('Ride', True, True)] + [('Ride', True, False)] * 2,
    )

  def test_stories_of_the_hidden_pages(self):
    import io
    from unittest import mock
    from PIL import Image
    import my_runs
    import road
    import run_story

    def picture(url, **query):
      response = self.client.get(url, query_string=query)
      self.assertEqual(response.status_code, 200, url)
      self.assertEqual(response.mimetype, 'image/jpeg')
      self.assertIn('noindex', response.headers['X-Robots-Tag'])
      self.assertEqual(Image.open(io.BytesIO(response.data)).size, (1080, 1920))
      return response

    self.share('road')
    owner = self.make_user(my_runs.OWNER, admin=True)
    rider = self.make_user(road.RIDER)
    for url in (
      '/42195/story.jpg',
      self.at('road') + 'story.jpg',
      self.at('road') + 'story-2025-08-05.jpg',
    ):
      self.assertEqual(self.client.get(url).status_code, 404, url)  # nothing there yet
    self.login(owner)
    # Nothing to be proud of, and then the marathon under three hours.
    self.put_runs(self.a_run(1, '2026-04-01', 5000))
    with mock.patch.object(run_story, 'runs_story', wraps=run_story.runs_story) as story:
      picture('/42195/story.jpg')
      self.assertIsNone(story.call_args.kwargs['race'])
      self.put_runs(self.a_run(2, '2026-05-01', 42200, pace=250, name='The race'))
      picture('/42195/story.jpg', lang='en')
      self.assertEqual(story.call_args.kwargs['race']['name'], 'The race')
      self.assertEqual(story.call_args.kwargs['line'], '2 runs')
      self.assertEqual(story.call_args.kwargs['link'], 'localhost/42195')

    back = self.a_trip(6, '2025-08-06')
    back['names'] = back['names'][::-1]
    self.put_road(
      [self.a_run(1, '2025-06-01', 5000, up=900, heights=[[0, 100], [2000, 1300], [4000, 100]])],
      [
        self.a_ride(5, '2025-08-05', 303000),
        self.a_ride(6, '2025-08-06', 303000),
        self.a_ride(7, '2024-08-01', 303000),
      ],
      trips=[self.a_trip(5, '2025-08-05'), back, self.a_trip(7, '2024-08-01')],
    )
    self.client.get('/signout/')
    picture(self.at('road') + 'story.jpg')
    with mock.patch.object(run_story, 'trip_story', wraps=run_story.trip_story) as story:
      # The way there and the way back are one.
      picture(self.at('road') + 'story-2025-08-05.jpg', lang='en')
      words = story.call_args.kwargs
      self.assertEqual((words['title'], words['big']), ('Start – End and back', '606'))
      self.assertEqual([len(leg) for leg in story.call_args.args[2]], [2, 2])
      picture(self.at('road') + 'story-2024-08-01.jpg', lang='el')
      self.assertEqual(story.call_args.kwargs['title'], 'Αρχή – Τέλος')
      self.assertEqual(self.client.get(self.at('road') + 'story-2025-08-06.jpg').status_code, 404)

      # With the face on it, it is drawn once for each language.
      story.reset_mock()
      red = io.BytesIO()
      Image.new('RGB', (60, 60), (250, 0, 0)).save(red, 'JPEG')
      self.fetch.return_value = red.getvalue()
      rider.google_photo = 'https://lh3.googleusercontent.com/a/x=s96-c'
      rider.put()
      for lang in ('el', 'en', 'el', 'en'):
        picture(self.at('road') + 'story-2024-08-01.jpg', lang=lang)
      self.assertEqual(story.call_count, 2)
      # And once more when the address changes, as it is on it.
      self.model.SecretPage(id='road', open=True, words='fluffy-moose').put()
      picture('/fluffy-moose/story-2024-08-01.jpg', lang='en')
      self.assertEqual(story.call_count, 3)
      self.assertEqual(story.call_args.kwargs['link'], 'localhost/fluffy-moose')
    download = picture(self.at('road') + 'story.jpg', download=1).headers['Content-Disposition']
    self.assertEqual(download, 'attachment; filename="1.jpg"')

    page = self.client.get(self.at('road')).get_data(as_text=True)
    self.assertEqual(page.count('<dialog class="ask picture-box story-box"'), 3)
    self.assertEqual(page.count('data-ask="story-2025-08-05"'), 2)
    self.assertIn(self.at('road') + '#trip-2025-08-05"', page)
    self.assertIn('id="trip-2025-08-05"', page)
    page = self.client.get('/42195/').get_data(as_text=True)
    self.assertEqual(page.count('<dialog class="ask picture-box story-box"'), 1)

  def test_road_keeps_one_file(self):
    import importlib
    import io
    from unittest import mock

    import my_runs
    import road

    control = importlib.import_module('control.road')
    self.make_user(road.RIDER)
    self.login(self.make_user(my_runs.OWNER, admin=True))
    runs = [self.a_run(n, '2025-06-%02d' % n, 5000 + n) for n in range(1, 6)]
    with mock.patch.object(control, 'ROWS', 2):
      self.put_road(runs, [self.a_ride(9, '2025-06-09', 9000)], photos=[self.ROAD_PHOTO] * 2)
    parts = self.road_parts()
    self.assertEqual(
      [name.split('-', 2)[2] for name in parts],
      ['photos-0', 'photos-1', 'rides-0', 'runs-0', 'runs-1', 'runs-2'],
    )
    kms = [run['km'] for run in self.client.get(self.at('road') + 'replay.json').json['runs']]
    self.assertEqual(kms, [5.001, 5.002, 5.003, 5.004, 5.005, 9])

    # What is not such a file changes nothing.
    for raw in (b'', b'not json', b'[]', b'{"runs": []}', b'\xff\xfe'):
      page = self.client.post(
        self.at('road'),
        data={'road': (io.BytesIO(raw), 'road.json')},
        content_type='multipart/form-data',
        follow_redirects=True,
      ).get_data(as_text=True)
      self.assertIn('This is not a file of runs and rides.', page, raw)
    self.assertIn(
      'This is not a file of runs and rides.',
      self.client.post(self.at('road'), follow_redirects=True).get_data(as_text=True),
    )
    self.assertEqual(self.road_parts(), parts)

    # A new one takes the place of all of it.
    self.put_road(runs[:1])
    self.assertEqual([name.split('-', 2)[2] for name in self.road_parts()], ['runs-0'])
    self.assertFalse(set(self.road_parts()) & set(parts))
    self.assertEqual(len(self.client.get(self.at('road') + 'replay.json').json['runs']), 1)
    # And when the code expects something else of it, the page asks for it again.
    with mock.patch.object(control, 'EDITION', control.EDITION + 1):
      page = self.client.get(self.at('road'))
      self.assertEqual(page.status_code, 200)
      self.assertIn('name="road"', page.get_data(as_text=True))
      self.assertEqual(self.client.get(self.at('road') + 'replay.json').status_code, 404)

  # The two big days of one member ---------------------------------------------
  def put_duo(self, raw):
    """The form of that page."""
    import io

    return self.client.post(
      self.at('duo'),
      data={'duo': (io.BytesIO(raw), 'duo.json')},
      content_type='multipart/form-data',
      follow_redirects=True,
    )

  # The marathon, the ride and the total of somebody made up.
  DUO_RECORDS = {
    'people': {
      'them': {
        '6': {'value': 15000.0, 'date': '2025-05-04', 'activity': None, 'name': ''},
        '7': {'value': 42500.0, 'date': '2025-05-04', 'activity': None, 'name': ''},
        '8': {'value': 130000.0, 'date': '2026-05-04', 'activity': None, 'name': ''},
        '9': {'value': 777.0, 'date': '2026-05-04', 'activity': None, 'name': ''},
      }
    },
    'totals': {'them': {'lifetime': 4321000}},
  }

  def duo_file(self):
    track = lambda meters, seconds: [
      [seconds * n / 20, meters * n / 20, 10 * n, 36.5 + n / 100, 18.5] for n in range(21)
    ]
    return {
      'until': '2026-06-30',
      'runs': [
        self.a_run(1, '2025-05-04', 42500, track=track(42500, 15100)),
        self.a_run(2, '2025-06-01', 5000),
      ],
      'rides': [
        self.a_ride(3, '2026-05-04', 130000, track=track(130000, 21000)),
        self.a_ride(4, '2026-05-05', 20000),
      ],
    }

  def test_duo_opens_for_everybody(self):
    import duo
    import my_runs

    urls = [
      self.at('duo'),
      self.at('duo') + 'replay.json',
      self.at('duo') + 'abc.jpg',
      self.at('duo') + 'link.png',
    ]
    maker = self.make_user(my_runs.OWNER, admin=True)
    self.login(maker)
    for url in urls:
      self.assertEqual(self.client.get(url).status_code, 404, url)  # nobody rides
    rider = self.make_user(duo.RIDER, admin=True)
    self.put_duo(json.dumps(self.duo_file()).encode())
    google = GooglePhotos(self)
    google.pick('duo', {'them': self.jpeg()})
    page = self.client.get(self.at('duo')).get_data(as_text=True)
    self.assertIn('name="duo"', page)
    self.assertIn('name="next" value="%s#google-photos"' % self.at('duo'), page)
    urls[2] = self.at('duo') + '%s.jpg' % self.model.RunPicture.get_by_id('duo-photo').version

    # Once shared everybody looks, and nobody else adds to it: not an admin and not the rider.
    self.share('duo')
    saved = self.client.get(self.at('duo') + 'replay.json').json
    for user_db in (None, self.alice, self.admin, rider):
      self.client.get('/signout/')
      if user_db:
        self.login(user_db)
      for url in urls:
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, url)
        self.assertIn('noindex', response.headers['X-Robots-Tag'], url)
      page = self.client.get(self.at('duo')).get_data(as_text=True)
      self.assertNotIn('name="duo"', page)
      self.assertEqual(self.put_duo(json.dumps(self.duo_file()).encode()).status_code, 404)
      self.assertEqual(google.ask('duo').status_code, 404 if user_db else 302)
    self.assertEqual(self.client.get(self.at('duo') + 'replay.json').json, saved)
    self.assertEqual(self.client.get(urls[2]).status_code, 200)

    # A link to it has its own picture, and nothing leads there but the admin's list.
    html = self.client.get(self.at('duo'), headers={'User-Agent': 'WhatsApp/2'}).get_data(
      as_text=True
    )
    self.assertRegex(html, r'og:image" content="[^"]*link\.png\?v=')
    self.login(self.admin)
    self.assertIn(self.at('duo'), self.client.get('/admin/hidden/').get_data(as_text=True))
    for url in ('/', '/clubs/', '/clubs/marathon/', '/clubs/cycling/', '/whats-new/'):
      self.assertNotIn(self.at('duo'), self.client.get(url).get_data(as_text=True), url)
    self.assertNotIn(self.at('duo'), self.client.get('/sitemap.xml').get_data(as_text=True))
    rider.active = False
    rider.put()
    for url in urls:
      self.assertEqual(self.client.get(url).status_code, 404, url)

  def png(self):
    import io

    from PIL import Image

    out = io.BytesIO()
    Image.new('RGB', (30, 40), 'red').save(out, 'PNG')
    return out.getvalue()

  def test_duo(self):
    from unittest import mock

    import duo
    import garmin_club
    import my_runs

    rider = self.make_user(duo.RIDER)
    self.login(self.make_user(my_runs.OWNER, admin=True))

    def main():
      page = self.client.get(self.at('duo')).get_data(as_text=True)
      return page[page.index('data-road') : page.index('class="footer"')]

    # Without a Garmin and a file there is only who it is.
    self.assertNotIn('road-trip', main())
    rider.garmin = 'them'
    rider.put()
    with mock.patch.object(garmin_club, 'load', lambda: self.DUO_RECORDS):
      for lang in ('el', 'en'):
        self.client.get('/lang/%s/' % lang)
        page = main()
        for text in ('4:10:00', '130', '777', '365'):
          self.assertIn(text, page)
        self.assertIn({'el': '4.321', 'en': '4,321'}[lang], page)
        self.assertNotIn('data-road-trip', page)
        self.assertNotIn('data-run-replay', page)
        self.assertNotIn('of None', page)
      self.assertEqual(self.client.get(self.at('duo') + 'replay.json').status_code, 404)
      # What isn't such a file changes nothing, and photos don't come this way.
      for raw in (b'', b'{', b'{"runs": []}', b'not a file', self.jpeg()):
        page = self.put_duo(raw).get_data(as_text=True)
        self.assertIn('This is not a file', page)
      page = self.put_duo(json.dumps(self.duo_file()).encode()).get_data(as_text=True)
      self.assertIn('2 runs and 2 rides are in.', page)
      self.assertIn('is-face', page)
      GooglePhotos(self).pick('duo', {'a': self.jpeg()})
      self.assertNotIn('is-face', self.client.get(self.at('duo')).get_data(as_text=True))
      page = main()
      self.assertNotRegex(page, '[α-ωά-ώ]')
      self.assertEqual(page.count('data-road-trip'), 2)
      # Nine parts of 5 km, seven of 20 km.
      self.assertEqual(page.count('data-trip-line'), 9 + 7)
      self.assertEqual(page.count('data-trip-day='), 9 + 7)
      self.assertIn('Ride &lt;3&gt;', page)
      self.assertNotIn('<3>', page)
      # The marathon in the file took 12,658 seconds, of the 21,000 of the ride.
      self.assertIn('had reached kilometre 78.', page)
      self.assertEqual(self.client.get(self.at('duo') + 'link.png').mimetype, 'image/png')
      # The file may bring a story, in both languages, and no routes but of the two days.
      self.assertNotIn('data-duo-story', page)
      data = self.duo_file()
      data['runs'].insert(0, self.a_run(5, '2025-04-04', 5000))
      for row in data['runs'] + data['rides']:
        if 'track' not in row:
          row['path'] = ''
      words = {key: 'Made <up> %s' % key for key in duo.WORDS}
      data['story'] = {
        'shapes': [['skin', 'M0 0', 'M9 9']],
        'dial': [5, 0],
        'el': words,
        'en': words,
      }
      other = {key: 'Other <up> %s' % key for key in duo.OTHER} | {'steps': [['A <step>', 'to it']]}
      data['other'] = {'el': other, 'en': other}
      motto = {key: 'Motto <up> %s' % key for key in duo.MOTTO}
      data['motto'] = {'el': motto, 'en': motto}
      self.assertNotIn('duo-other', page)
      self.put_duo(json.dumps(data).encode())
      page = main()
      self.assertIn('Made &lt;up&gt; title', page)
      self.assertRegex(page, '<del>Other &lt;up&gt; word<')
      self.assertIn('Motto &lt;up&gt; text', page)
      self.assertIn('A &lt;step&gt;', page)
      self.assertEqual(page.count('data-duo-run='), 2)
      self.assertNotIn('data-run-replay', page)
      self.assertNotRegex(page, '[α-ωά-ώ]')
      self.assertEqual(self.client.get(self.at('duo') + 'link.png').mimetype, 'image/png')
      self.put_duo(json.dumps(self.duo_file()).encode())
    replay = self.client.get(self.at('duo') + 'replay.json').json['runs']
    self.assertEqual([run['special'] for run in replay], [False, False, True, False])

  # The marathons of one member --------------------------------------------------
  def put_rafters(self, raw):
    import io

    return self.client.post(
      self.at('rafters'),
      data={'rafters': (io.BytesIO(raw), 'rafters.json')},
      content_type='multipart/form-data',
      follow_redirects=True,
    )

  def rafters_file(self):
    import rafters

    words = {key: 'Made <up> %s' % key for key in rafters.WORDS}
    old = dict(self.a_run(1, '2010-05-04', 5000, pace=240), best={}, said='So <slow>')
    return {
      'until': '2026-06-30',
      'goal': 12600,
      'runs': [
        old,
        self.a_run(2, '2024-10-01', 5000, pace=250),
        self.a_run(3, '2024-11-10', 42200, pace=320),
        self.a_run(4, '2025-11-09', 42200, pace=290),
        self.a_run(5, '2026-01-09', 7000),
      ],
      'others': [{'at': '2026-02-01 10:00', 'kind': 'paddelball', 'm': 0, 's': 3600}],
      'words': {'el': words, 'en': words},
    }

  def test_rafters_starts_closed(self):
    import my_runs
    import rafters

    maker = self.make_user(my_runs.OWNER, admin=True)
    self.login(maker)
    self.assertEqual(self.client.get(self.at('rafters')).status_code, 404)  # nobody runs
    rider = self.make_user(rafters.RIDER)
    self.assertIn('name="rafters"', self.client.get(self.at('rafters')).get_data(as_text=True))
    self.login(rider)
    self.assertEqual(self.client.get(self.at('rafters')).status_code, 404)  # nothing there yet
    self.login(maker)
    raw = json.dumps(self.rafters_file()).encode()
    self.assertIn('5 runs are in.', self.put_rafters(raw).get_data(as_text=True))

    self.login(rider)
    response = self.client.get(self.at('rafters'))
    self.assertEqual(response.status_code, 200)
    self.assertIn('noindex', response.headers['X-Robots-Tag'])
    self.assertNotIn('name="rafters"', response.get_data(as_text=True))
    for lang in ('es', 'da'):  # the file's own words are in English there
      self.client.get('/lang/%s/' % lang)
      page = self.client.get(self.at('rafters')).get_data(as_text=True)
      self.assertIn('Made &lt;up&gt;', page)
      self.assertNotRegex(page.replace('Ελληνικά', ''), '[α-ωά-ώ]')
    self.client.get('/lang/el/')
    self.assertEqual(self.put_rafters(raw).status_code, 404)
    # For anybody else, the other admins too, it isn't there.
    for user_db in (None, self.alice, self.admin):
      self.client.get('/signout/')
      if user_db:
        self.login(user_db)
        self.assertEqual(self.put_rafters(raw).status_code, 404)
      self.assertEqual(self.client.get(self.at('rafters')).status_code, 404)
    self.assertNotIn(self.at('rafters'), self.client.get('/admin/hidden/').get_data(as_text=True))
    for url in ('/', '/clubs/', '/clubs/marathon/', '/whats-new/', '/%s/' % rafters.RIDER):
      self.assertNotIn(self.at('rafters'), self.client.get(url).get_data(as_text=True), url)
    self.assertNotIn(self.at('rafters'), self.client.get('/sitemap.xml').get_data(as_text=True))

  def test_rafters(self):
    from datetime import date
    from unittest import mock

    import my_runs
    import og_cards
    import rafters
    import slam_store

    rider = self.make_user(rafters.RIDER)
    rider.name = 'Carol Runner'
    rider.put()
    self.login(self.make_user(my_runs.OWNER, admin=True))
    for raw in (b'', b'{', b'{"runs": []}'):
      self.assertIn('This is not a file', self.put_rafters(raw).get_data(as_text=True))
    self.put_rafters(json.dumps(self.rafters_file()).encode())
    with mock.patch.object(slam_store, 'today', lambda: date(2025, 11, 19)):
      for lang in ('el', 'en'):
        self.client.get('/lang/%s/' % lang)
        page = self.client.get(self.at('rafters')).get_data(as_text=True)
        main = page[page.index('rafters-hero') : page.index('class="footer"')]
        self.assertIn('<b>10</b>', main)
        self.assertIn('Made &lt;up&gt; title', main)
        self.assertIn('So &lt;slow&gt;', main)
        self.assertNotIn('<slow>', main)
        self.assertEqual(main.count('data-race-lane='), 2)
        self.assertEqual(main.count('data-m='), 5)
        self.assertIn('data-limit="12600"', main)
        self.assertIn('Padel', main)
      self.assertIn('og:title" content="Carol Runner: 10 days without a marathon"', page)
      self.assertIn('og:image" content="http://localhost%slink.jpg"' % self.at('rafters'), page)
      draw = mock.patch.object(
        og_cards, 'rafters_card', autospec=True, side_effect=og_cards.rafters_card
      )
      with draw as card:
        self.client.get(self.at('rafters') + 'link.jpg')
      self.assertEqual(
        card.call_args.args[:-1],
        (
          *('Carol Runner', '42.195', '2024–2025', [('2024', '3:45:04'), ('2025', '3:23:58')]),
          *('Made <up> kicker', '10', 'μέρες χωρίς μαραθώνιο', None, (None, 'Carol Runner')),
        ),
      )
    self.assertNotRegex(main, '[α-ωά-ώ]')
    # The photo comes and goes with the file, and only the two see it.
    import base64

    self.assertNotIn('rafters-photo', main)
    file = dict(self.rafters_file(), photo=base64.b64encode(self.png()).decode())
    page = self.put_rafters(json.dumps(file).encode()).get_data(as_text=True)
    url = re.search(self.at('rafters') + r'[0-9a-f]{32}\.jpg', page)[0]
    self.assertEqual(self.client.get(url).mimetype, 'image/jpeg')
    self.assertEqual(self.client.get(self.at('rafters') + 'link.jpg').mimetype, 'image/jpeg')
    self.client.get('/signout/')
    self.login(self.alice)
    for picture in (url, self.at('rafters') + 'link.jpg'):
      self.assertEqual(self.client.get(picture).status_code, 404)
    self.login(self.model.User.get_by('username', my_runs.OWNER))
    for wrong in ('not base64', base64.b64encode(b'x').decode(), 7):
      page = self.put_rafters(json.dumps(dict(file, photo=wrong)).encode())
      self.assertIn('This is not a file', page.get_data(as_text=True))
    self.assertEqual(self.client.get(url).status_code, 200)
    self.put_rafters(json.dumps(self.rafters_file()).encode())
    self.assertEqual(self.client.get(url).status_code, 404)
    # Slower than the goal: there is nothing to play against it.
    self.put_rafters(json.dumps(dict(self.rafters_file(), goal=9000)).encode())
    self.assertNotIn('data-limit', self.client.get(self.at('rafters')).get_data(as_text=True))

  # The champion ------------------------------------------------------------------
  def put_champ(self, raw):
    import io

    return self.client.post(
      self.at('champ'),
      data={'champ': (io.BytesIO(raw), 'champ.json')},
      content_type='multipart/form-data',
      follow_redirects=True,
    )

  def champ_html(self):
    return self.client.get(self.at('champ')).get_data(as_text=True)

  def champ_file(self, match_id, **pictures):
    import base64
    import io

    from PIL import Image

    import champ

    webp = io.BytesIO()
    Image.new('RGBA', (30, 40)).save(webp, 'WEBP')
    kinds = {
      'jpg': self.jpeg((60, 40)),
      'webp': webp.getvalue(),
      'svg': b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 30"/>',
    }
    raws = {name: kinds[kind] for name, kind in champ.PICTURES.items()} | pictures
    words = {key: 'Made <up> %s' % key for key in champ.WORDS} | {'total': 'Made <up> {n} balls'}
    return {
      'match': match_id,
      'at': '2026-03-08T10:30',
      'each': 1000,
      'words': dict.fromkeys(champ.LANGS, words),
      'pictures': {name: base64.b64encode(raw).decode() for name, raw in raws.items()},
    }

  def play_the_champion(self):
    """Who made the page, who it is about and the ids of their matches: won, lost, won and
    level, in three weeks."""
    import champ
    import my_runs

    maker = self.make_user(my_runs.OWNER, admin=True)
    champion = self.make_user(champ.CHAMP)
    for day, other, sets1, sets2 in (
      (date(2026, 3, 1), self.alice, 3, 0),
      (date(2026, 3, 8), self.alice, 1, 3),
      (date(2026, 3, 8), self.bob, 3, 1),
      (date(2026, 3, 21), self.alice, 2, 2),
    ):
      self.submit(maker, champion, other, sets1, sets2, day=day)
    matches = self.model.Match.query().order(self.model.Match.date, self.model.Match.key)
    return maker, champion, [match_db.key.id() for match_db in matches]

  def test_champ_starts_closed(self):
    import champ
    import my_runs

    maker = self.make_user(my_runs.OWNER, admin=True)
    self.login(maker)
    page = self.at('champ')
    self.assertEqual(self.client.get(page).status_code, 404)  # nobody is on top
    champion = self.make_user(champ.CHAMP)
    self.assertEqual(self.client.get(page).status_code, 404)  # and has never played
    self.submit(maker, champion, self.alice, 3, 1, day=date(2026, 3, 1))
    raw = json.dumps(self.champ_file(1)).encode()

    self.login(maker)
    self.assertIn('name="champ"', self.client.get(page).get_data(as_text=True))
    self.assertIn('The champion is in.', self.put_champ(raw).get_data(as_text=True))
    self.assertIn('href="%s"' % page, self.client.get('/admin/hidden/').get_data(as_text=True))
    self.login(champion)
    response = self.client.get(page)
    self.assertEqual(response.status_code, 200)
    self.assertIn('noindex', response.headers['X-Robots-Tag'])
    html = response.get_data(as_text=True)
    self.assertNotIn('name="champ"', html)
    picture = re.search(page + r'figure-[0-9a-f]{32}\.webp', html)[0]
    self.assertEqual(self.client.get(picture).status_code, 200)
    self.assertEqual(self.put_champ(raw).status_code, 404)
    # For anybody else, the other admins too, it isn't there.
    for user_db in (None, self.alice, self.admin):
      self.client.get('/signout/')
      if user_db:
        self.login(user_db)
      for url in (page, picture):
        self.assertEqual(self.client.get(url).status_code, 404, url)
      self.assertEqual(self.put_champ(raw).status_code, 404)
    self.assertNotIn(page, self.client.get('/admin/hidden/').get_data(as_text=True))
    for url in ('/', '/records/', '/clubs/tennis/', '/whats-new/', '/%s/' % champ.CHAMP):
      self.assertNotIn(page, self.client.get(url).get_data(as_text=True), url)
    self.assertNotIn(page, self.client.get('/sitemap.xml').get_data(as_text=True))
    # Open, it is everybody's, and still nobody else's to change.
    self.share('champ')
    for user_db in (None, self.alice, self.admin):
      self.client.get('/signout/')
      if user_db:
        self.login(user_db)
      for url in (page, picture):
        self.assertEqual(self.client.get(url).status_code, 200, url)
      self.assertEqual(self.put_champ(raw).status_code, 404)

  def test_champ(self):
    import bet

    maker, champion, ids = self.play_the_champion()
    self.login(maker)

    def main(user_db=maker, lang='el'):
      self.login(user_db)
      self.client.get('/lang/%s/' % lang)
      page = self.client.get(self.at('champ')).get_data(as_text=True)
      return page[page.index('champ-hero') : page.index('class="footer"')]

    # Without a file it stands on its numbers.
    page = main()
    self.assertIn('is-print', page)
    self.assertNotIn('champ-day"', page)
    self.assertIn('1 από 3', page)
    shown = self.at('champ') + 'link.jpg'
    self.assertIn('og:image" content="http://localhost%s"' % shown, self.champ_html())
    self.assertIn('src="%s"' % shown, self.client.get('/admin/hidden/').get_data(as_text=True))
    good = self.champ_file(ids[1])
    for wrong in (
      b'',
      b'{',
      b'{"match": 1}',
      json.dumps(good | {'pictures': {}}).encode(),
      json.dumps(self.champ_file(ids[1], sign=b'<svg onload="x()"/>')).encode(),
      json.dumps(self.champ_file(ids[1], figure=self.jpeg((60, 40)))).encode(),
      json.dumps(self.champ_file(ids[1], photo=b'not a photo')).encode(),
    ):
      self.assertIn('This is not a file', self.put_champ(wrong).get_data(as_text=True))
      self.assertIn('is-print', main())

    self.put_champ(json.dumps(good).encode())
    for lang in ('el', 'en', 'es', 'da'):
      page = main(lang=lang)
      self.assertIn('Made &lt;up&gt; story', page)
      self.assertNotIn('<up>', page)
      # Played in three weeks, and each adds as much to the total.
      self.assertRegex(page, 'Made &lt;up&gt; 3[.,]?000 balls')
      self.assertIn('<dd>9–6</dd>', page)
      self.assertEqual(page.count('data-champ-flag'), page.count('data-champ-stop>'))
      if lang != 'el':
        self.assertNotRegex(page, '[α-ωά-ώ]', lang)
    self.assertIn('href="/match/%d/"' % ids[1], page)  # of the photo, and the one lost
    self.assertIn('/%d</small>' % bet.SIDES[1].goal, page)  # a bet that is on
    # The game is the other way around for the champion, who has nobody to challenge.
    page = main()
    self.assertIn('Δοκίμασε κι εσύ', page)
    self.assertIn('champ-bet-him', page)
    page = main(champion)
    self.assertIn('Δοκίμασε να χάσεις', page)
    self.assertNotIn('champ-bet-him', page)

    # The pictures have addresses of their own, which end with the next file.
    self.login(maker)
    page = self.champ_html()
    urls = {}
    for name, end, kind in (
      ('photo', 'jpg', 'jpeg'),
      ('share', 'jpg', 'jpeg'),
      ('figure', 'webp', 'webp'),
      ('front', 'svg', 'svg+xml'),
    ):
      urls[name] = re.search(self.at('champ') + name + r'-[0-9a-f]{32}\.' + end, page)[0]
      response = self.client.get(urls[name])
      self.assertEqual(response.mimetype, 'image/%s' % kind)
      self.assertIn("default-src 'none'", response.headers['Content-Security-Policy'])
      self.assertIn('private', response.headers['Cache-Control'])
      self.assertEqual(self.client.get(urls[name][: -len(end)] + 'png').status_code, 404)
    # A shared link has the picture of the file, and so does the list of the admin.
    self.assertIn('og:image" content="http://localhost%s"' % urls['share'], page)
    self.assertIn('og:image:type" content="image/jpeg"', page)
    listed = self.client.get('/admin/hidden/').get_data(as_text=True)
    self.assertIn('src="%s"' % urls['share'], listed)
    self.assertNotIn(shown, listed)
    self.put_champ(json.dumps(good).encode())
    for url in urls.values():
      self.assertEqual(self.client.get(url).status_code, 404, url)

  def test_the_axe_of_the_champion(self):
    """The first ball brings its second words, about the two halves of it that are on the
    court by then. champ.ts finds the parts by these names, and needs all of them."""
    maker, *_ = self.play_the_champion()
    self.login(maker)
    page = self.champ_html()
    says = json.loads(re.search("data-says='([^']+)'", page)[1])
    self.assertEqual(says[1], ['2', 'μισά μπαλάκια. Και τα δύο μέσα.'])
    self.assertEqual(says[-1][0], '0')
    for part in ('axe', 'edge', 'strings', 'ball', 'number', 'line', 'hit'):
      self.assertEqual(len(re.findall(r'data-champ-%s\b' % part, page)), 1, part)
    self.assertEqual(page.count('/seasons/ball.svg'), 2)

  def test_the_match_of_the_photo_leads_to_the_champion(self):
    import eggs

    maker, champion, ids = self.play_the_champion()
    page = self.at('champ')
    match, thumb = '/match/%d/' % ids[1], '/match/%d/thumb/' % ids[1]

    def seen(user_db, url=match):
      self.client.get('/signout/')
      if user_db:
        self.login(user_db)
      html = self.client.get(url).get_data(as_text=True)
      self.assertNotIn(page, html)  # nobody reads the address there
      return html.count('data-thumb="%sthumb/"' % url)

    # Nowhere without a file, which has the match.
    self.assertEqual(seen(maker), 0)
    self.assertEqual(self.client.post(thumb).status_code, 404)
    self.put_champ(json.dumps(self.champ_file(ids[1])).encode())
    for user_db in (maker, champion):
      self.assertEqual(seen(user_db), 1)
      self.assertEqual(self.client.post(thumb).json, {'url': page})
      self.assertEqual(self.client.get(thumb).status_code, 405)
      # Only there: not on another match, nor on the one of somebody else.
      for other in ids[0], ids[2], ids[3]:
        self.assertEqual(seen(user_db, '/match/%d/' % other), 0)
        self.assertEqual(self.client.post('/match/%d/thumb/' % other).status_code, 404)
    self.assertEqual(self.client.post('/match/1/thumb/').status_code, 404)
    # Whoever can't open the page hears nothing of it.
    for user_db in (None, self.alice, self.admin):
      self.assertEqual(seen(user_db), 0)
      self.assertEqual(self.client.post(thumb).status_code, 404)
    self.assertEqual(eggs.pages_of(self.alice.key.get()), {})

    self.share('champ')
    for user_db in (None, self.alice, champion):
      self.assertEqual(seen(user_db), 1)
      self.assertEqual(self.client.post(thumb).json, {'url': page})
    self.assertEqual(list(eggs.pages_of(self.alice.key.get())), ['champ'])
    self.assertEqual(eggs.pages_of(champion.key.get()), {})  # their own is no find
    self.eggs_for_admins_only()
    self.assertEqual(seen(self.alice), 0)
    self.assertEqual(self.client.post(thumb).status_code, 404)

  def band_file(self, records=1, photos=0):
    import base64

    import band

    langs = {'el': 'Ένα <b>', 'en': 'Some <b>'}
    words = {lang: dict.fromkeys(band.WORDS, text) for lang, text in langs.items()}
    for lang in words:
      words[lang]['buses'] = ['Bus "one" %s' % lang, "Bus 'two'"]
    song = {'title': 'La <la>', 's': 65, 'video': 'abc-EFG_123', 'note': langs}
    data = {
      'name': 'A <Name>',
      'band': 'The Band',
      'lettering': {'path': 'M0 0L9.5,-2z', 'width': 10, 'height': 2},
      'since': 2006,
      'house': '7',
      'door': '9X',
      'show': {'name': 'S', 'place': 'A <place>', 'date': '1.2.06', 'acts': ['An act', 'Next']},
      'words': words,
      'years': [{'year': 2006, 'text': langs}],
      'papers': [{'year': 2009, 'title': 'P', 'where': 'W', 'url': 'https://example.com/p'}],
      'records': [
        {'title': 'R', 'year': 2016, 'url': 'https://example.com/r', 'songs': [song]},
      ]
      * records,
      'people': [{'name': 'N', 'plays': langs}],
      'quote': {'text': 'Q', 'who': 'W', 'url': 'https://example.com/q'},
      'links': [{'name': 'L', 'icon': 'globe2', 'url': 'https://example.com/l'}],
      'photos': photos,
    }
    picture = base64.b64encode(self.png()).decode()
    return data | {'pictures': dict.fromkeys(band.pictures(data), picture)}

  def put_band(self, file):
    import io

    raw = file if isinstance(file, bytes) else json.dumps(file).encode()
    return self.client.post(
      self.at('band'),
      data={'band': (io.BytesIO(raw), 'band.json')},
      content_type='multipart/form-data',
      follow_redirects=True,
    )

  def test_band(self):
    from datetime import date
    from unittest import mock

    import my_runs
    import slam_store

    maker = self.make_user(my_runs.OWNER, admin=True)
    url = self.at('band')
    self.login(maker)
    self.assertIn('name="band"', self.client.get(url).get_data(as_text=True))
    self.assertIn('on stage', self.put_band(self.band_file(2)).get_data(as_text=True))
    listed = self.client.get('/admin/hidden/').get_data(as_text=True)
    self.assertIn('href="%s"' % url, listed)
    self.assertRegex(listed, r'src="%sshare-[0-9a-f]{32}\.jpg"' % url)
    with mock.patch.object(slam_store, 'today', lambda: date(2026, 12, 27)):
      for lang in ('el', 'es', 'da', 'en'):
        self.client.get('/lang/%s/' % lang)
        response = self.client.get(url)
        page = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn('noindex', response.headers['X-Robots-Tag'])
        self.assertIn('<strong>20</strong>', page)
        self.assertIn('A &lt;place&gt;', page)
        self.assertIn('A &lt;Name&gt;', page)
        self.assertIn('La &lt;la&gt;', page)
        self.assertIn('1:05', page)
        self.assertNotIn('<la>', page)
        self.assertEqual(page.count('data-band-record'), 2)
        self.assertNotIn('<iframe', page)  # nothing plays before they tap a song
        # It is about somebody else: the footer names nobody.
        self.assertNotIn('Lipis', page[page.index('class="footer"') :])
        if lang != 'el':  # the file's own words are in English there
          main = page[page.index('band-hero') : page.index('class="footer"')]
          self.assertNotRegex(main, '[α-ωά-ώ]')
    picture = url + r'%s-[0-9a-f]{32}\.jpg'
    share = re.search('property="og:image" content="[^"]*(%s)"' % (picture % 'share'), page)[1]
    self.assertIn('property="og:image:type" content="image/jpeg"', page)
    self.assertEqual(self.client.get(share).mimetype, 'image/jpeg')
    self.assertEqual(self.client.get(url + 'share-x.jpg').status_code, 404)
    for other in ('/', '/clubs/', '/whats-new/', '/sitemap.xml'):
      self.assertNotIn(url, self.client.get(other).get_data(as_text=True), other)

    # A new file takes the place of the old one, with its pictures.
    cover = re.search(picture % 'cover1', page)[0]
    self.assertEqual(self.client.get(cover).status_code, 200)
    self.put_band(self.band_file())
    self.assertEqual(self.client.get(cover).status_code, 404)
    self.assertEqual(self.client.get(share).status_code, 404)

    # A file may have the first photo in other light too.
    file = self.band_file()
    hero = file['pictures']['hero']
    file['pictures'] |= {'off': hero, 'blue': hero, 'green': hero}
    page = self.put_band(file).get_data(as_text=True)
    self.assertEqual(re.findall(r'band-light is-(\w+)', page), ['blue', 'off'])
    self.assertEqual(self.client.get(re.search(picture % 'off', page)[0]).status_code, 200)
    # One that was saved before that has only the photo.
    file_db = self.model.RunLog.get_by_id('band')
    del file_db.data['lights']
    file_db.put()
    page = self.client.get(url).get_data(as_text=True)
    self.assertNotIn('band-light', page)
    self.assertRegex(page, picture % 'hero')

    # For anybody else, the other admins too, it isn't there.
    share = re.search(picture % 'share', page)[0]
    cover = re.search(picture % 'cover0', page)[0]
    for user_db in (None, self.alice, self.admin):
      self.client.get('/signout/')
      if user_db:
        self.login(user_db)
        self.assertEqual(self.put_band(self.band_file()).status_code, 404)
      for part in (url, share, cover):
        self.assertEqual(self.client.get(part).status_code, 404)

    # It is about somebody without an account, so its maker has the switch. Then all see
    # all of it, but only its maker can change it.
    save = '/profile/page/band/'
    for user_db in (self.alice, self.admin):
      self.login(user_db)
      self.assertEqual(self.client.post(save, data={'open': '1'}).status_code, 404)
    self.login(maker)
    self.assertIn('Private: only you see it, and whoever gets a link from you.', page)
    self.assertIn('name="open" value="1" role="switch" aria-checked="false"', page)
    self.assertEqual(self.client.post(save, data={'open': '1'}).location, url)
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('Public: whoever has the address can open it.', page)
    self.assertIn('name="open" value="0" role="switch" aria-checked="true"', page)
    for user_db in (None, self.alice, self.admin):
      self.client.get('/signout/')
      if user_db:
        self.login(user_db)
        self.assertEqual(self.put_band(self.band_file()).status_code, 404)
      page = self.client.get(url).get_data(as_text=True)
      for hidden in ('name="band"', 'secret-bar', 'Lipis', '/@'):
        self.assertNotIn(hidden, page)
      for part in (share, cover):
        self.assertEqual(self.client.get(part).status_code, 200)

  def test_the_bus_of_the_band(self):
    import my_runs

    maker = self.make_user(my_runs.OWNER, admin=True)
    stage = self.at('band')
    bus = stage + 'bus/'
    self.login(self.admin)
    self.assertEqual(self.client.get(bus).status_code, 404)  # nothing there yet
    self.client.get('/signout/')
    self.login(maker)
    self.assertEqual(self.client.get(bus).location, stage)  # where its file goes
    self.assertEqual(self.client.get(stage + 'link.jpg').mimetype, 'image/jpeg')
    self.assertIn(stage + 'link.jpg"', self.client.get(stage).get_data(as_text=True))
    page = self.put_band(self.band_file(photos=2)).get_data(as_text=True)
    cover = re.search(stage + r'cover0-[0-9a-f]{32}\.jpg', page)[0]
    # It is a game: the page of the band doesn't link to it.
    self.assertIn('data-bus="%s"' % bus, page)
    self.assertNotIn('href="%s"' % bus, page)
    self.assertNotIn(bus + 'photo', page)

    for user_db in (maker, self.admin):
      self.client.get('/signout/')
      self.login(user_db)
      response = self.client.get(bus)
      self.assertIn('noindex', response.headers['X-Robots-Tag'])
      page = response.get_data(as_text=True)
      photos = re.findall(bus + r'photo\d-[0-9a-f]{32}\.jpg', page)
      names = [url.removeprefix(bus)[:6] for url in photos]
      self.assertEqual(names, ['photo0', 'photo1'])
      self.assertEqual(self.client.get(photos[1]).mimetype, 'image/jpeg')
      # Only what hangs in there.
      self.assertEqual(self.client.get(cover.replace(stage, bus)).status_code, 404)
      self.assertNotIn('Lipis', page[page.index('class="footer"') :])
      # The admins see the bus, not the page of the band.
      self.assertEqual('href="%s"' % stage in page, user_db == maker)
      self.assertNotIn('secret-bar', page)  # nor whose page it is
      for picture in (cover, stage + 'link.jpg'):
        status = 200 if user_db == maker else 404
        self.assertEqual(self.client.get(picture).status_code, status, picture)
      self.assertIn('og:image" content="http://localhost%slink.jpg"' % bus, page)
      self.assertEqual(self.client.get(bus + 'link.jpg').mimetype, 'image/jpeg')
      self.assertIn('href="%s"' % bus, self.client.get('/admin/hidden/').get_data(as_text=True))
      for url in ('/', '/clubs/', '/whats-new/', '/sitemap.xml'):
        self.assertNotIn(bus, self.client.get(url).get_data(as_text=True), url)
    for user_db in (None, self.alice):
      self.client.get('/signout/')
      if user_db:
        self.login(user_db)
      for url in (bus, bus + 'link.jpg', *photos):
        self.assertEqual(self.client.get(url).status_code, 404)

    # Whoever gets into the page of the band can win the game.
    self.share('band')
    self.client.get('/signout/')
    for url in (bus, *photos):
      self.assertEqual(self.client.get(url).status_code, 200)
    self.assertIn('href="%s"' % stage, self.client.get(bus).get_data(as_text=True))
    self.assertNotIn('Lipis', self.client.get(bus).get_data(as_text=True))

  def test_a_wrong_band_file(self):
    import my_runs

    self.login(self.make_user(my_runs.OWNER, admin=True))
    good = self.band_file()
    song = good['records'][0]['songs'][0]
    bad = (
      b'',
      b'{',
      b'[]',
      dict(good, records=[]),
      dict(good, words={'en': good['words']['en']}),
      dict(good, pictures={}),
      dict(good, pictures=dict(good['pictures'], hero='eA==')),
      dict(good, links=[{'name': 'L', 'icon': 'x', 'url': 'javascript:alert(1)'}]),
      dict(good, links=[{'name': 'L', 'icon': 'x"', 'url': 'https://example.com/'}]),
      dict(good, records=[dict(good['records'][0], songs=[dict(song, video='"><script>')])]),
      dict(good, lettering=dict(good['lettering'], path='M0 0"><script>')),
      dict(good, show=dict(good['show'], acts=[''])),
      dict(good, photos=1),  # and no picture of it
    )
    for file in bad:
      self.assertIn('This is not a file', self.put_band(file).get_data(as_text=True))

  def test_the_link_of_the_road_shares_its_routes(self):
    from unittest import mock

    import avatars
    import my_runs
    import og_image
    import photo
    import road

    def tag(name):
      """What a chat app finds, as it isn't signed in."""
      self.client.get('/signout/')
      html = self.client.get(self.at('road'), headers={'User-Agent': 'WhatsApp/2'}).get_data(
        as_text=True
      )
      return re.search(r'property="og:%s" content="([^"]+)"' % name, html)[1]

    link = lambda: tag('image').removeprefix('http://localhost')
    self.share('road')
    friend = self.make_user(my_runs.OWNER, admin=True)
    self.member_of(road.RIDER, name='Full Name', nickname='Nick')
    face = photo.square_jpeg(self._image((60, 60)).getvalue())
    with (
      mock.patch.object(avatars, 'one', return_value=face) as faces,
      mock.patch.object(og_image, 'routes_card', wraps=og_image.routes_card) as card,
    ):
      self.login(friend)
      runs = [self.a_run(1, '2025-06-01', 10000), self.a_run(2, '2025-06-08', 42200)]
      self.put_road(runs, [self.a_ride(3, '2025-06-02', 90000)])
      first = link()
      self.assertIn('link.png?v=', first)
      self.assertIn('Full Name: 142 χλμ. με τα πόδια και με το ποδήλατο', tag('title'))
      self.assertIn('2 τρεξίματα και 1 ποδηλατάδες', tag('description'))
      picture = self.client.get(first)
      self.assertEqual((picture.status_code, picture.mimetype), (200, 'image/png'))
      # It was drawn with the file and is only read from then on.
      self.assertEqual(card.call_count, 1)
      self.assertEqual(len(card.call_args.args[0]), 3)
      words = card.call_args.kwargs
      self.assertEqual((words['name'], words['big']), ('Full Name', '142'))
      self.assertEqual(faces.call_args.args[0].username, road.RIDER)
      self.assertEqual(words['line'], '2 τρεξίματα, 1 ποδηλατάδες')
      # A new file has a new one, at an address that the chat apps don't know yet.
      self.login(friend)
      self.put_road(runs[:1])
      self.assertNotEqual(link(), first)
      self.assertEqual(card.call_count, 2)
      self.assertEqual(self.model.RunPicture.query().count(), 1)

  def test_big3(self):
    import collections

    import big3
    import legends

    self.assertEqual(len(big3.MATCHES), 150)
    self.assertEqual(
      [match.year for match in big3.MATCHES], sorted(match.year for match in big3.MATCHES)
    )
    won = collections.Counter((match.winner, match.loser) for match in big3.MATCHES)
    self.assertEqual((won['rafa', 'nole'], won['nole', 'rafa']), (29, 31))
    self.assertEqual((won['nole', 'roger'], won['roger', 'nole']), (27, 23))
    self.assertEqual((won['rafa', 'roger'], won['roger', 'rafa']), legends.FEDAL_SCORE)
    for _, surface, rafa, roger in legends.FEDAL_SURFACES:
      on = [m for m in big3.MATCHES if m.surface == surface and 'nole' not in (m.winner, m.loser)]
      wins = sum(match.winner == 'rafa' for match in on)
      self.assertEqual((wins, len(on) - wins), (rafa, roger))
    for match in big3.MATCHES:
      if 'RET' not in match.score:
        sets = [[int(games) for games in one.split('-')] for one in match.score.split()]
        self.assertGreater(sum(a > b for a, b in sets), len(sets) / 2, match)
    self.assertEqual([row['key'] for row in big3.table()], ['nole', 'rafa', 'roger'])
    self.assertEqual((big3.SLAMS_WON, big3.SLAMS_PLAYED), (66, 81))
    self.assertEqual((big3.longest_run(), big3.CLEAN_YEARS), (18, 8))
    self.assertEqual([sum(won.values()) for _, _, won, _ in big3.SHARES], [66, 104, 13, 18])
    self.assertEqual((big3.TROPHIES, big3.TROPHIES_PLAYED), (183, 288))
    self.assertEqual((len(big3.THE_REST), sum(count for _, count in big3.THE_REST)), (10, 15))
    self.assertLessEqual(set(big3.WITHOUT_THEM), set(big3.OTHERS))
    self.assertEqual(set(big3.OTHER_FLAGS), set(big3.OTHERS.values()))
    for lang in ('el', 'en'):
      self.client.get('/lang/%s/' % lang)
      response = self.client.get('/big3/')
      self.assertEqual(response.headers['X-Robots-Tag'], 'noindex, nofollow')
      page = response.get_data(as_text=True)
      self.assertIn('content="noindex, nofollow"', page)
      self.assertEqual(page.count('class="b3-tile'), 150)
      # Two numbers in each of the 6 cells, 3 totals and 3 lanes.
      self.assertEqual(page.count('class="b3-score"'), 24)
      self.assertIn('Andy Murray', page)
      self.assertIn('id="%s" class="gie-single"' % big3.PHOTO['id'], page)
      self.assertIn('data-b3-quiz', page)
      for flag in (*big3.FLAGS.values(), *big3.OTHER_FLAGS.values()):
        self.assertIn('fi-%s ' % flag, page)
      if lang == 'en':
        main = page[page.index('class="row legend') : page.index('class="footer"')]
        self.assertNotRegex(main, '[α-ωά-ώ]')
    self.assertTrue(self.client.get('/big-3/').headers['Location'].endswith('/big3/'))
    self.assert_old_picture('/og/legend/big3')

  def test_legends_are_hidden(self):
    import legends

    for path in (
      '/',
      '/whats-new/',
      '/history/',
      '/clubs/',
      '/clubs/chess/',
      '/rules/',
      '/sitemap.xml',
      '/rafa/',
    ):
      page = self.client.get(path).get_data(as_text=True)
      for key in (
        *legends.ALL,
        'novak',
        'carlsen',
        'garry',
        'hansen',
        'crossover',
        'big3',
        'big-3',
      ):
        self.assertNotIn('href="/%s/' % key, page, '%s on %s' % (key, path))
        self.assertNotIn('<loc>http://localhost/%s/' % key, page)

  def eggs_for_admins_only(self):
    """The easter eggs with the switch that hides them turned on."""
    from unittest import mock

    import eggs

    hidden = mock.patch.object(eggs, 'ADMINS_ONLY', True)
    hidden.start()
    self.addCleanup(hidden.stop)

  def test_eggs_are_for_everyone(self):
    from unittest import mock

    import eggs

    self.submit(self.admin, self.alice, self.bob, 3, 0)
    match_db = self.model.Match.query().get()
    with mock.patch.object(eggs, 'rabbit_is_out', return_value=True):
      for user_db in (None, self.alice):
        if user_db:
          self.login(user_db)
        else:
          self.client.get('/signout/')
        for path, mark in (
          ('/', 'data-eggs'),
          ('/match/%d/' % match_db.key.id(), 'data-bagel'),
          ('/clubs/agents/', 'data-rabbit'),
          ('/418/', 'data-teapot'),
        ):
          self.assertIn(mark, self.client.get(path).get_data(as_text=True), path)
        # The page that opens at half of them still waits.
        self.assertEqual(self.client.get('/potato/').status_code, 404)

  def test_eggs_can_be_for_the_admins_only(self):
    from unittest import mock

    import eggs

    self.eggs_for_admins_only()
    self.submit(self.admin, self.alice, self.bob, 3, 0)
    match_db = self.model.Match.query().get()
    self.join_agents(self.alice)
    pages = ('/', '/match/%d/' % match_db.key.id(), '/clubs/agents/')
    with mock.patch.object(eggs, 'rabbit_is_out', return_value=True):
      for user_db in (None, self.alice):
        if user_db:
          self.login(user_db)
        else:
          self.client.get('/signout/')
        for path in pages:
          page = self.client.get(path).get_data(as_text=True)
          for mark in ('data-eggs', 'data-bagel', 'data-rabbit'):
            self.assertNotIn(mark, page, '%s on %s' % (mark, path))
        self.assertEqual(self.client.get('/potato/').status_code, 404)
      self.assertEqual(self.client.post('/profile/egg/potato/').status_code, 404)
      # The photos in the tour are everybody's.
      self.assertEqual(self.client.post('/profile/egg/tour/').status_code, 200)
      self.login(self.admin)
      found = ''.join(self.client.get(path).get_data(as_text=True) for path in pages)
      for mark in ('data-eggs', 'data-bagel', 'data-rabbit'):
        self.assertIn(mark, found)
      self.assertEqual(self.client.post('/profile/egg/potato/').status_code, 200)
      self.assertEqual(self.client.get('/potato/').status_code, 200)

  def test_a_teapot_does_not_brew_coffee(self):
    # The 418 is there for everyone who asks. No page links to it.
    for path in ('/coffee/', '/418/'):
      response = self.client.get(path)
      self.assertEqual(response.status_code, 418, path)
      page = response.get_data(as_text=True)
      self.assertIn('class="teapot"', page)
      self.assertIn('Είμαι τσαγιέρα', page)
      self.assertIn('/og/teapot.jpg"', page)
      # A chat shows no picture of an error.
      chat = {'User-Agent': 'WhatsApp/2.26.10.5 A'}
      response = self.client.get(path, headers=chat)
      self.assertEqual(response.status_code, 200, path)
      self.assertIn('/og/teapot.jpg"', response.get_data(as_text=True))
      self.assertEqual(self.client.get('/no/such/page/', headers=chat).status_code, 404)
    self.assertNotIn('teapot', self.client.get('/no/such/page/').get_data(as_text=True))
    # Where it used to be.
    self.assertTrue(self.client.get('/teapot/').headers['Location'].endswith('/418/'))
    with self.app.test_request_context('/'):
      self.assertTrue(self.model.User.is_username_reserved('coffee'))
      self.assertTrue(self.model.User.is_username_reserved('teapot'))
    for path in ('/', '/clubs/', '/rules/', '/tour/', '/sitemap.xml', '/robots.txt'):
      listed = self.client.get(path).get_data(as_text=True)
      self.assertNotIn('coffee', listed, path)
      self.assertNotIn('teapot', listed, path)
      self.assertNotIn('/418/', listed, path)
    # Its egg, the tea it pours, goes by the rule of all the eggs.
    self.eggs_for_admins_only()
    self.login(self.alice)
    self.assertNotIn('data-teapot', self.client.get('/coffee/').get_data(as_text=True))
    self.assertEqual(self.client.post('/profile/egg/teapot/').status_code, 404)
    self.login(self.admin)
    self.assertIn('data-teapot', self.client.get('/coffee/').get_data(as_text=True))
    self.assertEqual(self.client.post('/profile/egg/teapot/').get_json(), {})
    self.assertIn('teapot', self.admin.key.get().eggs)

  def test_eggs_found_show_only_in_the_admin(self):
    import eggs

    self.assertEqual(self.client.post('/profile/egg/potato/').status_code, 302)  # a visitor
    self.login(self.alice)
    for egg in ('potato', '2008', 'potato'):
      self.assertEqual(self.client.post('/profile/egg/%s/' % egg).get_json(), {})
    self.assertEqual(self.client.post('/profile/egg/nothing/').status_code, 404)
    self.assertEqual(self.client.get('/profile/egg/potato/').status_code, 405)
    alice = self.alice.key.get()
    self.assertEqual(set(alice.eggs), {'potato', '2008'})
    self.assertEqual(self.bob.key.get().eggs, {})
    for path in ('/profile/', '/alice/'):
      page = self.client.get(path).get_data(as_text=True)
      self.assertNotIn('🥚', page)
      self.assertNotIn('tag-egg', page)
    self.login(self.admin)
    page = self.client.get('/admin/user/').get_data(as_text=True)
    self.assertEqual(page.count('🥚 2'), 1)
    self.assertEqual(page.count('🥚'), 1)
    page = self.client.get('/admin/user/%d/update/' % alice.key.id()).get_data(as_text=True)
    self.assertIn('2 of %d' % len(eggs.EGGS), ' '.join(page.split()))
    self.assertIn('The potato', page)

  def test_finding_half_the_eggs_opens_the_hidden_page(self):
    import eggs
    import i18n

    for egg in eggs.EGGS.values():
      self.assertIn(egg.how, i18n.EN)
    self.client.get('/lang/en/')
    self.login(self.alice)
    names = list(eggs.EGGS)
    self.assertAlmostEqual(eggs.OPENS_AT, len(names) / 2, delta=3)
    half = eggs.OPENS_AT - 1
    for egg in names[:half]:
      self.assertEqual(self.client.post('/profile/egg/%s/' % egg).get_json(), {})
    # Not yet: no page, no badge.
    self.assertEqual(self.client.get('/potato/').status_code, 404)
    self.assertNotIn('tag-egg', self.client.get('/profile/').get_data(as_text=True))
    seventh = self.client.post('/profile/egg/%s/' % names[half]).get_json()
    self.assertEqual((seventh['url'], seventh['text']), ('/potato/', 'You found half of them.'))
    self.assertIn('class="tag-egg"', self.client.get('/profile/').get_data(as_text=True))
    page = self.client.get('/potato/').get_data(as_text=True)
    self.assertIn('You found %d of %d' % (eggs.OPENS_AT, len(names)), page)
    self.assertNotIn('admin.', page)
    self.assertEqual(page.count('class="is-found"'), eggs.OPENS_AT)
    self.assertIn('Nobody yet.', page)  # the list is for all of them
    for egg in names[eggs.OPENS_AT :]:
      self.assertNotIn(i18n.EN[eggs.EGGS[egg].how], page)  # the rest stay secret
    for egg in names[half + 1 : -1]:
      self.assertEqual(self.client.post('/profile/egg/%s/' % egg).get_json(), {})
    last = self.client.post('/profile/egg/%s/' % names[-1]).get_json()
    self.assertEqual(last['url'], '/potato/')
    self.assertEqual(last['text'], 'You found them all.')
    self.assertEqual(self.client.post('/profile/egg/%s/' % names[-1]).get_json(), {})  # once
    response = self.client.get('/potato/')
    self.assertEqual(response.headers['X-Robots-Tag'], 'noindex, nofollow')
    page = response.get_data(as_text=True)
    self.assertIn('The first one to do it.', page)
    self.assertEqual(page.count('class="is-found"'), len(names))
    main = page[page.index('class="row history-page egg-page"') : page.index('class="footer"')]
    self.assertNotRegex(main, '[α-ωά-ώ]')
    # The badge is on their own pages, and only they see it.
    for path in ('/profile/', '/alice/'):
      self.assertIn(
        'class="tag-egg"><a href="/potato/"', self.client.get(path).get_data(as_text=True)
      )
    for user_db in (self.bob, None):
      if user_db:
        self.login(user_db)
      else:
        self.client.get('/signout/')
      self.assertNotIn('tag-egg', self.client.get('/alice/').get_data(as_text=True))
      self.assertEqual(self.client.get('/potato/').status_code, 404)
      for path in ('/', '/clubs/', '/whats-new/', '/sitemap.xml', '/alice/'):
        self.assertNotIn('/potato/', self.client.get(path).get_data(as_text=True), path)
    # The second one to find them all is number 2, and an admin who hasn't
    # sees the page with what is still missing kept secret.
    self.login(self.bob)
    for egg in names:
      self.client.post('/profile/egg/%s/' % egg)
    self.assertIn('Number 2 to do it.', self.client.get('/potato/').get_data(as_text=True))
    self.login(self.admin)
    self.client.post('/profile/egg/potato/')
    page = self.client.get('/potato/').get_data(as_text=True)
    self.assertIn('You have found 1 of %d.' % len(names), page)
    self.assertEqual(page.count('class="is-found"'), 1)
    self.assertNotIn('greedisgood', page)

  def test_admin_page_with_every_egg(self):
    import eggs

    self.submit(self.admin, self.alice, self.bob, 3, 0)
    match_db = self.model.Match.query().get()
    self.login(self.alice)
    self.client.post('/profile/egg/potato/')
    self.assertNotEqual(self.client.get('/admin/eggs/').status_code, 200)
    self.login(self.admin)
    page = self.client.get('/admin/eggs/').get_data(as_text=True)
    for egg in eggs.EGGS.values():
      self.assertIn('<h3>%s</h3>' % egg.name, page)
    self.assertEqual(page.count('<section class="egg-card is-found"'), 1)
    self.assertIn('1 of %d' % len(eggs.EGGS), page)
    self.assertIn('href="/match/%d/"' % match_db.key.id(), page)  # the latest bagel
    self.assertIn('/admin/eggs/', self.client.get('/admin/').get_data(as_text=True))

  def rally_day(self):
    """Today, which a test can't have change on it at midnight in Greece."""
    from unittest import mock

    import slam_store

    pinned = mock.patch.object(slam_store, 'today', return_value=date.today())
    pinned.start()
    self.addCleanup(pinned.stop)
    return date.today()

  def rally_marks(self, *paths):
    """[(look, surface, text)] of the marks of the rally on these pages."""
    pages = ''.join(self.client.get(path).get_data(as_text=True) for path in paths)
    return re.findall(r'data-rally="(\w+)" data-surface="(\w+)" data-text="([^"]*)"', pages)

  def rally_stop(self, stop):
    return self.client.post('/profile/rally/%d/' % stop).status_code

  def test_rally(self):
    import eggs

    today = self.rally_day()
    self.submit(self.admin, self.alice, self.bob, 2, 1, day=today - timedelta(400), surface='clay')
    match_db = self.model.Match.query().get()
    self.submit(self.admin, self.alice, self.carol, 2, 0, day=today - timedelta(30))
    everywhere = '/', '/alice/bob/', '/bob/alice/', '/match/%d/' % match_db.key.id()
    old, worn, new = ('old', 'clay', '400'), ('worn', 'clay', 'Ρεβάνς;'), ('new', 'hard', '400')

    # Nothing for a visitor, for a member of another club, or for whoever hasn't played.
    self.client.get('/signout/')
    self.assertEqual(self.rally_marks(*everywhere), [])
    self.assertEqual(self.rally_stop(1), 302)
    for user_db in (self.member_of('neo', 'agents'), self.make_user('dave')):
      self.login(user_db)
      self.assertEqual(self.rally_marks('/clubs/tennis/', *everywhere), [])
      self.assertEqual(self.rally_stop(1), 404)

    self.login(self.alice)
    self.assertRegex(
      self.client.get('/').get_data(as_text=True), r'Ανενεργοί\s*<span class="rally"'
    )
    self.assertEqual(self.rally_marks(*everywhere), [old])
    self.assertEqual([self.rally_stop(stop) for stop in (0, 2, 3, 4)], [404] * 4)
    self.assertEqual(self.client.get('/profile/rally/1/').status_code, 405)
    self.assertEqual(self.rally_stop(1), 200)
    self.assertEqual(self.rally_marks(*everywhere), [old, worn, worn, worn])
    self.assertEqual([self.rally_stop(stop) for stop in (3, 2, 3)], [404, 200, 404])

    # What is on a page is only for the one it is written for.
    self.login(self.bob)
    self.assertEqual(self.rally_marks(*everywhere), [old])
    self.submit(self.bob, self.bob, self.alice, 3, 2)
    self.login(self.alice)
    self.assertEqual(self.rally_marks('/'), [old, new])
    self.assertEqual(self.rally_marks('/alice/bob/'), [new, worn])
    self.assertEqual(self.rally_stop(3), 200)
    self.assertEqual(self.rally_marks(*everywhere), [('can', 'hard', '400')])

    # Kept with the easter eggs, and none of them.
    alice = self.alice.key.get()
    self.assertEqual(alice.eggs, {'tennis:%d' % stop: today.isoformat() for stop in (1, 2, 3)})
    self.assertEqual((eggs.count(alice), eggs.pages_of(alice), eggs.found_by(alice)), (0, {}, []))
    self.eggs_for_admins_only()
    self.assertEqual(self.rally_marks(*everywhere), [])
    self.assertEqual(self.rally_stop(1), 404)

  def test_rally_stays_out_of_the_lists_kept_for_everybody(self):
    today = self.rally_day()
    self.submit(self.admin, self.alice, self.bob, 2, 1, day=today - timedelta(800))
    self.submit(self.admin, self.alice, self.bob, 2, 1, day=today - timedelta(40))
    last_db = self.model.Match.query().order(-self.model.Match.date).get()
    for days in range(5, 36):  # so many that their last one is with the older ones
      self.model.Match(
        user_key=self.admin.key,
        date=today - timedelta(days),
        player1_key=self.bob.key,
        player2_key=self.carol.key,
        player1_sets=2,
      ).put()
    alice = self.alice.key.get()
    days = {'tennis:1': today - timedelta(50), 'tennis:2': today - timedelta(45)}
    alice.eggs = {stop: day.isoformat() for stop, day in days.items()}
    alice.put()
    self.login(self.alice)
    page = self.client.get('/?all=1').get_data(as_text=True)
    self.assertIn('/match/%d/' % last_db.key.id(), page)
    self.assertNotIn('data-rally="new"', page)
    for path in ('/match/%d/' % last_db.key.id(), '/alice/bob/'):
      self.assertIn(('new', 'hard', '760'), self.rally_marks(path))

  def test_rally_in_the_admin(self):
    today = self.rally_day()
    self.submit(self.admin, self.alice, self.bob, 2, 1, day=today - timedelta(400))
    self.submit(self.admin, self.carol, self.bob, 2, 1, day=today - timedelta(300))
    self.submit(self.admin, self.alice, self.bob, 2, 1, day=today - timedelta(3))
    self.login(self.admin)
    page = self.client.get('/admin/eggs/').get_data(as_text=True)
    self.assertIn('Nobody has started yet.', page)
    for user_db, stops in ((self.carol, (20,)), (self.alice, (10, 8, 2))):
      user_db = user_db.key.get()
      user_db.eggs = {
        'tennis:%d' % stop: (today - timedelta(days)).isoformat()
        for stop, days in enumerate(stops, 1)
      }
      user_db.put()
    page = ' '.join(self.client.get('/admin/eggs/').get_data(as_text=True).split())
    self.assertNotIn('Nobody has started yet.', page)
    self.assertIn('Nobody has found one yet.', page)  # it isn't one of the eggs
    self.assertRegex(page, r'<b>Alice</b> <span>7 days</span>.*<b>Carol</b> <span>1 of 3</span>')
    self.assertEqual(page.count('<span class="is-found">'), 4)
    self.login(self.alice)
    self.assertNotEqual(self.client.get('/admin/eggs/').status_code, 200)

  def test_the_admin_page_knows_every_egg_and_word(self):
    import unicodedata

    import eggs

    items = [item for _, _, items in eggs.GUIDE for item in items]
    self.assertEqual(sorted(key for key, *_ in items), sorted(eggs.EGGS))
    words = {key for key, how, _, _ in items if not how} | set(eggs.TEAPOT_WORDS)
    words |= {word for *_, spellings in items for word in spellings}
    plain = {
      re.sub('[\u0300-\u036f ]', '', unicodedata.normalize('NFD', word)).replace('ς', 'σ')
      for word in words
    }
    path = os.path.join(os.path.dirname(eggs.__file__), 'static/src/script/site/eggs.ts')
    with open(path, encoding='utf-8') as script:
      listed = script.read().split('const WORDS = new Map', 1)[1].split(']);', 1)[0]
    listed = {word.replace('ς', 'σ') for word in re.findall(r"^  \['([^']+)'", listed, re.M)}
    self.assertEqual(plain, listed)

  def test_every_egg_is_one_the_script_reports(self):
    import eggs

    source = ''
    for name in ('eggs', 'gus'):
      path = 'static/src/script/site/%s.ts' % name
      with open(os.path.join(os.path.dirname(eggs.__file__), path), encoding='utf-8') as script:
        source += script.read()
    names = re.findall(r"(?:found|word)\(\s*'(\w+)'", source)
    self.assertEqual(set(names), set(eggs.EGGS))

  def test_bagel_for_a_heavy_loss(self):
    import eggs

    for sets1, sets2, comments, has in (
      (3, 0, '', True),
      (0, 4, '', True),
      (2, 0, '', False),
      (3, 1, '', False),
      (1, 0, '6-0, sorry', True),
      (1, 0, 'Bagel!', True),
      (1, 0, 'ένα 0-6 και πάμε', True),
      (1, 0, '16-0 στα 2026-01-05', False),
    ):
      self.submit(self.admin, self.alice, self.bob, sets1, sets2, comments=comments)
      match_db = self.model.Match.query().order(-self.model.Match.created).get()
      self.assertEqual(eggs.bagel(match_db), has, (sets1, sets2, comments))
      page = self.client.get('/match/%d/' % match_db.key.id()).get_data(as_text=True)
      self.assertEqual(page.count('data-bagel'), int(has))

  def test_white_rabbit_on_wednesday_nights(self):
    from datetime import datetime
    from unittest import mock

    import eggs
    import i18n

    # Wednesday 13 January 2027, 22:00 in Greece is 20:00 UTC.
    self.assertFalse(eggs.rabbit_is_out(datetime(2027, 1, 13, 19, 59)))
    self.assertTrue(eggs.rabbit_is_out(datetime(2027, 1, 13, 20, 0)))
    self.assertTrue(eggs.rabbit_is_out(datetime(2027, 1, 13, 23, 59)))
    self.assertFalse(eggs.rabbit_is_out(datetime(2027, 1, 14, 0, 1)))
    # One word a night, also past midnight, and all of them have English.
    self.assertEqual(
      eggs.shaman_says(datetime(2027, 1, 13, 20, 0)),
      eggs.shaman_says(datetime(2027, 1, 13, 23, 59)),
    )
    for text in eggs.SHAMAN_SAYS:
      self.assertIn(text, i18n.EN)
    self.join_agents(self.alice)
    self.client.get('/lang/en/')
    with mock.patch.object(eggs, 'rabbit_is_out', return_value=False):
      self.assertNotIn('data-rabbit', self.client.get('/clubs/agents/').get_data(as_text=True))
    with mock.patch.object(eggs, 'rabbit_is_out', return_value=True):
      with mock.patch.object(eggs, 'shaman_says', return_value=eggs.SHAMAN_SAYS[0]):
        # The shaman's word is for the club alone.
        page = self.client.get('/clubs/agents/').get_data(as_text=True)
        self.assertIn('data-rabbit', page)
        self.assertIn('speaks only to the Agents', page)
        self.assertNotIn('There is no spoon', page)
        self.login(self.alice)
        page = self.client.get('/clubs/agents/').get_data(as_text=True)
        self.assertIn('There is no spoon', page)

  def test_tour_photos_open_the_legends(self):
    page = self.client.get('/tour/').get_data(as_text=True)
    for name, key in (
      ('Nadal', 'rafa'),
      ('Federer', 'roger'),
      ('Djokovic', 'nole'),
      ('Magnus', 'magnus'),
      ('Gus', 'gus'),
    ):
      self.assertIn('<a class="tour-rival" href="/%s/" aria-label="%s">' % (key, name), page)

  def test_my_year_before_christmas(self):
    self.submit(self.alice, self.alice, self.bob, 2, 1, day=date(2025, 5, 4))
    self.submit(self.admin, self.admin, self.bob, 0, 2, day=date(2025, 7, 4))
    with self.on_day(date(2025, 12, 24)):
      # Only the admins open it, and the homepage is quiet.
      page = self.client.get('/2025/mine/').get_data(as_text=True)
      self.assertIn('bi-eye', page)
      self.login(self.alice)
      self.assertEqual(self.client.get('/2025/mine/').status_code, 404)
      self.assertEqual(self.client.get('/2025/mine/story.png').status_code, 404)
      home = self.client.get('/').get_data(as_text=True)
      self.assertNotIn('/2025/mine/', home)
      self.assertNotIn('href="/years/"', home)

  def test_member_year_hidden_links(self):
    from unittest import mock

    import og_image

    self.submit(self.alice, self.alice, self.bob, 2, 1, day=date(2025, 5, 4))
    with self.on_day(date(2025, 12, 24)):
      # The admins try anyone's before Christmas; it stays closed for the rest.
      self.login(self.admin)
      response = self.client.get('/2025/bob/')
      self.assertEqual(response.headers['X-Robots-Tag'], 'noindex, nofollow')
      page = response.get_data(as_text=True)
      self.assertIn('content="noindex, nofollow"', page)
      self.assertIn('Εσύ και Alice', page)
      self.assertIn('data-signed-in="0"', page)
      self.assertNotIn('data-tour-seen', page)
      address = page.split('data-url="')[1].split('"')[0].replace('&amp;', '&')
      self.assertTrue(address.startswith('/2025/bob/story.png'))
      self.assertEqual(self.client.get(address).mimetype, 'image/png')
      self.assertIn('href="/2025/" data-tour-close', page)
      self.assertEqual(self.client.get('/2025/carol/').status_code, 404)  # didn't play
      # A tree for each of the two who played, none lit yet, leads there and back.
      members = self.client.get('/admin/user/').get_data(as_text=True)
      self.assertEqual((members.count('🎄'), members.count('🌲')), (0, 2))
      self.assertIn('href="/2025/bob/?from=admin"', members)
      page = self.client.get('/2025/bob/?from=admin').get_data(as_text=True)
      self.assertIn('href="/admin/user/" data-tour-close', page)
      self.assertEqual(self.client.get('/2025/nobody/').status_code, 404)
      self.assertEqual(self.client.get('/2026/bob/').status_code, 404)
      self.login(self.alice)
      for path in ('/2025/bob/', '/2025/alice/', '/2025/bob/story.png', '/2025/bob/link.png'):
        self.assertEqual(self.client.get(path).status_code, 404, path)
    with self.on_day(date(2025, 12, 25)):
      # A link to it shows whose it is.
      self.assertIn('/2025/bob/link.png"', self.client.get('/2025/bob/').get_data(as_text=True))
      with mock.patch.object(og_image, 'player_card', wraps=og_image.player_card) as card:
        response = self.client.get('/2025/bob/link.png')
      self.assertEqual(response.mimetype, 'image/png')
      self.assertEqual(response.headers['X-Robots-Tag'], 'noindex, nofollow')
      self.assertIn('private', response.headers['Cache-Control'])
      self.assertEqual(card.call_args.args, ('Bob',))
      stats = dict(card.call_args.kwargs['stats'])
      self.assertEqual([stats[key] for key in ('Αγώνες', 'Νίκες', 'Σετ')], ['1', '0', '1-2'])
      # A member's own address is the same as /mine/.
      self.assertIn('data-tour-seen', self.client.get('/2025/alice/').get_data(as_text=True))
      for path in ('/', '/2025/', '/bob/', '/years/', '/sitemap.xml'):
        self.assertNotIn('/2025/bob/', self.client.get(path).get_data(as_text=True), path)
      with self.client.session_transaction() as session:
        session.clear()
      self.assertEqual(self.client.get('/2025/bob/?from=admin').status_code, 200)
      self.assertEqual(self.client.get('/2025/bob/story.png').status_code, 200)
      self.assertFalse(self.bob.key.get().year_seen)

  def test_my_year_slides_card_and_tree(self):
    import io
    from PIL import Image

    self.submit(self.alice, self.alice, self.bob, 2, 1, day=date(2025, 5, 4), surface='clay')
    self.submit(self.alice, self.alice, self.bob, 2, 0, day=date(2025, 6, 4), surface='clay')
    with self.on_day(date(2025, 12, 25)):
      home = self.client.get('/').get_data(as_text=True)
      self.assertIn('data-tour-card="/2025/mine/no/"', home)
      self.assertIn('href="/years/"', home)
      page = self.client.get('/2025/mine/').get_data(as_text=True)
      for part in (
        '2 αγώνες',
        '2 νίκες στη σειρά',
        'Εσύ και Bob',
        'Καλή χρονιά, Alice',
        'τώρα είσαι στο',
        'data-tour-seen="/2025/mine/seen/"',
        'data-page="http://localhost/2025/#p-alice"',
      ):
        self.assertIn(part, page)
      self.assertNotIn('bi-eye', page)
      self.assertIn('href="/2025/mine/"', self.client.get('/2025/').get_data(as_text=True))
      address = page.split('data-url="')[1].split('"')[0].replace('&amp;', '&')
      picture = self.client.get(address)
      self.assertEqual(Image.open(io.BytesIO(picture.data)).size, (1080, 1920))
      self.assertIn('private', picture.headers['Cache-Control'])
      self.client.get('/lang/en/')
      self.assertIn('You and Bob', self.client.get('/2025/mine/').get_data(as_text=True))
      self.client.get('/lang/el/')

      # Opening the page isn't seeing it: the slides say so once they start.
      self.assertFalse(self.alice.key.get().year_seen)
      self.assertEqual(self.client.post('/2025/mine/seen/').status_code, 200)
      self.assertEqual(self.alice.key.get().year_seen, 2025)
      self.assertNotIn('/2025/mine/no/', self.client.get('/').get_data(as_text=True))
      # Saying no closes the card and is not seeing it.
      self.login(self.bob)
      self.assertIn('/2025/mine/no/', self.client.get('/').get_data(as_text=True))
      self.assertEqual(self.client.post('/2025/mine/no/').status_code, 200)
      self.assertNotIn('/2025/mine/no/', self.client.get('/').get_data(as_text=True))
      # Someone who didn't play has nothing to open.
      self.login(self.carol)
      self.assertEqual(self.client.get('/2025/mine/').status_code, 404)
      self.assertNotIn('/2025/mine/', self.client.get('/').get_data(as_text=True))
      self.assertEqual(self.client.get('/years/').status_code, 200)
      # The admins see a tree with lights next to whoever saw it.
      self.login(self.admin)
      members = self.client.get('/admin/user/').get_data(as_text=True)
      self.assertEqual((members.count('🎄'), members.count('🌲')), (1, 1))

    # After January 7 the card and the tree are gone, and it's in the archive.
    with self.on_day(date(2026, 1, 8)):
      self.assertNotIn('ul-year', self.client.get('/admin/user/').get_data(as_text=True))
      self.login(self.bob)
      self.assertIn('href="/2025/mine/"', self.client.get('/years/').get_data(as_text=True))
      page = self.client.get('/2025/mine/').get_data(as_text=True)
      self.assertIn('Αυτό ήταν το 2025 σου', page)
      self.assertNotIn('τώρα είσαι στο', page)
      # A deleted opponent doesn't break it.
      self.alice.key.delete()
      self.assertIn('Πρώην μέλος', self.client.get('/2025/mine/').get_data(as_text=True))
      self.assertEqual(self.client.get('/2025/mine/story.png').status_code, 200)
      with self.client.session_transaction() as session:
        session.clear()
      self.assertEqual(self.client.get('/2025/mine/').status_code, 302)
      self.assertEqual(self.client.get('/years/').status_code, 302)

  def test_my_year_is_told_once_on_christmas_day(self):
    import push

    self.submit(self.alice, self.alice, self.bob, 2, 1, day=date(2025, 5, 4))
    sent = self.mock_webpush()
    self.subscribe(self.alice, self.carol)
    self.assertEqual(push.year_ready(date(2025, 12, 24)), 0)
    self.assertEqual(push.year_ready(date(2025, 12, 25)), 1)
    [alice] = self.pushes(sent, 'alice')
    self.assertEqual(alice['title'], 'Το 2025 σου είναι έτοιμο')
    self.assertEqual(alice['body'], '1 αγώνας, 1 νίκη και μια εικόνα για το Instagram.')
    self.assertTrue(alice['url'].endswith('/2025/mine/'))
    self.assertEqual(self.pushes(sent, 'carol'), [])  # she didn't play
    self.assertEqual(push.year_ready(date(2025, 12, 25)), 0)  # once
    self.assertEqual(push.year_ready(date(2025, 12, 31)), 0)
    self.login(self.alice)
    self.assertEqual(self.client.get('/admin/cron/year/').status_code, 403)
    with open(os.path.join(os.path.dirname(__file__), '..', 'main', 'cron.yaml')) as cron:
      self.assertIn(
        '/admin/cron/year/\n    schedule: every day 12:00\n    timezone: Europe/Athens', cron.read()
      )

  def test_match_page(self):
    self.submit(self.alice, self.alice, self.bob, 2, 1, surface='clay')
    self.submit(self.carol, self.alice, self.bob, 1, 2)
    self.submit(self.alice, self.alice, self.carol, 2, 0)
    self.run_tasks()
    first = self.model.Match.query(
      self.model.Match.player1_sets == 2, self.model.Match.surface == 'clay'
    ).get()
    url = '/match/%d/' % first.key.id()
    self.assertIn(url, self.client.get('/').get_data(as_text=True))
    html = self.client.get(url).get_data(as_text=True)
    self.assertIn('mp-board', html)
    self.assertIn('data-surface="clay"', html)
    self.assertIn('Αγώνας 1 από 2', html)
    self.assertIn('/alice/bob/', html)
    self.assertIn('Την ίδια μέρα', html)
    self.assertIn('wa.me', html)
    # Only the people who can edit it see Edit.
    with self.client.session_transaction() as session:
      session.clear()
    html = self.client.get(url).get_data(as_text=True)
    self.assertNotIn('/%d/update/' % first.key.id(), html)
    self.login(self.alice)
    self.assertIn('/%d/update/' % first.key.id(), self.client.get(url).get_data(as_text=True))
    # Logged by someone who didn't play: say who.
    second = self.model.Match.query(self.model.Match.user_key == self.carol.key).get()
    self.assertIn(
      'Καταγραφή: carol',
      self.client.get('/match/%d/' % second.key.id())
      .get_data(as_text=True)
      .replace('Carol', 'carol'),
    )
    self.assertEqual(self.client.get('/match/999999/').status_code, 404)

  def match_story(self, match_id, **args):
    """(response, PIL image) of a match's story picture."""
    import io
    from PIL import Image

    response = self.client.get('/match/%d/story.png' % match_id, query_string=args)
    image = Image.open(io.BytesIO(response.data)) if response.status_code == 200 else None
    return response, image

  def story_court(self, image, layout):
    """The colour of the court on a story picture: in the far doubles alley."""
    import match_story

    scale = (layout.near - layout.far) / match_story.LENGTH
    left = (match_story.WIDTH - match_story.BREADTH * scale) / 2
    return image.getpixel((int(left + match_story.ALLEY * scale / 2), layout.far + 14))

  def story_address(self, match_id):
    """The address of the story picture in the box on the match's page."""
    page = self.client.get('/match/%d/' % match_id).get_data(as_text=True)
    return page.split('id="match-story"')[1].split('<img src="')[1].split('"')[0]

  def test_match_story_picture_for_instagram(self):
    import importlib
    import match_story

    self.submit(self.alice, self.alice, self.bob, 2, 1, surface='clay')
    match_id = self.model.Match.query().get().key.id()
    url = '/match/%d/' % match_id
    # Anybody who can see the match gets its picture, signed in or not.
    with self.client.session_transaction() as session:
      session.clear()
    response, image = self.match_story(match_id)
    self.assertEqual((response.status_code, response.mimetype), (200, 'image/png'))
    self.assertEqual(image.size, (1080, 1920))
    self.assertIn('max-age=300', response.headers['Cache-Control'])
    # The court and the ground around it are in the colour of the surface.
    court, ground = match_story.SURFACES['clay']
    image = image.convert('RGB')
    self.assertEqual(image.getpixel((4, 0)), ground)
    self.assertEqual(self.story_court(image, match_story.PLAIN), court)
    # The page: the Story button, and a box with the picture, Share (which
    # copies the match's own link for the Link sticker) and Download.
    page = self.client.get(url).get_data(as_text=True)
    for part in (
      'data-ask="match-story" data-picture-open',
      'id="match-story"',
      'data-picture-share data-copy',
      'data-page="http://localhost%s"' % url,
      'αυτοκόλλητο Link',
      'download=1',
      'download="alice-bob.png"',
    ):
      self.assertIn(part, page)
    # The address on the page says the language and changes with the picture.
    address = self.story_address(match_id)
    self.assertIn('lang=el', address)
    kept = self.client.get(address.replace('&amp;', '&'))
    self.assertEqual(kept.data, response.data)
    self.assertIn('max-age=86400', kept.headers['Cache-Control'])
    english, _image = self.match_story(match_id, lang='en')
    self.assertNotEqual(english.data, response.data)
    saved, _image = self.match_story(match_id, download=1)
    self.assertIn('alice-bob.png', saved.headers['Content-Disposition'])
    self.assertEqual(self.client.get('/match/999999/story.png').status_code, 404)
    # What it says, the winner on the far side of the net.
    match_control = importlib.import_module('control.match')
    with self.app.test_request_context('/'):
      match_db = self.model.Match.get_by_id(match_id)
      alice, bob = match_db.player1_key.get(), match_db.player2_key.get()
      parts = match_control.story_parts(match_db, alice, bob, 2, 1, 1)
    self.assertEqual(
      (parts['far']['name'], parts['far']['won'], parts['near']['won'], parts['score']),
      ('Alice', True, False, (2, 1)),
    )
    gain = round(match_db.elo1_diff)
    self.assertGreater(gain, 0)
    self.assertEqual(
      (parts['far']['line'], parts['near']['line']),
      ('#1 · Elo +%d' % gain, '#2 · Elo -%d' % gain),
    )
    self.assertEqual(
      (parts['rivalry'], parts['win'], parts['slam']), ('Ο πρώτος τους αγώνας', 'Νίκη', None)
    )
    self.assertIn('Χώμα · ', parts['facts'])
    # Another match between them: the picture says so, at a new address.
    self.submit(self.bob, self.alice, self.bob, 0, 2)
    self.assertNotEqual(self.story_address(match_id), address)
    with self.app.test_request_context('/', headers={'Cookie': 'lang=en'}):
      match_db = self.model.Match.get_by_id(match_id)
      parts = match_control.story_parts(match_db, alice, bob, 2, 3, 2)
    self.assertEqual((parts['rivalry'], parts['win']), ('Between them 2–3 sets', 'Win'))

  def test_match_story_of_a_slam_is_a_night_session(self):
    import importlib
    import match_story
    import slam_poster

    slam_db, players = self.playing_slam(4)
    slam_db = self.play_slam_out(slam_db)
    self.assertEqual(slam_db.status, 'finished')
    semi_id, final_id = slam_db.links['0-0'][0], slam_db.links['1-0'][0]
    match_control = importlib.import_module('control.match')

    def parts_of(match_id):
      with self.app.test_request_context('/'):
        match_db = self.model.Match.get_by_id(match_id)
        return match_control.story_parts(
          match_db, match_db.player1_key.get(), match_db.player2_key.get(), 2, 0, 1
        )

    # The Slam's name and the round; the winner of the final is the champion.
    semi, final = parts_of(semi_id), parts_of(final_id)
    self.assertEqual(semi['slam'], dict(name='Poures Open', round='Semi-final'))
    self.assertEqual(semi['win'], 'Νίκη')
    self.assertEqual(final['slam'], dict(name='Poures Open', round='Final'))
    self.assertEqual(final['win'], 'Πρωταθλητής')
    self.assertEqual(final['far']['name'], slam_db.champion_key.get().nickname)
    # The picture: the ground is the night of the Slam page, the court still
    # the colour of its surface.
    response, image = self.match_story(final_id)
    self.assertEqual((response.status_code, image.size), (200, (1080, 1920)))
    image = image.convert('RGB')
    self.assertEqual(image.getpixel((4, 0)), slam_poster.TOP)
    self.assertEqual(self.story_court(image, match_story.SLAM), match_story.SURFACES['hard'][0])
    # A match outside the Slam keeps the day look.
    self.submit(players[0], players[0], players[1], 1, 0, surface='grass')
    friendly_id = max(
      (m for m in self.model.Match.query() if m.surface == 'grass'), key=lambda m: m.created
    ).key.id()
    _response, image = self.match_story(friendly_id)
    self.assertEqual(image.convert('RGB').getpixel((4, 0)), match_story.SURFACES['grass'][1])

  def test_install_as_app(self):
    self.submit(self.alice, self.alice, self.bob, 2, 1)
    manifest = self.client.get('/manifest.json')
    self.assertEqual(manifest.status_code, 200)
    data = manifest.get_json()
    self.assertEqual(data['display'], 'standalone')
    self.assertTrue(any(i['purpose'] == 'maskable' for i in data['icons']))
    self.assertTrue(data['shortcuts'] and data['screenshots'])
    worker = self.client.get('/sw.js')
    self.assertEqual(worker.status_code, 200)
    self.assertIn('no-cache', worker.headers['Cache-Control'])
    self.assertIn(self.config.CURRENT_VERSION_ID, worker.get_data(as_text=True))
    # The install dialog shows the whole club, in the size the manifest says.
    self.assertEqual([s['form_factor'] for s in data['screenshots']], ['narrow', 'wide'])
    for shot in data['screenshots']:
      self.assertIn('/og/install/', shot['src'])
      self.assertIn('lang=el', shot['src'])
      picture = self.client.get(shot['src'])
      self.assertEqual(picture.status_code, 200, shot['src'])
      width, height = struct.unpack('>II', picture.data[16:24])
      self.assertEqual('%dx%d' % (width, height), shot['sizes'])
      english = self.client.get(shot['src'].replace('lang=el', 'lang=en'))
      self.assertNotEqual(english.data, picture.data)
    self.assertEqual(self.client.get('/og/install/square.png').status_code, 404)
    for url in ['/og/splash/1290x2796.png']:
      response = self.client.get(url)
      self.assertEqual(response.status_code, 200, url)
      self.assertTrue(response.data.startswith(b'\x89PNG'), url)
    self.assertEqual(self.client.get('/og/splash/100x100.png').status_code, 404)
    page = self.client.get('/app/').get_data(as_text=True)
    self.assertIn('data-install-go', page)
    home = self.client.get('/').get_data(as_text=True)
    self.assertIn('apple-touch-startup-image', home)

  def test_install_prompts_for_members_and_hide_for_7_days(self):
    home = self.client.get('/').get_data(as_text=True)
    self.assertNotIn('install-chip', home)
    self.assertNotIn('id="install-sheet"', home)
    self.assertNotIn('data-install-card', home)
    # The footer link is there for everyone who hasn't installed, visitors too.
    self.assertIn('install-footer', home)
    self.login(self.alice)
    home = self.client.get('/').get_data(as_text=True)
    self.assertIn('install-chip', home)
    self.assertIn('data-install-card', home)
    self.assertIn('data-auto="1"', home)

    # Later: the card and the popup go away for a week, the header chip stays.
    self.assertEqual(self.client.post('/app/state/', json={'state': 'hidden'}).status_code, 200)
    home = self.client.get('/').get_data(as_text=True)
    self.assertIn('install-chip', home)
    self.assertNotIn('data-install-card', home)
    self.assertIn('data-auto="0"', home)
    self.assertIn('install-footer', home)

    alice = self.alice.key.get()
    alice.app_hidden = date.today() - timedelta(days=7)
    alice.put()
    self.assertIn('data-install-card', self.client.get('/').get_data(as_text=True))

    self.client.post('/app/state/', json={'state': 'installed'})
    home = self.client.get('/').get_data(as_text=True)
    self.assertNotIn('install-chip', home)
    self.assertNotIn('data-install-card', home)
    self.assertNotIn('install-footer', home)
    self.assertEqual(self.client.post('/app/state/', json={'state': 'nope'}).status_code, 400)

  def test_install_steps_for_every_iphone_browser(self):
    self.login(self.alice)
    source = os.path.join(os.path.dirname(__file__), '../main/static/src/script/site/install.ts')
    with open(source, encoding='utf-8') as script:
      picks = script.read().split('const iosBrowser =')[1].split(';')[0]
    browsers = sorted(re.findall(r"[?:] '(\w+)'", picks))
    home = self.client.get('/').get_data(as_text=True)
    self.assertEqual(sorted(re.findall(r'data-install-share="(\w+)"', home)), browsers)
    # Each one has a drawing of its bar, but Edge: its menu's place isn't known.
    self.assertEqual(home.count('class="install-bar"'), len(browsers) - 1)
    # "All the ways to install" lands on the guides.
    self.assertIn('href="/app/#ways"', home)
    self.assertIn('id="ways"', self.client.get('/app/').get_data(as_text=True))

  def test_install_card_for_signed_in_non_players(self):
    user_db = self.model.User(
      name='Dora', nickname='Dora', username='dora', email='dora@example.com', active=True
    )
    user_db.put()
    self.login(user_db)
    self.assertIn('data-install-card', self.client.get('/').get_data(as_text=True))

  # Photos ---------------------------------------------------------------------
  def _image(self, size=(1200, 800), fmt='JPEG', mode='RGB', exif_orientation=None):
    import io
    from PIL import Image

    image = Image.new(mode, size, (200, 30, 30) if mode == 'RGB' else (200, 30, 30, 0))
    out = io.BytesIO()
    kwargs = {}
    if exif_orientation:
      exif = Image.Exif()
      exif[0x0112] = exif_orientation
      kwargs['exif'] = exif
    image.save(out, fmt, **kwargs)
    out.seek(0)
    return out

  def test_profile_nudge_asks_for_photo_and_whatsapp(self):
    self.login(self.alice)
    page = self.client.get('/').get_data(as_text=True)
    self.assertIn('profile-nudge', page)
    self.assertIn('action="/profile/phone/"', page)
    self.assertIn('Συμπλήρωσε το προφίλ σου', page)

    # A bad number isn't saved; a Greek mobile gets +30.
    self.client.post('/profile/phone/', data={'phone': 'call me'})
    self.assertEqual(self.alice.key.get(use_cache=False, use_memcache=False).phone, '')
    self.client.post('/profile/phone/', data={'phone': '694 123 4567'})
    alice = self.alice.key.get(use_cache=False, use_memcache=False)
    self.assertEqual(alice.phone, '+306941234567')
    page = self.client.get('/').get_data(as_text=True)
    self.assertNotIn('action="/profile/phone/"', page)
    self.assertIn('Βάλε τη φωτογραφία σου', page)

    # "Later" hides it for a week, then it's back while the photo's missing.
    self.client.post('/profile/photo/later/')
    self.assertNotIn('profile-nudge', self.client.get('/').get_data(as_text=True))
    import importlib

    photo_control = importlib.import_module('control.photo')
    alice = self.alice.key.get(use_cache=False, use_memcache=False)
    self.assertEqual(
      photo_control.profile_nudge(alice, date.today() + timedelta(days=7)), ['photo']
    )

    # Members who aren't on the ranking get the card too.
    member = self.model.User(
      name='Dan', nickname='Dan', username='dan', email='dan@example.com', active=True
    )
    member.put()
    self.login(member)
    self.assertIn('profile-nudge', self.client.get('/').get_data(as_text=True))

  def test_whatsapp_only_for_club_members(self):
    import util

    self.assertEqual(util.whatsapp_url('+30 694 123 4567'), 'https://wa.me/306941234567')
    self.assertEqual(util.whatsapp_url('0044 7700 900123'), 'https://wa.me/447700900123')
    self.assertEqual(util.whatsapp_url('2310123456'), 'https://wa.me/302310123456')
    self.assertEqual(util.whatsapp_url('12'), '')
    self.bob.phone = '+306941234567'
    self.bob.put()
    link = 'https://wa.me/306941234567'

    self.assertNotIn('6941234567', self.client.get('/bob/').get_data(as_text=True))
    stranger = self.model.User(
      name='Eve', nickname='Eve', username='eve', email='eve@example.com', active=True
    )
    stranger.put()
    self.login(stranger)
    self.assertNotIn('6941234567', self.client.get('/bob/').get_data(as_text=True))
    self.login(self.alice)
    self.assertIn(link, self.client.get('/bob/').get_data(as_text=True))
    self.login(self.bob)  # not on your own page
    self.assertNotIn(link, self.client.get('/bob/').get_data(as_text=True))

  def test_captain_sees_the_whatsapp_of_their_club(self):
    import slam_store

    mine = self.member_of('mine', 'poker', 'chess', phone='6941111111')
    other = self.member_of('other', 'chess', phone='6942222222')
    captain = self.member_of('captain', 'poker', 'chess', owns=['poker'], phone='6943333333')
    mine_link, other_link, own_link = (
      'https://wa.me/3069%s' % rest for rest in ('41111111', '42222222', '43333333')
    )
    self.login(captain)
    self.assertIn(mine_link, self.page('/mine/'))
    self.assertNotIn('wa.me', self.page('/other/'))
    # A button next to each member, not to whoever is out or to themselves.
    page = self.page('/clubs/poker/manage/')
    self.assertIn(mine_link, page)
    self.assertNotIn(other_link, page)
    self.assertNotIn(own_link, page)
    # And the wishes on their birthday.
    for user_db in (mine, other):
      user_db.birthday = slam_store.today().replace(year=1984)
      user_db.put()
    page = self.page('/birthdays/')
    self.assertIn(mine_link, page)
    self.assertNotIn(other_link, page)
    # The rest of the club don't see each other's, nor their captain's.
    self.login(mine)
    self.assertNotIn('wa.me', self.page('/captain/'))
    self.assertNotIn('wa.me', self.page('/birthdays/'))

  def test_photo_resize(self):
    import io
    import photo
    from PIL import Image

    data = photo.square_jpeg(self._image((4000, 3000)).getvalue())
    image = Image.open(io.BytesIO(data))
    self.assertEqual(image.size, (photo.SIZE, photo.SIZE))
    self.assertEqual(image.format, 'JPEG')
    self.assertFalse(image.info.get('exif'))
    # Small photos are not blown up; transparency turns white.
    data = photo.square_jpeg(self._image((100, 140), fmt='PNG', mode='RGBA').getvalue())
    image = Image.open(io.BytesIO(data))
    self.assertEqual(image.size, (100, 100))
    self.assertEqual(image.getpixel((50, 50)), (255, 255, 255))
    with self.assertRaises(photo.PhotoError):
      photo.square_jpeg(b'not an image')

  def test_photo_upload_replace_and_remove(self):
    self.login(self.alice)
    self.assertIn('gravatar.com', self.alice.avatar_url)
    response = self.client.post(
      '/profile/photo/',
      data={
        'photo': (self._image(), 'me.jpg'),
        'next': '/profile/update/',
      },
      content_type='multipart/form-data',
    )
    self.assertEqual(response.status_code, 302)
    self.assertTrue(response.headers['Location'].endswith('/profile/update/'))
    alice = self.alice.key.get(use_cache=False, use_memcache=False)
    self.assertTrue(alice.photo)
    url = alice.avatar_url
    self.assertEqual(url, '/photo/%d/%d.jpg' % (alice.key.id(), alice.photo))
    served = self.client.get(url)
    self.assertEqual(served.status_code, 200)
    self.assertEqual(served.headers['Content-Type'], 'image/jpeg')
    self.assertIn('immutable', served.headers['Cache-Control'])
    self.assertIn(url, self.client.get('/profile/').get_data(as_text=True))

    # A new upload replaces the old one: still one stored photo (#39).
    response = self.client.post(
      '/profile/photo/',
      data={'photo': (self._image((300, 300)), 'b.png')},
      content_type='multipart/form-data',
      headers={'X-Photo-Upload': '1'},
    )
    self.assertEqual(response.get_json(), {'next': '/profile/'})
    self.assertEqual(self.model.UserPhoto.query().count(), 1)
    alice = self.alice.key.get(use_cache=False, use_memcache=False)
    self.assertNotEqual(alice.avatar_url, url)
    self.assertEqual(self.client.get(url).status_code, 302)

    # A bad file changes nothing.
    response = self.client.post(
      '/profile/photo/',
      data={'photo': (io_bytes(b'nope'), 'x.jpg')},
      content_type='multipart/form-data',
    )
    self.assertEqual(response.status_code, 302)
    self.assertEqual(self.alice.key.get(use_cache=False, use_memcache=False).photo, alice.photo)

    # Others can't change it; admins can.
    self.login(self.bob)
    self.assertEqual(
      self.client.post('/profile/photo/%d/remove/' % alice.key.id()).status_code, 403
    )
    self.login(self.admin)
    self.assertEqual(
      self.client.post('/profile/photo/%d/remove/' % alice.key.id()).status_code, 302
    )
    alice = self.alice.key.get(use_cache=False, use_memcache=False)
    self.assertEqual(alice.photo, 0)
    self.assertIn('gravatar.com', alice.avatar_url)
    self.assertEqual(self.model.UserPhoto.query().count(), 0)

  def test_deleting_a_user_deletes_the_photo(self):
    self.login(self.bob)
    self.client.post(
      '/profile/photo/',
      data={'photo': (self._image(), 'me.jpg')},
      content_type='multipart/form-data',
    )
    self.assertEqual(self.model.UserPhoto.query().count(), 1)
    self.bob.key.delete()
    self.assertEqual(self.model.UserPhoto.query().count(), 0)

  def test_profile_page_is_the_form(self):
    self.login(self.alice)
    page = self.client.get('/profile/').get_data(as_text=True)
    self.assertIn('name="nickname"', page)
    self.assertEqual(self.client.get('/profile/update/').status_code, 302)
    response = self.client.post(
      '/profile/',
      data={
        'nickname': 'Ali',
        'name': 'Alice A',
        'email': 'alice@example.com',
        'phone': '',
        'username': 'alice.a',
      },
    )
    self.assertEqual(response.status_code, 302)
    self.assertTrue(response.headers['Location'].endswith('/alice.a/'))
    self.assertEqual(self.alice.key.get(use_cache=False, use_memcache=False).nickname, 'Ali')

  def test_club_tags_on_profile(self):
    self.login(self.alice)
    page = self.client.get('/profile/').get_data(as_text=True)
    self.assertIn('value="chess"', page)
    # Tennis is locked on for players on the ranking.
    self.assertRegex(page, r'value="tennis"\s+checked\s+disabled')
    self.client.post(
      '/profile/',
      data={
        'nickname': 'Alice',
        'name': 'Alice',
        'email': 'alice@example.com',
        'phone': '',
        'username': 'alice',
        'clubs': ['padel', 'chess', 'nope'],
      },
    )
    # The button saves what is typed: a club is a tap, and its captain opens.
    alice = self.stored(self.alice)
    self.assertEqual(alice.clubs, ['tennis'])
    self.assertFalse(alice.founder)
    alice.clubs = ['tennis', 'chess', 'padel']
    alice.put()
    page = self.client.get('/profile/').get_data(as_text=True)
    self.assertIn('account-card-tags', page)
    # And on their public page.
    public = self.client.get('/alice/').get_data(as_text=True)
    self.assertIn('player-tags', public)
    self.assertIn('Σκάκι', public)
    # Each tag links to its club: its own page, or the clubs on History.
    self.assertIn('href="/clubs/chess/"', public)
    self.assertIn('href="/history/#tennis"', public)
    self.assertIn('href="/clubs/"', public)

  def test_poker_coming_soon(self):
    self.alice.clubs = ['tennis', 'poker']
    self.alice.put()
    # Everyone gets the sneak peek and the links to it; who is in stays hidden.
    page = self.client.get('/clubs/poker/').get_data(as_text=True)
    self.assertIn('poker-page', page)
    self.assertIn('Έρχεται σύντομα', page)
    self.assertEqual(page.count('class="poker-card"'), 5)
    self.assertIn('poker-seats-hidden', page)
    self.assertEqual(page.count('poker-back'), 1)
    self.assertNotIn('href="/alice/"', page)
    self.assertIn('/signin/', page)
    self.assertIn(
      'class="club active" href="/clubs/poker/"',
      self.client.get('/clubs/').get_data(as_text=True),
    )
    self.assertIn('href="/clubs/poker/"', self.client.get('/whats-new/').get_data(as_text=True))
    self.assertIn('/clubs/poker/', self.client.get('/sitemap.xml').get_data(as_text=True))
    self.assertIn('href="/clubs/poker/"', self.client.get('/alice/').get_data(as_text=True))
    # Signed in but not in the club: still face down, asked in.
    self.login(self.bob)
    page = self.client.get('/clubs/poker/').get_data(as_text=True)
    self.assertIn('poker-seats-hidden', page)
    self.assertNotIn('href="/alice/"', page)
    self.assertIn('action="/clubs/poker/join/"', page)
    # In the club: who is in, by name.
    self.login(self.alice)
    page = self.client.get('/clubs/poker/').get_data(as_text=True)
    self.assertNotIn('poker-seats-hidden', page)
    self.assertIn('href="/alice/"', page)
    self.assertEqual(page.count('class="poker-avatar"'), 1)
    self.assertNotIn('action="/clubs/poker/join/"', page)
    # Admins see them too, and are asked in.
    self.login(self.admin)
    page = self.client.get('/clubs/poker/').get_data(as_text=True)
    self.assertIn('href="/alice/"', page)
    self.assertIn('action="/clubs/poker/join/"', page)
    # A member who is no longer active is not at the table.
    self.alice.active = False
    self.alice.put()
    self.assertEqual(
      self.client.get('/clubs/poker/').get_data(as_text=True).count('class="poker-avatar"'), 0
    )
    # In English too.
    self.client.get('/lang/en/')
    page = self.client.get('/clubs/poker/').get_data(as_text=True)
    self.assertIn('Coming soon', page)
    self.assertIn('Three kinds of night', page)
    self.assertIn('Who&#39;s in', page)

  def test_poker_sneak_peek_until_there_are_nights(self):
    """Whoever isn't in the club always gets it, its members only until the
    first night they know of. Neither a demo nor somebody else's invitation
    is one."""

    def peek():
      return 'id="peek"' in self.client.get('/clubs/poker/').get_data(as_text=True)

    def seen_by(*user_dbs):
      found = []
      for user_db in user_dbs:
        self.login(user_db)
        found.append(peek())
      return found

    self.poker_players()
    everyone = (self.alice, self.bob, self.carol)
    self.assertEqual(seen_by(*everyone), [True, True, True])
    demo_db = self.new_night(self.admin, demo='y')
    self.assertTrue(demo_db.demo)
    self.assertEqual(seen_by(self.admin, *everyone), [True, True, True, True])
    # By invitation only: gone for the host, and nothing tells the others.
    night_db = self.new_night()
    night_db.private = True
    night_db.put()
    self.assertEqual(seen_by(*everyone), [False, True, True])
    # A night for the whole club, to come and then played.
    night_db.private = False
    night_db.put()
    self.assertEqual(seen_by(*everyone), [False, False, True])
    night_db.status = 'closed'
    night_db.put()
    self.assertEqual(seen_by(*everyone), [False, False, True])
    self.assertNotIn(
      'Τίποτα δεν έχει παιχτεί ακόμα', self.client.get('/clubs/poker/').get_data(as_text=True)
    )
    with self.client.session_transaction() as session:
      session.clear()
    self.assertTrue(peek())

  def test_poker_club_seats_and_who_sees(self):
    import poker_club

    for username, nickname in (('zed', 'Zed'), ('abe', 'Abe')):
      self.model.User(
        name=nickname,
        nickname=nickname,
        username=username,
        email='%s@example.com' % username,
        active=True,
        verified=True,
        clubs=['poker'],
      ).put()
    members = self.model.User.query(self.model.User.clubs == 'poker').fetch()
    zed = next(db for db in members if db.username == 'zed')
    # By name, or by Poker Elo once there is one.
    self.assertEqual([db.nickname for db in poker_club.seats(members)], ['Abe', 'Zed'])
    ranked = [zed.key.id()]
    self.assertEqual([db.nickname for db in poker_club.seats(members, ranked)], ['Zed', 'Abe'])
    # Signed out or not in the club: nothing. A Prospect in the club does see it.
    self.assertFalse(poker_club.can_see(None))
    self.assertFalse(poker_club.can_see(self.bob))
    self.assertTrue(poker_club.can_see(self.admin))
    zed.prospect = True
    self.assertTrue(poker_club.can_see(zed))
    zed.active = False
    self.assertFalse(poker_club.can_see(zed))
    # The club's owner is in it without ticking it.
    self.bob.owns = ['poker']
    self.assertTrue(poker_club.can_see(self.bob))

  def test_club_members_captain_then_founders_prospects_last(self):
    keys = ['agents', 'poker', 'warcraft3', 'marathon', 'chess']
    # By name alone it would be Alice, Bob, Carol, Dave. Dave is the captain.
    dave = self.make_user('dave')
    for user_db, founder, prospect in (
      (self.alice, False, True),
      (self.bob, False, False),
      (self.carol, True, False),
      (dave, False, False),
    ):
      user_db.founder, user_db.prospect = founder, prospect
      user_db.clubs = keys
      user_db.owns = keys if user_db is dave else []
      user_db.chess = user_db.username + 'plays'
      user_db.put()

    def order(url, start):
      page = self.client.get(url).get_data(as_text=True)
      page = page[page.index(start) :]
      return sorted(('Alice', 'Bob', 'Carol', 'Dave'), key=lambda name: page.index(name))

    wanted = ['Dave', 'Carol', 'Bob', 'Alice']
    self.assertEqual(order('/clubs/agents/', 'agents-list'), wanted)
    self.assertEqual(order('/clubs/warcraft3/', 'wc-cards'), wanted)
    self.assertEqual(order('/clubs/marathon/', 'garmin-waiting'), wanted)
    self.assertEqual(order('/clubs/chess/', 'chess-elo-list'), wanted)
    self.assertEqual(order('/clubs/chess/', 'chess-profiles'), wanted)
    self.login(self.admin)
    self.assertEqual(order('/clubs/poker/', 'id="members"'), wanted)
    self.assertEqual(order('/clubs/poker/manage/', 'cm-list'), wanted)
    # Tennis: invited (no match yet) under the ranking.
    for user_db in (self.alice, self.bob, self.carol, dave):
      user_db.clubs = ['tennis']
      user_db.owns = ['tennis'] if user_db is dave else []
      user_db.put()
    self.assertEqual(order('/', 'invited'), wanted)

  def test_garmin_heroes_show_their_captain(self):
    for club, title, english in (
      ('marathon', 'Προπονητής', 'Coach'),
      ('cycling', 'Αρχηγός του δρόμου', 'Road captain'),
    ):
      url = '/clubs/%s/' % club
      self.client.get('/lang/el/')
      self.assertNotIn('garmin-coach', self.client.get(url).get_data(as_text=True))
      self.bob.clubs = self.bob.owns = [club]
      self.bob.put()
      page = self.client.get(url).get_data(as_text=True)
      hero = page[page.index('garmin-hero') : page.index('</header>', page.index('garmin-hero'))]
      self.assertIn('class="garmin-coach" href="/bob/"', hero)
      self.assertIn('<small>%s</small>' % title, hero)
      self.client.get('/lang/en/')
      self.assertIn('<small>%s</small>' % english, self.client.get(url).get_data(as_text=True))
      # A deactivated captain isn't shown.
      self.bob.active = False
      self.bob.put()
      self.assertNotIn('garmin-coach', self.client.get(url).get_data(as_text=True))
      self.bob.active = True
      self.bob.put()

  def test_agents_club(self):
    page = self.client.get('/clubs/agents/').get_data(as_text=True)
    self.assertIn('agents-page', page)
    self.assertIn('Ξύπνα, Neo', page)
    # No members yet: the card on History is faded, with no link.
    self.assertNotIn('href="/clubs/agents/"', self.client.get('/history/').get_data(as_text=True))
    self.login(self.alice)
    data = {
      'nickname': 'Alice',
      'name': 'Alice',
      'email': 'alice@example.com',
      'phone': '',
      'username': 'alice',
    }
    # Nobody puts themselves in (invites.py).
    self.client.post('/profile/', data=dict(data, clubs=['agents']))
    self.assertNotIn('agents', self.stored(self.alice).clubs)
    self.join_agents(self.alice)
    alice = self.stored(self.alice)
    page = self.client.get('/clubs/agents/').get_data(as_text=True)
    self.assertIn('href="/alice/"', page)
    self.assertIn('href="/clubs/agents/"', self.client.get('/alice/').get_data(as_text=True))
    self.assertIn('href="/clubs/agents/"', self.client.get('/history/').get_data(as_text=True))
    # Listed like `ls -l`: permissions by group, clubs, days and joined date.
    self.assertIn('ls -l agents/', page)
    self.assertIn('-rwxr-xr-x', page)
    for change, mode in (
      ({'founder': True}, '-rwxrwxr-x'),
      ({'prospect': True}, '-r-xr--r--'),
      ({'owns': ['agents']}, '-rwxrwxrwx'),
    ):
      for field, value in change.items():
        setattr(alice, field, value)
      alice.put()
      self.assertIn(mode, self.client.get('/clubs/agents/').get_data(as_text=True))
    alice.owns, alice.founder, alice.prospect = [], False, False
    alice.put()
    # Leaving the club takes them off the page. It has no way back, so it takes a tap:
    # the form of a page that was open for hours doesn't do it.
    self.client.post('/profile/', data=dict(data, clubs=['poker']))
    self.assertEqual(self.stored(self.alice).clubs, ['agents'])
    self.assertEqual(self.tap_club('agents', on=False), 'out')
    self.assertEqual(self.stored(self.alice).clubs, [])
    self.assertNotIn('agents-list', self.client.get('/clubs/agents/').get_data(as_text=True))

  def join_agents(self, *user_dbs):
    for user_db in user_dbs:
      user_db.clubs = ['agents']
      user_db.put()

  def test_agents_rule_book_is_for_its_members(self):
    def page():
      return self.client.get('/clubs/agents/').get_data(as_text=True)

    def assert_hidden():
      html = page()
      self.assertNotIn('rulebook', html)
      self.assertNotIn('id="rules"', html)
      self.assertNotIn('Πληρώνεις. Αλλιώς', html)
      self.assertNotIn('Εσύ δίνεις τις εντολές', html)

    self.join_agents(self.alice)
    # Not for visitors, for members of other clubs, or for an admin outside it.
    assert_hidden()
    self.login(self.bob)
    assert_hidden()
    self.bob.admin = True
    self.bob.put()
    self.login(self.bob)
    assert_hidden()
    self.login(self.alice)
    html = page()
    self.assertIn('rulebook.txt', html)
    # Paying comes first.
    first = html.split('id="rules"')[1].split('<li')[1]
    self.assertIn('Πληρώνεις. Αλλιώς', first)
    # Leaving the club closes the book.
    self.alice.clubs = ['poker']
    self.alice.put()
    self.login(self.alice)
    assert_hidden()

  # The Agents, by invitation only (invites.py) ----------------------------------
  def agents_by_invitation(self):
    """Their root, two more members and somebody outside."""
    self.mock_webpush()
    self.morpheus = self.member_of('morpheus', 'agents', owns=['agents'])
    self.trinity = self.member_of('trinity', 'agents')
    self.tank = self.member_of('tank', 'agents')
    self.neo = self.member_of('neo', 'chess', prospect=True)
    self.subscribe(self.morpheus)
    self.set_clock()

  def set_clock(self):
    """Only later() moves it: what invites.py has to say goes out when it is due."""
    from importlib import import_module
    from unittest import mock

    import invites

    self.now, self.due = datetime.utcnow(), []

    def defer(function, *args, _countdown=0):
      self.due.append((self.now + timedelta(seconds=_countdown), function, args))

    pages = ('invite', 'club', 'club_join', 'history', 'tour')
    for module in (invites, *(import_module('control.' + name) for name in pages)):
      clock = mock.patch.object(module, 'datetime', wraps=datetime)
      clock.start().utcnow.side_effect = lambda: self.now
      self.addCleanup(clock.stop)
    profile = import_module('control.profile')
    clock = mock.patch.object(profile, 'datetime', wraps=profile.datetime)
    clock.start().datetime.utcnow.side_effect = lambda: self.now
    self.addCleanup(clock.stop)
    tasks = mock.patch.object(invites, 'deferred')
    tasks.start().defer.side_effect = defer
    self.addCleanup(tasks.stop)

  def later(self, minutes=0, seconds=0):
    """The time moves on. Returns who heard what in the meantime."""
    self.now += timedelta(minutes=minutes, seconds=seconds)
    due = [task for task in self.due if task[0] <= self.now]
    self.due = [task for task in self.due if task[0] > self.now]
    self.heard.clear()
    for _at, function, args in due:
      function(*args)
    return sorted((heard.to, heard.title) for heard in self.heard)

  def call_agent(self, by_db, user_db, off=False):
    self.login(by_db)
    data = {'user_id': user_db.key.id(), 'off': '1' if off else ''}
    return self.client.post('/clubs/agents/invite/', data=data)

  def pill(self, user_db, say):
    self.login(user_db)
    return self.client.post('/clubs/agents/invitation/', data={'say': say})

  def open_door(self, by_db, user_db, say, key='agents'):
    self.login(by_db)
    return self.client.post('/clubs/%s/requests/%d/' % (key, user_db.key.id()), data={'say': say})

  def as_seen_by(self, user_db, path='/clubs/agents/'):
    self.login(user_db)
    return self.page(path)

  def scene(self, user_db):
    """What their invitation says to them: None without one."""
    self.login(user_db)
    page = self.client.get('/clubs/agents/invitation/', follow_redirects=True)
    found = re.search(r'agents-invite is-(\w+)"', page.text)
    return found and found.group(1)

  def test_agents_nobody_gets_in_by_themselves(self):
    self.agents_by_invitation()
    self.bob.founder = True
    self.bob.put()
    outside = (self.neo, self.bob, self.admin)
    for user_db in outside:
      self.login(user_db)
      before = self.stored(user_db).clubs
      self.assertEqual(self.client.post('/clubs/agents/join/').status_code, 404)
      tap = {'name': 'clubs', 'value': 'agents', 'on': '1'}
      self.assertEqual(self.client.post('/profile/auto/', data=tap).status_code, 400)
      # Not a yes to an invitation nobody sent, nor a word for themselves.
      self.pill(user_db, 'yes')
      self.open_door(user_db, user_db, 'yes')
      self.assertEqual(self.stored(user_db).clubs, before, user_db.username)
      # No button that says they can.
      page = self.page('/clubs/agents/')
      self.assertNotIn('/clubs/agents/join/', page)
      self.assertIn('Μόνος του δεν μπαίνει κανείς.', page)
      self.assertRegex(self.page('/profile/'), r'value="agents"[^>]* disabled')
    self.assertIn(
      'Μόνος του δεν μπαίνει κανείς.', self.app.test_client().get('/clubs/agents/').text
    )
    # Not even the captain puts somebody in, or lets in who hasn't said yes.
    self.login(self.morpheus)
    add = {'action': 'add', 'user_id': self.neo.key.id()}
    self.assertEqual(self.client.post('/clubs/agents/manage/', data=add).status_code, 400)
    back = '/clubs/agents/manage/%d/back/' % self.neo.key.id()
    self.assertEqual(self.client.post(back).status_code, 404)
    self.call_agent(self.trinity, self.neo)
    self.later(minutes=11)
    self.open_door(self.morpheus, self.neo, 'yes')
    self.assertEqual(self.stored(self.neo).clubs, ['chess'])
    # Who is outside doesn't call anybody, unless they run every club.
    self.assertEqual(self.call_agent(self.neo, self.carol).status_code, 403)
    self.assertEqual(self.open_door(self.trinity, self.neo, 'yes').status_code, 403)
    self.assertEqual(self.call_agent(self.bob, self.carol).status_code, 302)
    self.assertIn('Carol', self.as_seen_by(self.trinity))
    # The rest of the clubs have no such door.
    for path in ('invitation/', 'invitation/state/'):
      self.assertEqual(self.client.get('/clubs/chess/' + path).status_code, 404)
    self.assertEqual(self.client.post('/clubs/chess/invite/').status_code, 404)

  def test_agents_a_member_calls_and_the_captain_opens(self):
    self.agents_by_invitation()
    self.call_agent(self.trinity, self.neo)
    # Ten minutes to take it back, and nothing shows until then.
    self.assertIn('φεύγει στις', self.page('/clubs/agents/'))
    self.assertEqual(self.later(minutes=9), [])
    page = self.as_seen_by(self.neo)
    self.assertNotIn('/clubs/agents/invitation/', page)
    self.assertEqual(self.later(minutes=2), [('neo', 'Ξύπνα, Neo…')])
    # What shows on a locked screen doesn't say from whom or for what.
    self.assertEqual(self.heard[0].body, 'Έχεις πρόσκληση. Κόκκινο ή μπλε;')
    self.assertTrue(self.heard[0].url.endswith('/clubs/agents/invitation/'))
    self.assertIn('περιμένουμε απάντηση', self.as_seen_by(self.trinity))
    self.assertNotIn('φεύγει στις', self.page('/clubs/agents/'))
    # In their header and on the club's page.
    self.assertIn('agents-pill.svg', self.as_seen_by(self.neo, '/rules/'))
    self.assertIn('Έχεις πρόσκληση', self.page('/clubs/agents/'))
    self.assertNotIn('rulebook', self.page('/clubs/agents/'))
    # It has the club's rules, who calls them and two pills. Reading isn't an answer.
    page = self.page('/clubs/agents/invitation/')
    for text in ('Ξύπνα, Neo…', '<b>Trinity</b>', 'Πληρώνεις. Αλλιώς', 'Αρνούμαι', 'Δέχομαι'):
      self.assertIn(text, page)
    self.assertEqual(self.scene(self.neo), 'asked')
    # Yes: they wait, the captain hears at once and nobody else does.
    self.pill(self.neo, 'yes')
    self.assertEqual(self.stored(self.neo).clubs, ['chess'])
    self.assertEqual(self.later(), [('morpheus', 'Neo πήρε το κόκκινο χάπι')])
    self.assertTrue(self.heard[0].url.endswith('/clubs/agents/#requests'))
    self.assertEqual(self.scene(self.neo), 'yes')
    state = self.client.get('/clubs/agents/invitation/state/')
    self.assertEqual(
      (state.get_json(), state.headers['Cache-Control']), ({'state': 'yes'}, 'no-store')
    )
    self.assertNotIn('rulebook', self.page('/clubs/agents/'))
    # The special offer is the captain's alone, with how many wait in the header.
    self.assertNotIn('Ειδική προσφορά', self.as_seen_by(self.trinity))
    self.assertIn('περιμένει τον root', self.page('/clubs/agents/'))
    self.assertNotIn('#requests', self.page('/rules/'))
    self.assertIn('Ειδική προσφορά', self.as_seen_by(self.morpheus))
    self.assertRegex(self.page('/rules/'), r'href="/clubs/agents/#requests"[^>]*>.*<b>1</b></a>')
    # In, with everything else they had as it was.
    self.open_door(self.morpheus, self.neo, 'yes')
    neo = self.stored(self.neo)
    self.assertEqual((sorted(neo.clubs), neo.prospect), (['agents', 'chess'], True))
    self.assertEqual(self.later(), [('neo', 'Access granted'), ('trinity', 'Neo είναι μέσα.')])
    self.assertEqual(self.scene(self.neo), 'in')
    self.assertEqual(self.client.get('/clubs/agents/invitation/state/').get_json(), {'state': 'in'})
    self.assertIn('rulebook.txt', self.page('/clubs/agents/'))
    self.assertNotIn('Ειδική προσφορά', self.as_seen_by(self.morpheus))
    self.assertNotIn('#requests', self.page('/rules/'))
    # A second tap, late: nothing.
    self.open_door(self.morpheus, self.neo, 'no')
    self.assertIn('agents', self.stored(self.neo).clubs)
    self.assertEqual(self.later(minutes=30), [])

  def test_agents_a_no_leaves_everything_as_it_was(self):
    self.agents_by_invitation()
    self.call_agent(self.trinity, self.neo)
    self.later(minutes=11)
    before = self.stored(self.neo).to_dict(exclude=['modified'])
    self.pill(self.neo, 'no')
    self.assertEqual(self.scene(self.neo), 'no')
    # The wrong pill: ten minutes to say so, and nobody knows.
    self.assertIn('περιμένουμε απάντηση', self.as_seen_by(self.trinity))
    self.assertEqual(self.later(minutes=9), [])
    self.assertIn('Πήρα λάθος χάπι', self.as_seen_by(self.neo, '/clubs/agents/invitation/'))
    self.pill(self.neo, 'undo')
    self.assertEqual(self.scene(self.neo), 'asked')
    self.assertEqual(self.later(minutes=30), [])
    # No for good: whoever called them hears, and nobody else sees it.
    self.pill(self.neo, 'no')
    self.assertEqual(self.later(minutes=11), [('trinity', 'Neo πήρε το μπλε χάπι')])
    self.assertEqual(self.stored(self.neo).to_dict(exclude=['modified']), before)
    self.assertNotIn('Πήρα λάθος χάπι', self.as_seen_by(self.neo, '/clubs/agents/invitation/'))
    self.pill(self.neo, 'undo')
    self.pill(self.neo, 'yes')
    self.assertEqual(self.scene(self.neo), 'no')
    self.assertNotIn('agents-pill.svg', self.page('/rules/'))
    self.assertIn('πήρε το μπλε χάπι', self.as_seen_by(self.trinity))
    self.assertIn('πήρε το μπλε χάπι', self.as_seen_by(self.morpheus))
    self.assertNotIn('πήρε το μπλε χάπι', self.as_seen_by(self.tank))
    # Anybody in the club can call them again. Yes, and then no after all.
    self.call_agent(self.tank, self.neo)
    self.assertEqual(self.later(minutes=11), [('neo', 'Ξύπνα, Neo…')])
    self.pill(self.neo, 'yes')
    self.pill(self.neo, 'no')
    self.assertEqual(self.later(minutes=11), [('tank', 'Neo πήρε το μπλε χάπι')])
    self.open_door(self.morpheus, self.neo, 'yes')
    self.assertEqual(self.stored(self.neo).clubs, ['chess'])
    # A week later it is as if nothing was ever sent.
    self.later(minutes=8 * 24 * 60)
    self.assertIsNone(self.scene(self.neo))
    self.assertNotIn('πήρε το μπλε χάπι', self.as_seen_by(self.tank))

  def test_agents_the_captain_says_no(self):
    self.agents_by_invitation()
    self.call_agent(self.trinity, self.neo)
    self.pill(self.neo, 'yes')  # before the ten minutes: the link was sent by hand
    self.assertEqual(self.later(), [('morpheus', 'Neo πήρε το κόκκινο χάπι')])
    self.open_door(self.morpheus, self.neo, 'no')
    # Ten minutes to change it, and until then only the captain knows.
    self.assertIn('Αναίρεση', self.page('/clubs/agents/'))
    self.assertEqual(self.scene(self.neo), 'yes')
    self.assertIn('περιμένει τον root', self.as_seen_by(self.trinity))
    self.open_door(self.morpheus, self.neo, 'undo')
    self.assertNotIn('Αναίρεση', self.page('/clubs/agents/'))
    self.assertEqual(self.later(minutes=11), [])
    self.open_door(self.morpheus, self.neo, 'no')
    self.assertEqual(
      self.later(minutes=11), [('neo', 'Access denied'), ('trinity', 'Access denied: Neo')]
    )
    self.assertEqual(self.scene(self.neo), 'refused')
    self.assertEqual(self.stored(self.neo).clubs, ['chess'])
    self.open_door(self.morpheus, self.neo, 'undo')
    self.pill(self.neo, 'yes')
    self.assertEqual(self.scene(self.neo), 'refused')
    # The last word stands for a week, unless the captain is the one who asks.
    choice = '<option value="%d">Neo</option>' % self.neo.key.id()
    self.assertNotIn(choice, self.as_seen_by(self.tank))
    self.call_agent(self.tank, self.neo)
    self.assertEqual(self.scene(self.neo), 'refused')
    self.assertIn(choice, self.as_seen_by(self.morpheus))
    self.later(minutes=8 * 24 * 60)
    self.assertIn(choice, self.as_seen_by(self.tank))
    self.call_agent(self.tank, self.neo)
    self.assertEqual(self.later(minutes=11), [('neo', 'Ξύπνα, Neo…')])

  def test_agents_the_captains_own_invitation_needs_only_a_yes(self):
    self.agents_by_invitation()
    self.call_agent(self.morpheus, self.neo)
    self.later(minutes=11)
    self.assertNotIn('Τον τελευταίο λόγο', self.as_seen_by(self.neo, '/clubs/agents/invitation/'))
    self.pill(self.neo, 'yes')
    self.assertIn('agents', self.stored(self.neo).clubs)
    self.assertEqual(self.later(), [('morpheus', 'Neo είναι μέσα.')])
    # Called by the captain of then: it waits for the captain of now.
    self.call_agent(self.morpheus, self.carol)
    self.morpheus.owns, self.trinity.owns = [], ['agents']
    self.morpheus.put()
    self.trinity.put()
    self.pill(self.carol, 'yes')
    self.assertNotIn('agents', self.stored(self.carol).clubs)
    self.open_door(self.trinity, self.carol, 'yes')
    self.assertIn('agents', self.stored(self.carol).clubs)

  def test_agents_without_a_captain_and_in_the_captains_place(self):
    self.agents_by_invitation()
    self.morpheus.owns = []
    self.morpheus.put()
    self.bob.founder = True
    self.bob.put()
    self.subscribe(self.admin)
    # The admins hear, and whoever runs every club opens.
    self.call_agent(self.trinity, self.neo)
    self.pill(self.neo, 'yes')
    self.assertEqual(self.later(), [('admin', 'Neo took the red pill')])
    self.assertIn(
      'Τώρα αποφασίζουν οι ιδρυτές.', self.as_seen_by(self.neo, '/clubs/agents/invitation/')
    )
    self.assertIn('/clubs/agents/#requests', self.as_seen_by(self.admin, '/rules/'))
    self.open_door(self.bob, self.neo, 'yes')
    self.assertIn('agents', self.stored(self.neo).clubs)
    # An admin who is called isn't their own captain, whether there is one or not.
    self.call_agent(self.trinity, self.admin)
    self.pill(self.admin, 'yes')
    for owns in ([], ['agents']):
      self.morpheus.owns = owns
      self.morpheus.put()
      self.assertNotIn('Ειδική προσφορά', self.as_seen_by(self.admin))
      self.open_door(self.admin, self.admin, 'yes')
      self.assertEqual(self.stored(self.admin).clubs, ['tennis'])
    self.open_door(self.morpheus, self.admin, 'yes')
    self.assertIn('agents', self.stored(self.admin).clubs)

  def test_agents_an_invitation_is_taken_back(self):
    self.agents_by_invitation()
    self.call_agent(self.trinity, self.neo)
    # Not by another member, and in time nobody ever knows.
    self.call_agent(self.tank, self.neo, off=True)
    self.assertEqual(self.scene(self.neo), 'asked')
    self.call_agent(self.trinity, self.neo, off=True)
    self.assertIsNone(self.scene(self.neo))
    self.assertEqual(self.later(minutes=30), [])
    self.pill(self.neo, 'yes')
    self.assertEqual((self.stored(self.neo).clubs, self.later()), (['chess'], []))
    # One invitation each: the second member to call them comes too late.
    self.call_agent(self.trinity, self.neo)
    self.call_agent(self.tank, self.neo)
    self.assertIn('Κάποιος πρόλαβε.', self.page('/clubs/agents/'))
    self.later(minutes=11)
    self.assertIn('<b>Trinity</b>', self.as_seen_by(self.neo, '/clubs/agents/invitation/'))
    # The captain can take back anybody's. Once it is answered it stays.
    self.call_agent(self.morpheus, self.neo, off=True)
    self.assertIsNone(self.scene(self.neo))
    self.call_agent(self.tank, self.neo)
    self.pill(self.neo, 'yes')
    self.call_agent(self.tank, self.neo, off=True)
    self.assertEqual(self.scene(self.neo), 'yes')
    # Nobody who is in already, and not oneself.
    for user_db in (self.tank, self.trinity):
      self.call_agent(self.tank, user_db)
      self.assertNotIn('φεύγει στις', self.page('/clubs/agents/'))

  def test_agents_invitation_is_for_the_invited(self):
    self.agents_by_invitation()
    url = '/clubs/agents/invitation/'
    # A visitor signs in first, and learns no more than that.
    page = self.app.test_client().get(url).text
    self.assertIn('agents-invite is-who', page)
    self.assertIn('/signin/', page)
    for hidden in ('Πληρώνεις. Αλλιώς', 'Trinity', 'Morpheus'):
      self.assertNotIn(hidden, page)
    self.assertEqual(self.app.test_client().post(url, data={'say': 'yes'}).status_code, 302)
    # Whoever has none is back on the club's page.
    self.login(self.neo)
    response = self.client.get(url)
    self.assertEqual((response.status_code, response.location), (302, '/clubs/agents/'))
    self.assertIn('Δεν υπάρχει πρόσκληση για σένα εδώ.', self.page('/clubs/agents/'))
    # A member sees what they would send, and tries it with nothing to answer.
    self.login(self.trinity)
    for look, following in (
      ('', 'yes'),
      ('?look=asked', 'yes'),
      ('?look=yes', 'no'),
      ('?look=no', 'asked'),
    ):
      page = self.page(url + look)
      self.assertIn('Έτσι τη βλέπουν όσοι καλείς.', page)
      self.assertNotIn('name="say"', page)
      self.assertIn('look=%s"' % following, page)
    self.assertIn('Trinity', self.page(url))
    self.assertIn('agents-invite is-in', self.page(url + '?look=in'))
    # An admin from outside invites too, but the rules in it aren't theirs to read.
    self.assertIn('look=asked', self.as_seen_by(self.trinity))
    page = self.as_seen_by(self.admin)
    self.assertIn('id="invite"', page)
    self.assertNotIn('look=asked', page)
    self.assertEqual(self.pill(self.trinity, 'maybe').status_code, 400)
    # The address of that look, sent by hand, is the invitation for whoever has one.
    self.call_agent(self.trinity, self.neo)
    self.login(self.neo)
    page = self.page(url + '?look=no')
    self.assertIn('name="say" value="yes"', page)
    # Not for search engines, and with a picture of its own to share.
    self.assertIn('<meta name="robots" content="noindex">', page)
    self.assertNotIn(url, self.client.get('/sitemap.xml').text)
    picture = re.search(r'property="og:image" content="[^"]*?/p/(img/[^"?]+)', page).group(1)
    path = os.path.join(os.path.dirname(__file__), '..', 'main', 'static', picture)
    self.assertLess(os.path.getsize(path), 600 * 1024)  # WhatsApp shows nothing over it

  def test_agents_an_invitation_goes_with_its_member(self):
    import invites

    self.agents_by_invitation()
    for user_db in (self.neo, self.carol, self.bob):
      self.call_agent(self.trinity, user_db)
    kept = lambda: sorted(int(key) for key in self.model.ClubInvites.get_by_id('agents').people)
    self.assertEqual(len(kept()), 3)
    # Put in by an admin: there is nothing left to answer.
    self.login(self.admin)
    self.save_member(self.carol, clubs=['agents'])
    self.assertIn('agents', self.stored(self.carol).clubs)
    self.assertEqual(kept(), sorted([self.neo.key.id(), self.bob.key.id()]))
    # Deactivated: no answer, no news and no row.
    neo = self.stored(self.neo)
    neo.active = False
    neo.put()
    self.assertEqual(self.later(minutes=11), [('bob', 'Ξύπνα, Bob…')])
    self.assertNotIn('Neo', self.as_seen_by(self.trinity).split('id="invite"')[1])
    self.assertIsNone(invites.answer('agents', neo, True, self.now))
    # Deleted, and so is the invitation.
    import_api = __import__('api.v1.user', fromlist=['user'])
    import_api.delete_user_dbs([self.neo.key])
    self.assertEqual(kept(), [self.bob.key.id()])

  def test_agents_the_captain_undoes_a_removal(self):
    self.agents_by_invitation()
    self.login(self.morpheus)
    tank = self.tank.key.id()
    back = '/clubs/agents/manage/%d/back/' % tank
    remove = {'action': 'remove', 'user_id': tank}
    self.client.post('/clubs/agents/manage/', data=remove)
    self.assertEqual(self.stored(self.tank).clubs, [])
    self.client.post(back)
    self.assertEqual(self.stored(self.tank).clubs, ['agents'])
    # Only the undo of what they just did: later there is just the invitation.
    self.client.post('/clubs/agents/manage/', data=remove)
    with self.client.session_transaction() as session:
      session.pop('club-undo')
    self.assertEqual(self.client.post(back).status_code, 404)
    self.assertEqual(self.stored(self.tank).clubs, [])
    page = self.page('/clubs/agents/manage/')
    self.assertIn('/clubs/agents/#invite', page)
    self.assertNotIn('value="add"', page)

  def test_agents_invitation_reads_in_every_language(self):
    import i18n

    self.agents_by_invitation()
    self.call_agent(self.trinity, self.neo)
    self.later(minutes=11)
    looks = ['/clubs/agents/invitation/?look=' + look for look in ('asked', 'yes', 'no', 'in')]
    self.pill(self.neo, 'yes')
    for lang in i18n.LANGUAGES[1:]:
      for user_db, paths in (
        (self.neo, ['/clubs/agents/', '/clubs/agents/invitation/', '/profile/', '/tour/']),
        (self.trinity, ['/clubs/agents/'] + looks),
        (self.morpheus, ['/clubs/agents/', '/clubs/agents/manage/', '/rules/']),
      ):
        self.login(user_db)
        self.client.get('/lang/%s/' % lang)
        for path in paths:
          page = self.page(path)
          for own in ('Ελληνικά', 'Ελλάδα', 'Κύπρος'):  # languages and countries keep theirs
            page = page.replace(own, '')
          greek = re.findall(r'[^<>"]*[α-ωά-ώ][^<>"]*', page)
          self.assertEqual(greek, [], '%s %s' % (lang, path))

  def test_agents_page_has_its_second_name_and_its_mentor(self):
    import clubs

    self.join_agents(self.alice)
    page = self.client.get('/clubs/agents/').get_data(as_text=True)
    self.assertIn('<div class="history-kicker">Dead Pixel Society</div>', page)
    self.assertIn('<h1>Agents<', page)
    # The mentor has no account yet: the username, linked to his GitHub.
    self.assertIn(
      '<b><a href="https://github.com/ksymeon" target="_blank" rel="noopener">ksymeon</a></b>',
      page,
    )
    self.assertIn('<span>mentor</span>', page)
    self.assertNotIn('href="/ksymeon/"', page)
    # Every list keeps the first name.
    for path in ('/clubs/', '/history/', '/alice/'):
      listed = self.client.get(path).get_data(as_text=True)
      self.assertIn('Agents', listed, path)
      self.assertNotIn('Dead Pixel Society', listed, path)
    self.assertEqual(self.client.get('/og/agents.png').status_code, 200)
    # With an account the mentor's name links to their page, in the club or not.
    mentor = self.make_user('ksymeon')
    mentor.nickname = 'Oracle'
    mentor.put()
    page = self.client.get('/clubs/agents/').get_data(as_text=True)
    self.assertIn('<b><a href="/ksymeon/">Oracle</a></b>', page)
    self.assertNotIn('github.com/ksymeon', page)
    self.assertNotIn('agents-group-mentor', page)
    # The mentor of the Poures, for life: a tag on his page and his profile,
    # set in code by his username. Nobody else has it, and nothing stores it.
    self.assertTrue(mentor.mentor)
    self.assertFalse(self.alice.mentor)
    self.assertNotIn('mentor', mentor.to_dict())
    self.assertIn('class="tag-mentor"', self.client.get('/ksymeon/').get_data(as_text=True))
    self.assertNotIn('tag-mentor', self.client.get('/alice/').get_data(as_text=True))
    self.login(mentor)
    self.assertIn('class="tag-mentor"', self.client.get('/profile/').get_data(as_text=True))
    self.login(self.alice)
    self.assertNotIn('tag-mentor', self.client.get('/profile/').get_data(as_text=True))
    self.client.get('/signout/')
    # In the club, their group in the list says so: a captain stays a captain.
    self.join_agents(mentor)
    page = self.client.get('/clubs/agents/').get_data(as_text=True)
    self.assertIn('<td class="agents-group agents-group-mentor">mentor</td>', page)
    self.assertEqual(clubs.ls_group(mentor, 'agents'), 'mentor')
    self.assertEqual(clubs.ls_group(mentor, 'poker'), 'mentor')  # a mentor in general
    mentor.owns = ['agents']
    self.assertEqual(clubs.ls_group(mentor, 'agents'), 'root')

  def test_agents_meetings_are_for_the_members_only(self):
    from datetime import datetime, timedelta

    import meetings
    import model
    import push

    sent = self.mock_webpush()
    self.join_agents(self.alice, self.bob)
    self.subscribe(self.alice, self.bob, self.carol)
    ask = '/clubs/agents/meetings/ask/'
    # Nobody but the club: no list on the page, no asking.
    self.assertNotIn('id="meetings"', self.client.get('/clubs/agents/').get_data(as_text=True))
    self.assertEqual(self.client.get(ask).status_code, 302)
    self.login(self.carol)
    self.assertNotIn('id="meetings"', self.client.get('/clubs/agents/').get_data(as_text=True))
    self.assertEqual(self.client.get(ask).status_code, 403)
    self.assertEqual(self.client.post(ask).status_code, 403)
    self.assertEqual(self.client.get('/clubs/poker/meetings/ask/').status_code, 404)
    self.assertEqual(model.Meeting.query().count(), 0)

    # A member sees the next slot with nothing in it: Wednesday at 22:00, Greek time.
    self.login(self.alice)
    start, nothing = meetings.next_up('agents', datetime.utcnow())
    self.assertIsNone(nothing)
    local = meetings.to_local(start)
    day = local.strftime('%Y-%m-%d')
    self.assertEqual((local.weekday(), local.strftime('%H:%M')), (2, '22:00'))
    page = self.client.get('/clubs/agents/').get_data(as_text=True)
    self.assertIn('id="meetings"', page)
    self.assertIn('Κανένα Meeting ακόμα', page)
    self.assertIn('Ζήτα Meeting', page)
    self.assertIn('Κάθε Τετάρτη στις 22:00', page)
    # Asking with something concrete: a form where all of it can stay empty.
    form = self.client.get(ask).get_data(as_text=True)
    self.assertIn('<option value="%d">Bob</option>' % self.bob.key.id(), form)
    self.assertNotIn('<option value="%d">' % self.carol.key.id(), form)
    self.assertNotIn('datetime-local', form)

    # She pings: the meeting is on, she is in, and the other member hears about it.
    response = self.client.post(ask)
    self.assertEqual(response.status_code, 302)
    self.assertTrue(response.headers['Location'].endswith('/clubs/agents/#meetings'))
    meeting_db = model.Meeting.query().get()
    self.assertEqual(meeting_db.key.id(), 'agents-' + day)
    self.assertEqual(
      (meeting_db.club, meeting_db.user_key, meeting_db.starts_at),
      ('agents', self.alice.key, start),
    )
    self.assertEqual(meeting_db.going_keys, [self.alice.key])
    self.assertIsNone(meeting_db.shaman_key)
    self.run_tasks()
    [ping] = self.pushes(sent, 'bob')
    self.assertEqual(ping['title'], 'Alice ζήτησε Meeting')
    self.assertIn('Dead Pixel Society · Τετάρτη', ping['body'])
    self.assertIn('στις 22:00. Είσαι μέσα;', ping['body'])
    self.assertTrue(ping['url'].endswith('/clubs/agents/#meetings'))
    self.assertEqual(self.pushes(sent, 'alice') + self.pushes(sent, 'carol'), [])
    # One at a time: asking again changes nothing, and nobody is told twice.
    self.client.post(ask, data={'topic': 'Another one'})
    self.login(self.bob)
    self.client.post(ask)
    self.assertEqual(self.client.get(ask).status_code, 302)
    self.run_tasks()
    self.assertEqual(model.Meeting.query().count(), 1)
    self.assertEqual(meeting_db.key.get(use_cache=False, use_memcache=False).topic, '')
    self.assertEqual(len(sent), 1)

    # The other member sees it on, with the pencil: its topic, its link and
    # its shaman are any member's to set. Calling it off is not his.
    edit = '/clubs/agents/meetings/%s/' % day
    page = self.client.get('/clubs/agents/').get_data(as_text=True)
    self.assertIn('agents-on', page)
    self.assertNotIn('Ζήτα Meeting', page)
    self.assertIn('<span>22:00 ', page)
    self.assertIn('href="%s"' % edit, page)
    self.assertIn('χωρίς link ακόμα', page)
    self.assertIn('το παίρνω εγώ', page)
    self.assertNotIn('Ματαίωση Meeting', self.client.get(edit).get_data(as_text=True))
    self.assertEqual(self.client.post(edit + 'delete/').status_code, 403)
    self.assertEqual(self.client.get('/clubs/agents/meetings/2026-01-07/').status_code, 404)

    # The shaman's seat is empty: any member takes it with one tap.
    seat = edit + 'shaman/'

    def shaman_key():
      return meeting_db.key.get(use_cache=False, use_memcache=False).shaman_key

    self.assertIn('action="%s"' % seat, page)
    self.assertEqual(self.client.post(seat, data={'take': '1'}).status_code, 302)
    self.assertEqual(shaman_key(), self.bob.key)
    self.client.post(seat, data={'take': '1'})  # a second tap changes nothing
    self.assertEqual(shaman_key(), self.bob.key)
    page = self.client.get('/clubs/agents/').get_data(as_text=True)
    self.assertIn('agents-seat-leave', page)
    self.assertNotIn('το παίρνω εγώ', page)
    # Once taken, nobody takes it over with a tap, or empties it for him.
    self.login(self.alice)
    page = self.client.get('/clubs/agents/').get_data(as_text=True)
    self.assertNotIn('action="%s"' % seat, page)
    self.client.post(seat, data={'take': '1'})
    self.client.post(seat)
    self.assertEqual(shaman_key(), self.bob.key)
    self.login(self.carol)
    self.assertEqual(self.client.post(seat, data={'take': '1'}).status_code, 403)
    # He leaves it again.
    self.login(self.bob)
    self.assertEqual(self.client.post(seat).status_code, 302)
    self.assertIsNone(shaman_key())

    # Taking the seat said he is in. He takes that back with a tap, and says it again.
    going = edit + 'going/'

    def going_keys():
      return meeting_db.key.get(use_cache=False, use_memcache=False).going_keys

    self.assertEqual(going_keys(), [self.alice.key, self.bob.key])
    self.assertEqual(self.client.post(going).status_code, 302)
    self.assertEqual(going_keys(), [self.alice.key])
    self.client.post(going, data={'going': '1'})
    self.client.post(going, data={'going': '1'})  # twice is once
    self.assertEqual(going_keys(), [self.alice.key, self.bob.key])
    self.login(self.carol)
    self.assertEqual(self.client.post(going, data={'going': '1'}).status_code, 403)
    self.login(self.alice)
    page = self.client.get('/clubs/agents/').get_data(as_text=True)
    self.assertIn('action="%s"' % going, page)
    self.assertIn('μέσα (2):', page)
    self.assertIn('Alice,', page)

    # Any member makes it concrete: a topic, the link of the call and a shaman.
    self.login(self.bob)
    data = {
      'topic': 'Skills and hooks',
      'link': 'meet.google.com/abc-defg-hij',
      'shaman': str(self.alice.key.id()),
    }
    self.assertEqual(self.client.post(edit, data=dict(data, shaman='12345')).status_code, 200)
    # Only an https address is a link: anything else comes back with a note.
    for bad in (
      'javascript:alert(1)',
      'meet',
      'https://meet google com',
      'ftp://meet.google.com/x',
    ):
      self.assertEqual(self.client.post(edit, data=dict(data, link=bad)).status_code, 200, bad)
    self.assertEqual(self.client.post(edit, data=data).status_code, 302)
    meeting_db = meeting_db.key.get(use_cache=False, use_memcache=False)
    self.assertEqual(meeting_db.shaman_key, self.alice.key)
    # As the Meet app copies it, without the https:// in front.
    self.assertEqual(meeting_db.link, 'https://meet.google.com/abc-defg-hij')
    page = self.client.get('/clubs/agents/').get_data(as_text=True)
    self.assertIn('Skills and hooks', page)
    self.assertIn('href="https://meet.google.com/abc-defg-hij"', page)
    self.assertIn('Μπες στο Meet', page)
    self.assertIn('shaman:', page)
    self.assertIn('href="/alice/"', page)
    # Whoever is not in the club never gets the link. An admin from outside
    # sees the meeting and can change it, without the link, which stays.
    self.login(self.carol)
    self.assertNotIn('meet.google.com', self.client.get('/clubs/agents/').get_data(as_text=True))
    self.login(self.admin)
    page = self.client.get('/clubs/agents/').get_data(as_text=True)
    self.assertIn('Skills and hooks', page)
    self.assertNotIn('meet.google.com', page)
    self.assertNotIn('Μπες στο Meet', page)
    form = self.client.get(edit).get_data(as_text=True)
    self.assertIn('Skills and hooks', form)
    self.assertNotIn('meet.google.com', form)
    self.assertNotIn('name="link"', form)
    self.assertEqual(self.client.post(edit, data=dict(data, link='')).status_code, 302)
    self.assertEqual(
      meeting_db.key.get(use_cache=False, use_memcache=False).link,
      'https://meet.google.com/abc-defg-hij',
    )
    self.login(self.bob)
    # A saved link that is not an https one is never one to press.
    meeting_db.link = 'javascript:alert(1)'
    meeting_db.put()
    page = self.client.get('/clubs/agents/').get_data(as_text=True)
    self.assertNotIn('href="javascript', page)
    self.assertIn('χωρίς link ακόμα', page)
    meeting_db.link = 'https://meet.google.com/abc-defg-hij'
    meeting_db.put()

    # Half an hour before it the members hear that it is about to begin, and
    # at any other hour the Wednesday job is quiet.
    self.assertEqual(push.meetings_soon(start - timedelta(hours=5)), 0)
    self.assertEqual(push.meetings_soon(start - timedelta(minutes=30)), 2)
    soon = self.pushes(sent, 'bob')[-1]
    self.assertEqual(soon['title'], 'Dead Pixel Society στις 22:00')
    self.assertEqual(soon['body'], 'Skills and hooks')
    # It rings though the ping may still be on the phone, and a phone that
    # can't take it within half an hour of the start never shows it.
    self.assertEqual((ping['tag'], ping['again'], soon['again']), (soon['tag'], False, True))
    self.assertEqual(sent[-1][2]['ttl'], 3600)
    self.assertEqual(len(self.pushes(sent, 'alice')), 1)
    self.assertEqual(self.pushes(sent, 'carol'), [])
    self.assertEqual(self.client.get('/admin/cron/meetings/').status_code, 403)
    with open(os.path.join(os.path.dirname(__file__), '..', 'main', 'cron.yaml')) as cron:
      self.assertIn('schedule: every wednesday 21:30\n    timezone: Europe/Athens', cron.read())

    # Once it's over it moves under the earlier ones, and the next Wednesday
    # is free for anyone to ask for. Two weeks back: on a Wednesday night the
    # next slot is a week away and today's is still on.
    before = start - timedelta(days=14)
    model.Meeting(
      id=meetings.key_name('agents', before),
      club='agents',
      user_key=meeting_db.user_key,
      starts_at=before,
      topic=meeting_db.topic,
      link=meeting_db.link,
      shaman_key=meeting_db.shaman_key,
      going_keys=meeting_db.going_keys,
    ).put()
    meeting_db.key.delete()
    old = '/clubs/agents/meetings/%s/' % meetings.day_of(before)
    page = self.client.get('/clubs/agents/').get_data(as_text=True)
    self.assertIn('τα προηγούμενα', page)
    self.assertIn('Κανένα Meeting ακόμα', page)
    self.assertIn('Skills and hooks', page)
    self.assertIn('ήταν (2):', page)  # who was in stays
    self.assertNotIn('meet.google.com', page)  # the call is over
    self.assertNotIn('action="%sshaman/"' % old, page)  # and so is the say on its shaman
    self.assertNotIn('action="%sgoing/"' % old, page)
    self.assertNotIn('href="%s"' % old, page)
    self.assertEqual(self.client.get(old).status_code, 403)
    self.assertEqual(push.meetings_soon(start - timedelta(minutes=30)), 0)  # nobody asked
    # The next one starts with the same call, a ping too.
    self.assertIn(
      'value="https://meet.google.com/abc-defg-hij"', self.client.get(ask).get_data(as_text=True)
    )
    self.assertEqual(self.client.post(ask, data={'topic': 'Evals'}).status_code, 302)
    meeting_db = meetings.get('agents', day)
    self.assertEqual(
      (meeting_db.user_key, meeting_db.topic, meeting_db.link),
      (self.bob.key, 'Evals', 'https://meet.google.com/abc-defg-hij'),
    )
    # Whoever asked for it calls it off; so does whoever runs the club, who
    # also puts right the ones that are over.
    self.assertIn('Ματαίωση Meeting', self.client.get(edit).get_data(as_text=True))
    self.login(self.alice)
    self.assertEqual(self.client.post(edit + 'delete/').status_code, 403)
    self.alice.owns = ['agents']
    self.alice.put()
    self.assertEqual(self.client.get(old).status_code, 200)
    self.assertEqual(self.client.post(old + 'delete/').status_code, 403)  # it happened: it stays
    self.assertEqual(self.client.post(edit + 'delete/').status_code, 302)
    self.assertEqual(
      [db.key.id() for db in model.Meeting.query()], ['agents-' + meetings.day_of(before)]
    )
    self.assertIn('Ζήτα Meeting', self.client.get('/clubs/agents/').get_data(as_text=True))

  def test_the_header_shows_the_agents_a_coming_meeting(self):
    from datetime import datetime, timedelta

    import meetings
    import model

    def sign():
      page = self.client.get('/rules/').get_data(as_text=True)
      return 'class="meeting-sign ' in page and 'href="/clubs/agents/#meetings"' in page

    self.join_agents(self.alice, self.bob)
    self.login(self.bob)
    self.assertFalse(sign())  # nobody asked for one
    # One that is over is no reason for a sign either.
    now = datetime.utcnow()
    before = meetings.slot_start('agents', now) - timedelta(days=7)
    model.Meeting(
      id=meetings.key_name('agents', before),
      club='agents',
      user_key=self.alice.key,
      starts_at=before,
    ).put()
    self.assertFalse(sign())

    meeting_db, _new = meetings.ask('agents', self.alice, now)
    self.assertTrue(sign())
    # The rain falls while he is not in, stops once he is, and back.
    page = self.client.get('/rules/').text
    self.assertIn('στις 22:00. Είσαι μέσα;" aria-label="Agents Meeting: ', page)
    self.assertIn('/clubs/agents-rain.svg', page)
    self.assertNotIn('meeting-sign-in', page)
    going = '/clubs/agents/meetings/%s/going/' % meetings.day_of(meeting_db.starts_at)
    self.client.post(going, data={'going': '1'})
    page = self.client.get('/rules/').text
    self.assertIn('στις 22:00" aria-label="Agents Meeting: ', page)
    self.assertIn('meeting-sign-in', page)
    self.assertNotIn('/clubs/agents-rain.svg', page)
    self.client.post(going)
    self.assertNotIn('meeting-sign-in', self.client.get('/rules/').text)
    # Nobody but the club: not a member of other clubs, not an admin, not a visitor.
    self.login(self.carol)
    self.assertFalse(sign())
    self.carol.admin = True
    self.carol.put()
    self.assertFalse(sign())
    self.assertFalse('meeting-sign' in self.app.test_client().get('/rules/').text)

    self.login(self.bob)
    meeting_db.key.delete()  # called off
    self.assertFalse(sign())

  def test_meetings_keep_one_slot_a_week(self):
    from datetime import datetime, timedelta

    import meetings
    import model

    # Wednesday 13 January 2027 at 22:00 in Greece is 20:00 UTC.
    slot = datetime(2027, 1, 13, 20, 0)
    week = timedelta(days=7)
    for now in (
      datetime(2027, 1, 7, 0, 0),  # last week's is over since this minute
      datetime(2027, 1, 10, 18, 0),
      slot,
      slot + timedelta(hours=3, minutes=59),
    ):
      self.assertEqual(meetings.slot_start('agents', now), slot, now)
    self.assertEqual(meetings.slot_start('agents', slot + timedelta(hours=4)), slot + week)
    # In the summer the same hour of Greece is an hour earlier in UTC.
    self.assertEqual(
      meetings.slot_start('agents', datetime(2027, 7, 5, 12, 0)), datetime(2027, 7, 7, 19, 0)
    )
    self.assertEqual(meetings.key_name('agents', slot), 'agents-2027-01-13')

    # Nobody asked: the slot is free until it begins, then it is gone.
    now = datetime(2027, 1, 10, 18, 0)
    self.assertEqual(meetings.next_up('agents', now), (slot, None))
    self.assertEqual(meetings.next_up('agents', slot + timedelta(minutes=1)), (slot + week, None))
    # A member asks: it is on, they are in. One at a time: whoever asks next finds it on.
    member, other = self.make_user('neo'), self.make_user('trinity')
    for user_db in (member, other):
      user_db.clubs = ['agents']
      user_db.put()
    meeting_db, new = meetings.ask('agents', member, now, topic='Hooks', shaman_key=other.key)
    self.assertTrue(new)
    self.assertEqual(
      (meeting_db.key.id(), meeting_db.starts_at, meeting_db.user_key, meeting_db.shaman_key),
      ('agents-2027-01-13', slot, member.key, other.key),
    )
    self.assertEqual(meeting_db.going_keys, [member.key])
    again, new = meetings.ask('agents', other, now, topic='Mine')
    self.assertFalse(new)
    self.assertEqual((again.key, again.topic), (meeting_db.key, 'Hooks'))
    # It stays the coming one until a few hours after its start; then it is
    # one of the older ones and next week's slot is free.
    late, over = slot + timedelta(hours=3), slot + timedelta(hours=5)
    self.assertEqual(meetings.next_up('agents', late), (slot, meeting_db))
    self.assertEqual(meetings.next_up('agents', over), (slot + week, None))
    self.assertEqual(meetings.older([meeting_db], late), [])
    self.assertEqual(meetings.older([meeting_db], over), [meeting_db])

    # Admins see and change them without being in the club; a club that keeps none has none.
    admin = model.User(name='Ann', nickname='Ann', username='ann', admin=True)
    guest = model.User(name='Gus', nickname='Gus', username='gus')
    self.assertTrue(meetings.can_see(admin, 'agents'))
    self.assertFalse(meetings.can_see(guest, 'agents'))
    self.assertFalse(meetings.can_see(None, 'agents'))
    self.assertFalse(meetings.can_see(admin, 'poker'))
    # The coming one is any member's to change; one that is over is for
    # whoever runs the club and the admins.
    for user_db, coming, past in ((member, True, False), (other, True, False), (admin, True, True)):
      self.assertEqual(meetings.can_change(user_db, meeting_db, late), coming)
      self.assertEqual(meetings.can_change(user_db, meeting_db, over), past)
    self.assertFalse(meetings.can_change(guest, meeting_db, late))
    # Whoever asked for it calls it off, while it is still to come.
    self.assertTrue(meetings.can_call_off(member, meeting_db, late))
    self.assertFalse(meetings.can_call_off(other, meeting_db, late))
    self.assertTrue(meetings.can_call_off(admin, meeting_db, late))
    self.assertFalse(meetings.can_call_off(member, meeting_db, over))
    self.assertFalse(meetings.can_call_off(admin, meeting_db, over))
    # The empty shaman's seat of the coming meeting is a member's to take, not an
    # admin's from outside the club, and only whoever sits in it leaves it.
    self.assertFalse(meetings.can_take(member, meeting_db, late))
    self.assertTrue(meetings.can_leave(other, meeting_db, late))
    self.assertFalse(meetings.can_leave(member, meeting_db, late))
    self.assertFalse(meetings.can_leave(other, meeting_db, over))
    meeting_db.shaman_key = None
    self.assertTrue(meetings.can_take(member, meeting_db, late))
    self.assertFalse(meetings.can_take(member, meeting_db, over))
    self.assertFalse(meetings.can_take(admin, meeting_db, late))
    self.assertFalse(meetings.can_leave(admin, meeting_db, late))
    # "I'm in" is a member's to say, to the coming meeting only.
    self.assertTrue(meetings.can_answer(other, meeting_db, late))
    self.assertFalse(meetings.can_answer(other, meeting_db, over))
    self.assertFalse(meetings.can_answer(admin, meeting_db, late))
    self.assertTrue(meetings.set_going(meeting_db, other, True))
    self.assertFalse(meetings.set_going(meeting_db, other, True))
    self.assertEqual(meeting_db.going_keys, [member.key, other.key])
    self.assertTrue(meetings.set_going(meeting_db, other, False))
    self.assertFalse(meetings.set_going(meeting_db, other, False))
    self.assertEqual(meeting_db.going_keys, [member.key])

    # The link of the call: kept with https:// in front, and only such a one is a link.
    self.assertEqual(
      meetings.clean_link(' meet.google.com/abc-defg-hij '), 'https://meet.google.com/abc-defg-hij'
    )
    self.assertEqual(meetings.clean_link('http://meet.google.com/x'), 'https://meet.google.com/x')
    self.assertEqual(meetings.clean_link(None), '')
    self.assertTrue(meetings.is_link('https://meet.google.com/abc-defg-hij?authuser=0'))
    for bad in (
      '',
      'https://meet',
      'https://user@meet.google.com/x',
      'https://javascript:alert(1)',
    ):
      self.assertFalse(meetings.is_link(bad), bad)
    # The next meeting starts with the link that was saved last.
    dbs = [model.Meeting(club='agents', starts_at=slot - week * n) for n in (1, 2, 3)]
    self.assertEqual(meetings.last_link(dbs), '')
    dbs[0].link, dbs[0].modified = 'https://meet.google.com/old', now - timedelta(days=9)
    dbs[2].link, dbs[2].modified = 'https://meet.google.com/new', now - timedelta(days=1)
    self.assertEqual(meetings.last_link(dbs), 'https://meet.google.com/new')

  def test_sign_in_returns_to_the_page(self):
    import util

    with self.app.test_request_context('/signin/'):
      for path in ('/clubs/agents/', '/clubs/poker/?a=1', '/profile/#clubs'):
        self.assertEqual(util.get_next_url(path), 'http://localhost' + path)
      self.assertEqual(util.get_next_url('http://localhost/rules/'), 'http://localhost/rules/')
      # Never off the site, however the link is dressed up.
      for url in ('https://example.com/x', '//example.com/x', '/\\example.com/x', 'rules/'):
        self.assertEqual(util.get_next_url(url), '/')
    page = self.client.get('/signin/?next=/clubs/agents/').get_data(as_text=True)
    self.assertIn('next=http://localhost/clubs/agents/', page)

  def test_tour_shows_your_own_records(self):
    import garmin_club

    self.addCleanup(garmin_club._cache.clear)
    garmin_club._cache[garmin_club.RECORDS_PATH] = {
      'updated': '2026-12-19',
      'people': {
        'alice-g': {'1': {'value': 250}, '3': {'value': 1500}, '6': {'value': 14000}},
        'bob-g': {'3': {'value': 1400}, '9': {'value': 700}},
      },
    }

    def slide(name):
      page = self.client.get('/tour/').get_data(as_text=True)
      return page.split('data-tour-slide="%s"' % name)[1].split('data-tour-slide=')[0]

    # Visitors, and members with no Garmin: made up, and marked so.
    self.assertIn('4:08:47', slide('marathon-records'))
    self.login(self.alice)
    self.assertIn('tour-example', slide('marathon-records'))
    self.bob.garmin, self.bob.clubs = 'bob-g', ['marathon']
    self.bob.put()
    # Not in the club yet: their place is where they'd stand in it.
    self.alice.garmin = 'Alice-G'
    self.alice.put()
    own = slide('marathon-records')
    self.assertNotIn('tour-example', own)
    self.assertNotIn('4:08:47', own)
    self.assertEqual(re.findall(r'<b>([\d:]+)<small>', own), ['25:00', '3:53:20'])
    self.assertEqual(re.findall(r'tour-place">(\d)<', own), ['2', '1'])
    # Nothing public in cycling: that one stays an example.
    self.assertIn('tour-example', slide('cycling-records'))
    self.login(self.bob)
    self.assertIn('<b>700<small>μ.</small></b>', slide('cycling-records'))

  def test_garmin_total_distance(self):
    import garmin_club

    self.addCleanup(garmin_club._cache.clear)
    garmin_club._cache[garmin_club.RECORDS_PATH] = {
      'updated': '2026-12-24',
      'people': {'alice-g': {'3': {'value': 1500}}, 'bob-g': {}},
      'totals': {
        'alice-g': {'lifetime': 12345678},
        'bob-g': {'lifetime': 23456789},
      },
    }
    for user_db, garmin in ((self.alice, 'Alice-G'), (self.bob, 'bob-g')):
      user_db.garmin, user_db.clubs = garmin, ['marathon', 'cycling']
      user_db.put()
    for club in ('marathon', 'cycling'):
      page = self.client.get('/clubs/%s/' % club).get_data(as_text=True)
      total = page.split('id="total"')[1].split('</section>')[0]
      self.assertIn('Όλα τα αθλήματα, από την αρχή', total)
      self.assertLess(total.index('23.457<small>km'), total.index('12.346<small>km'))
      # How many times around the Earth: in words for the first, short for the rest.
      self.assertIn('0,6 φορές τον γύρο της Γης</li>', total)
      self.assertIn('0,3×', total)
      # The total comes last, after the records.
      self.assertEqual(re.findall(r'garmin-board garmin-\w+" id="([\w-]+)"', page)[-1], 'total')

  def test_garmin_pages_link_to_each_other(self):
    for club, other in (('marathon', 'cycling'), ('cycling', 'marathon')):
      page = self.client.get('/clubs/%s/' % club).get_data(as_text=True)
      switch = page.split('class="garmin-switch"')[1].split('</nav>')[0]
      self.assertIn('href="/clubs/%s/" aria-current="page"' % club, switch)
      self.assertIn('href="/clubs/%s/">' % other, switch)
      # And again at the end, after the rankings.
      end = page.split('class="clubs-next"')[1].split('</nav>')[0]
      self.assertIn('href="/clubs/%s/"' % other, end)
      self.assertNotIn('href="/clubs/%s/"' % club, end)

  def test_garmin_records(self):
    import garmin_club

    data_file = {
      'updated': '2026-12-19',
      'people': {
        'mcjojos': {
          '3': {'value': 1198.9, 'date': '2025-10-18', 'activity': 20728345514, 'name': '5k PB'}
        }
      },
      'totals': {'mcjojos': {'lifetime': 5000000}},
    }
    self.addCleanup(garmin_club._cache.clear)
    garmin_club._cache[garmin_club.RECORDS_PATH] = data_file
    page = self.client.get('/clubs/marathon/').get_data(as_text=True)
    self.assertIn('garmin-marathon', page)
    self.assertIn('Κανένα ρεκόρ ακόμα', page)
    # Visitors with a Garmin are asked to join: they sign in and come back.
    self.assertIn('Έχεις Garmin; Μπες στο club!', page)
    self.assertIn('/signin/?next=/clubs/marathon/', page)
    self.assertIn('href="/clubs/marathon/"', self.client.get('/history/').get_data(as_text=True))
    self.login(self.alice)
    data = {
      'nickname': 'Alice',
      'name': 'Alice',
      'email': 'alice@example.com',
      'phone': '',
      'username': 'alice',
    }
    self.assertIn('garmin-steps', self.client.get('/profile/').get_data(as_text=True))
    # So are members outside the club; in the club, only the Garmin is missing.
    page = self.client.get('/clubs/cycling/').get_data(as_text=True)
    self.assertIn('Έχεις Garmin; Μπες στο club!', page)
    self.assertIn('action="/clubs/cycling/join/"', page)
    self.alice.clubs = ['tennis', 'marathon', 'cycling']
    self.alice.put()
    page = self.client.get('/clubs/cycling/').get_data(as_text=True)
    self.assertNotIn('Έχεις Garmin; Μπες στο club!', page)
    self.assertIn('action="/clubs/cycling/connect/"', page)
    # A bad id is refused; the profile link is cut down to the id.
    self.client.post('/profile/', data=dict(data, garmin='not an id'))
    self.assertEqual(self.alice.key.get(use_cache=False, use_memcache=False).garmin, '')
    self.client.post(
      '/profile/', data=dict(data, garmin='https://connect.garmin.com/modern/profile/MCJojos')
    )
    self.assertEqual(self.alice.key.get(use_cache=False, use_memcache=False).garmin, 'MCJojos')
    page = self.client.get('/clubs/marathon/').get_data(as_text=True)
    self.assertIn('19:59', page)
    self.assertIn('https://connect.garmin.com/modern/activity/20728345514', page)
    self.assertNotIn('club-invite', page)
    self.assertEqual(self.client.get('/clubs/garmin/ids.json').get_json(), ['mcjojos'])
    # Someone not pulled yet is waiting, not hidden.
    self.client.post('/profile/', data=dict(data, garmin='someone-new'))
    page = self.client.get('/clubs/marathon/').get_data(as_text=True)
    self.assertIn('Περιμένουν το επόμενο τράβηγμα', page)
    self.assertNotIn('Κρυφά ρεκόρ', page)
    # Cycling has no public record of theirs: hidden, not ranked.
    self.client.post('/profile/', data=dict(data, garmin='MCJojos'))
    page = self.client.get('/clubs/cycling/').get_data(as_text=True)
    self.assertIn('garmin-cycling', page)
    self.assertIn('Κρυφά ρεκόρ', page)
    self.assertNotIn('19:59', page)
    # Leaving both clubs drops the id, but not before they save.
    self.tap_club('marathon', on=False)
    self.client.post('/profile/', data=dict(data, garmin='MCJojos'))
    self.assertEqual(self.stored(self.alice).garmin, 'MCJojos')
    self.tap_club('cycling', on=False)
    self.assertEqual(self.stored(self.alice).garmin, 'MCJojos')
    self.client.post('/profile/', data=dict(data, garmin='MCJojos'))
    self.assertEqual(self.stored(self.alice).garmin, '')

  def test_garmin_notice_says_what_is_missing(self):
    import garmin_club

    data = {'people': {'shut': {}, 'no-total': {'3': {'value': 1200.0}}}}
    self.addCleanup(garmin_club._cache.clear)
    garmin_club._cache[garmin_club.RECORDS_PATH] = data
    shown_to_all = 'σε όλους, όχι μόνο στα μέλη'
    self.alice.clubs = ['marathon']
    self.alice.put()
    self.login(self.alice)
    # Before they add it, they read who will see it.
    self.assertIn(shown_to_all, self.page('/clubs/marathon/'))
    for garmin, notice in (
      ('new-one', 'Το Garmin σου περιμένει το επόμενο τράβηγμα'),
      ('shut', 'Τα ρεκόρ σου είναι κρυφά στο Garmin'),
      ('no-total', 'Λείπει η συνολική σου απόσταση'),
    ):
      self.alice.garmin = garmin
      self.alice.put()
      for url in ('/clubs/marathon/', '/profile/'):
        page = self.page(url)
        self.assertIn(notice, page)
        self.assertIn(shown_to_all, page)
        # Their link is in: nothing to copy.
        self.assertNotIn('Αντέγραψε εδώ', page)
    # All there: nothing to say. And it's never about someone else.
    data['totals'] = {'no-total': {'lifetime': 5000}}
    self.assertNotIn('club-invite', self.page('/clubs/marathon/'))
    self.alice.garmin = 'shut'
    self.alice.put()
    self.login(self.bob)
    self.assertNotIn('Τα ρεκόρ σου είναι κρυφά', self.page('/clubs/marathon/'))

  def test_admins_hear_when_a_garmin_needs_a_pull(self):
    import garmin_club

    sent = self.mock_webpush()
    self.addCleanup(garmin_club._cache.clear)
    data = {'updated': '2026-12-24', 'people': {'known': {'3': {'value': 1200.0}}, 'shut': {}}}
    garmin_club._cache[garmin_club.RECORDS_PATH] = data
    self.alice.admin = True
    self.alice.put()
    self.turn_on_push(self.alice)
    self.run_tasks()
    sent.clear()
    neo = self.member_of('neo', 'marathon')
    self.login(neo)
    add = lambda value: self.client.post('/clubs/marathon/connect/', data={'value': value})

    def news():
      self.run_tasks()
      titles = [payload['title'] for _, payload, _ in sent]
      sent.clear()
      return titles

    # A typo put right before it goes out is told once, and nothing is told
    # about one that was pulled already.
    add('neo-tpyo')
    add('neo-runs')
    self.run_tasks()
    self.assertIn('neo-runs', sent[0][1]['body'])
    self.assertTrue(sent[0][1]['url'].endswith('/admin/user/%s/update/' % neo.key.id()))
    self.assertEqual(news(), ['Neo added their Garmin'])
    add('known')
    self.assertEqual(news(), [])
    # The profile too, but only when it's a new one.
    form = {'nickname': 'Neo', 'name': 'Neo', 'username': 'neo'}
    for _ in range(2):
      self.client.post('/profile/', data=dict(form, garmin='neo-bikes'))
    self.assertEqual(news(), ['Neo added their Garmin'])
    # Hidden, and then they say it's public: once until the next pull.
    add('shut')
    self.assertEqual(news(), [])
    button = 'action="/clubs/garmin/public/"'
    self.assertIn(button, self.page('/clubs/marathon/'))
    tell = lambda: self.client.post('/clubs/garmin/public/', data={'club': 'marathon'})
    self.assertTrue(tell().location.endswith('/clubs/marathon/'))
    tell()
    self.assertEqual(news(), ['Neo made their Garmin public'])
    page = self.page('/clubs/marathon/')
    self.assertNotIn(button, page)
    self.assertIn('Το είπαμε στους admin', page)
    data['updated'] = '2026-12-31'
    self.assertIn(button, self.page('/clubs/marathon/'))
    # Nothing missing, nothing to tell.
    data['totals'] = {'shut': {'lifetime': 5000}}
    data['people']['shut'] = {'3': {'value': 1200.0}}
    tell()
    self.assertEqual(news(), [])
    self.assertEqual(self.client.get('/clubs/garmin/public/').status_code, 405)

  def test_private_birthday(self):
    from datetime import timedelta

    self.login(self.alice)
    self.assertIn('name="birthday"', self.client.get('/profile/').get_data(as_text=True))
    data = {
      'nickname': 'Alice',
      'name': 'Alice',
      'email': 'alice@example.com',
      'phone': '',
      'username': 'alice',
    }
    # A date in the future is refused.
    future = date.today() + timedelta(days=3)
    response = self.client.post('/profile/', data=dict(data, birthday=future.isoformat()))
    self.assertEqual(response.status_code, 200)
    self.assertIsNone(self.alice.key.get(use_cache=False, use_memcache=False).birthday)
    # Birthday in 3 days, 40 years ago.
    soon = date.today() + timedelta(days=3)
    try:
      born = soon.replace(year=soon.year - 40)
    except ValueError:
      born = date(soon.year - 40, 2, 28)
    response = self.client.post('/profile/', data=dict(data, birthday=born.isoformat()))
    self.assertEqual(response.status_code, 302)
    alice = self.alice.key.get(use_cache=False, use_memcache=False)
    self.assertEqual(alice.birthday, born)
    self.assertIn(born.isoformat(), self.client.get('/profile/').get_data(as_text=True))
    # Never on a player or head-to-head page, and never the date itself.
    for url in ('/alice/', '/', '/alice/bob/'):
      page = self.client.get(url).get_data(as_text=True)
      self.assertNotIn(born.isoformat(), page)
      self.assertNotIn(born.strftime('%d %b'), page)
      self.assertEqual('bday-card' in page, url == '/')
    self.login(self.bob)
    self.assertNotIn(born.isoformat(), self.client.get('/alice/').get_data(as_text=True))
    self.assertNotIn('birthday', str(self.client.get('/api/v1/auth/').get_data(as_text=True)))
    # Admins see it on the dashboard, without the age.
    self.login(self.admin)
    page = self.client.get('/admin/').get_data(as_text=True)
    self.assertIn('admin-birthdays', page)
    self.assertIn('Alice', page)
    self.assertNotIn('turns', page)
    # Clearing it works.
    self.login(self.alice)
    self.client.post('/profile/', data=dict(data, birthday=''))
    self.assertIsNone(self.alice.key.get(use_cache=False, use_memcache=False).birthday)

  def test_country_of_residence(self):
    self.login(self.alice)
    self.assertEqual(self.alice.country, 'gr')  # Greece unless they pick another
    page = self.client.get('/profile/').get_data(as_text=True)
    self.assertIn('name="country" value="gr" checked', page)
    for key in ('gr', 'cy', 'dk', 'de', 'ch', 'es'):
      self.assertIn('name="country" value="%s"' % key, page)
    self.assertIn('Danmark', page)  # in their own language
    self.assertRegex(page, r'<span lang="es"><span class="fi fi-es"></span> España')
    data = {
      'nickname': 'Alice',
      'name': 'Alice',
      'email': 'alice@example.com',
      'phone': '',
      'username': 'alice',
    }
    response = self.client.post('/profile/', data=dict(data, country='dk'))
    self.assertEqual(response.status_code, 302)
    self.assertEqual(self.alice.key.get(use_cache=False, use_memcache=False).country, 'dk')
    # Public only on the chess page (for chess members), never on their own page.
    own = self.client.get('/alice/').get_data(as_text=True)
    own = re.sub(r'(?s)<div class="lang-switch.*?</div>', '', own)  # has flags too
    self.assertNotIn('fi-dk', own)
    self.assertNotIn('Δανία', page)  # flags only, no names
    # Anything outside the list falls back to Greece.
    self.client.post('/profile/', data=dict(data, country='fr'))
    self.assertEqual(self.alice.key.get(use_cache=False, use_memcache=False).country, 'gr')

  def test_chess_running_board_shows_founder_name_as_markup(self):
    members = self.make_chess_members()
    members['lipis'].founder = True
    members['lipis'].put()
    import chess_club
    from unittest import mock

    game = {
      'white': 'lipis',
      'black': 'samanat',
      'turn': 'white',
      'url': 'https://www.chess.com/game/daily/1',
      'fen': 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1',
      'start': 1,
      'days': 3,
    }
    with mock.patch.object(chess_club, 'running', return_value=[game]):
      page = self.client.get('/clubs/chess/').get_data(as_text=True)
    self.assertIn('Σειρά: <span class="founder-name"', page)
    self.assertNotIn('&lt;span class=&#34;founder-name', page)
    self.assertNotIn('&lt;span class="founder-name', page)
    self.assertEqual(page.count('class="turn" src="/p/img/chess/wP.svg"'), 1)  # white to move

  def test_chess_username_on_profile(self):
    from unittest import mock
    import chess_club

    spelled = {'trooper8': 'trooper8', 'bobplays': 'BobPlays'}
    lookup = mock.patch.object(
      chess_club, 'lookup', side_effect=lambda name: spelled.get(name.lower())
    )
    lookup.start()
    self.addCleanup(lookup.stop)
    self.make_chess_members(skip=('trooper8',))
    fresh = lambda db: db.key.get(use_cache=False, use_memcache=False)
    self.login(self.alice)
    data = {
      'nickname': 'Alice',
      'name': 'Alice',
      'email': 'alice@example.com',
      'phone': '',
      'username': 'alice',
    }
    self.assertIn('name="chess"', self.client.get('/profile/').get_data(as_text=True))
    # A chess member is asked for it on the chess page.
    for user_db in (self.alice, self.bob):
      user_db.clubs = ['tennis', 'chess']
      user_db.put()
    self.assertIn('/clubs/chess/connect/', self.client.get('/clubs/chess/').get_data(as_text=True))
    # A pasted profile link becomes the username; it matches trooper8's games.
    response = self.client.post(
      '/profile/', data=dict(data, chess='https://www.chess.com/member/Trooper8')
    )
    self.assertEqual(response.status_code, 302)
    self.assertEqual(fresh(self.alice).chess, 'trooper8')  # spelled as on chess.com
    # Club Elo, with a chess.com challenge for everyone but yourself.
    page = self.client.get('/clubs/chess/').get_data(as_text=True)
    self.assertIn('chess-elo-list', page)
    self.assertIn('href="https://www.chess.com/play/online/new?opponent=samanat"', page)
    self.assertNotIn('opponent=trooper8"', page)
    page = self.client.get('/clubs/chess/').get_data(as_text=True)
    self.assertNotIn('/clubs/chess/connect/', page)
    self.assertIn('<a href="/alice/">', page)  # trooper8's row links to Alice's page
    self.assertIn('fi fi-gr chess-flag', page)  # Greece by default
    # Her country of residence shows as a flag here, and only here.
    self.client.post('/profile/', data=dict(data, chess='trooper8', country='ch'))
    page = self.client.get('/clubs/chess/').get_data(as_text=True)
    self.assertIn('fi fi-ch chess-flag', page)
    self.assertNotIn('fi-ch', self.client.get('/alice/').get_data(as_text=True))
    self.assertIn('<span>68</span><i>&ndash;</i><span>66</span>', page)  # same table as before
    # Nobody else can claim it, and nonsense is refused.
    self.login(self.bob)
    bob = {
      'nickname': 'Bob',
      'name': 'Bob',
      'email': 'bob@example.com',
      'phone': '',
      'username': 'bob',
    }
    # And names chess.com doesn't know.
    for typed in ('trooper8', 'no spaces!', 'nobody_here'):
      response = self.client.post('/profile/', data=dict(bob, chess=typed))
      self.assertEqual(response.status_code, 200, typed)
      self.assertEqual(fresh(self.bob).chess, '')
    # A new member is listed (and their games fetched next time) before any game.
    self.client.post('/profile/', data=dict(bob, chess='@bobplays'))
    self.assertEqual(fresh(self.bob).chess, 'BobPlays')
    self.assertIn('bobplays', self.client.get('/clubs/chess/usernames.json').get_json())
    page = self.client.get('/clubs/chess/').get_data(as_text=True)
    self.assertIn('href="https://www.chess.com/member/BobPlays"', page)
    # Leaving the chess club drops the username.
    self.login(self.alice)
    self.tap_club('chess', on=False)
    self.client.post('/profile/', data=dict(data, chess='trooper8'))
    self.assertEqual(fresh(self.alice).chess, '')
    self.assertNotIn('<a href="/alice/">', self.client.get('/clubs/chess/').get_data(as_text=True))

  def test_next_birthday(self):
    user = self.model.User(name='X', nickname='X', username='x', birthday=date(1980, 2, 29))
    self.assertEqual(user.next_birthday(date(2027, 2, 1)), date(2027, 3, 1))
    self.assertEqual(user.next_birthday(date(2028, 2, 1)), date(2028, 2, 29))
    user.birthday = date(1980, 1, 5)
    self.assertEqual(user.next_birthday(date(2026, 12, 19)), date(2027, 1, 5))
    self.assertEqual(user.next_birthday(date(2027, 1, 5)), date(2027, 1, 5))
    self.assertIsNone(
      self.model.User(name='Y', nickname='Y', username='y').next_birthday(date(2026, 1, 1))
    )

  def test_birthday_reminder_a_week_ahead(self):
    import club_notify

    monday = date(2027, 1, 4)
    # Alice (ranked, so tennis) has her birthday on Wednesday next week;
    # Erin is in the chess club only; Bob's is this week, too soon.
    self.alice.birthday = date(1985, 1, 13)
    self.alice.put()
    self.bob.birthday = date(1985, 1, 6)
    self.bob.put()
    erin = self.make_user('erin')
    erin.clubs = []
    erin.clubs = ['chess']
    erin.birthday = date(1990, 1, 12)
    erin.put()
    self.assertEqual(
      [(d, u.username) for d, u in club_notify.birthdays_ahead(monday)],
      [(date(2027, 1, 13), 'alice')],
    )
    sent = self.mock_webpush()
    self.turn_on_push(self.admin, quiet=True)
    with self.app.test_request_context('/'):
      self.assertEqual(club_notify.queue_birthdays(monday), 1)
    self.run_tasks()
    [(_, payload, _)] = sent
    self.assertEqual(payload['title'], 'Birthday next week')
    # Never the year, nor how old they turn.
    self.assertEqual(payload['body'], 'Alice Wed 13 Jan')

  def birthday_card(self):
    """The homepage's birthday card as the signed-in member sees it, '' if none."""
    page = self.client.get('/').get_data(as_text=True)
    if 'bday-card' not in page:
      return ''
    start = page.index('<section class="bday-card')
    return page[start : page.index('</section>', start)]

  def test_birthdays_coming_up_for_signed_in_members(self):
    from datetime import timedelta

    import slam_store

    today = slam_store.today()

    def born(days, age):
      day = today + timedelta(days=days)
      try:
        return day.replace(year=day.year - age)
      except ValueError:
        return date(day.year - age, 2, 28)

    # Alice today, Bob tomorrow, Carol in 12 days; Dave too far, Erin inactive.
    # Alice is a founder: her name carries the title, like everywhere else.
    self.alice.birthday, self.alice.phone, self.alice.founder = born(0, 41), '6911111111', True
    self.bob.birthday = born(1, 38)
    self.carol.birthday = born(12, 45)
    dave = self.make_user('dave')
    dave.birthday = born(15, 30)
    erin = self.make_user('erin')
    erin.birthday, erin.active = born(2, 33), False
    ndb.put_multi([self.alice, self.bob, self.carol, dave, erin])

    # Visitors never see it.
    self.assertEqual(self.birthday_card(), '')

    # Any signed-in member does, soonest first, even with no club at all.
    self.carol.clubs = []
    self.carol.put()
    self.login(self.carol)
    card = self.birthday_card()
    self.assertIn('Έρχονται γενέθλια', card)
    names = re.findall(r'<b>(?:<span[^>]*>)?(\w+)', card)
    self.assertEqual(names, ['Alice', 'Bob', 'Carol'])
    self.assertIn('Σήμερα · Χρόνια πολλά!', card)
    self.assertIn('Αύριο', card)
    # Day and month only: never a year, a date of birth or an age.
    for member in (self.alice, self.bob, self.carol):
      self.assertNotIn(str(member.birthday.year), card)
      self.assertNotIn(member.birthday.isoformat(), card)
    self.assertNotRegex(card, r'\b(41|38|45)\b')
    # Phones are for the club's members: no WhatsApp button for Carol.
    self.assertNotIn('wa.me', card)

    # Bob is on the ranking, so he can send Alice his wishes.
    self.login(self.bob)
    card = self.birthday_card()
    self.assertIn('wa.me/306911111111', card)
    self.assertEqual(card.count('bday-wish'), 1)

    # On your own day the card wishes you, with no button to yourself.
    self.login(self.alice)
    card = self.birthday_card()
    self.assertIn('Σήμερα · Χρόνια πολλά!', card)
    self.assertNotIn('bday-wish', card)

    # Without a birthday near, no card.
    for member in (self.alice, self.bob, self.carol):
      member.birthday = None
    ndb.put_multi([self.alice, self.bob, self.carol])
    self.assertEqual(self.birthday_card(), '')

  def flow(self, path='/panta-rhei/', status=200):
    """The page's own part, without the header and the footer."""
    response = self.client.get(path)
    self.assertEqual(response.status_code, status, path)
    page = response.get_data(as_text=True)
    return page[page.index('<div class="flow"') : page.index('<footer')] if status == 200 else page

  def lived(self, user_db, days, *club_keys, **values):
    """Just became that many days old, in these clubs."""
    import panta_rhei

    born = panta_rhei.to_local(datetime.utcnow() - timedelta(days=days))
    user_db.birthday = born.date()
    user_db.birth_time = born.time().replace(second=0, microsecond=0)
    user_db.clubs = list(club_keys)
    user_db.populate(**values)
    user_db.put()
    return user_db

  def test_panta_rhei_is_for_the_members(self):
    self.lived(self.alice, 15000, 'tennis', world_open=True)
    erin = self.lived(self.make_user('erin'), 15000, 'tennis', world_open=True, prospect=True)
    paths = ('/panta-rhei/', '/panta-rhei/alice/')

    # A visitor signs in first, and hears nothing of it.
    for path in paths:
      response = self.client.get(path)
      self.assertEqual(response.status_code, 302)
      self.assertIn('/signin/', response.headers['Location'])
    self.assertNotIn('/panta-rhei/', self.client.get('/whats-new/').get_data(as_text=True))
    self.assertEqual(self.client.post('/panta-rhei/', data={'open': 1}).status_code, 302)

    # For a Prospect there is no such page, and a Prospect has none to visit.
    self.login(erin)
    for path in paths:
      self.assertEqual(self.client.get(path).status_code, 404)
    self.assertEqual(self.client.post('/panta-rhei/', data={'open': 1}).status_code, 404)
    for path in ('/rules/', '/whats-new/'):
      self.assertNotIn('/panta-rhei/', self.client.get(path).get_data(as_text=True))
    for user_db in (self.alice, self.admin):
      self.login(user_db)
      for path in ('/rules/', '/whats-new/'):
        self.assertIn('href="/panta-rhei/"', self.client.get(path).get_data(as_text=True))
      self.flow('/panta-rhei/erin/', status=404)
      self.assertNotIn('Erin', self.flow())

  def test_panta_rhei_shows_a_life_and_a_world_for_each_club(self):
    import clubs

    self.alice.birthday = date(1985, 12, 5)
    self.alice.clubs = ['agents', 'poker', 'tennis']
    self.alice.put()
    self.login(self.alice)
    page = self.flow()
    self.assertIn('data-flow="502624800000"', page)  # 1985-12-05 12:00 in Greece
    self.assertEqual(page.count('class="flow-row"'), 7)
    self.assertIn('Alice, τόσο έχεις ζήσει μέχρι τώρα.', page)
    self.assertIn('href="https://github.com/lipis/time-flies"', page)
    self.assertEqual(re.findall('data-world-tab="([^"]+)"', page), ['tennis', 'poker', 'agents'])
    self.assertEqual(len(re.findall('id="world-[^"]+"', page)), 3)
    # One world shows at a time, and the address may say which.
    for club in ('tennis', 'poker', 'agents'):
      page = self.flow('/panta-rhei/?club=' + club)
      self.assertIn('<div class="flow" data-world="%s"' % club, page)
      shown = [
        tag
        for tag in re.findall('<div class="flow-panel"[^>]*>', page)
        if not tag.rstrip('> ').endswith('hidden')
      ]
      self.assertEqual(len(shown), 1)
      self.assertIn('id="world-%s"' % club, shown[0])
      self.assertEqual(re.findall('id="tab-([^"]+)"[^>]*aria-selected="true"', page), [club])
    # Without one, or with a club that isn't theirs, it's whose number comes next.
    front = re.search('<div class="flow" data-world="([^"]+)"', self.flow()).group(1)
    self.assertIn('data-world="%s" data-flow' % front, self.flow('/panta-rhei/?club=chess'))

    # One club needs no row of icons.
    self.alice.clubs = ['chess']
    self.alice.put()
    page = self.flow()
    self.assertNotIn('role="tab', page)
    self.assertIn('id="world-chess"', page)

    # It tells of the notifications until they are on.
    self.assertIn('/profile/#push', page)
    self.subscribe(self.alice)
    self.assertNotIn('/profile/#push', self.flow())

    # All of it in English too, every club of it.
    self.alice.clubs = list(clubs.KEYS)
    self.alice.put()
    self.client.get('/lang/en/')
    page = self.flow()
    self.assertIn('<h1>Panta Rhei</h1>', page)
    self.assertEqual(len(re.findall('id="world-[^"]+"', page)), len(clubs.KEYS))
    self.assertEqual(re.findall('[α-ωά-ώΑ-Ω]+', page), [])

  def test_panta_rhei_goes_by_the_hour_they_were_born(self):
    self.alice.birthday, self.alice.clubs = date(1985, 12, 5), ['tennis', 'poker']
    self.alice.put()
    self.login(self.alice)
    page = self.flow('/panta-rhei/?club=tennis')
    self.assertIn('Μετράμε από το μεσημέρι.', page)
    self.assertIn('data-flow="502624800000"', page)
    # 2,500 weeks later, and it says when.
    self.assertIn('2.500 εβδομάδες · 3 Νοεμβρίου 2033, 12:00', page)

    # She gives the hour, stays where she was, and every number moves.
    response = self.client.post('/panta-rhei/', data={'birth_time': '14:35', 'club': 'tennis'})
    self.assertEqual(response.headers['Location'], '/panta-rhei/?club=tennis')
    page = self.flow('/panta-rhei/?club=tennis')
    self.assertIn('Μετράμε από τις 14:35.', page)
    self.assertIn('data-flow="502634100000"', page)
    self.assertIn('2.500 εβδομάδες · 3 Νοεμβρίου 2033, 14:35', page)
    # It opens nothing, and only the page of hers has the form.
    self.assertFalse(self.fresh(self.alice).world_open)
    self.client.post('/panta-rhei/', data={'open': 1})
    self.assertEqual(self.fresh(self.alice).birth_time, time(14, 35))
    self.assertIn('Τη βλέπουν και τα μέλη που μπαίνουν στον κόσμο σου.', self.flow())
    self.login(self.bob)
    page = self.flow('/panta-rhei/alice/?club=tennis')
    self.assertIn('3 Νοεμβρίου 2033, 14:35', page)
    for words in ('flow-hour', 'birth_time', 'Μετράμε'):
      self.assertNotIn(words, page)

    # Midnight is an hour too, nonsense isn't one, and an empty one is noon.
    self.login(self.alice)
    self.client.post('/panta-rhei/', data={'birth_time': '00:00'})
    self.assertIn('Μετράμε από τις 00:00.', self.flow())
    for nonsense in ('25:00', 'noon', '14.35', '14:35:10'):
      response = self.client.post('/panta-rhei/', data={'birth_time': nonsense})
      self.assertEqual(response.status_code, 400)
    self.assertEqual(self.fresh(self.alice).birth_time, time())
    self.client.post('/panta-rhei/', data={'birth_time': ''})
    self.assertIsNone(self.fresh(self.alice).birth_time)
    self.assertIn('Μετράμε από το μεσημέρι.', self.flow())
    self.login(self.bob)
    self.assertIn('Μετράμε από το μεσημέρι.', self.flow('/panta-rhei/alice/'))

    # Whoever takes their birthday off takes the hour with it.
    alice = self.fresh(self.alice)
    alice.birth_time = time(14, 35)
    alice.put()
    alice.birthday = None
    alice.put()
    self.assertIsNone(self.fresh(self.alice).birth_time)

  def test_panta_rhei_without_a_birthday_or_a_club(self):
    self.login(self.carol)
    page = self.flow()
    self.assertNotIn('data-flow=', page)
    self.assertNotIn('flow-door', page)  # nothing to open yet
    self.assertIn('href="/profile/#birthday"', page)
    self.assertIn('id="birthday"', self.client.get('/profile/').get_data(as_text=True))

    self.lived(self.carol, 15000, world_open=True)
    page = self.flow()
    self.assertIn('data-flow=', page)
    self.assertNotIn('flow-panel', page)
    self.assertIn('href="/profile/#clubs"', page)
    self.login(self.bob)
    self.assertIn('15.000 μέρες', self.flow())
    self.assertIn('Δεν έχει διαλέξει ακόμα club.', self.flow('/panta-rhei/carol/'))

  def test_a_member_opens_their_worlds_themselves(self):
    self.lived(self.alice, 15000, 'chess', 'poker')
    self.lived(self.bob, 14000, 'tennis')
    year = self.alice.birthday.year

    # Closed at first: it isn't in the list, and the address gives nothing away.
    self.login(self.bob)
    self.assertNotIn('Alice', self.flow())
    self.assertIn('Κάνε την αρχή', self.flow())
    self.flow('/panta-rhei/alice/', status=404)

    # The admins see it all the same, with a lock on it.
    self.login(self.admin)
    page = self.flow()
    self.assertIn('href="/panta-rhei/alice/"', page)
    self.assertEqual(page.count('flow-locked'), 2)
    self.assertIn('Με λουκέτο', page)
    self.assertIn('Το βλέπεις επειδή είσαι admin.', self.flow('/panta-rhei/alice/'))

    # She says when, and stays on the world she was in.
    self.login(self.alice)
    self.assertIn('Ο κόσμος σου είναι κλειδωμένος', self.flow())
    self.assertIn('Η χρονιά μένει κρυφή', self.client.get('/profile/').get_data(as_text=True))
    response = self.client.post('/panta-rhei/', data={'open': 1, 'club': 'chess'})
    self.assertEqual(response.headers['Location'], '/panta-rhei/?club=chess')
    self.assertTrue(self.fresh(self.alice).world_open)
    self.assertIn('Ο κόσμος σου είναι ανοιχτός', self.flow())
    self.assertIn('Τη χρονιά τη δείχνεις εσύ', self.client.get('/profile/').get_data(as_text=True))
    # Her own address is her own page.
    response = self.client.get('/panta-rhei/alice/?club=chess')
    self.assertEqual(response.headers['Location'], '/panta-rhei/?club=chess')

    # The others come in, and the door is hers alone.
    self.login(self.bob)
    self.assertIn('href="/panta-rhei/alice/"', self.flow())
    page = self.flow('/panta-rhei/alice/?club=chess')
    self.assertIn('<div class="flow" data-world="chess"', page)
    self.assertIn('Τόσο έχει ζήσει μέχρι τώρα.', page)
    head = self.client.get('/panta-rhei/alice/').get_data(as_text=True)
    self.assertRegex(head, r'<title>\s*Alice, Τα πάντα ρει \|')
    for words in ('flow-door', 'flow-bell', 'flow-lock', 'επειδή είσαι admin'):
      self.assertNotIn(words, page)
    self.assertIn('href="/panta-rhei/"', page)  # the way back to his own
    self.assertIn('Εσύ', page)
    self.login(self.admin)
    self.assertNotIn('επειδή είσαι admin', self.flow('/panta-rhei/alice/'))
    self.assertEqual(self.flow().count('flow-locked'), 1)  # Bob's

    # Nowhere else does the year show.
    self.login(self.bob)
    for path in ('/birthdays/', '/alice/', '/clubs/chess/', '/clubs/poker/'):
      page = self.client.get(path, follow_redirects=True).get_data(as_text=True)
      self.assertNotIn(str(year), page, path)

    # And she locks it again.
    self.login(self.alice)
    self.client.post('/panta-rhei/', data={'open': 0})
    self.assertFalse(self.fresh(self.alice).world_open)
    self.login(self.bob)
    self.flow('/panta-rhei/alice/', status=404)

    # Somebody who left is not there for anyone.
    self.alice = self.fresh(self.alice)
    self.alice.world_open, self.alice.active = True, False
    self.alice.put()
    for user_db in (self.bob, self.admin):
      self.login(user_db)
      self.flow('/panta-rhei/alice/', status=404)
    self.flow('/panta-rhei/nobody/', status=404)

  def test_the_day_of_a_number(self):
    import panta_rhei

    self.lived(self.alice, 16384, 'agents', 'poker', world_open=True)
    self.lived(self.bob, 12000, 'tennis', world_open=True)
    # Her page opens on the club that has it, and says so at the top.
    self.login(self.alice)
    page = self.flow()
    self.assertIn('<div class="flow" data-world="agents"', page)
    [strip] = re.findall('<p class="flow-mark">(.*?)</p>', page, re.DOTALL)
    at = panta_rhei.to_utc(panta_rhei.born(self.alice)) + timedelta(days=16384)
    self.assertIn('<b>2¹⁴ = 16K</b>', strip)
    self.assertIn('16.384 μέρες · Σήμερα στις %s' % panta_rhei.hour(at), strip)
    self.assertNotIn('data-until', strip)  # it's here
    # The next ones have their hour, and the first of them a countdown.
    coming = page[page.index('Έρχονται') : page.index('Πέρασαν')]
    self.assertRegex(coming, r'data-until="\d{13}">\d\d:\d\d:\d\d<')
    self.assertRegex(coming, r'<span>[^<]+ · \d+ \S+ \d{4}, \d\d:\d\d(:\d\d)?</span>')
    # The others see it on her card, before anybody else's.
    self.make_user('aaron')
    self.lived(self.model.User.get_by('username', 'aaron'), 12000, 'tennis', world_open=True)
    self.login(self.bob)
    page = self.flow()
    self.assertIn('🎉 2¹⁴ = 16K', page)
    self.assertLess(page.index('/panta-rhei/alice/'), page.index('/panta-rhei/aaron/'))

  def test_the_best_hand_of_the_day_wears_a_crown(self):
    self.lived(self.alice, 16666, 'poker', 'tennis', world_open=True)
    self.lived(self.bob, 13579, 'poker', world_open=True)
    self.lived(self.carol, 17111, 'poker')  # four aces, but nobody knows
    self.login(self.bob)
    page = self.flow('/panta-rhei/')
    crown = page[page.index('class="flow-crown"') :]
    self.assertIn('/panta-rhei/alice/?club=poker', crown[: crown.index('</p>')])
    self.assertIn('(καρέ εξάρια)', crown[: crown.index('</p>')])
    self.assertIn('👑 🎉 Καρέ εξάρια', page)
    self.assertNotIn('Carol', page)

    # Carol opens hers and takes it.
    self.carol.world_open = True
    self.carol.put()
    page = self.flow()
    self.assertIn('👑 🎉 Καρέ άσοι', page)
    self.assertEqual(page.count('👑'), 2)  # on the Poker world and on her card
    # Nobody has beaten anybody with one hand on the table.
    for user_db in (self.alice, self.bob):
      user_db.world_open = False
      user_db.put()
    self.assertNotIn('👑', self.flow())

  def test_a_number_is_told_to_its_member_only(self):
    import panta_rhei
    import push

    sent = self.mock_webpush()
    erin = self.make_user('erin')
    self.lived(self.bob, 9000, 'poker', 'agents', lang='en')
    born = date(1981, 4, 18)
    for user_db in (self.alice, self.carol, erin):
      user_db.birthday, user_db.clubs, user_db.world_open = born, ['poker', 'tennis'], True
    erin.prospect = True
    ndb.put_multi([self.alice, self.carol, erin])
    self.subscribe(self.alice, self.bob, self.admin, erin)  # not carol

    def morning(day):
      return panta_rhei.to_utc(datetime(day.year, day.month, day.day, 11))

    # The day before and the day after: not a word.
    day = date(2026, 12, 4)
    self.assertEqual(push.numbers(morning(day - timedelta(days=1))), 0)
    self.assertEqual(push.numbers(morning(day)), 1)
    self.assertEqual({endpoint.rsplit('/', 1)[1] for endpoint, _, _ in sent}, {'alice'})
    [told] = self.pushes(sent, 'alice')
    self.assertEqual(told['title'], 'Καρέ εξάρια')
    self.assertEqual(told['body'], 'Πόκερ: σήμερα κλείνεις 16.666 μέρες στις 11:00.')
    self.assertTrue(told['url'].endswith('/panta-rhei/?club=poker'))
    # Till midnight, for a phone that is off.
    self.assertEqual(sent[0][2]['ttl'], 13 * 60 * 60)
    # The job may run again; she hears it once.
    self.assertEqual(push.numbers(morning(day)), 0)
    self.assertEqual(push.numbers(morning(day + timedelta(days=1))), 0)
    # Somebody who isn't in the club has nothing to hear.
    self.alice.clubs = ['tennis']
    self.alice.put()
    self.assertEqual(push.numbers(morning(date(2028, 2, 22))), 0)

    # In the member's language, two clubs on one day.
    self.bob.birthday, self.bob.clubs = born, ['tennis', 'chess']
    self.bob.birth_time = time(14, 35)
    self.bob.put()
    self.assertEqual(push.numbers(morning(date(2029, 3, 17))), 2)
    [told] = self.pushes(sent, 'bob')
    self.assertEqual(told['title'], 'A Grand Slam and an ATP 500 · Grandmaster')
    self.assertEqual(told['body'], 'Tennis, Chess: your life reaches 2,500 weeks at 13:35 today.')

    self.login(self.bob)
    self.assertEqual(self.client.get('/admin/cron/panta-rhei/').status_code, 403)
    self.assertEqual(
      self.client.get('/admin/cron/panta-rhei/', headers={'X-Appengine-Cron': 'true'}).status_code,
      200,
    )

  def test_everyones_birthdays_by_month(self):
    from unittest import mock

    import slam_store

    self.alice.birthday = date(1985, 12, 5)
    self.bob.birthday = date(1986, 12, 25)
    self.carol.birthday = date(1984, 2, 29)
    dave = self.make_user('dave')
    dave.birthday, dave.active = date(1987, 3, 3), False
    ndb.put_multi([self.alice, self.bob, self.carol, dave])

    # Visitors are sent to sign in, and the page isn't in their menu.
    response = self.client.get('/birthdays/')
    self.assertEqual(response.status_code, 302)
    self.assertIn('/signin/', response.headers['Location'])
    self.assertNotIn('/birthdays/', self.client.get('/').get_data(as_text=True))

    # Any member gets there from the account menu on any page.
    self.admin.clubs = []
    self.admin.put()
    self.login(self.admin)
    self.assertIn('href="/birthdays/"', self.client.get('/rules/').get_data(as_text=True))
    with mock.patch.object(slam_store, 'today', return_value=date(2026, 12, 23)):
      page = self.client.get('/birthdays/').get_data(as_text=True)
      home = self.birthday_card()
    # From this month on; the active members only.
    self.assertEqual(re.findall(r'<h2>(\w+)</h2>', page), ['Δεκέμβριος', 'Φεβρουάριος'])
    names = re.findall(
      r'<b>(?:<span[^>]*>)?(\w+)', page[page.index('class="bday-months') : page.index('<footer')]
    )
    self.assertEqual(names, ['Alice', 'Bob', 'Carol'])
    self.assertIn('5 Δεκεμβρίου', page)
    self.assertIn('29 Φεβρουαρίου', page)
    self.assertIn('Παρασκευή 25 Δεκεμβρίου', page)  # the next one, on top
    # Never a year or an age.
    for text in ('1984', '1985', '1986', '1987'):
      self.assertNotIn(text, page)
    # The homepage card leads here, and whoever has no birthday is asked for it.
    self.assertIn('href="/birthdays/"', home)
    self.assertIn('bday-add', page)
    self.login(self.bob)
    self.assertNotIn('bday-add', self.client.get('/birthdays/').get_data(as_text=True))

    # With nobody's birthday the page still opens.
    for member in (self.alice, self.bob, self.carol):
      member.birthday = None
    ndb.put_multi([self.alice, self.bob, self.carol])
    self.assertIn('bday-none', self.client.get('/birthdays/').get_data(as_text=True))

  def test_admin_filters_members_with_no_birthday_or_phone(self):
    self.alice.birthday, self.alice.phone = date(1985, 5, 20), '6911111111'
    self.alice.put()
    self.bob.birthday, self.bob.phone = date(1986, 6, 21), ''
    self.bob.put()
    self.login(self.admin)
    page = self.client.get('/admin/user/?view=no-birthday').get_data(as_text=True)
    self.assertIn('No birthday', page)
    self.assertIn('No phone', page)
    self.assertIn('@carol', page)
    self.assertNotIn('@alice', page)
    self.assertNotIn('@bob', page)
    page = self.client.get('/admin/user/?view=no-phone').get_data(as_text=True)
    self.assertIn('@bob', page)
    self.assertNotIn('@alice', page)

  def test_players_cannot_make_themselves_founders(self):
    self.login(self.alice)
    self.client.post(
      '/profile/',
      data={
        'nickname': 'Alice',
        'name': 'Alice',
        'email': 'alice@example.com',
        'phone': '',
        'username': 'alice',
        'founder': 'y',
      },
    )
    self.assertFalse(self.alice.key.get(use_cache=False, use_memcache=False).founder)

  def test_admin_sets_garmin(self):
    self.login(self.admin)
    path = '/admin/user/%d/update/' % self.bob.key.id()

    def save(garmin, clubs):
      data = {
        'name': 'Bob',
        'nickname': 'Bob',
        'username': 'bob',
        'email': 'bob@example.com',
        'phone': '',
        'active': 'y',
        'clubs': clubs,
        'garmin': garmin,
      }
      page = self.client.post(path, data=data).get_data(as_text=True)
      return page, self.bob.key.get(use_cache=False, use_memcache=False).garmin

    # The whole link or just its end.
    link = 'https://connect.garmin.com/modern/profile/Bob-Runs'
    self.assertEqual(save(link, ['marathon'])[1], 'Bob-Runs')
    self.assertIn('value="Bob-Runs"', self.client.get(path).get_data(as_text=True))
    page, saved = save('has space', ['marathon'])
    self.assertIn('Not a Garmin Connect profile link.', page)
    self.assertEqual(saved, 'Bob-Runs')
    # One member per Garmin profile, whatever the case.
    self.alice.garmin = 'Alice-Runs'
    self.alice.put()
    page, saved = save('alice-runs', ['cycling'])
    self.assertIn('Another member already has this Garmin profile.', page)
    self.assertEqual(saved, 'Bob-Runs')
    # Out of both clubs, it goes.
    self.assertEqual(save('Bob-Runs', ['poker'])[1], '')

  def test_admin_sets_founder_and_clubs(self):
    self.login(self.admin)
    self.client.post(
      '/admin/user/%d/update/' % self.bob.key.id(),
      data={
        'name': 'Bob',
        'nickname': 'Bob',
        'username': 'bob',
        'email': 'bob@example.com',
        'phone': '',
        'active': 'y',
        'founder': 'y',
        'clubs': ['tennis', 'poker'],
      },
    )
    bob = self.bob.key.get(use_cache=False, use_memcache=False)
    self.assertTrue(bob.founder)
    self.assertEqual(bob.clubs, ['tennis', 'poker'])

  def test_admin_edit_from_player_page_goes_back_there(self):
    self.assertNotIn('/admin/user/', self.client.get('/bob/').get_data(as_text=True))
    self.login(self.alice)
    self.assertNotIn('/admin/user/', self.client.get('/bob/').get_data(as_text=True))
    self.login(self.admin)
    url = '/admin/user/%d/update/?back=player' % self.bob.key.id()
    self.assertIn(url, self.client.get('/bob/').get_data(as_text=True))
    # Members who don't play tennis have it too.
    dave = self.member_of('dave', 'poker')
    dave_url = '/admin/user/%d/update/?back=player' % dave.key.id()
    self.assertIn(dave_url, self.client.get('/dave/').get_data(as_text=True))
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('name="back" value="player"', page)
    self.assertIn('href="/bob/">Cancel', page)
    data = {
      'name': 'Bob',
      'nickname': 'Bob',
      'username': 'bobby',
      'email': 'bob@example.com',
      'phone': '',
      'active': 'y',
      'clubs': ['tennis'],
      'back': 'player',
    }
    response = self.client.post('/admin/user/%d/update/' % self.bob.key.id(), data=data)
    self.assertTrue(response.headers['Location'].endswith('/bobby/'))
    del data['back']
    response = self.client.post('/admin/user/%d/update/' % self.bob.key.id(), data=data)
    self.assertTrue(response.headers['Location'].endswith('/admin/user/'))

  def test_admin_sets_wc3_race_only_with_warcraft(self):
    self.login(self.admin)
    url = '/admin/user/%d/update/' % self.bob.key.id()
    data = {
      'name': 'Bob',
      'nickname': 'Bob',
      'username': 'bob',
      'email': 'bob@example.com',
      'phone': '',
      'active': 'y',
      'founder': 'y',
      'clubs': ['tennis', 'warcraft3'],
      'race': 'orc',
    }
    self.client.post(url, data=data)
    bob = self.bob.key.get(use_cache=False, use_memcache=False)
    self.assertEqual(bob.race, 'orc')
    self.assertEqual(bob.wc3_race[2], 'Orc')
    page = self.client.get('/bob/').get_data(as_text=True)
    self.assertIn('tag-race race-orc', page)
    page = self.client.get('/clubs/warcraft3/').get_data(as_text=True)
    self.assertIn('wc-card race-orc', page)
    self.assertIn('/bob/', page)
    # Out of the Warcraft III club, the race goes.
    data['clubs'] = ['tennis']
    self.client.post(url, data=data)
    self.assertEqual(self.bob.key.get(use_cache=False, use_memcache=False).race, '')

  def test_members_pick_their_own_race(self):
    self.bob.clubs = ['tennis', 'warcraft3']
    self.bob.put()
    self.login(self.bob)
    data = {
      'nickname': 'Bob',
      'name': 'Bob',
      'email': 'bob@example.com',
      'phone': '',
      'username': 'bob',
      'race': 'undead',
    }
    page = self.client.get('/profile/').get_data(as_text=True)
    self.assertIn('name="race"', page)
    self.client.post('/profile/', data=data)
    self.assertEqual(self.bob.key.get(use_cache=False, use_memcache=False).race, 'undead')
    # Leaving the Warcraft III club clears it.
    self.tap_club('warcraft3', on=False)
    self.client.post('/profile/', data=data)
    self.assertEqual(self.bob.key.get(use_cache=False, use_memcache=False).race, '')

  def test_players_cannot_give_themselves_the_name_badge(self):
    self.login(self.alice)
    self.client.post(
      '/profile/',
      data={
        'nickname': 'Alice',
        'name': 'Alice',
        'email': 'alice@example.com',
        'phone': '',
        'username': 'alice',
        'named_poures': 'y',
      },
    )
    self.assertFalse(self.alice.key.get(use_cache=False, use_memcache=False).named_poures)

  def test_name_badge_belongs_to_one_member(self):
    self.login(self.admin)

    def give(user_db, name):
      self.client.post(
        '/admin/user/%d/update/' % user_db.key.id(),
        data={
          'name': name,
          'nickname': name,
          'username': name.lower(),
          'email': '%s@example.com' % name.lower(),
          'phone': '',
          'active': 'y',
          'named_poures': 'y',
          'clubs': ['tennis'],
        },
      )

    give(self.bob, 'Bob')
    self.assertTrue(self.bob.key.get(use_cache=False, use_memcache=False).named_poures)
    page = self.client.get('/bob/').get_data(as_text=True)
    # Bob plays tennis, so his page doesn't say it; a member who doesn't, does.
    self.assertNotIn('Godfather', page)
    zed = self.model.User(
      name='Zed', nickname='Zed', username='zed', active=True, clubs=['poker'], named_poures=True
    )
    zed.put()
    self.assertIn('tag-named', self.client.get('/zed/').get_data(as_text=True))
    zed.key.delete()
    self.assertNotIn('tag-named', self.client.get('/alice/').get_data(as_text=True))
    self.assertIn(
      'Bob has it now',
      self.client.get('/admin/user/%d/update/' % self.carol.key.id()).get_data(as_text=True),
    )

    # Giving it to Carol takes it off Bob: one member only.
    give(self.carol, 'Carol')
    self.assertTrue(self.carol.key.get(use_cache=False, use_memcache=False).named_poures)
    self.assertFalse(self.bob.key.get(use_cache=False, use_memcache=False).named_poures)
    self.assertEqual(self.model.User.query(self.model.User.named_poures == True).count(), 1)

  def test_one_owner_per_club(self):
    import clubs

    self.assertEqual(clubs.clean(['poker'], owns=['chess', 'nope']), ['poker', 'chess'])
    self.login(self.admin)

    def give(user_db, name, owns):
      self.client.post(
        '/admin/user/%d/update/' % user_db.key.id(),
        data={
          'name': name,
          'nickname': name,
          'username': name.lower(),
          'email': '%s@example.com' % name.lower(),
          'phone': '',
          'active': 'y',
          'clubs': ['tennis'],
          'owns': owns,
        },
      )

    def fresh(user_db):
      return user_db.key.get(use_cache=False, use_memcache=False)

    give(self.bob, 'Bob', ['tennis', 'poker', 'nope'])
    bob = fresh(self.bob)
    self.assertEqual(bob.owns, ['tennis', 'poker'])
    # Owners are always in the clubs they own.
    self.assertIn('poker', bob.clubs)
    page = self.client.get('/bob/').get_data(as_text=True)
    self.assertIn('tag-owner', page)
    self.assertIn('Αρχηγός', page)
    self.assertNotIn('tag-owner', self.client.get('/alice/').get_data(as_text=True))
    # The Clubs page shows the bolt and the name; the word is for screen readers.
    page = self.client.get('/clubs/').get_data(as_text=True)
    self.assertIn('club-owner', page)
    self.assertIn('<span class="sr-only">Αρχηγός:</span> Bob', page)
    edit = self.client.get('/admin/user/%d/update/' % self.carol.key.id()).get_data(as_text=True)
    self.assertIn('<small class="owner-now">now Bob</small>', edit)

    # Giving poker to Carol takes it off Bob; Bob keeps tennis.
    give(self.carol, 'Carol', ['poker'])
    self.assertEqual(fresh(self.carol).owns, ['poker'])
    self.assertEqual(fresh(self.bob).owns, ['tennis'])
    owners = clubs.owners(self.model.User.query(self.model.User.owns > ''))
    self.assertEqual(owners['tennis'].key, self.bob.key)
    self.assertEqual(owners['poker'].key, self.carol.key)

  def test_account_menu_links_to_managed_clubs(self):
    self.bob.owns = ['poker']
    self.bob.put()
    self.admin.clubs = ['tennis', 'chess']
    self.admin.put()

    # Owners get a manage link for each club they own.
    self.login(self.bob)
    page = self.client.get('/').get_data(as_text=True)
    self.assertIn('href="/clubs/poker/manage/"', page)
    self.assertIn('Διαχείριση: Πόκερ', page)
    self.assertNotIn('account-fold', page)
    self.assertNotIn('href="/clubs/tennis/manage/"', page)

    # The admin walks the same flow for the clubs they are in.
    self.login(self.admin)
    page = self.client.get('/').get_data(as_text=True)
    self.assertIn('href="/clubs/tennis/manage/"', page)
    self.assertIn('href="/clubs/chess/manage/"', page)
    self.assertNotIn('href="/clubs/poker/manage/"', page)

    # More than two fold into one row, and Admin comes before everything else.
    self.assertIn('account-fold', page)  # two clubs and the Slams
    menu = page[page.index('account-menu') :]
    self.assertLess(menu.index('</span> Admin</a>'), menu.index('Η σελίδα μου'))

    # Plain members get none.
    self.login(self.alice)
    self.assertNotIn('/manage/', self.client.get('/').get_data(as_text=True))
    self.assertNotIn('clubs-manage', self.client.get('/clubs/').get_data(as_text=True))

  def test_founders_run_every_club(self):
    import clubs
    import poker_store
    import types

    self.carol.founder, self.carol.clubs = True, ['tennis', 'chess']
    self.carol.put()
    dave = self.make_user('dave')

    def fresh(user_db):
      return user_db.key.get(use_cache=False, use_memcache=False)

    def act(key, user_db, action):
      return self.client.post(
        '/clubs/%s/manage/' % key, data={'user_id': user_db.key.id(), 'action': action}
      )

    self.login(self.carol)
    # Every club, even the ones she isn't in.
    for key in clubs.KEYS:
      status = self.client.get('/clubs/%s/manage/' % key).status_code
      self.assertEqual(status, 200, key)
    act('poker', dave, 'add')
    self.assertIn('poker', fresh(dave).clubs)
    act('poker', dave, 'remove')
    self.assertNotIn('poker', fresh(dave).clubs)
    # Tennis too: on the ranking and off it.
    act('tennis', dave, 'add')
    self.assertTrue(fresh(dave).is_player)
    act('tennis', dave, 'remove')
    self.assertFalse(fresh(dave).is_player)
    # What only the admins do stays with them.
    self.assertEqual(self.client.get('/admin/').status_code, 403)

    # Her menu lists the clubs she is in; the Clubs page links to them all.
    page = self.client.get('/').get_data(as_text=True)
    self.assertIn('href="/clubs/chess/manage/"', page)
    self.assertIn('href="/clubs/tennis/manage/"', page)
    self.assertNotIn('href="/clubs/poker/manage/"', page)
    page = self.client.get('/clubs/').get_data(as_text=True)
    self.assertIn('clubs-manage', page)
    for key in clubs.KEYS:
      self.assertIn('href="/clubs/%s/manage/"' % key, page)

    # Like the Poker captain, a founder can act as the host of any night.
    night = types.SimpleNamespace(demo=False, secret=False, user_key=None)
    self.assertTrue(poker_store.is_host(fresh(self.carol), night))
    self.assertFalse(poker_store.is_host(fresh(dave), night))

    # Not a founder, not an owner: nothing. The admin: everything.
    self.login(dave)
    self.assertEqual(self.client.get('/clubs/chess/manage/').status_code, 403)
    self.login(self.admin)
    page = self.client.get('/clubs/').get_data(as_text=True)
    self.assertIn('href="/clubs/tennis/manage/"', page)
    self.assertIn('href="/clubs/3on3/manage/"', page)

  def test_owner_runs_their_club(self):
    self.bob.owns = ['tennis', 'poker']
    self.bob.put()
    self.carol.clubs = []
    self.carol.prospect = True
    self.carol.put()

    def fresh(user_db):
      return user_db.key.get(use_cache=False, use_memcache=False)

    def act(key, user_db, action):
      return self.client.post(
        '/clubs/%s/manage/' % key, data={'user_id': user_db.key.id(), 'action': action}
      )

    # Only the owner (or the admin) gets in.
    self.login(self.alice)
    self.assertEqual(self.client.get('/clubs/tennis/manage/').status_code, 403)
    self.assertEqual(act('poker', self.carol, 'add').status_code, 403)
    self.assertNotIn('poker', fresh(self.carol).clubs)

    self.login(self.bob)
    page = self.client.get('/clubs/tennis/manage/').get_data(as_text=True)
    self.assertIn('Πρόσθεσε στη βαθμολογία', page)
    self.assertIn('href="/clubs/tennis/manage/"', page)
    self.assertEqual(self.client.get('/clubs/chess/manage/').status_code, 403)
    self.assertEqual(self.client.get('/clubs/nope/manage/').status_code, 404)

    act('poker', self.carol, 'add')
    self.assertIn('poker', fresh(self.carol).clubs)
    act('poker', self.carol, 'remove')
    self.assertNotIn('poker', fresh(self.carol).clubs)

    # Tennis is the ranking: adding puts them on it (Prospect goes),
    # removing takes them off.
    act('tennis', self.carol, 'add')
    carol = fresh(self.carol)
    self.assertTrue(carol.is_player)
    self.assertFalse(carol.prospect)
    act('tennis', self.carol, 'remove')
    carol = fresh(self.carol)
    self.assertFalse(carol.is_player)
    self.assertNotIn('tennis', carol.clubs)
    self.assertGreaterEqual(carol.rank, self.config.MAX_PLAYERS)

    # Owners always stay in the club they own.
    act('poker', self.bob, 'remove')
    self.assertIn('poker', fresh(self.bob).club_tags_keys())

  def test_member_taken_out_of_a_club_comes_back_with_undo(self):
    self.bob.owns = ['tennis', 'poker']
    self.bob.put()
    self.carol.clubs, self.carol.prospect = ['tennis', 'poker'], True
    self.carol.put()
    back = '/clubs/%s/manage/%d/back/'

    self.login(self.bob)
    for key, text in (('poker', 'carol: εκτός club.'), ('tennis', 'carol: εκτός βαθμολογίας.')):
      data = {'user_id': self.carol.key.id(), 'action': 'remove'}
      self.client.post('/clubs/%s/manage/' % key, data=data)
      self.assertNotIn(key, self.stored(self.carol).clubs)
      url = back % (key, self.carol.key.id())
      page = self.client.get('/clubs/%s/manage/' % key).get_data(as_text=True)
      self.assertIn(text.lower(), page.lower())
      self.assertIn('action="%s"' % url, page)
      self.assertEqual(self.client.post(url).status_code, 302)
      self.assertIn(key, self.stored(self.carol).clubs)
      self.client.post(url)  # a second tap changes nothing
      self.assertEqual(self.stored(self.carol).clubs.count(key), 1)
      # Nothing to undo when they weren't in.
      self.client.post('/clubs/%s/manage/' % key, data=data)
      self.flashes()
      self.client.post('/clubs/%s/manage/' % key, data=data)
      self.assertEqual(self.flashes(), [])
      self.client.post(url)
    self.assertTrue(self.stored(self.carol).prospect)

    # Only whoever runs the club.
    self.login(self.alice)
    self.assertEqual(self.client.post(back % ('poker', self.carol.key.id())).status_code, 403)

  def test_manage_page_says_captain_only_to_the_captain(self):
    self.bob.owns = ['poker']
    self.bob.put()
    kicker = re.compile(r'<div class="cm-kicker">(.*?)</div>', re.S)
    for user_db, title in ((self.bob, 'Πρόεδρος'), (self.admin, 'Διαχείριση')):
      self.login(user_db)
      page = self.client.get('/clubs/poker/manage/').get_data(as_text=True)
      self.assertIn(title, kicker.search(page).group(1))

  def test_deactivated_member_is_signed_out(self):
    self.login(self.admin)
    self.assertEqual(self.client.get('/admin/').status_code, 200)
    self.admin.active = False
    self.admin.put()
    self.assertEqual(self.client.get('/admin/').status_code, 302)
    self.assertEqual(self.client.get('/profile/').status_code, 302)
    self.assertEqual(self.client.get('/').status_code, 200)

  def test_match_list_goes_to_the_full_homepage(self):
    response = self.client.get('/match/')
    self.assertEqual(response.status_code, 302)
    self.assertTrue(response.headers['Location'].endswith('/?all=1'))

  def test_founders_are_told_when_they_act_over_a_captain(self):
    self.bob.owns = ['poker', 'tennis']
    self.bob.put()
    self.carol.founder = True
    self.carol.owns = ['chess']
    self.carol.put()
    self.login(self.carol)
    said = 'Εδώ κάνεις κουμάντο σαν ιδρυτής.'
    page = self.client.get('/clubs/poker/manage/').get_data(as_text=True)
    self.assertIn('class="founder-note"', page)
    self.assertIn('Πρόεδρος: <b>Bob</b>', page)
    page = self.client.get('/slam/new/').get_data(as_text=True)
    self.assertIn(said, page)
    self.assertIn('Αρχηγός: <b>Bob</b>', page)
    # No captain: nobody to name. Their own club: nothing to say.
    page = self.client.get('/clubs/cycling/manage/').get_data(as_text=True)
    self.assertIn(said, page)
    self.assertNotIn('Αρχηγός του δρόμου: <b>', page)
    self.assertNotIn(said, self.client.get('/clubs/chess/manage/').get_data(as_text=True))
    # A Slam on: on its page too, for the founder and not for the captain.
    self.login(self.bob)
    slam_db = self.make_slam(by=self.bob, fee=0, prize='winner')
    url = '/slam/%s/' % slam_db.key.id()
    self.assertNotIn(said, self.client.get(url).get_data(as_text=True))
    self.assertNotIn(said, self.client.get('/clubs/poker/manage/').get_data(as_text=True))
    self.login(self.carol)
    self.assertIn(said, self.client.get(url).get_data(as_text=True))
    self.login(self.admin)
    self.assertNotIn(said, self.client.get(url).get_data(as_text=True))

  def test_poker_a_founder_is_told_it_is_not_their_night(self):
    said = 'Εδώ κάνεις κουμάντο σαν ιδρυτής.'
    self.poker_players()
    self.carol.founder, self.carol.clubs = True, ['poker']
    self.carol.put()
    for host, told in ((self.alice, True), (self.carol, False)):
      night_db = self.new_night(host)
      self.login(self.carol)
      page = self.client.get('/poker/%s/' % night_db.ref).get_data(as_text=True)
      self.assertEqual(said in page, told)

  def test_captain_hands_over_the_club(self):
    sent = self.mock_webpush()
    self.turn_on_push(self.carol)
    self.bob.owns = ['tennis', 'poker']
    self.bob.clubs = ['tennis']  # an owner is in the club without the tag too
    self.bob.put()
    for user_db in (self.alice, self.carol):
      user_db.clubs = ['tennis', 'poker']
      user_db.put()
    dave = self.make_user('dave')
    dave.clubs = ['chess']
    dave.put()
    del sent[:]

    def fresh(user_db):
      return user_db.key.get(use_cache=False, use_memcache=False)

    def give(key, user_db):
      return self.client.post(
        '/clubs/%s/manage/' % key, data={'user_id': user_db.key.id(), 'action': 'captain'}
      )

    # A member can't give the club away.
    self.login(self.alice)
    self.assertEqual(give('poker', self.alice).status_code, 403)
    self.assertEqual(give('tennis', self.alice).status_code, 403)

    self.login(self.bob)
    page = self.client.get('/clubs/poker/manage/').get_data(as_text=True)
    self.assertIn('value="captain"', page)
    self.assertIn('btn-confirm', page)
    # Each club has its own title for its captain.
    self.assertIn('Όρισε πρόεδρο', page)
    self.assertIn('Ο νέος πρόεδρος στο club Πόκερ', page)
    self.assertNotIn('αρχηγό', page)
    self.assertIn('Όρισε αρχηγό', self.client.get('/clubs/tennis/manage/').get_data(as_text=True))
    # Only to someone in the club, and not to themselves.
    give('poker', dave)
    give('poker', self.bob)
    self.assertEqual(fresh(dave).owns, [])
    self.assertEqual(fresh(self.bob).owns, ['tennis', 'poker'])
    self.run_tasks()
    self.assertEqual(sent, [])

    # Carol takes over: Bob stays a member and is off the manage page.
    response = give('poker', self.carol)
    self.assertTrue(response.location.endswith('/clubs/'))
    self.assertEqual(fresh(self.carol).owns, ['poker'])
    self.assertEqual(fresh(self.bob).owns, ['tennis'])
    self.assertIn('poker', fresh(self.bob).clubs)
    self.assertEqual(self.client.get('/clubs/poker/manage/').status_code, 403)
    self.assertEqual(give('poker', self.alice).status_code, 403)
    self.run_tasks()
    [(_, payload, _)] = sent
    self.assertEqual(payload['title'], 'Είσαι ο νέος πρόεδρος: Πόκερ')
    self.assertIn('Bob', payload['body'])
    self.assertEqual(payload['url'], '/clubs/poker/manage/')

    give('tennis', self.alice)
    self.run_tasks()
    self.assertEqual(self.heard[-1].to, 'alice')
    self.assertEqual(fresh(self.alice).owns, ['tennis'])

    # A founder and the admin move it from whoever has it.
    carol = fresh(self.carol)
    carol.founder = True
    carol.put()
    for user_db, old, new in ((carol, self.alice, self.bob), (self.admin, self.bob, self.alice)):
      self.login(user_db)
      self.assertIn(
        'value="captain"', self.client.get('/clubs/tennis/manage/').get_data(as_text=True)
      )
      give('tennis', new)
      self.assertEqual(fresh(old).owns, [])
      self.assertEqual(fresh(new).owns, ['tennis'])

  def test_every_club_names_its_captain(self):
    import captains
    import clubs
    import i18n
    import push

    def titles(lang):
      with self.app.test_request_context(headers={'Cookie': 'lang=%s' % lang}):
        self.assertEqual(i18n.get_lang(), lang)
        return {key: push.new_captain_text(key, self.bob)[0] for key in clubs.KEYS}

    def signs(lang):
      with self.app.test_request_context(headers={'Cookie': 'lang=%s' % lang}):
        self.bob.owns = clubs.KEYS
        return {key: push.club_signature(key, self.bob) for key in clubs.KEYS}

    greek, english = signs('el'), signs('en')
    self.assertEqual(greek['poker'], 'Ο πρόεδρος · Πόκερ')
    self.assertEqual(greek['chess'], 'Η πρώτη σκακιέρα · Σκάκι')
    self.assertEqual(greek['agents'], 'Ο root · Agents')
    self.assertEqual(greek['padel'], 'Ο αρχηγός · Padel')
    self.assertEqual(english['poker'], 'The Poker chairman')
    self.assertEqual(english['tennis'], 'The Tennis captain')

    greek, english = titles('el'), titles('en')
    self.assertEqual(greek['tennis'], 'Είσαι ο νέος αρχηγός: Τένις')
    self.assertEqual(greek['chess'], 'Είσαι η νέα πρώτη σκακιέρα: Σκάκι')
    self.assertEqual(greek['agents'], 'Είσαι ο νέος root: Agents')
    self.assertEqual(english['tennis'], "You're the new Tennis captain")
    self.assertEqual(english['poker'], "You're the new Poker chairman")
    self.assertEqual(english['cycling'], "You're the new Cycling road captain")
    self.assertEqual(english['padel'], "You're the new Padel captain")
    # Every title has its English.
    for title, _new, _whom in captains.TITLES.values():
      self.assertTrue(title.isascii() or title in i18n.EN, title)

  def test_tennis_is_the_ranking(self):
    self.login(self.admin)

    def save(clubs):
      self.client.post(
        '/admin/user/%d/update/' % self.bob.key.id(),
        data={
          'name': 'Bob',
          'nickname': 'Bob',
          'username': 'bob',
          'email': 'bob@example.com',
          'phone': '',
          'active': 'y',
          'clubs': clubs,
        },
      )
      return self.bob.key.get(use_cache=False, use_memcache=False)

    self.assertTrue(save(['tennis', 'poker']).is_player)
    bob = save(['poker'])
    self.assertFalse(bob.is_player)
    self.assertGreaterEqual(bob.rank, self.config.MAX_PLAYERS)
    self.assertTrue(save(['tennis', 'poker']).is_player)
    # No "player" permission to tick any more.
    self.assertNotIn(
      'name="permissions"',
      self.client.get('/admin/user/%d/update/' % self.bob.key.id()).get_data(as_text=True),
    )

  def test_owners_cannot_leave_their_club(self):
    self.alice.owns = ['poker']
    self.alice.clubs = ['tennis', 'poker']
    self.alice.put()
    self.login(self.alice)
    page = self.client.get('/profile/').get_data(as_text=True)
    self.assertIn('club-owner-mark', page)
    self.assertRegex(page, r'value="poker" checked disabled')
    self.assertEqual(self.tap_club('poker', on=False), 'in')
    self.assertEqual(self.stored(self.alice).clubs, ['tennis', 'poker'])
    # Nor on their own club page.
    self.client.post(
      '/clubs/poker/manage/', data={'user_id': self.alice.key.id(), 'action': 'remove'}
    )
    self.assertIn('poker', self.alice.key.get(use_cache=False, use_memcache=False).clubs)
    self.assertNotIn(
      'value="remove"', self.client.get('/clubs/poker/manage/').get_data(as_text=True)
    )

  def test_players_cannot_make_themselves_owners(self):
    self.login(self.alice)
    self.client.post(
      '/profile/',
      data={
        'nickname': 'Alice',
        'name': 'Alice',
        'email': 'alice@example.com',
        'phone': '',
        'username': 'alice',
        'owns': ['tennis'],
      },
    )
    self.assertEqual(self.alice.key.get(use_cache=False, use_memcache=False).owns, [])

  def test_new_members_start_as_prospects(self):
    import auth

    with self.app.test_request_context('/'):
      eve = auth.create_user_db(
        'google_eve', 'Eve', 'eve@example.com', 'eve@example.com', verified=True
      )
    self.assertTrue(eve.prospect)
    page = self.client.get('/%s/' % eve.username).get_data(as_text=True)
    self.assertIn('prospect-card', page)
    self.assertIn('Υποψήφιος', page)
    self.assertIn('ανοιχτή θέση', page)
    self.assertNotIn('prospect-card', self.client.get('/alice/').get_data(as_text=True))

  def test_prospect_goes_when_they_become_a_player(self):
    self.carol.prospect = True
    self.carol.clubs = []
    self.carol.put()
    self.login(self.admin)
    self.client.post(
      '/admin/user/%d/update/' % self.carol.key.id(),
      data={
        'name': 'Carol',
        'nickname': 'Carol',
        'username': self.carol.username,
        'email': self.carol.email or '',
        'phone': '',
        'active': 'y',
        'prospect': 'y',
        'clubs': ['tennis'],
      },
    )
    self.assertFalse(self.carol.key.get(use_cache=False, use_memcache=False).prospect)

  def test_admin_lifts_prospect(self):
    self.bob.prospect = True
    self.bob.put()
    self.login(self.admin)
    self.client.post(
      '/admin/user/%d/update/' % self.bob.key.id(),
      data={
        'name': 'Bob',
        'nickname': 'Bob',
        'username': 'bob',
        'email': 'bob@example.com',
        'phone': '',
        'active': 'y',
        'clubs': ['tennis'],
      },
    )
    self.assertFalse(self.bob.key.get(use_cache=False, use_memcache=False).prospect)

  def test_founder_names_get_the_gold_highlight(self):
    self.alice.founder = True
    self.alice.put()
    self.submit(self.alice, self.alice, self.bob, 2, 1)
    self.run_tasks()
    mark = 'class="founder-name"'
    home = self.client.get('/').get_data(as_text=True)
    # Once in the ranking and once on the match card, never for Bob.
    self.assertEqual(home.count(mark), 2)
    self.assertIn('title="Ιδρυτής των Πουρέδων, εκεί από το 2002">Alice</span>', home)
    self.assertNotIn('2002">Bob</span>', home)
    self.assertEqual(home.count('class="founder-badge"'), 2)
    self.assertIn(mark, self.client.get('/alice/bob/').get_data(as_text=True))

  def test_tennis_players_page_leaves_out_founder_and_godfather(self):
    self.alice.founder = self.alice.named_poures = True
    self.alice.put()

    def shown():
      page = self.client.get('/alice/').get_data(as_text=True)
      return [
        mark
        for mark in ('tag-founder', 'founder-card', 'tag-named', 'Ιδρυτής των Πουρέδων')
        if mark in page
      ]

    # In the Tennis club with no matches yet, then on the ranking.
    self.assertEqual(shown(), [])
    self.submit(self.alice, self.alice, self.bob, 2, 1)
    self.run_tasks()
    self.assertEqual(shown(), [])
    # Hasn't played for years, then retired: still a tennis profile.
    self.alice = self.alice.key.get(use_cache=False, use_memcache=False)
    self.alice.seen = date(2021, 1, 1)
    self.alice.put()
    self.assertEqual(shown(), [])
    self.alice.take_off_ranking()
    self.alice.put()
    self.assertIn('player-retired', self.client.get('/alice/').get_data(as_text=True))
    self.assertEqual(shown(), [])
    # Lists and match cards keep the founder's mark.
    self.assertIn('founder-badge', self.client.get('/').get_data(as_text=True))

    # A founder who doesn't play tennis keeps everything.
    self.carol.founder = self.carol.named_poures = True
    self.carol.clubs = ['chess']
    self.carol.put()
    page = self.client.get('/carol/').get_data(as_text=True)
    for mark in ('tag-founder', 'founder-card', 'tag-named', 'Ιδρυτής των Πουρέδων'):
      self.assertIn(mark, page)

  def test_founder_page(self):
    dan = self.model.User(
      name='Dan',
      nickname='Dan',
      username='dan',
      email='dan@example.com',
      active=True,
      verified=True,
      founder=True,
    )
    dan.put()
    page = self.client.get('/dan/').get_data(as_text=True)
    self.assertIn('founder-card', page)
    self.assertIn('%d χρόνια' % self.config.founded_years(date.today()), page)
    self.assertNotIn('class="club-tour"', page)
    self.assertNotIn('founder-card', self.client.get('/alice/').get_data(as_text=True))
    # A member who never played isn't "retired", even with the starting Elo.
    dan.elo = 1500.0
    dan.put()
    self.assertNotIn('player-retired', self.client.get('/dan/').get_data(as_text=True))

  def test_non_tennis_member_page_hides_tennis(self):
    erin = self.model.User(
      name='Erin',
      nickname='Erin',
      username='erin',
      email='erin@example.com',
      active=True,
      verified=True,
      clubs=['chess', 'poker'],
      elo=1500.0,
    )
    erin.put()
    page = self.client.get('/erin/').get_data(as_text=True)
    self.assertIn('player-tags', page)
    self.assertNotIn('player-stat-grid', page)
    self.assertNotIn('class="club-tour"', page)
    self.assertNotIn('badges-card', page)
    self.assertNotIn('recent-chart', page)
    self.assertIn('μέλος των Πουρέδων', page)
    # Their own page still has the club tour, without "no matches yet".
    self.login(erin)
    page = self.client.get('/erin/').get_data(as_text=True)
    self.assertIn('class="club-tour"', page)
    self.assertNotIn('Δεν έχεις αγώνες ακόμα', page)
    # Ticking Tennis brings the tennis bits back.
    erin.clubs = ['tennis', 'chess']
    erin.put()
    self.assertIn('player-stat-grid', self.client.get('/erin/').get_data(as_text=True))
    # Players always count as tennis.
    self.assertIn('player-stat-grid', self.client.get('/alice/').get_data(as_text=True))

  def test_founding_year_and_founder_years(self):
    self.assertIn('από το 2002', self.client.get('/history/').get_data(as_text=True))
    # Full years: the day before the anniversary is still one short.
    self.assertEqual(self.config.founded_years(date(2026, 6, 30)), 23)
    self.assertEqual(self.config.founded_years(date(2026, 7, 1)), 24)

  def test_page_address_cannot_be_a_site_page(self):
    self.login(self.alice)
    for username in ('history', 'admin', 'old', 'p', 'h2h', 'whats-new', 'sw.js', '2024', '123'):
      response = self.client.post(
        '/profile/',
        data={
          'nickname': 'Alice',
          'name': 'Alice',
          'email': 'alice@example.com',
          'phone': '',
          'username': username,
        },
      )
      self.assertEqual(response.status_code, 200, username)
      self.assertEqual(
        self.alice.key.get(use_cache=False, use_memcache=False).username, 'alice', username
      )
    self.assertTrue(self.model.User.is_username_available('history.buff'))
    self.login(self.admin)
    response = self.client.post(
      '/admin/user/%d/update/' % self.bob.key.id(),
      data={
        'name': 'Bob',
        'nickname': 'Bob',
        'username': 'records',
        'email': 'bob@example.com',
        'phone': '',
        'active': 'y',
        'clubs': ['tennis'],
      },
    )
    self.assertIn('This is the address of a site page.', response.get_data(as_text=True))

  def test_google_contacts_new_members(self):
    google = GoogleContacts(
      self,
      person(
        'c1',
        'Γιώργος Πλάτανος',
        emails=['platanos@gmail.com'],
        phones=['694 000 0001'],
        birthday=(1983, 3, 14),
      ),
      person('c2', 'Alice Other', phones=['+4520123456'], birthday=(0, 7, 21)),
      person('c3', 'Nikos Potamos', nickname='Spud', birthday=(0, 7, 21)),
      person('c4', phones=['6940000009']),
    )
    # Only for the admins.
    urls = '/admin/user/contacts/', '/admin/user/contacts/back/'
    self.login(self.alice)
    for url in urls:
      self.assertEqual(self.client.get(url).status_code, 403)
    self.assertEqual(google.ask().status_code, 403)
    self.assertEqual(google.add('c1').status_code, 403)
    self.login(self.admin)
    form = self.client.get('/admin/user/create/').get_data(as_text=True)
    self.assertIn('/admin/user/contacts/ask/', form)
    # Without the permission there is nothing but the button, and nothing comes in.
    self.assertIn('Open Google Contacts', google.page())
    self.assertIn('/contacts/', google.add('c1').location)
    self.assertEqual(google.asked, [])
    self.assertEqual(self.client.get(urls[1] + '?state=x').status_code, 404)

    google.allow(google.ask())
    page = google.page()
    self.assertIn('+30 694 000 0001', page)
    self.assertIn('14 March 1983', page)
    self.assertEqual(page.count('name="year-'), 2)
    self.assertNotIn('people/c4', page)  # no name
    self.assertEqual(self.model.User.query().count(), 4)  # looking adds nobody
    # While it lasts Google isn't asked again.
    self.assertEqual(google.ask().location, '/admin/user/contacts/')

    self.heard.clear()
    response = google.add('c1')
    user_db = self.model.User.get_by('username', 'giorgos')
    self.assertEqual(response.location, '/admin/user/%d/update/' % user_db.key.id())
    self.assertEqual((user_db.name, user_db.nickname), ('Γιώργος Πλάτανος', 'Γιώργος'))
    self.assertEqual((user_db.email, user_db.phone), ('platanos@gmail.com', '+306940000001'))
    self.assertEqual(user_db.birthday, date(1983, 3, 14))
    self.assertTrue(user_db.verified and user_db.active)
    self.assertFalse(user_db.admin or user_db.prospect or user_db.clubs or user_db.auth_ids)
    self.assertEqual(self.heard, [])
    # The page they land on can be saved as it is.
    self.assertIn('Γιώργος is a member now.', self.client.get(response.location).text)

    # Two more, for tennis. One has a year now; the other name is taken by Alice.
    data = {'view': 'tennis', 'year-people/c3': '1985'}
    self.assertEqual(google.add('c2', 'c3', **data).location, '/admin/user/?view=tennis')
    other = self.model.User.get_by('username', 'alice.other')
    spud = self.model.User.get_by('username', 'spud')
    self.assertEqual((other.nickname, other.country), ('Alice Other', 'dk'))
    self.assertEqual((other.birthday, spud.birthday), (None, date(1985, 7, 21)))
    self.assertTrue(other.is_player and spud.is_player)
    self.assertIn('No birthday for Alice Other', self.client.get('/admin/user/').text)

    # Once more, or out of nowhere: nobody twice.
    google.add('c1', 'c2', 'c3', 'c99')
    self.assertEqual(self.model.User.query().count(), 7)

  def test_google_contacts_fill_in_what_is_missing(self):
    self.bob.auth_ids = []
    self.bob.email = ''
    self.bob.name = 'Babis Kerasias'
    self.bob.put()
    self.carol.phone = '+306940000003'
    self.carol.birthday = date(1980, 1, 1)
    self.carol.put()
    google = GoogleContacts(
      self,
      person('c1', 'Whoever', account='alice', phones=['6940000001'], birthday=(0, 5, 6)),
      person('c2', 'Μπάμπης Κερασιάς', emails=['carol@example.com', 'b@example.com']),
      person('c3', 'Carol C', phones=['6940000003'], birthday=(1999, 9, 9)),
      person('c4', 'Someone Else', phones=['6940000004'], emails=['x@example.com']),
    )
    self.login(self.admin)
    google.allow(google.ask())
    fresh = lambda user_db: user_db.key.get(use_cache=False, use_memcache=False)

    page = google.page()
    missing = page[page.index('Members with something missing') : page.index('Not members yet')]
    self.assertIn('@alice', missing)
    # c2 has Carol's email too, so that is who Google says they are.
    self.assertNotIn('@bob', page)
    google.people['people/c2'] = person('c2', 'Μπάμπης Κερασιάς', emails=['b@example.com'])
    self.assertIn('@bob', google.page())

    google.add('c1', 'c2', 'c3', **{'year-people/c1': '1981'})
    alice, bob, carol = fresh(self.alice), fresh(self.bob), fresh(self.carol)
    self.assertEqual((alice.phone, alice.birthday), ('+306940000001', date(1981, 5, 6)))
    self.assertEqual((alice.name, alice.email), ('Alice', 'alice@example.com'))
    self.assertEqual((bob.email, bob.verified), ('b@example.com', True))
    self.assertEqual((carol.phone, carol.birthday), ('+306940000003', date(1980, 1, 1)))
    self.assertEqual(self.model.User.query().count(), 4)
    self.assertIn('Alice (phone, birthday)', self.client.get('/admin/user/').text)

    # For one member: whoever the admin says, but not another member.
    url = '/admin/user/%d/update/' % self.bob.key.id()
    self.assertIn('Fill in from Google Contacts', self.client.get(url).text)
    page = google.page(to=self.bob.key.id())
    self.assertIn('people/c4', page)
    self.assertNotIn('people/c3', page)
    self.assertEqual(google.add('c4', to=self.bob.key.id()).location, url)
    bob = fresh(self.bob)
    self.assertEqual((bob.phone, bob.email, bob.birthday), ('+306940000004', 'b@example.com', None))
    self.assertEqual(google.ask(to=999999).status_code, 404)
    # With nothing missing there is no button and no page.
    url = '/admin/user/%d/update/' % self.carol.key.id()
    self.assertNotIn('Google Contacts', self.client.get(url).text)
    answer = self.client.get('/admin/user/contacts/?to=%d' % self.carol.key.id())
    self.assertEqual(answer.location, url)

  def test_google_contacts_when_google_says_no(self):
    google = GoogleContacts(self, person('c1', 'Nikos Potamos'))
    self.login(self.admin)
    google.allow(google.ask(), error='access_denied')
    self.assertIn('didn’t open', google.page())
    google.allow(google.ask())
    google.refuses = 403, 'SERVICE_DISABLED'
    self.assertIn('People API', google.page())
    google.refuses = 500, 'oops'
    google.add('c1')
    self.assertIn('Open Google Contacts', google.page())
    self.assertEqual(self.model.User.query().count(), 4)
    google.refuses = None
    google.allow(google.ask())
    # Another account: Google asks which one.
    self.assertIn('prompt=select_account', google.ask(other=1).location)
    # It is over when they sign out, and never anybody else's.
    self.client.get('/signout/')
    self.login(self.admin)
    self.assertIn('Open Google Contacts', google.page())
    self.config.CONFIG_DB.google_client_id = ''
    self.assertEqual(self.client.get('/admin/user/contacts/').status_code, 404)
    self.assertNotIn('Google Contacts', self.client.get('/admin/user/create/').text)

  def test_new_usernames_avoid_site_pages(self):
    import auth

    with self.app.test_request_context():
      self.assertEqual(
        auth.create_user_db('x1', 'History', 'history@example.com').username, 'history1'
      )
      self.assertEqual(auth.create_user_db('x2', 'N', '2001@example.com').username, 'player.2001')

  def test_members_cannot_put_themselves_on_the_ranking(self):
    dan = self.model.User(
      name='Dan',
      nickname='Dan',
      username='dan',
      email='dan@example.com',
      active=True,
      verified=True,
      prospect=True,
    )
    dan.put()
    self.login(dan)
    self.client.post(
      '/profile/',
      data={
        'nickname': 'Dan',
        'name': 'Dan',
        'email': 'dan@example.com',
        'phone': '',
        'username': 'dan',
        'clubs': ['tennis', 'chess'],
      },
    )
    self.assertEqual(self.tap_club('tennis'), 'waits')
    self.assertEqual(self.stored(dan).clubs, [])
    # Players can't take themselves off it either.
    self.login(self.alice)
    self.assertIsNone(self.tap_club('tennis', on=False))
    self.assertTrue(self.alice.key.get(use_cache=False, use_memcache=False).is_player)

    # New members show on the admin page, one click adds them to Tennis.
    self.login(self.admin)
    page = self.client.get('/admin/').get_data(as_text=True)
    self.assertIn('New members', page)
    self.assertIn('/admin/user/%d/player/' % dan.key.id(), page)
    response = self.client.post('/admin/user/%d/player/' % dan.key.id())
    self.assertEqual(response.status_code, 302)
    dan = dan.key.get(use_cache=False, use_memcache=False)
    self.assertTrue(dan.is_player)
    self.assertFalse(dan.prospect)
    self.assertEqual(dan.clubs, ['tennis'])
    self.assertNotIn('New members', self.client.get('/admin/').get_data(as_text=True))
    # Admins only.
    self.login(self.alice)
    self.assertNotEqual(
      self.client.post('/admin/user/%d/player/' % self.carol.key.id()).status_code, 302
    )

  def test_players_with_no_games_show_as_invited(self):
    self.submit(self.alice, self.alice, self.bob, 2, 1)
    self.run_tasks()
    page = self.client.get('/').get_data(as_text=True)
    self.assertIn('Καλεσμένοι', page)
    invited = page[page.index('Καλεσμένοι') : page.index('</table>')]
    self.assertIn('/carol/', invited)
    self.assertNotIn('/alice/', invited)

  def test_old_players_move_into_tennis(self):
    import migrate

    self.alice.clubs = []
    self.alice.permissions = ['player']
    self.alice.put()
    # Ticked Tennis but was never on the ranking: stays off it.
    self.carol.clubs = ['tennis', 'chess']
    self.carol.permissions = []
    self.carol.put()
    config_db = self.model.Config.get_master_db()
    config_db.tennis_from_player_done = False
    migrate.tennis_from_player(config_db)
    alice = self.alice.key.get(use_cache=False, use_memcache=False)
    self.assertEqual(alice.clubs, ['tennis'])
    self.assertEqual(alice.permissions, [])
    self.assertEqual(self.carol.key.get(use_cache=False, use_memcache=False).clubs, ['chess'])
    self.assertTrue(config_db.tennis_from_player_done)
    # Once only.
    self.carol.clubs = ['tennis']
    self.carol.put()
    migrate.tennis_from_player(config_db)
    self.assertEqual(self.carol.key.get(use_cache=False, use_memcache=False).clubs, ['tennis'])

  def test_phones_are_all_written_the_same_way(self):
    import migrate
    import util

    for typed, saved, shown in (
      ('6900000000', '+306900000000', '+30 690 000 0000'),
      ('690-000 0000', '+306900000000', '+30 690 000 0000'),
      ('306900000000', '+306900000000', '+30 690 000 0000'),
      ('0030 690 0000000', '+306900000000', '+30 690 000 0000'),
      ('+30 (0) 690 0000000', '+306900000000', '+30 690 000 0000'),
      ('2310123456', '+302310123456', '+30 231 012 3456'),
      ('+44 7700 900123', '+447700900123', '+44 7700 900123'),
      ('447400123456', '+447400123456', '+44 7400 123456'),
      ('+45 32 12 34 56', '+4532123456', '+45 32 12 34 56'),
    ):
      self.assertEqual(util.phone_filter(typed), saved)
      self.assertEqual(util.phone_format(saved), shown)
      self.assertEqual(util.phone_filter(shown), saved)
      self.assertTrue(util.is_valid_phone(typed))
    for typed in ('', None, 'call me', '12', '69000', '+30 690', '69000000001'):
      self.assertFalse(util.is_valid_phone(typed))
      self.assertEqual(util.phone_filter(typed), typed or '')

    # Saved before the rule: put right by themselves, once.
    fresh = lambda user_db: user_db.key.get(use_cache=False, use_memcache=False)
    hook = self.model.User._pre_put_hook
    self.model.User._pre_put_hook = lambda user_db: None
    try:
      self.alice.phone, self.bob.phone = '690 000 0000', 'ask me'
      self.alice.put()
      self.bob.put()
    finally:
      self.model.User._pre_put_hook = hook
    self.assertEqual(fresh(self.alice).phone, '690 000 0000')
    config_db = self.model.Config.get_master_db()
    config_db.phones_done = False
    migrate.phones(config_db)
    self.assertEqual(fresh(self.alice).phone, '+306900000000')
    self.assertEqual(fresh(self.bob).phone, 'ask me')
    self.assertTrue(config_db.phones_done)

    # The admin and the member see it spaced.
    self.login(self.admin)
    page = self.page('/admin/user/%d/update/' % self.alice.key.id())
    self.assertIn('value="+30 690 000 0000"', page)
    self.login(self.alice)
    self.assertIn('value="+30 690 000 0000"', self.page('/profile/'))

  def test_removing_a_player_keeps_their_history(self):
    self.submit(self.alice, self.alice, self.bob, 2, 1)
    self.bob.clubs = ['tennis', 'chess']
    self.bob.put()
    self.login(self.admin)
    self.client.post(
      '/admin/user/%d/update/' % self.bob.key.id(),
      data={
        'name': 'Bob',
        'nickname': 'Bob',
        'username': 'bob',
        'email': 'bob@example.com',
        'phone': '',
        'active': 'y',
        'clubs': ['chess'],
      },
    )
    self.run_tasks()
    bob = self.bob.key.get(use_cache=False, use_memcache=False)
    self.assertFalse(bob.is_player)
    self.assertEqual(bob.clubs, ['chess'])
    # Their page and matches stay, marked as retired, without a rank.
    self.assertGreaterEqual(bob.rank, self.config.MAX_PLAYERS)
    page = self.client.get('/bob/').get_data(as_text=True)
    self.assertIn('player-retired', page)
    self.assertNotIn('player-retired', self.client.get('/alice/').get_data(as_text=True))
    self.assertEqual(self.model.Match.query().count(), 1)

  def test_new_member_goes_to_the_admins_phones(self):
    import auth

    sent = self.mock_webpush()
    self.turn_on_push(self.admin, quiet=True)
    with self.app.test_request_context('/'):
      user_db = auth.create_user_db('google_77', 'Zoe', 'zoe', 'zoe@example.com', verified=True)
    self.run_tasks()
    [(_, payload, _)] = sent
    self.assertEqual(payload['title'], 'Zoe joined')
    self.assertIn('/admin/user/%d/' % user_db.key.id(), payload['url'])

  def test_first_sign_in_to_an_account_the_admin_made(self):
    import auth

    sent = self.mock_webpush()
    self.turn_on_push(self.admin, quiet=True)
    gina = self.model.User(
      name='Gina', nickname='Gina', username='gina', email='gina@example.com'
    ).put()
    self.login(self.admin)
    self.assertNotIn('@gina', self.client.get('/admin/').get_data(as_text=True))
    with self.app.test_request_context('/'):
      auth.create_user_db('google_g1', 'Gina', 'gina', 'gina@example.com', verified=True)
    self.run_tasks()
    self.assertEqual(sent[0][1]['title'], 'Gina signed in for the first time')
    first = gina.get().connected
    self.assertIsNotNone(first)
    page = self.client.get('/admin/').get_data(as_text=True)
    self.assertIn('Signed in for the first time · @gina', page)
    self.assertNotIn('Joined · @gina', page)
    # Another Google account later isn't a first time.
    with self.app.test_request_context('/'):
      auth.create_user_db('google_g2', 'Gina', 'gina', 'gina@example.com', verified=True)
    self.assertEqual(gina.get().connected, first)

  def test_admins_hear_about_every_sign_in_but_their_own(self):
    import auth

    sent = self.mock_webpush()
    self.subscribe(self.admin)
    claims = {'sub': '77', 'email': 'zoe@example.com', 'email_verified': True, 'name': 'Zoe'}

    def sign_in(user_db=None):
      with self.app.test_request_context('/'):
        auth.signin_user_db(user_db or auth.retrieve_user_from_google(claims))
      self.run_tasks()

    sign_in()  # brand new: "joined" and nothing more
    self.assertEqual([p['title'] for p in self.pushes(sent, 'admin')], ['Zoe joined'])
    sign_in()
    last = self.pushes(sent, 'admin')[-1]
    self.assertEqual(last['title'], 'Zoe signed in')
    self.assertIn('/admin/user/', last['url'])
    # With another Google account for the same email: a sign-in, not a new member.
    claims['sub'] = '78'
    sign_in()
    self.assertEqual(self.pushes(sent, 'admin')[-1]['title'], 'Zoe signed in')
    self.assertEqual(len(sent), 3)
    sign_in(self.fresh(self.admin))
    self.assertEqual(len(sent), 3)

  def test_admin_home_has_the_notifications_switch(self):
    self.login(self.admin)
    page = self.client.get('/admin/').get_data(as_text=True)
    self.assertIn('id="push"', page)
    self.assertIn('data-push-toggle', page)

  def test_admin_notifies_chosen_members(self):
    from unittest import mock

    import push

    for user_db in (self.alice, self.bob):
      endpoint = 'https://push.example.com/%s' % user_db.username
      push.subscribe(user_db, {'endpoint': endpoint, 'keys': {'p256dh': 'x', 'auth': 'y'}})
    url = '/admin/notify/'
    alice, bob, carol = (db.key.id() for db in (self.alice, self.bob, self.carol))
    data = {'user_ids': [alice, carol], 'message': ' Court at 8? '}

    # Admins only.
    self.login(self.alice)
    self.assertEqual(self.client.get(url).status_code, 403)
    self.assertEqual(self.client.post(url, data=data).status_code, 403)

    self.login(self.admin)
    self.assertIn(url, self.client.get('/admin/').get_data(as_text=True))
    # Only whoever has a device on can be picked; the rest are named.
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('value="%d"' % alice, page)
    self.assertIn('value="%d"' % bob, page)
    self.assertNotIn('value="%d"' % carol, page)
    self.assertRegex(page, r'Notifications are off for[^<]*Carol')

    with mock.patch('pywebpush.webpush') as webpush:
      # Nobody picked, or nothing to say: nothing goes out, the rest stays.
      page = self.client.post(url, data={'message': 'Hello there'}).get_data(as_text=True)
      self.assertIn('Pick at least one member.', page)
      self.assertIn('Hello there', page)
      page = self.client.post(url, data={'user_ids': [bob], 'message': ' '})
      self.assertRegex(page.get_data(as_text=True), r'value="%d" checked' % bob)
      page = self.client.post(url, data={'user_ids': [bob], 'message': 'x' * 301})
      self.assertEqual(page.status_code, 200)
      self.assertEqual(webpush.call_count, 0)

      response = self.client.post(url, data=data)
      self.assertEqual(response.location, url)
      self.assertEqual(webpush.call_count, 1)
      self.assertEqual(self.heard, [('alice', 'Admin', 'Court at 8?', '/')])
      page = self.client.get(url).get_data(as_text=True)
      self.assertIn('Sent to Alice.', page)
      self.assertNotIn('Court at 8?', page)

      # The push service is down: the admin hears it and keeps the message.
      webpush.side_effect = OSError('down')
      page = self.client.post(url, data=data).get_data(as_text=True)
      self.assertIn('It did not go out to Alice.', page)
      self.assertIn('Court at 8?', page)

  def test_captain_sends_a_message_to_the_club(self):
    from unittest import mock

    import push
    import pywebpush

    url = '/clubs/poker/manage/'
    captain = self.member_of('captain', 'poker', 'padel', owns=['poker', 'padel'])
    founder = self.member_of('founder', 'poker', founder=True)
    neo = self.member_of('neo', 'poker', lang='en')
    trinity = self.member_of('trinity', 'poker', 'padel')
    self.member_of('cypher', 'poker')
    for user_db in (captain, founder, neo, trinity, self.alice, self.bob):
      endpoint = 'https://push.example.com/%s' % user_db.username
      push.subscribe(user_db, {'endpoint': endpoint, 'keys': {'p256dh': 'x', 'auth': 'y'}})
    send = lambda text, url=url: self.client.post(url, data={'action': 'send', 'message': text})
    alerts = lambda: re.findall(
      r'alert-(\w+)">.*?</button>\s*([^<]+?)\s*</div>', self.page(url), re.S
    )

    self.login(neo)
    self.assertEqual(send('Hello').status_code, 403)

    with mock.patch.object(pywebpush, 'webpush') as webpush:
      # A founder writes to the club too, under their own name.
      self.login(founder)
      self.assertIn('<b>Founder · Πόκερ</b>', self.page(url))
      self.heard.clear()
      send('Hello')
      self.assertEqual(
        [(to, title) for to, title, *_ in self.heard],
        [
          ('captain', 'Founder · Πόκερ'),
          ('neo', 'Founder · Poker'),
          ('trinity', 'Founder · Πόκερ'),
        ],
      )
      webpush.reset_mock()

      self.login(captain)
      page = self.page(url)
      self.assertIn('<b>Ο πρόεδρος · Πόκερ</b>', page)
      self.assertIn('Το παίρνουν 3 μέλη', page)
      self.assertIn('Δεν έχουν ανοίξει ειδοποιήσεις: Cypher.', page)
      # Nothing to say, or too much: nothing goes out and the text stays.
      self.assertIn('Γράψε το πρώτα.', send(' ').get_data(as_text=True))
      page = send('x' * 301).get_data(as_text=True)
      self.assertIn('Μέχρι 300 γράμματα.', page)
      self.assertIn('x' * 301, page)
      self.assertEqual(webpush.call_count, 0)

      # Everybody else in the club with a device on, each in their language.
      self.heard.clear()
      self.assertEqual(send(' Σάββατο στις 9; ').location, url)
      self.assertEqual(webpush.call_count, 3)
      # Over one connection, or the captain waits for a new one each time.
      [session] = {call.kwargs['requests_session'] for call in webpush.call_args_list}
      self.assertIsNotNone(session)
      self.assertEqual(
        self.heard,
        [
          ('founder', 'Ο πρόεδρος · Πόκερ', 'Σάββατο στις 9;', '/clubs/poker/'),
          ('neo', 'The Poker chairman', 'Σάββατο στις 9;', '/clubs/poker/'),
          ('trinity', 'Ο πρόεδρος · Πόκερ', 'Σάββατο στις 9;', '/clubs/poker/'),
        ],
      )
      page = self.page(url)
      self.assertIn('Στάλθηκε σε 3 μέλη.', page)
      self.assertNotIn('Σάββατο στις 9;', page)

      # A device that is gone: the captain hears who missed it.
      def gone(info, *args, **kwargs):
        if info['endpoint'].endswith('/neo'):
          raise pywebpush.WebPushException('gone', response=mock.Mock(status_code=410))

      webpush.side_effect = gone
      send('Στις 10;')
      self.assertEqual(
        alerts(), [('danger', 'Δεν έφτασε σε: Neo.'), ('success', 'Στάλθηκε σε 2 μέλη.')]
      )
      self.assertIn('Δεν έχουν ανοίξει ειδοποιήσεις: Cypher, Neo.', self.page(url))

      # The push service is down: the message stays in the box.
      webpush.side_effect = OSError('down')
      page = send('Στις 11;').get_data(as_text=True)
      self.assertIn('Δεν έφτασε σε: Founder, Trinity.', page)
      self.assertIn('Στις 11;</textarea>', page)
      webpush.side_effect = None

      # A club with no page of its own yet, and one with nobody to hear it.
      self.heard.clear()
      send('Padel;', '/clubs/padel/manage/')
      self.assertEqual(self.heard, [('trinity', 'Ο αρχηγός · Padel', 'Padel;', '/clubs/')])
      captain.owns, captain.clubs = ['3on3'], []
      captain.put()
      self.assertNotIn('value="send"', self.page('/clubs/3on3/manage/'))

      # An admin sends one with their own name on it.
      self.login(self.admin)
      self.heard.clear()
      send('Court at 8?', '/clubs/tennis/manage/')
      self.assertEqual(
        self.heard,
        [(name, 'Admin · Τένις', 'Court at 8?', '/') for name in ('alice', 'bob')],
      )

  def test_no_emails_to_members_ever(self):
    # Nobody has a device on: they hear nothing, there's no email instead.
    self.submit(self.alice, self.alice, self.bob, 2, 1)
    self.offer(self.alice, self.carol)
    self.slam_players(3)
    self.make_slam()
    self.run_tasks()
    self.assertTrue({'bob', 'carol'} <= {heard.to for heard in self.heard})
    self.login(self.alice)
    self.assertNotIn('name="email_', self.client.get('/profile/').get_data(as_text=True))
    self.login(self.admin)
    for path in (
      '/feedback/',
      '/admin/config/',
      '/admin/emails/',
      '/email/off/%d/slam/x/' % self.alice.key.id(),
    ):
      self.assertEqual(self.client.get(path).status_code, 404, path)

  def test_the_language_is_saved_on_the_profile(self):
    self.login(self.bob)
    self.client.get('/lang/en/')
    self.assertEqual(self.bob.key.get(use_cache=False, use_memcache=False).lang, 'en')
    # A new device without the cookie uses the language saved on the profile.
    self.client.delete_cookie('lang')
    self.assertIn('lang="en"', self.client.get('/').get_data(as_text=True))
    # So does one where another language was picked before.
    for device, saved in (('el', 'en'), ('en', 'el')):
      self.client.get('/lang/%s/' % saved)
      self.client.set_cookie('lang', device)
      self.assertIn('lang="%s"' % saved, self.client.get('/').get_data(as_text=True))
    # The Greek everyone starts with isn't a pick: the device decides.
    self.login(self.alice)
    self.assertIn('lang="en"', self.client.get('/').get_data(as_text=True))
    self.client.get('/lang/el/')
    self.client.set_cookie('lang', 'en')
    self.assertIn('lang="el"', self.client.get('/').get_data(as_text=True))

  def test_a_language_picked_before_signing_in_is_kept(self):
    import auth

    def sign_in(user_db, cookie):
      with self.app.test_request_context('/', headers={'Cookie': 'lang=%s' % cookie}):
        auth.signin_user_db(user_db)
      return user_db.key.get(use_cache=False, use_memcache=False).picked_lang

    self.assertIsNone(sign_in(self.bob, 'xx'))
    self.assertEqual(sign_in(self.bob, 'en'), 'en')
    # They have one now: another device doesn't change it.
    self.assertEqual(sign_in(self.bob, 'el'), 'en')

  def test_the_ranking_goes_to_whoever_has_a_device_on(self):
    import club_notify

    start, end = club_notify.week_dates()
    dave = self.make_user('dave')
    self.submit(dave, dave, self.carol, 2, 0, day=start - timedelta(days=3))
    self.submit(self.alice, self.alice, self.bob, 2, 1, day=end)
    sent = self.mock_webpush()
    self.turn_on_push(dave, quiet=True)
    # Carol didn't play either, but she has nothing on.
    self.assertEqual(club_notify.queue_weekly(force=True), 1)
    self.run_tasks()
    [(_, payload, _)] = sent
    self.assertIn('1 αγώνας', payload['title'])

  def test_weekly_ranking(self):
    import club_notify

    start, end = club_notify.week_dates()
    self.assertEqual(start.weekday(), 0)
    self.assertEqual((end - start).days, 13)
    self.assertLess(end, date.today())
    # Every other Monday only.
    self.assertTrue(club_notify.is_send_monday(date(2026, 12, 21)))
    self.assertFalse(club_notify.is_send_monday(date(2026, 12, 28)))
    self.assertTrue(club_notify.is_send_monday(date(2027, 1, 4)))
    self.assertFalse(club_notify.is_send_monday(date(2027, 1, 5)))
    self.login(self.admin)
    self.assertEqual(
      self.client.get('/admin/cron/weekly/?force=1').get_data(as_text=True),
      'cron.weekly ranking=0 birthdays=0',
    )
    self.submit(self.alice, self.alice, self.bob, 2, 1, day=end)
    self.submit(self.carol, self.carol, self.bob, 2, 0, day=start)
    self.subscribe(self.alice, self.bob, self.carol, self.admin)
    self.login(self.admin)
    # Only active players who didn't play in the two weeks: Alice, Bob and
    # Carol played, the admin never did (not on the ranking).
    self.assertEqual(
      self.client.get('/admin/cron/weekly/?force=1').get_data(as_text=True),
      'cron.weekly ranking=0 birthdays=0',
    )
    dave = self.make_user('dave')
    self.submit(dave, dave, self.bob, 2, 0, day=start - timedelta(days=3))
    self.subscribe(dave)
    self.mock_webpush()
    before = len(self.heard)
    self.login(self.admin)
    self.assertEqual(
      self.client.get('/admin/cron/weekly/?force=1').get_data(as_text=True),
      'cron.weekly ranking=1 birthdays=0',
    )
    self.assertEqual(club_notify.queue_weekly(today=date(2026, 12, 28)), 0)
    self.run_tasks()
    [heard] = self.heard[before:]
    self.assertEqual((heard.to, heard.url), ('dave', '/'))
    self.assertIn('2', heard.title)

  # Bets (bets.py) ---------------------------------------------------------------
  def offer(self, by, who, sets=(10, 10), place='tsuru', url=None):
    import bet_places

    self.login(by)
    food = bet_places.PLACES[place].food if place in bet_places.PLACES else 'sushi'
    return self.client.post(
      url or '/bets/%s/' % who.username,
      data={'sets1': sets[0], 'sets2': sets[1], 'food': food, 'place_%s' % food: place},
    )

  def answer(self, user_db, bet_db, what):
    """A tap on yes, chicken, set or delete."""
    self.login(user_db)
    return self.client.post('/bets/%d/%s/' % (bet_db.key.id(), what))

  def saved_bets(self):
    ndb.get_context().clear_cache()
    return self.model.Bet.query().order(self.model.Bet.created).fetch()

  def make_captain(self, user_db):
    user_db.owns = ['tennis']
    user_db.put()

  def bet_page(self, user_db, bet_db):
    self.login(user_db)
    return self.page('/bets/%d/' % bet_db.key.id())

  def test_a_bet_from_the_offer_to_the_dinner(self):
    self.make_captain(self.carol)
    self.submit(self.alice, self.alice, self.bob, 2, 1)
    self.run_tasks()
    self.heard.clear()
    response = self.offer(self.alice, self.bob, (3, 2), 'marea')
    [bet_db] = self.saved_bets()
    url = '/bets/%d/' % bet_db.key.id()
    self.assertEqual(response.location, url)
    self.assertEqual((bet_db.status, bet_db.sets, bet_db.place), ('open', [3, 2], 'marea'))
    self.run_tasks()
    self.assertEqual([(heard.to, heard.url) for heard in self.heard], [('bob', url)])
    self.assertIn('Alice', self.heard[0].title)

    # Bob has it on the homepage and answers on its page, under the rules. Nobody else can.
    self.login(self.bob)
    page = self.page('/')
    self.assertLess(page.index('Περιμένουν εσένα'), page.index('href="%s"' % url))
    self.assertNotIn('Τα στοιχήματά σου', page)
    self.login(self.alice)
    page = self.page('/')
    self.assertLess(page.index('Τα στοιχήματά σου'), page.index('href="%s"' % url))
    self.assertNotIn('Περιμένουν εσένα', page)
    page = self.bet_page(self.bob, bet_db)
    self.assertLess(page.index('Τέλος.'), page.index('action="%syes/"' % url))
    for user_db in (self.alice, self.carol):
      self.assertNotIn('%syes/' % url, self.bet_page(user_db, bet_db))
      self.answer(user_db, bet_db, 'yes')
      self.assertEqual(self.saved_bets()[0].status, 'open')
    self.answer(self.bob, bet_db, 'yes')
    self.assertEqual(self.saved_bets()[0].status, 'agreed')
    self.heard.clear()
    self.run_tasks()
    self.assertEqual(sorted(heard.to for heard in self.heard), ['admin', 'alice', 'carol'])

    # The captain or an admin sets it, not the two.
    for user_db in (self.alice, self.bob):
      self.answer(user_db, bet_db, 'set')
      self.assertEqual(self.saved_bets()[0].status, 'agreed')
    self.login(self.carol)
    page = self.page('/')
    self.assertLess(page.index('Περιμένουν εσένα'), page.index('href="%s"' % url))
    self.assertNotIn('Τα στοιχήματά σου', page)
    self.assertIn('%sset/' % url, self.bet_page(self.carol, bet_db))
    self.answer(self.carol, bet_db, 'set')
    [bet_db] = self.saved_bets()
    self.assertEqual((bet_db.status, bet_db.goals), ('on', [5, 3]))  # they were 2-1
    self.assertIn('Μέρα 1', self.bet_page(self.bob, bet_db))
    bet_db.put_on -= timedelta(4)
    bet_db.put()
    self.assertIn('Μέρα 5', self.bet_page(self.bob, bet_db))
    self.heard.clear()
    self.run_tasks()
    self.assertEqual(sorted(heard.to for heard in self.heard), ['alice', 'bob'])

    # The sets count from here on, and only the ones against each other.
    self.submit(self.alice, self.alice, self.bob, 2, 1)
    self.submit(self.alice, self.alice, self.carol, 3, 0)
    self.assertIn('Πληρώνει όποιος χάσει', self.bet_page(self.bob, bet_db))
    self.heard.clear()
    self.submit(self.bob, self.bob, self.alice, 1, 0)
    self.run_tasks()
    won, lost = [heard for heard in self.heard if heard.url == url]
    if won.to != 'bob':
      won, lost = lost, won
    self.assertEqual((won.to, won.title), ('bob', 'Κέρδισες το στοίχημα!'))
    self.assertEqual((lost.to, lost.body), ('alice', 'Το δείπνο το κερνάς εσύ.'))
    page = self.bet_page(self.carol, bet_db)
    self.assertIn('Πληρώνει: Alice', page)
    self.assertIn('5 μέρες', page)
    self.client.get('/signout/')
    page = self.page('/bets/')
    self.assertLess(page.index('Κρίθηκαν'), page.index('4–3'))

    # It is told once: the match after it is just a match.
    self.heard.clear()
    self.submit(self.bob, self.bob, self.alice, 2, 0)
    self.run_tasks()
    self.assertEqual([heard for heard in self.heard if heard.url == url], [])
    self.assertIn('4–3', self.page('/bets/'))
    # A new one between the two can start.
    self.offer(self.alice, self.bob)
    self.assertEqual(len(self.saved_bets()), 2)

  def bet_on(self, player1, player2):
    """One that both agreed on: whoever is first to 3 sets."""
    now = datetime.utcnow()
    bet_db = self.model.Bet(
      challenger_key=player1.key,
      challenged_key=player2.key,
      turn_key=player2.key,
      status='on',
      sets=[3, 3],
      goals=[3, 3],
      place='tsuru',
      offered=now,
      answered=now,
      put_on=now,
    )
    bet_db.put()
    return bet_db

  def dinners(self):
    """How many are saved: (dinners, images)."""
    return self.model.BetDinner.query().count(), self.model.BetImage.query().count()

  def test_a_bet_ends_with_one_picture_of_the_dinner(self):
    from unittest import mock

    google = GooglePhotos(self)
    bet_db = self.bet_on(self.alice, self.bob)
    url = '/bets/%d/' % bet_db.key.id()
    where = 'dinner/%d' % bet_db.key.id()
    debt, button = 'Χρωστάει δείπνο: Bob', 'value="%s"' % where
    picture = lambda path: re.search(r'src="(/bets/dinner/[^"]+)"', self.page(path)).group(1)

    # Not before it is over.
    self.login(self.alice)
    self.assertNotIn(button, self.page(url))
    self.assertEqual(google.ask(where).status_code, 404)
    self.submit(self.alice, self.alice, self.bob, 3, 1)
    self.run_tasks()
    self.heard.clear()

    # Everybody sees who owes it. The picture is for the two, or for whoever sets the bets.
    for user_db, may in (
      (self.alice, True),
      (self.bob, True),
      (self.admin, True),
      (self.carol, False),
      (None, False),
    ):
      if user_db:
        self.login(user_db)
      else:
        self.client.get('/signout/')
      page = self.page(url)
      self.assertIn(debt, page)
      self.assertIn(debt, self.page('/bets/'))
      self.assertEqual(button in page, may)
      if user_db:
        self.assertEqual(google.ask(where).status_code, 302 if may else 404)

    # The two have it on their homepage too, for a month.
    self.login(self.bob)
    self.assertIn(debt, self.page('/'))
    with mock.patch('slam_store.today', return_value=date.today() + timedelta(31)):
      self.assertNotIn(debt, self.page('/'))
      self.assertIn('εδώ και 31 μέρες', self.page(url))

    google.pick(where, {'a': self.jpeg()})
    self.run_tasks()
    self.assertEqual(
      [(heard.to, heard.url, heard.body) for heard in self.heard], [('alice', url, 'Alice 3–1 Bob')]
    )
    self.heard.clear()
    self.assertEqual(self.dinners(), (1, 2))
    self.assertNotIn(debt, self.page('/'))
    self.client.get('/signout/')
    before = picture(url)
    self.assertTrue(before.endswith('-full.jpg'))
    self.assertTrue(picture('/bets/').endswith('-thumb.jpg'))
    for path in (before, picture('/bets/')):
      response = self.client.get(path)
      self.assertEqual((response.status_code, response.mimetype), (200, 'image/jpeg'))
      self.assertIn('noindex', response.headers['X-Robots-Tag'])
    self.assertNotIn(debt, self.page(url) + self.page('/bets/'))

    # Only one: another takes its place, and nobody is told again.
    self.login(self.alice)
    google.pick(where, {'b': self.jpeg(size=(600, 800))})
    self.run_tasks()
    self.assertEqual((self.dinners(), self.heard), ((1, 2), []))
    self.assertEqual(self.client.get(before).status_code, 404)
    self.assertEqual(self.client.get(picture(url)).status_code, 200)

    delete = '/bets/%s/delete/' % where
    self.login(self.carol)
    self.assertEqual(self.client.post(delete).status_code, 404)
    self.assertEqual(self.dinners(), (1, 2))
    self.login(self.bob)
    self.assertEqual(self.client.post(delete).location, url)
    self.assertEqual(self.dinners(), (0, 0))
    self.assertIn(debt, self.page(url))
    # And it goes with its bet.
    google.pick(where, {'c': self.jpeg()})
    self.assertEqual(self.dinners(), (1, 2))
    self.answer(self.admin, bet_db, 'delete')
    self.assertEqual(self.dinners(), (0, 0))

  def test_the_first_bet_has_a_dinner_too(self):
    import bet

    google = GooglePhotos(self)
    first, second = (self.make_user(side.username) for side in bet.SIDES)
    self.login(first)
    self.assertEqual(google.ask('dinner/first').status_code, 404)  # nobody has won yet
    self.model.Match(
      player1_key=first.key,
      player2_key=second.key,
      player1_sets=bet.SIDES[0].goal,
      player2_sets=0,
      date=date.today(),
      surface='hard',
      user_key=first.key,
    ).put()
    self.assertIn('Χρωστάει δείπνο: %s' % second.nickname, self.page('/the-bet/'))
    google.pick('dinner/first', {'a': self.jpeg()})
    self.run_tasks()
    self.assertEqual(
      [(heard.to, heard.url) for heard in self.heard], [(second.username, '/the-bet/')]
    )
    for path in ('/the-bet/', '/bets/'):
      self.assertIn('src="/bets/dinner/first/', self.page(path))
    self.login(self.admin)
    self.client.delete('/api/v1/admin/user/?user_keys=%s' % second.key.urlsafe().decode())
    self.assertEqual(self.dinners(), (0, 0))

  def test_a_counter_offer(self):
    self.offer(self.alice, self.bob, (12, 8), 'tsuru')
    [bet_db] = self.saved_bets()
    url = '/bets/%d/change/' % bet_db.key.id()
    self.login(self.bob)
    page = self.page(url)
    self.assertIn('value="12"', page)
    self.assertIn('value="tsuru" checked', page)
    self.run_tasks()
    self.heard.clear()
    self.offer(self.bob, None, (10, 9), 'padella', url=url)
    [bet_db] = self.saved_bets()
    self.assertEqual((bet_db.sets, bet_db.place), ([10, 9], 'padella'))
    self.assertEqual((bet_db.status, bet_db.turn_key), ('open', self.alice.key))
    self.run_tasks()
    self.assertEqual([heard.to for heard in self.heard], ['alice'])
    self.assertIn('αντιπρόταση', self.heard[0].title)
    # Now it is Alice's turn, and Bob has nothing to answer.
    # The page says so.
    page = '/bets/%d/' % bet_db.key.id()
    self.assertEqual(self.answer(self.bob, bet_db, 'yes').location, page)
    self.assertEqual(self.client.get(url).location, page)
    self.assertEqual(self.saved_bets()[0].status, 'open')
    self.answer(self.alice, bet_db, 'yes')
    self.assertEqual(self.saved_bets()[0].status, 'agreed')

  def test_a_bet_of_somebody_who_can_set_it_is_on_at_once(self):
    self.make_captain(self.carol)
    for by, to in ((self.alice, self.carol), (self.admin, self.bob)):
      self.offer(by, to)
      bet_db = self.saved_bets()[-1]
      self.answer(to, bet_db, 'yes')
      bet_db = self.saved_bets()[-1]
      self.assertEqual((bet_db.status, bet_db.goals), ('on', [10, 10]))
    self.heard.clear()
    self.run_tasks()
    self.assertEqual(
      {heard.to for heard in self.heard if 'ισχύει' in heard.title}, {'alice', 'admin'}
    )

  def test_whoever_sets_a_bet_has_the_last_word(self):
    self.offer(self.alice, self.bob)
    [bet_db] = self.saved_bets()
    url = '/bets/%d/change/' % bet_db.key.id()
    self.offer(self.admin, None, (1, 1), 'grada', url=url)  # not before the two agree
    self.answer(self.bob, bet_db, 'yes')
    self.offer(self.alice, None, (1, 1), 'grada', url=url)
    self.assertEqual(self.saved_bets()[0].sets, [10, 10])
    self.offer(self.admin, None, (7, 9), 'grada', url=url)
    [bet_db] = self.saved_bets()
    self.assertEqual((bet_db.status, bet_db.goals, bet_db.place), ('on', [7, 9], 'grada'))

  def test_a_chicken_is_seen_for_a_week(self):
    self.offer(self.alice, self.bob)
    [bet_db] = self.saved_bets()
    self.run_tasks()
    self.heard.clear()
    self.answer(self.bob, bet_db, 'chicken')
    self.run_tasks()
    self.assertEqual(
      [(heard.to, heard.title) for heard in self.heard], [('alice', '🐔 Bob: Κότα!')]
    )
    self.client.get('/signout/')
    self.assertIn('Κότες της εβδομάδας', self.page('/bets/'))
    self.assertIn('Bob: Κότα!', self.page('/bets/%d/' % bet_db.key.id()))
    # It isn't one of the two that may wait, but the two have to let it pass.
    self.offer(self.alice, self.bob)
    self.assertEqual(len(self.saved_bets()), 1)
    [bet_db] = self.saved_bets()
    bet_db.answered -= timedelta(7, 60)
    bet_db.put()
    self.assertNotIn('Κότες της εβδομάδας', self.page('/bets/'))
    self.assertEqual(self.client.get('/bets/%d/' % bet_db.key.id()).location, '/bets/')
    # Looking at pages deletes nothing; the next offer cleans up.
    self.assertEqual(len(self.saved_bets()), 1)
    self.offer(self.alice, self.bob)
    self.assertEqual([bet_db.status for bet_db in self.saved_bets()], ['open'])

  def test_an_offer_waits_for_a_week(self):
    self.offer(self.alice, self.bob)
    [bet_db] = self.saved_bets()
    bet_db.offered -= timedelta(7, 60)
    bet_db.put()
    self.login(self.bob)
    self.assertNotIn('/bets/%d/' % bet_db.key.id(), self.page('/bets/'))
    self.assertEqual(self.answer(self.bob, bet_db, 'yes').location, '/bets/')
    self.assertIn('Αυτό το στοίχημα δεν υπάρχει πια', self.page('/bets/'))
    self.assertEqual(self.saved_bets()[0].status, 'open')
    self.offer(self.bob, self.alice)
    [bet_db] = self.saved_bets()
    self.assertEqual(bet_db.challenger_key, self.bob.key)

  def test_what_an_offer_needs(self):
    self.login(self.alice)
    page = self.page('/bets/bob/')
    self.assertLess(page.index('Μένεις ως την τελευταία μπάλα'), page.index('name="sets1"'))
    for sets, place in (
      ((0, 10), 'tsuru'),
      ((10, 101), 'tsuru'),
      ((-1, 5), 'tsuru'),
      (('', 5), 'tsuru'),
      ((10, 10), 'souvlaki'),
    ):
      response = self.offer(self.alice, self.bob, sets, place)
      self.assertEqual(response.location, '/bets/bob/', (sets, place))
    self.assertEqual(self.saved_bets(), [])
    self.assertEqual(self.client.get('/bets/nobody/').status_code, 404)

  def test_the_offer_starts_even(self):
    suggested = lambda: [
      int(sets) for sets in re.findall(r'name="sets\d"[^>]*value="(\d+)"', self.page('/bets/bob/'))
    ]
    self.login(self.alice)
    self.assertEqual(suggested(), [10, 10])
    for _ in range(4):
      self.submit(self.alice, self.alice, self.bob, 3, 1)
    self.login(self.alice)
    self.assertEqual(suggested(), [15, 5])
    self.assertIn('12 → 27', self.page('/bets/bob/'))

  def test_bet_limits_and_who_can_take_part(self):
    dave = self.make_user('dave')
    erin = self.make_user('erin')
    erin.clubs = []  # a member, not on the ranking yet
    erin.put()
    self.offer(self.alice, self.bob)
    self.offer(self.bob, self.alice)  # one for the two of them
    self.offer(self.alice, self.carol)
    self.assertEqual(self.offer(self.alice, dave).location, '/bets/')  # two wait already
    self.assertEqual(len(self.saved_bets()), 2)
    self.login(self.alice)
    self.assertNotIn('href="/bets/dave/"', self.page('/bets/'))
    self.offer(self.alice, self.alice)
    self.offer(erin, self.bob)
    self.offer(dave, erin)
    self.assertEqual(len(self.saved_bets()), 2)
    self.login(erin)
    self.assertNotIn('/bets/', self.page('/bob/').split('<footer')[0])
    # Off the ranking: an offer waits for nobody, a bet that is on goes on.
    bet_db = self.saved_bets()[0]
    self.bob.permissions, self.bob.clubs = [], []
    self.bob.put()
    self.login(self.alice)
    self.assertEqual(self.client.get('/bets/%d/' % bet_db.key.id()).location, '/bets/')
    bet_db.status, bet_db.goals = 'on', [10, 10]
    bet_db.put()
    self.assertIn('Πληρώνει όποιος χάσει', self.bet_page(self.alice, bet_db))

  def test_an_offer_can_be_taken_back(self):
    self.offer(self.alice, self.bob)
    [bet_db] = self.saved_bets()
    self.run_tasks()
    self.heard.clear()
    url = '/bets/%d/delete/' % bet_db.key.id()
    self.assertIn(url, self.bet_page(self.alice, bet_db))
    self.assertNotIn(url, self.bet_page(self.bob, bet_db))
    for user_db in (self.bob, self.carol):
      self.assertEqual(self.answer(user_db, bet_db, 'delete').status_code, 403)
    self.assertEqual(self.answer(self.alice, bet_db, 'delete').location, '/bets/')
    self.assertEqual(self.saved_bets(), [])
    # Once the two agree, only an admin can. Nobody is told.
    self.offer(self.alice, self.bob)
    [bet_db] = self.saved_bets()
    self.answer(self.bob, bet_db, 'yes')
    self.run_tasks()
    self.heard.clear()
    self.assertEqual(self.answer(self.alice, bet_db, 'delete').status_code, 403)
    self.answer(self.admin, bet_db, 'delete')
    self.assertEqual(self.saved_bets(), [])
    self.run_tasks()
    self.assertEqual(self.heard, [])

  def test_bets_are_for_tennis_people(self):
    def about_bets(path):
      return re.search('/bets/|στοιχήματα', self.page(path), re.I)

    self.offer(self.alice, self.bob)
    [bet_db] = self.saved_bets()
    neo = self.member_of('neo', 'agents')
    self.login(neo)
    pages = ['/clubs/agents/', '/clubs/tennis/', '/bob/', '/whats-new/', '/profile/', '/rafa/']
    for path in pages + ['/big3/']:
      self.assertIsNone(about_bets(path), path)
    # A link somebody sent them opens the ranking, which says why.
    for path in ('/bets/', '/bets/bob/', '/bets/%d/' % bet_db.key.id()):
      self.assertEqual(self.client.get(path).location, '/clubs/tennis/', path)
      self.assertEqual(self.page('/clubs/tennis/').count('Στοιχήματα μπαίνουν μόνο'), 1)
    # They can't offer one, nor get one.
    self.offer(neo, self.bob)
    self.offer(self.alice, neo)
    self.assertEqual(len(self.saved_bets()), 1)
    # Once a tennis player, always one, and a Prospect is one for tennis.
    for user_db in (
      self.member_of('serena', 'agents', sets_won=2),
      self.member_of('morpheus', prospect=True),
    ):
      self.login(user_db)
      for path in ('/bob/', '/whats-new/', '/profile/', '/rafa/', '/big3/', '/bets/'):
        self.assertIsNotNone(about_bets(path), path)
    # An admin gets to them whatever their clubs, to delete one.
    neo.admin = True
    neo.put()
    self.assertIn('/delete/', self.bet_page(neo, bet_db))
    # Visitors see tennis as it is.
    with self.client.session_transaction() as session:
      session.clear()
    self.assertIn('Bob', self.page('/bets/'))
    self.assertIsNotNone(about_bets('/'))
    self.assertEqual(self.client.get('/bets/bob/').status_code, 302)  # to sign in

  def test_bet_picker_and_homepage_nudge(self):
    import bets

    self.submit(self.alice, self.alice, self.bob, 2, 0, day=date.today() - timedelta(30))
    self.submit(self.alice, self.alice, self.bob, 2, 1, day=date.today() - timedelta(25))
    self.submit(self.alice, self.alice, self.carol, 2, 1, day=date.today() - timedelta(22))
    alice = self.stored(self.alice)
    order = [(p.username, n) for p, n, _ in bets.opponents(alice)]
    self.assertEqual(order, [('admin', 0), ('carol', 1), ('bob', 2)])
    self.login(self.alice)
    home = self.page('/')
    self.assertIn('bet-nudge', home)
    self.assertIn('href="/bets/carol/"', home)
    # Nobody that they already have a bet with.
    self.offer(self.alice, self.carol)
    self.assertNotIn('href="/bets/carol/"', self.page('/'))
    self.assertIn('Απαντάει: Carol', self.page('/carol/'))
    # Played recently: no nudge, but the button is on player pages.
    self.submit(self.alice, self.alice, self.bob, 2, 1)
    self.login(self.alice)
    self.assertNotIn('bet-nudge', self.page('/'))
    self.assertIn('href="/bets/bob/"', self.page('/bob/'))

  def test_every_food_has_its_page_and_picture(self):
    import bet_places

    for place in ('tsuru', 'grada', 'padella', 'picanha'):
      self.offer(self.alice, self.bob, place=place)
      [bet_db] = self.saved_bets()
      page = self.page('/bets/%d/' % bet_db.key.id())
      self.assertIn(bet_places.PLACES[place].address, page)
      self.assertIn('noindex', page)
      food = bet_places.FOODS[bet_places.PLACES[place].food]
      self.assertIn('/p/img/bet/%s.svg' % food.house, page)
      picture = self.client.get(re.search(r'/og/bet/\d+\.png\?v=[\w-]+', page).group(0))
      self.assertEqual(picture.mimetype, 'image/png')
      bet_db.key.delete()
      self.assertEqual(self.client.get('/og/bet/%d.png' % bet_db.key.id()).status_code, 404)

  def test_a_dinner_with_a_rule_of_its_own(self):
    import bet_places

    rule = bet_places.FOODS['meat'].rule
    self.login(self.alice)
    # In the form it waits for its food to be ticked.
    self.assertIn('<li data-food="meat">', self.page('/bets/bob/'))
    for place, times in (('maestranza', 2), ('tsuru', 0)):  # with the rules and on the menu
      self.offer(self.alice, self.bob, place=place)
      [bet_db] = self.saved_bets()
      self.assertEqual(self.bet_page(self.bob, bet_db).count(rule), times, place)
      bet_db.key.delete()

  def test_a_bet_reads_in_every_language(self):
    import bets
    import i18n

    bet_db = bets.offer(self.alice, self.bob, (10, 10), 'thalasses')
    url = '/bets/%d/' % bet_db.key.id()
    self.login(self.bob)
    for lang in i18n.LANGUAGES[1:]:
      self.client.get('/lang/%s/' % lang)
      for path in ('/', '/bets/', '/bets/carol/', url, url + 'change/'):
        page = self.page(path).replace('Ελληνικά', '')  # the name of the language itself
        self.assertNotRegex(page, '[α-ωά-ώ]', '%s %s' % (lang, path))

  def test_the_links_of_the_challenges_open_the_bets(self):
    for url in ('/challenges/', '/challenges/bob/'):
      response = self.client.get(url)
      self.assertEqual((response.status_code, response.location), (301, '/bets/'), url)

  # Money on the next match (slips.py) -------------------------------------------
  def slip_players(self):
    """Alice and Bob have played, so the Elo knows the two; Dave and Carol only watch."""
    self.submit(self.alice, self.alice, self.bob, 2, 1, day=date.today() - timedelta(9))
    return self.make_user('dave')

  def slip_forms(self, path, action):
    """What each form of a page that posts to action would send, but for the closed ones."""
    found = re.findall(
      r'<form method="POST" action="%s">(.*?)</form>' % re.escape(action), self.page(path), re.S
    )
    return [
      dict(re.findall(r'name="(\w+)" value="([^"]*)"', f)) for f in found if ' disabled' not in f
    ]

  def say(self, by, pick, other, path=None):
    """A tap on the side of pick, with the euros and the slip that the page has."""
    self.login(by)
    names = (pick.username, other.username)
    forms = self.slip_forms(path or '/%s/%s/' % names, '/bets/match/')
    form = next(form for form in forms if (form['pick'], form['other']) == names)
    return self.client.post('/bets/match/', data=form)

  def play(self, player1, player2, sets1, sets2, **more):
    """A match of today, as the players know it."""
    import slam_store

    return self.submit(self.alice, player1, player2, sets1, sets2, day=slam_store.today(), **more)

  def tap(self, by, slip_db, what, **form):
    self.login(by)
    return self.client.post('/bets/match/%d/%s/' % (slip_db.key.id(), what), data=form)

  def saved_slips(self):
    ndb.get_context().clear_cache()
    return self.model.Slip.query().order(self.model.Slip.created).fetch()

  def time_passes(self, **age):
    """All that there is happened that much earlier."""
    import match_cache

    age = timedelta(**age)
    for match_db in self.model.Match.query().fetch():
      match_db.created -= age
      match_db.date -= timedelta(age.days)
      match_db.put()
    match_cache.invalidate()
    for slip_db in self.saved_slips():
      slip_db.created -= age
      for go in slip_db.goes:
        go.at -= age
      if slip_db.eaten:
        slip_db.eaten -= age
      slip_db.put()

  def slip_on(self, starter, taker, pick, other):
    """One that is on since an hour."""
    self.say(starter, pick, other)
    self.say(taker, other, pick)
    self.time_passes(hours=1)
    self.run_tasks()
    self.heard.clear()
    return self.saved_slips()[-1]

  def comeback_forms(self, slip_db):
    self.login(slip_db.starter_key.get())
    return self.slip_forms('/bets/', '/bets/match/%d/comeback/' % slip_db.key.id())

  def shown_slip(self, slip_db):
    import slips

    ndb.get_context().clear_cache()
    return slips.by_id(slip_db.key.id())

  def about_slips(self):
    """What was said about them since the last time, without the other notifications."""
    self.run_tasks()
    told = sorted(heard for heard in self.heard if '#slip-' in heard.url)
    self.heard.clear()
    return told

  def test_money_on_the_next_match(self):
    import stakes

    dave = self.slip_players()
    cost = stakes.price(self.stored(self.alice).elo, self.stored(self.bob).elo)
    self.assertGreater(cost, 50)
    self.about_slips()

    # Carol is with Alice, and that's all she says: the percentage knows the euros.
    response = self.say(self.carol, self.alice, self.bob)
    self.assertEqual(response.location, '/bets/')
    [slip_db] = self.saved_slips()
    [go] = slip_db.goes
    self.assertEqual((go.starter_euros, go.taker_euros), (cost, 100 - cost))
    self.assertIsNone(slip_db.taker_key)
    url = '/bets/#slip-%d' % slip_db.key.id()
    # The one who loses, if you ask her, hears it first, in ten minutes.
    [told] = self.about_slips()
    self.assertEqual((told.to, told.url), ('bob', url))
    self.assertEqual(told.title, 'Carol λέει ότι χάνεις από Alice')
    self.assertIn('Με %d € είσαι μέσα' % (100 - cost), told.body)
    self.assertIn('Πάρ’ το πίσω', self.page('/bets/'))
    self.assertIn('Περιμένει ως', self.page('/'))

    # Dave is with Bob, so the two are in it together and it's on at once.
    self.login(dave)
    self.assertIn('Ποιος είναι με Bob;', self.page('/'))
    self.say(dave, self.bob, self.alice, '/bets/')
    self.assertIn('Παίζεται! Απέναντι: Carol.', self.page('/bets/'))
    [slip_db] = self.saved_slips()
    self.assertEqual(slip_db.taker_key, dave.key)
    [told] = self.about_slips()
    self.assertEqual((told.to, told.title), ('carol', 'Dave μπήκε απέναντι'))
    self.assertIn('Alice – Bob', told.body)
    # Neither of them has a second one on the same match, nor can take it back.
    for user_db in (self.carol, dave):
      self.login(user_db)
      self.assertEqual(self.slip_forms('/alice/bob/', '/bets/match/'), [])
      self.tap(user_db, slip_db, 'delete')
      self.assertEqual(len(self.saved_slips()), 1)

    # The next match decides it: Carol treats Dave to what she put in.
    self.time_passes(hours=1)
    self.play(self.bob, self.alice, 2, 0)
    shown = self.shown_slip(slip_db)
    self.assertEqual((shown.stage, shown.owed, shown.behind), ('owed', cost, 0))
    lost, won = self.about_slips()
    self.assertEqual((lost.to, lost.title), ('carol', 'Κερνάς Dave, %d €' % cost))
    self.assertEqual(lost.body, 'Alice 0–2 Bob. Θέλεις ρεβάνς;')
    self.assertEqual((won.to, won.title), ('dave', 'Σε κερνάει Carol, %d €' % cost))
    for user_db, text in (
      (self.carol, 'Κερνάς Dave'),
      (dave, 'Σε κερνάει Carol'),
      (self.alice, 'Carol κερνάει Dave'),
    ):
      self.login(user_db)
      for path in ('/bets/', '/'):
        self.assertIn(text, self.page(path), (user_db.username, path))

    # They had it. Only Dave can say so, and take it back.
    self.assertNotIn('/eaten/', self.page('/bets/'))
    self.tap(self.carol, slip_db, 'eaten')
    self.assertIsNone(self.saved_slips()[0].eaten)
    self.tap(dave, slip_db, 'eaten')
    self.assertEqual(self.shown_slip(slip_db).stage, 'eaten')
    self.assertIn('Όχι ακόμα', self.page('/bets/'))
    self.assertNotIn('slip-strip', self.page('/'))
    self.tap(dave, slip_db, 'eaten')
    self.assertEqual(self.shown_slip(slip_db).stage, 'owed')
    self.assertEqual(self.about_slips(), [])

  def test_whoever_plays_is_with_themselves(self):
    self.slip_players()
    self.login(self.alice)
    [form] = self.slip_forms('/alice/bob/', '/bets/match/')
    self.assertEqual(form['pick'], 'alice')
    self.client.post('/bets/match/', data=dict(form, pick='bob', other='alice'))
    self.assertEqual(self.saved_slips(), [])
    self.assertIn('Κάτι άλλαξε στο μεταξύ', self.page('/bets/'))
    # Alice against Bob himself. He hears that she says it to his face.
    self.say(self.alice, self.alice, self.bob)
    [told] = self.about_slips()
    self.assertEqual((told.to, told.title), ('bob', 'Alice λέει ότι σε κερδίζει'))
    self.login(self.bob)
    [form] = self.slip_forms('/alice/bob/', '/bets/match/')
    self.assertEqual(form['pick'], 'bob')
    self.say(self.bob, self.bob, self.alice)
    [slip_db] = self.saved_slips()
    self.assertEqual(slip_db.taker_key, self.bob.key)

  def test_a_bet_is_only_on_players_that_the_elo_knows(self):
    dave = self.slip_players()
    self.login(self.carol)
    for path in ('/alice/dave/', '/dave/carol/'):  # Dave and Carol never played
      self.assertEqual(self.slip_forms(path, '/bets/match/'), [])
    sent = {'pick': 'alice', 'other': 'dave', 'euros': 50, 'slip': 0}
    self.client.post('/bets/match/', data=sent)
    self.client.post('/bets/match/', data=dict(sent, other='alice'))
    self.assertEqual(self.client.post('/bets/match/', data=dict(sent, other='x')).status_code, 404)
    self.assertEqual(self.saved_slips(), [])
    # Who is off the ranking can't, whoever plays. An admin still sees them all.
    dave.clubs = ['chess']
    dave.admin = True
    dave.put()
    self.login(dave)
    self.assertEqual(self.slip_forms('/alice/bob/', '/bets/match/'), [])
    self.assertNotIn('id="coupon"', self.page('/bets/'))

  def test_the_euros_are_the_ones_they_saw(self):
    self.slip_players()
    self.login(self.carol)
    form = self.slip_forms('/alice/bob/', '/bets/match/')[0]
    self.client.post('/bets/match/', data=dict(form, euros=int(form['euros']) - 1))
    self.client.post('/bets/match/', data=dict(form, slip=7))
    self.client.post('/bets/match/', data={'pick': 'alice', 'other': 'bob'})
    self.assertEqual(self.saved_slips(), [])
    # The price stays as it was when the first one said it, also when the Elo moves.
    self.say(self.alice, self.alice, self.bob)
    self.play(self.bob, self.carol, 3, 0)
    self.login(self.bob)
    [taking] = self.slip_forms('/alice/bob/', '/bets/match/')
    self.assertEqual(int(taking['euros']), 100 - int(form['euros']))
    # Taken back in the meantime: the page that Bob still has open does nothing.
    [slip_db] = self.saved_slips()
    self.tap(self.alice, slip_db, 'delete')
    self.assertEqual(self.saved_slips(), [])
    self.login(self.bob)
    self.client.post('/bets/match/', data=taking)
    self.assertEqual(self.saved_slips(), [])

  def test_a_slip_taken_back_in_ten_minutes_was_never_there(self):
    self.slip_players()
    self.about_slips()
    self.say(self.carol, self.alice, self.bob)
    [slip_db] = self.saved_slips()
    self.tap(self.bob, slip_db, 'delete')  # not his
    self.assertEqual(len(self.saved_slips()), 1)
    self.tap(self.carol, slip_db, 'delete')
    self.assertEqual(self.saved_slips(), [])
    self.assertEqual(self.about_slips(), [])
    # A tap on one that is gone says so.
    for what in ('fan', 'eaten', 'comeback', 'delete'):
      self.assertEqual(self.tap(self.carol, slip_db, what).location, '/bets/')
      self.assertIn('Αυτό το στοίχημα δεν υπάρχει πια.', self.page('/bets/'))

  def test_a_draw_waits_for_the_next_match(self):
    dave = self.slip_players()
    slip_db = self.slip_on(self.carol, dave, self.alice, self.bob)
    self.play(self.alice, self.bob, 1, 1)
    self.play(self.alice, self.carol, 2, 0)
    self.assertEqual(self.shown_slip(slip_db).stage, 'on')
    self.assertEqual(self.about_slips(), [])
    self.play(self.alice, self.bob, 2, 1)
    shown = self.shown_slip(slip_db)
    self.assertEqual((shown.stage, shown.behind), ('owed', 1))
    self.assertEqual(shown.owed, slip_db.goes[0].taker_euros)
    # The score was typed the wrong way round: the match says who owes, not the slip.
    match_db = self.model.Match.query().order(-self.model.Match.created).get()
    self.play(self.bob, self.alice, 2, 1, match_id=match_db.key.id())
    self.assertEqual(self.shown_slip(slip_db).behind, 0)

  def test_a_match_that_had_started_does_not_count(self):
    dave = self.slip_players()
    self.say(self.carol, self.alice, self.bob)
    self.say(dave, self.bob, self.alice)
    self.play(self.bob, self.alice, 2, 0)  # logged a moment later
    [slip_db] = self.saved_slips()
    self.assertEqual(self.shown_slip(slip_db).stage, 'on')

  def test_whoever_is_behind_can_come_back(self):
    dave = self.slip_players()
    slip_db = self.slip_on(self.carol, dave, self.alice, self.bob)
    self.play(self.bob, self.alice, 2, 0)
    self.about_slips()
    owed = self.shown_slip(slip_db).owed
    action = '/bets/match/%d/comeback/' % slip_db.key.id()
    # Dave is ahead and has no say in it.
    self.login(dave)
    self.assertEqual(self.slip_forms('/bets/', action), [])
    self.tap(dave, slip_db, 'comeback', pick='alice', win=0, lose=100)
    self.assertEqual(self.shown_slip(slip_db).stage, 'owed')
    # Carol can be with either of the two, and knows what it does.
    self.login(self.carol)
    forms = {form['pick']: form for form in self.slip_forms('/bets/', action)}
    self.assertEqual(sorted(forms), ['alice', 'bob'])
    for form in forms.values():
      self.assertLess(int(form['win']), owed)
      self.assertTrue(owed < int(form['lose']) <= 100)
    self.client.post(action, data=dict(forms['bob'], win=0, lose=owed + 1))  # not what it said
    self.assertEqual(self.shown_slip(slip_db).stage, 'owed')
    self.client.post(action, data=forms['bob'])
    self.client.post(action, data=forms['bob'])  # a second tap
    shown = self.shown_slip(slip_db)
    self.assertEqual((shown.stage, shown.comeback, shown.owed), ('on', True, owed))
    self.assertEqual(len(shown.db.goes), 2)
    self.assertEqual([pick.username for pick in shown.picks], ['bob', 'alice'])
    [told] = self.about_slips()
    self.assertEqual((told.to, told.title), ('dave', 'Carol θέλει ρεβάνς'))
    self.assertIn('Αν κερδίσει Bob', told.body)
    self.assertIn('%s €' % forms['bob']['lose'], told.body)

    # Bob wins again, so this time she was right.
    self.time_passes(hours=1)
    self.play(self.bob, self.alice, 2, 1)
    shown = self.shown_slip(slip_db)
    left = int(forms['bob']['win'])
    self.assertEqual(shown.owed, left)
    self.assertEqual(shown.stage, 'owed' if left else 'even')
    self.assertEqual(len(self.about_slips()), 2)

  def test_a_comeback_waits_for_the_match_before_it(self):
    dave = self.slip_players()
    slip_db = self.slip_on(self.carol, dave, self.alice, self.bob)
    cost = slip_db.goes[0].starter_euros
    self.play(self.bob, self.alice, 2, 0)
    [form, *_] = self.comeback_forms(slip_db)
    self.tap(self.carol, slip_db, 'comeback', **form)
    # Somebody deletes the match that Carol lost, so nobody owes anything yet.
    match_db = self.model.Match.query().order(-self.model.Match.created).get()
    self.login(self.admin)
    self.client.post('/%d/delete/' % match_db.key.id())
    shown = self.shown_slip(slip_db)
    self.assertEqual((shown.stage, shown.comeback, shown.behind), ('on', False, None))
    self.assertEqual(shown.euros, [cost, 100 - cost])
    for user_db in (self.carol, dave, self.alice, self.admin):
      self.login(user_db)
      self.assertIn('<strong>%d €</strong>' % cost, self.page('/bets/'))
      self.page('/')
    # Logged again: she owes the same, and the comeback is on the match after it.
    self.play(self.bob, self.alice, 2, 0)
    shown = self.shown_slip(slip_db)
    self.assertEqual((shown.stage, shown.comeback, shown.owed), ('on', True, cost))

  def test_a_comeback_until_they_are_even_or_owe_a_dinner(self):
    import slips

    dave = self.slip_players()
    slip_db = self.slip_on(self.carol, dave, self.alice, self.bob)
    slip_db.goes[0].starter_euros = slip_db.goes[0].taker_euros = 50
    slip_db.put()
    winner, loser = self.bob, self.alice
    for owed, stage in ((50, 'owed'), (100, 'owed')):
      self.play(winner, loser, 2, 0)
      shown = self.shown_slip(slip_db)
      self.assertEqual((shown.owed, shown.stage), (owed, stage))
      options = slips.comebacks(shown, self.stored(self.carol))
      if owed < 100:
        self.assertEqual(max(option.lose for option in options), 100)
        [pick] = [option for option in options if option.player.key == self.alice.key]
        shown.db.goes.append(
          self.model.SlipGo(
            at=datetime.utcnow(), pick_key=self.alice.key, starter_euros=50, taker_euros=50
          )
        )
        shown.db.put()
        self.time_passes(hours=1)
    # She owes the whole dinner: no more comebacks, time to have it.
    self.assertEqual(options, [])
    self.login(self.carol)
    self.assertIn('Έφτασες τα 100 €. Ώρα για δείπνο!', self.page('/bets/'))
    # Had she won the second one, nobody would owe anything.
    self.about_slips()
    match_db = self.model.Match.query().order(-self.model.Match.created).get()
    self.play(loser, winner, 2, 0, match_id=match_db.key.id())
    shown = self.shown_slip(slip_db)
    self.assertEqual((shown.owed, shown.stage, shown.behind), (0, 'even', None))
    self.assertIn('Δεν κερνάει κανείς', self.page('/bets/'))

  def test_a_player_comes_back_only_with_themselves(self):
    import slips

    self.slip_players()
    slip_db = self.slip_on(self.alice, self.bob, self.alice, self.bob)
    self.play(self.bob, self.alice, 2, 0)
    [option] = slips.comebacks(self.shown_slip(slip_db), self.stored(self.alice))
    self.assertEqual(option.player.key, self.alice.key)
    self.assertEqual(slips.comebacks(self.shown_slip(slip_db), self.stored(self.bob)), [])

  def test_everybody_is_with_whoever_is_behind(self):
    from unittest import mock

    import club_notify

    dave = self.slip_players()
    slip_db = self.slip_on(self.carol, dave, self.alice, self.bob)
    self.tap(self.alice, slip_db, 'fan')  # nobody is behind yet
    self.assertEqual(self.saved_slips()[0].fan_keys, [])
    self.play(self.bob, self.alice, 2, 0)
    self.about_slips()
    self.login(self.alice)
    self.assertIn('aria-label="Μαζί με Carol"', self.page('/'))
    self.tap(self.alice, slip_db, 'fan')
    self.assertEqual(self.saved_slips()[0].fan_keys, [self.alice.key])
    self.assertNotIn('Μαζί με Carol', self.page('/'))
    self.assertIn('aria-pressed="true"', self.page('/bets/'))
    [told] = self.about_slips()
    self.assertEqual((told.to, told.title), ('carol', 'Alice είναι μαζί σου'))
    self.login(self.carol)
    self.assertIn('μαζί σου', self.page('/bets/'))
    # Not with them, and with them again: it was said already.
    self.tap(self.alice, slip_db, 'fan')
    self.assertEqual(self.about_slips(), [])
    self.tap(self.alice, slip_db, 'fan')
    self.assertEqual(self.about_slips(), [])
    # A slip of the finger is never said.
    self.tap(self.admin, slip_db, 'fan')
    self.tap(self.admin, slip_db, 'fan')
    self.assertEqual(self.about_slips(), [])
    # The two themselves aren't fans of it.
    for user_db in (self.carol, dave):
      self.tap(user_db, slip_db, 'fan')
    self.assertEqual(self.saved_slips()[0].fan_keys, [self.alice.key])
    with mock.patch.object(club_notify.memcache, 'add', return_value=True):
      self.assertEqual(self.about_slips(), [])

  def test_their_own_bills_are_on_top_and_the_last_one_first(self):
    import slips

    dave = self.slip_players()
    erin = self.make_user('erin')
    self.submit(self.alice, self.alice, self.carol, 2, 1, day=date.today() - timedelta(8))
    owed = self.slip_on(self.carol, dave, self.alice, self.bob)
    self.play(self.bob, self.alice, 2, 0)
    self.time_passes(hours=1)
    on = self.slip_on(self.carol, erin, self.carol, self.alice)
    self.say(erin, self.bob, self.alice)
    waits = self.saved_slips()[-1]

    def order(user_db, some=slips.in_order):
      ndb.get_context().clear_cache()
      found = some(slips.everything(), self.stored(user_db))
      return [shown.db.key for shown in found]

    # Her dinner, then what she waits for, and then what needs somebody.
    self.assertEqual(order(self.carol), [owed.key, on.key, waits.key])
    # She can't take that one, as she has one with Erin already.
    self.assertEqual(order(self.carol, slips.for_home), [owed.key, on.key])
    # Bob isn't on any: first the one that needs somebody.
    self.assertEqual(order(self.bob), [waits.key, owed.key, on.key])
    # But he can only be with himself, so his homepage has just Carol, who is behind. The
    # one that says that Alice loses is the first one on hers.
    self.assertEqual(order(self.bob, slips.for_home), [owed.key])
    self.assertEqual(order(self.alice, slips.for_home), [waits.key, owed.key])
    # The comeback of a minute ago is on top of what was on before it.
    [form, *_] = self.comeback_forms(owed)
    self.tap(self.carol, owed, 'comeback', **form)
    self.assertEqual(order(self.carol), [owed.key, on.key, waits.key])
    self.assertEqual([self.shown_slip(slip).stage for slip in (owed, on)], ['on', 'on'])

  def test_two_people_have_one_dinner_at_a_time(self):
    dave = self.slip_players()
    self.submit(self.alice, self.alice, self.carol, 2, 1, day=date.today() - timedelta(8))
    slip_db = self.slip_on(self.carol, dave, self.alice, self.bob)
    # Dave waits on another match. Carol can't take it before the first one is over.
    self.say(dave, self.alice, self.carol)
    self.login(self.carol)
    forms = self.slip_forms('/alice/carol/', '/bets/match/')
    self.assertEqual([(form['pick'], form['slip']) for form in forms], [('carol', '0')])
    # Bob can, and then it is on the table for the two of them.
    self.login(self.bob)
    forms = self.slip_forms('/alice/carol/', '/bets/match/')
    self.assertEqual([form['slip'] != '0' for form in forms], [False, True])
    self.play(self.alice, self.bob, 2, 0)
    self.tap(self.carol, slip_db, 'eaten')
    self.login(self.carol)
    [form] = self.slip_forms('/alice/carol/', '/bets/match/')
    self.assertNotEqual(form['slip'], '0')

  def test_the_first_that_waits_is_the_first_that_plays(self):
    dave = self.slip_players()
    self.say(self.carol, self.alice, self.bob)
    self.time_passes(hours=2)
    self.say(self.admin, self.alice, self.bob)
    first_db, second_db = self.saved_slips()
    self.assertEqual(second_db.starter_key, self.admin.key)
    self.say(dave, self.bob, self.alice)
    first_db, second_db = self.saved_slips()
    self.assertEqual((first_db.taker_key, second_db.taker_key), (dave.key, None))

  def test_slips_leave_the_pages_by_themselves(self):
    import slips

    dave = self.slip_players()

    def left(slip_db):
      shown = self.shown_slip(slip_db)
      return shown and shown.stage

    # Nobody took it in a week.
    self.say(self.carol, self.alice, self.bob)
    [slip_db] = self.saved_slips()
    self.time_passes(days=6)
    self.assertEqual(left(slip_db), 'open')
    self.time_passes(days=2)
    self.assertIsNone(left(slip_db))
    # The two played before anybody took it.
    self.say(self.carol, self.alice, self.bob)
    [slip_db] = self.saved_slips()  # the old one went when the new one came
    self.time_passes(hours=1)
    self.play(self.alice, self.bob, 2, 0)
    self.assertIsNone(left(slip_db))
    # They never played.
    slip_db = self.slip_on(self.carol, dave, self.alice, self.bob)
    self.assertEqual(len(self.saved_slips()), 1)
    self.time_passes(days=59)
    self.assertEqual(left(slip_db), 'on')
    self.time_passes(days=2)
    self.assertIsNone(left(slip_db))
    # It's not lost: what was agreed is archived, not deleted.
    slip_db = self.slip_on(self.carol, dave, self.alice, self.bob)
    self.assertEqual([slip_db.over for slip_db in self.saved_slips()], [True, False])
    # A dinner is owed for as long as it takes, and once they had it it stays two weeks.
    self.play(self.bob, self.alice, 2, 0)
    self.time_passes(days=100)
    self.assertEqual(left(slip_db), 'owed')
    self.tap(dave, slip_db, 'eaten')
    self.time_passes(days=13)
    self.assertEqual(left(slip_db), 'eaten')
    self.time_passes(days=2)
    self.assertIsNone(left(slip_db))
    self.assertEqual(slips.everything(), [])

  def test_an_admin_can_delete_any_slip(self):
    dave = self.slip_players()
    slip_db = self.slip_on(self.carol, dave, self.alice, self.bob)
    self.login(self.admin)
    self.assertIn('/bets/match/%d/delete/' % slip_db.key.id(), self.page('/bets/'))
    self.tap(self.admin, slip_db, 'delete')
    self.assertEqual(self.saved_slips(), [])
    self.assertEqual(self.about_slips(), [])

  def test_the_money_is_for_signed_in_tennis_people(self):
    dave = self.slip_players()
    slip_db = self.slip_on(self.carol, dave, self.alice, self.bob)
    neo = self.member_of('neo', 'agents')
    pages = ('/', '/bets/', '/alice/bob/', '/whats-new/', '/sitemap.xml', '/clubs/tennis/')

    def money(path):
      return re.search('slip|κουπόνι|τα λεφτά στο τραπέζι', self.page(path), re.I)

    for user_db in (None, neo):
      with self.client.session_transaction() as session:
        session.clear()
      if user_db:
        self.login(user_db)
      for path in pages:
        self.assertIsNone(money(path), path)
      for path in ('/bets/match/', '/bets/match/%d/fan/' % slip_db.key.id()):
        status = self.client.post(path, data={'pick': 'alice', 'other': 'bob'}).status_code
        self.assertEqual(status, 404 if user_db else 302, path)
    self.assertEqual(self.saved_slips()[0].fan_keys, [])
    self.login(self.alice)
    for path in ('/bets/', '/alice/bob/', '/whats-new/'):
      self.assertIsNotNone(money(path), path)
    # Looking never changes anything.
    for path in ('/bets/match/', '/bets/match/%d/delete/' % slip_db.key.id()):
      self.assertIn(self.client.get(path).status_code, (404, 405))
    self.assertEqual(len(self.saved_slips()), 1)

  def test_a_slip_goes_with_whoever_is_on_it(self):
    from api.v1 import user as user_api

    dave = self.slip_players()
    self.slip_on(self.carol, dave, self.alice, self.bob)
    self.login(self.alice)
    dave.active = False
    dave.put()
    self.assertNotIn('class="slip ', self.page('/bets/'))
    dave.active = True
    dave.put()
    self.assertIn('class="slip ', self.page('/bets/'))
    user_api.delete_user_dbs([dave.key])
    self.assertEqual(self.saved_slips(), [])

  def test_slips_in_the_recent_activity_of_the_admins(self):
    dave = self.slip_players()
    slip_db = self.slip_on(self.carol, dave, self.alice, self.bob)
    self.play(self.bob, self.alice, 2, 0)
    self.tap(dave, slip_db, 'eaten')
    self.login(self.admin)
    page = self.page('/admin/')
    rows = page[page.index('id="activity"') : page.index('id="activity-none"')]
    for text in (
      'Money on the table · Alice – Bob',
      'Somebody took the other side',
      'They had the dinner',
    ):
      self.assertIn(text, rows)

  def test_a_slip_reads_in_every_language(self):
    import i18n

    dave = self.slip_players()
    self.submit(self.alice, self.alice, self.carol, 2, 1, day=date.today() - timedelta(8))
    slip_db = self.slip_on(self.carol, dave, self.alice, self.bob)
    self.play(self.bob, self.alice, 2, 0)
    self.tap(self.admin, slip_db, 'fan')
    self.say(self.bob, self.alice, self.carol)
    self.page('/bets/')  # what the last tap said
    for lang in i18n.LANGUAGES[1:]:
      for user_db in (self.carol, dave, self.bob, self.alice, self.admin):
        self.login(user_db)
        self.client.get('/lang/%s/' % lang)
        for path in ('/', '/bets/', '/alice/bob/', '/alice/carol/', '/whats-new/'):
          page = self.page(path).replace('Ελληνικά', '')
          self.assertNotRegex(page, '[α-ωά-ώ]', '%s %s' % (lang, path))

  # Phone notifications (push.py) ----------------------------------------------
  SUBSCRIPTION = {
    'endpoint': 'https://push.example.com/bob-phone',
    'keys': {'p256dh': 'BP256', 'auth': 'AUTH'},
  }

  def mock_webpush(self, status=None):
    """Patches pywebpush.webpush; status raises a WebPushException with it."""
    from unittest import mock
    import pywebpush

    sent = []

    def webpush(subscription_info, data, **kwargs):
      sent.append((subscription_info['endpoint'], __import__('json').loads(data), kwargs))
      if status:
        raise pywebpush.WebPushException('gone', response=mock.Mock(status_code=status))

    patcher = mock.patch.object(pywebpush, 'webpush', side_effect=webpush)
    patcher.start()
    self.addCleanup(patcher.stop)
    return sent

  def turn_on_push(self, user_db, quiet=False):
    self.login(user_db)
    return self.client.post(
      '/app/push/', json={'on': True, 'subscription': self.SUBSCRIPTION, 'quiet': quiet}
    )

  def page(self, path):
    return self.client.get(path).get_data(as_text=True)

  def tap_club(self, key, on=True):
    """A tap on a club, on the profile or at the end of the tour. Returns how they
    stand with it then, None if it can't be done."""
    data = {'name': 'clubs', 'value': key, 'on': '1' if on else ''}
    response = self.client.post('/profile/auto/', data=data)
    return response.get_json()['club'] if response.status_code == 200 else None

  def test_connect_on_the_club_page(self):
    from unittest import mock
    import chess_club

    fresh = lambda db: db.key.get(use_cache=False, use_memcache=False)
    neo = self.member_of('neo', 'marathon')
    self.login(neo)
    connect = lambda key, value: self.client.post('/clubs/%s/connect/' % key, data={'value': value})
    with mock.patch.object(chess_club, 'lookup', side_effect=[None, 'TheOne']):
      connect('chess', 'theone')  # not in the club
      self.assertFalse(fresh(neo).chess)
      neo.clubs = ['chess', 'marathon']
      neo.put()
      # Refused: the box comes back with what was typed, once.
      connect('chess', 'theone')
      page = self.page('/clubs/chess/')
      self.assertIn('value="theone"', page)
      self.assertIn('Δεν βρήκαμε αυτό το όνομα στο chess.com.', page)
      self.assertNotIn('value="theone"', self.page('/clubs/chess/'))
      connect('chess', 'theone')
    self.assertEqual(fresh(neo).chess, 'TheOne')
    # Said once, in the place of the box.
    page = self.page('/clubs/chess/')
    self.assertIn('Είσαι κι εσύ στη σκακιέρα', page)
    self.assertNotIn('/clubs/chess/connect/', page)
    self.assertNotIn('Είσαι κι εσύ στη σκακιέρα', self.page('/clubs/chess/'))
    connect('marathon', '')
    self.assertIn('Γράψε το πρώτα.', self.page('/clubs/marathon/'))
    connect('marathon', 'https://connect.garmin.com/modern/profile/MrAnderson')
    self.assertEqual(fresh(neo).garmin, 'MrAnderson')
    self.assertEqual(connect('agents', 'x').status_code, 404)

  def poker_online_of(self, user_db):
    user_db = user_db.key.get(use_cache=False, use_memcache=False)
    return user_db.poker_site, user_db.poker_username

  def test_the_poker_page_asks_where_they_play_online(self):
    form = 'action="/clubs/poker/online/"'
    say = lambda **data: self.client.post('/clubs/poker/online/', data=data)
    self.member_of('trinity', 'poker', poker_site='pokerstars', poker_username='TheOne')
    neo = self.member_of('neo', 'poker')
    # Only its members are asked, and only they can answer.
    self.assertNotIn(form, self.page('/clubs/poker/'))
    self.login(self.alice)
    self.assertNotIn(form, self.page('/clubs/poker/'))
    say(poker_site='pokerstars', poker_username='Alice')
    self.assertEqual(self.poker_online_of(self.alice), ('', ''))
    self.login(neo)
    self.assertIn(form, self.page('/clubs/poker/'))
    # Refused: it asks again, with what they typed and what is wrong with it, once.
    for site, typed, why in (
      ('pokerstars', '', 'Διάλεξε πού παίζεις και γράψε το όνομά σου.'),
      ('partypoker', 'Neo', 'Διάλεξε πού παίζεις και γράψε το όνομά σου.'),
      ('ggpoker', 'neo@example.com', 'Αυτό είναι email.'),
      ('ggpoker', 'x' * 41, 'Δεν μοιάζει με όνομα παίχτη.'),
      ('pokerstars', 'theone', 'Αυτό το όνομα το έχει βάλει ήδη άλλο μέλος.'),
    ):
      with self.subTest(site=site, typed=typed):
        say(poker_site=site, poker_username=typed)
        page = self.page('/clubs/poker/')
        self.assertIn(why, page)
        self.assertIn('value="%s"' % typed, page)
        picked = [site] if site != 'partypoker' else []
        self.assertEqual(re.findall(r'value="(\w+)" checked', page), picked)
        self.assertNotIn(why, self.page('/clubs/poker/'))
        self.assertEqual(self.poker_online_of(neo), ('', ''))
    # The same name on the other site is somebody else's, and that's fine.
    say(poker_site='ggpoker', poker_username=' TheOne ')
    self.assertEqual(self.poker_online_of(neo), ('ggpoker', 'TheOne'))
    page = self.page('/clubs/poker/')
    self.assertIn('Θα σε βρίσκουμε στο GGPoker', page)
    self.assertIn('Εκεί σε λένε TheOne.', page)
    self.assertNotIn(form, page)
    page = self.page('/clubs/poker/')
    self.assertNotIn('Θα σε βρίσκουμε', page)
    self.assertNotIn(form, page)

  def test_the_poker_page_takes_no_for_an_answer(self):
    neo = self.member_of('neo', 'poker')
    self.login(neo)
    # Whatever is in the box by then.
    self.client.post(
      '/clubs/poker/online/',
      data={'poker_site': 'pokerstars', 'poker_username': 'Neo', 'nowhere': '1'},
    )
    self.assertEqual(self.poker_online_of(neo), ('none', ''))
    self.assertIn('Εντάξει, δεν σε ξαναρωτάμε', self.page('/clubs/poker/'))
    self.assertNotIn('Παίζεις online;', self.page('/clubs/poker/'))

  def test_poker_names_online_are_for_whoever_sees_the_money(self):
    names = ['TheOne77', 'Agent Steak']
    neo = self.member_of('neo', 'poker', poker_site='pokerstars', poker_username=names[0])
    cypher = self.member_of(
      'cypher', 'poker', poker_site='ggpoker', poker_username=names[1], prospect=True
    )
    tank = self.member_of('tank', 'poker', poker_site='none')
    seen = lambda path='/clubs/poker/': [name for name in names if name in self.page(path)]
    self.assertEqual(seen(), [])
    for user_db, sees in (
      (self.alice, []),  # not in the club
      (cypher, []),  # a Prospect
      (tank, names),
      (neo, names),
      (self.admin, names),
    ):
      with self.subTest(user_db.username):
        self.login(user_db)
        self.assertEqual(seen(), sees)
    # Nowhere else, whoever is looking.
    for path in ('/neo/', '/cypher/', '/clubs/', '/'):
      self.assertEqual(seen(path), [], path)
    self.assertFalse({'poker_site', 'poker_username'} & set(self.model.User.FIELDS))
    # Whoever leaves the club takes it with them.
    neo.clubs = ['tennis']
    neo.put()
    self.assertEqual(seen(), names[1:])

  def test_one_poker_name_online_on_the_profile(self):
    neo = self.member_of('neo', 'poker')
    self.login(neo)

    def save(**data):
      form = {'name': 'Neo', 'nickname': 'Neo', 'username': 'neo'}
      return self.client.post('/profile/', data=dict(form, **data))

    box = lambda page: re.search(r'<div class="account-poker[^>]*>', page).group()
    page = self.page('/profile/')
    self.assertNotIn('hidden', box(page))
    self.assertEqual(page.count('name="poker_site"'), 2)
    # The pick alone says nothing: it waits for the button.
    self.assertEqual(page.count('data-waits'), 2)
    tap = {'name': 'poker_site', 'value': 'pokerstars', 'on': '1'}
    self.assertEqual(self.client.post('/profile/auto/', data=tap).status_code, 400)
    save(poker_site='pokerstars')
    self.assertEqual(self.poker_online_of(neo), ('', ''))
    save(poker_site='pokerstars', poker_username='TheOne')
    self.assertEqual(self.poker_online_of(neo), ('pokerstars', 'TheOne'))
    self.assertRegex(self.page('/profile/'), r'value="pokerstars" checked')
    # One or the other: the new one takes its place.
    save(poker_site='ggpoker', poker_username='Mr Anderson')
    self.assertEqual(self.poker_online_of(neo), ('ggpoker', 'Mr Anderson'))
    # Refused, and the one they had stays.
    response = save(poker_site='ggpoker', poker_username='neo@example.com')
    self.assertIn('Αυτό είναι email.', response.get_data(as_text=True))
    self.assertEqual(self.poker_online_of(neo), ('ggpoker', 'Mr Anderson'))
    save()  # a page from before this was here
    self.assertEqual(self.poker_online_of(neo), ('ggpoker', 'Mr Anderson'))
    # Emptied, it goes, and the Poker page doesn't start asking again.
    save(poker_site='ggpoker', poker_username='')
    self.assertEqual(self.poker_online_of(neo), ('none', ''))
    self.assertNotIn('Παίζεις online;', self.page('/clubs/poker/'))
    # Out of the club by a slip it waits for them. With the button it goes, even a
    # wrong one, whose box is closed by then.
    save(poker_site='pokerstars', poker_username='TheOne')
    self.tap_club('poker', on=False)
    self.assertEqual(self.poker_online_of(neo), ('pokerstars', 'TheOne'))
    self.assertIn('hidden', box(self.page('/profile/')))
    self.assertEqual(save(poker_site='ggpoker', poker_username='neo@example.com').status_code, 302)
    self.assertEqual(self.poker_online_of(neo), ('', ''))

  def test_the_poker_captains_name_online(self):
    # A captain is in without having the club among theirs.
    neo = self.member_of('neo', owns=['poker'])
    self.login(neo)
    data = {'name': 'Neo', 'nickname': 'Neo', 'username': 'neo', 'poker_site': 'pokerstars'}
    page = self.client.post('/profile/', data=dict(data, poker_username='neo@example.com'))
    self.assertRegex(page.get_data(as_text=True), r'id="poker-box"[^>]*data-box-at="in" *>')
    self.assertIn('Αυτό είναι email.', page.get_data(as_text=True))
    self.client.post('/profile/', data=dict(data, poker_username='TheOne'))
    self.assertEqual(self.poker_online_of(neo), ('pokerstars', 'TheOne'))

  def test_admin_sets_a_poker_name_online(self):
    self.member_of('trinity', 'poker', poker_site='pokerstars', poker_username='TheOne')
    self.login(self.admin)

    def save(site, username, club='poker'):
      response = self.client.post(
        '/admin/user/%d/update/' % self.bob.key.id(),
        data={
          'name': 'Bob',
          'nickname': 'Bob',
          'username': 'bob',
          'email': 'bob@example.com',
          'phone': '',
          'active': 'y',
          'clubs': [club],
          'poker_site': site,
          'poker_username': username,
        },
      )
      return response.get_data(as_text=True), self.poker_online_of(self.bob)

    page, saved = save('pokerstars', 'theone')
    self.assertIn('Another member already has this name there.', page)
    self.assertEqual(saved, ('', ''))
    self.assertIn('Not a name at a poker table.', save('ggpoker', 'bob@example.com')[0])
    self.assertEqual(save('ggpoker', 'TheOne')[1], ('ggpoker', 'TheOne'))
    self.assertEqual(save('pokerstars', 'Bob')[1], ('pokerstars', 'Bob'))
    # Out of the club, it goes.
    self.assertEqual(save('pokerstars', 'Bob', 'tennis')[1], ('', ''))

  # The door of every club (invites.py, control/club_join.py) --------------------
  def chess_door(self):
    """Its captain, whose phone is on, and somebody outside."""
    self.mock_webpush()
    self.trinity = self.member_of('trinity', owns=['chess'])
    self.neo = self.member_of('neo')
    self.subscribe(self.trinity)
    self.set_clock()

  def knock(self, user_db, key='chess', off=False):
    self.login(user_db)
    return self.client.post('/clubs/%s/join/' % key, data={'off': '1'} if off else {})

  def stand(self, user_db, key='chess'):
    """How they stand with a club, as their profile has it."""
    page = self.as_seen_by(user_db, '/profile/')
    chip = r'data-stand="(\w+)"[^>]*>\s*<input type="checkbox" name="clubs" value="%s"' % key
    return re.search(chip, page).group(1)

  def test_nobody_gets_into_a_club_by_themselves(self):
    import clubs

    self.chess_door()
    # It is a tap by a member, never a link.
    self.assertIn('/signin/?next=/clubs/chess/', self.page('/clubs/chess/'))
    self.assertEqual(self.client.get('/clubs/chess/join/').status_code, 405)
    self.assertIn('/signin/', self.client.post('/clubs/chess/join/').location)
    for key in clubs.KEYS:
      if key in clubs.BY_INVITATION:
        continue
      with self.subTest(key):
        self.assertEqual(self.stand(self.neo, key), 'out')
        url = self.knock(self.neo, key).location
        self.assertEqual(self.stored(self.neo).clubs, [])
        self.assertEqual(self.stand(self.neo, key), 'waits')
        if url != '/clubs/':  # it has a page of its own
          page = self.page(url)
          self.assertIn('Περιμένεις στην πόρτα', page)
          self.assertIn('name="off" value="1"', page)
    for key in ('agents', 'nope'):
      self.assertEqual(self.knock(self.neo, key).status_code, 404, key)
    self.app.config['WTF_CSRF_ENABLED'] = True
    self.addCleanup(self.app.config.update, WTF_CSRF_ENABLED=False)
    self.assertEqual(self.knock(self.bob).status_code, 400)

  def test_the_captain_opens_the_door(self):
    self.chess_door()
    self.assertIn('Ζήτα να μπεις', self.as_seen_by(self.neo, '/clubs/chess/'))
    self.knock(self.neo)
    # Who decides, and with no phone on, how to hear of it.
    page = self.page('/clubs/chess/')
    self.assertIn('Τώρα αποφασίζει η πρώτη σκακιέρα: Trinity.', page)
    self.assertIn('href="/profile/#push"', page)
    self.subscribe(self.neo)
    self.assertIn('Θα το μάθεις και στο κινητό.', self.page('/clubs/chess/'))
    self.assertEqual(self.later(minutes=1), [])
    self.assertEqual(self.later(minutes=1), [('trinity', 'Neo')])
    self.assertEqual(self.heard[0].body, 'Θέλει να μπει στο club Σκάκι. Εγκρίνεις;')
    self.assertTrue(self.heard[0].url.endswith('/clubs/chess/manage/#requests'))
    # In the captain's header, and on top of the page where they run the club.
    manage = '/clubs/chess/manage/'
    sign = r'href="%s#requests"[^>]*><img src="/p/img/clubs/chess.svg" alt=""><b>1</b></a>' % manage
    self.assertRegex(self.as_seen_by(self.trinity, '/rules/'), sign)
    page = self.page(manage)
    door, rest = page.split('id="requests"')[1].split('</section>', 1)
    for text in ('Neo', 'name="say" value="yes"', 'name="say" value="no"'):
      self.assertIn(text, door)
    self.assertNotIn('Neo', rest)
    # Nobody else's business.
    for user_db in (self.neo, self.alice):
      response = self.open_door(user_db, self.neo, 'yes', 'chess')
      self.assertEqual(response.status_code, 403, user_db.username)
      self.assertNotIn('#requests', self.page('/clubs/'), user_db.username)
    self.assertEqual(self.open_door(self.trinity, self.neo, 'maybe', 'chess').status_code, 400)
    self.assertEqual(self.open_door(self.trinity, self.neo, 'yes', 'nope').status_code, 404)
    self.assertEqual(self.stored(self.neo).clubs, [])
    response = self.open_door(self.trinity, self.neo, 'yes', 'chess')
    self.assertEqual(response.location, manage + '#requests')
    self.assertEqual(self.stored(self.neo).clubs, ['chess'])
    page = self.page(manage)
    self.assertIn('Neo είναι μέσα.', page)
    self.assertNotIn('id="requests"', page)
    self.assertEqual(self.later(), [('neo', 'Σκάκι')])
    self.assertEqual(self.heard[0].body, 'Η πόρτα άνοιξε. Είσαι μέσα.')
    self.assertTrue(self.heard[0].url.endswith('/clubs/chess/'))
    # A second word, late, from another page of theirs.
    self.open_door(self.trinity, self.neo, 'no', 'chess')
    self.assertIn('Κάποιος πρόλαβε.', self.page(manage))
    self.assertEqual(self.later(minutes=30), [])
    self.assertEqual(self.stand(self.neo), 'in')
    self.assertNotIn('action="/clubs/chess/join/"', self.page('/clubs/chess/'))

  def test_a_knock_by_a_slip_is_no_news(self):
    self.chess_door()
    self.knock(self.neo)
    self.knock(self.neo, off=True)
    self.assertEqual(self.stand(self.neo), 'out')
    self.assertEqual(self.later(minutes=30), [])
    self.knock(self.neo)
    self.knock(self.neo)  # the same one
    self.assertEqual(self.later(minutes=2), [('trinity', 'Neo')])
    # Away and back again: they are at the door, and it doesn't ring twice a day.
    self.knock(self.neo, off=True)
    self.assertNotIn('id="requests"', self.as_seen_by(self.trinity, '/clubs/chess/manage/'))
    self.knock(self.neo)
    self.assertEqual(self.later(minutes=30), [])
    self.assertIn('id="requests"', self.as_seen_by(self.trinity, '/clubs/chess/manage/'))
    # They stay there for as long as nobody answers.
    self.later(minutes=60 * 24 * 60)
    self.assertEqual(self.stand(self.neo), 'waits')

  def test_the_captains_no_can_be_undone_and_lasts_a_week(self):
    self.chess_door()
    manage = '/clubs/chess/manage/'
    self.knock(self.neo)
    self.later(minutes=2)
    self.open_door(self.trinity, self.neo, 'no', 'chess')
    # Ten minutes to change it, and until then only the captain knows.
    page = self.page(manage)
    self.assertIn('Θα το μάθει στις', page)
    self.assertIn('name="say" value="undo"', page)
    self.assertNotIn('#requests', self.page('/rules/'))
    self.assertEqual(self.stand(self.neo), 'waits')
    self.open_door(self.trinity, self.neo, 'undo', 'chess')
    self.assertIn('name="say" value="yes"', self.page(manage))
    self.assertEqual(self.later(minutes=11), [])
    self.open_door(self.trinity, self.neo, 'no', 'chess')
    self.assertEqual(self.later(minutes=11), [('neo', 'Σκάκι')])
    self.assertIn('Η πόρτα έμεινε κλειστή αυτή τη φορά.', self.heard[0].body)
    self.assertNotIn('id="requests"', self.as_seen_by(self.trinity, manage))
    self.open_door(self.trinity, self.neo, 'undo', 'chess')  # too late
    # They ask again when the week is over.
    self.assertEqual(self.stand(self.neo), 'shut')
    page = self.page('/clubs/chess/')
    self.assertIn('Μπορείς να ξαναζητήσεις στις', page)
    self.assertNotIn('action="/clubs/chess/join/"', page)
    self.knock(self.neo)
    self.knock(self.neo, off=True)
    self.assertEqual(self.tap_club('chess'), 'shut')
    self.assertEqual(self.later(minutes=30), [])
    self.later(minutes=7 * 24 * 60)
    self.assertEqual(self.stand(self.neo), 'out')
    self.knock(self.neo)
    self.assertEqual(self.later(minutes=2), [('trinity', 'Neo')])

  def test_the_captain_adds_whoever_is_at_the_door(self):
    self.chess_door()
    add = lambda user_db: self.client.post(
      '/clubs/chess/manage/', data={'action': 'add', 'user_id': user_db.key.id()}
    )
    # On a page that was open since before they knocked: it is the yes they wait for.
    self.knock(self.neo)
    self.login(self.trinity)
    add(self.neo)
    self.assertEqual(self.stored(self.neo).clubs, ['chess'])
    self.assertEqual(self.later(), [('neo', 'Σκάκι')])
    self.assertEqual(self.later(minutes=30), [])
    # After a no the captain is the one who can change it.
    self.knock(self.bob)
    self.open_door(self.trinity, self.bob, 'no', 'chess')
    self.later(minutes=11)
    self.assertIn('Bob', self.page('/clubs/chess/manage/'))
    add(self.bob)
    self.assertEqual(self.stored(self.bob).clubs, ['tennis', 'chess'])
    self.assertEqual(
      self.model.ClubInvites.get_by_id('chess').people.keys(), {str(self.neo.key.id())}
    )

  def test_a_door_without_a_captain(self):
    self.chess_door()
    self.carol.founder = True
    self.carol.put()
    self.subscribe(self.admin)
    # The admins hear, and they or a founder open it.
    self.knock(self.neo, 'warcraft3')
    self.assertIn('Τώρα αποφασίζουν οι ιδρυτές.', self.page('/clubs/warcraft3/'))
    self.assertEqual(self.later(minutes=2), [('admin', 'Neo is at the door')])
    self.assertEqual(self.heard[0].body, 'They want in the Warcraft III club. Approve or reject.')
    door = '/clubs/warcraft3/manage/#requests'
    self.assertTrue(self.heard[0].url.endswith(door))
    self.assertIn(door, self.as_seen_by(self.admin, '/rules/'))
    self.open_door(self.carol, self.neo, 'yes', 'warcraft3')
    self.assertEqual(self.stored(self.neo).clubs, ['warcraft3'])
    self.assertEqual(self.later(), [('neo', 'Warcraft III')])
    # The captain's phone is off: somebody has to hear.
    self.model.PushSubscription.of(self.trinity.key)[0].key.delete()
    self.knock(self.neo)
    self.assertIn(('admin', 'Neo is at the door'), self.later(minutes=2))

  def test_nobody_opens_a_door_for_themselves(self):
    self.chess_door()
    self.carol.founder = True
    self.carol.put()
    for user_db in (self.carol, self.admin):
      with self.subTest(user_db.username):
        # Whoever runs every club asks its captain too.
        self.knock(user_db)
        self.assertEqual(self.stand(user_db), 'waits')
        self.open_door(user_db, user_db, 'yes', 'chess')
        add = {'action': 'add', 'user_id': user_db.key.id()}
        self.assertEqual(self.client.post('/clubs/chess/manage/', data=add).status_code, 400)
        self.assertEqual(self.stand(user_db), 'waits')
        # They are not among the ones they can let in or add.
        page = self.page('/clubs/chess/manage/')
        self.assertNotIn('requests/%d/' % user_db.key.id(), page)
        self.assertNotIn('name="user_id" value="%d"' % user_db.key.id(), page)
        self.assertEqual(self.later(minutes=2), [('trinity', user_db.nickname)])
        # Without a captain there is nobody to ask.
        self.assertIn('Μπες στο club', self.page('/clubs/warcraft3/'))
        self.knock(user_db, 'warcraft3')
        self.assertEqual(self.stand(user_db, 'warcraft3'), 'in')
        self.assertEqual(self.later(minutes=2), [])
    self.open_door(self.carol, self.admin, 'yes', 'chess')
    self.assertEqual(self.stand(self.admin), 'in')

  def test_a_garmin_opens_marathon_and_cycling(self):
    self.chess_door()
    self.trinity.owns = ['chess', 'marathon', 'cycling']
    self.trinity.put()

    def connect(user_db, key, value):
      self.login(user_db)
      self.client.post('/clubs/%s/connect/' % key, data={'value': value})
      return self.stored(user_db)

    # Whoever has none asks like everybody else, and can still put one in.
    self.knock(self.neo, 'marathon')
    self.assertEqual(self.stand(self.neo, 'marathon'), 'waits')
    self.assertIn('action="/clubs/marathon/connect/"', self.page('/clubs/marathon/'))
    self.assertEqual(connect(self.neo, 'marathon', 'not an id').clubs, [])
    neo = connect(self.neo, 'marathon', 'MrAnderson')
    self.assertEqual((neo.clubs, neo.garmin), (['marathon'], 'MrAnderson'))
    self.assertIn('Είσαι μέσα στο club Μαραθώνιος.', self.page('/clubs/marathon/'))
    self.assertEqual(self.later(minutes=2), [('trinity', 'Νέο μέλος στο club Μαραθώνιος')])
    self.assertEqual(self.heard[0].body, 'Neo είναι μέσα.')
    self.assertTrue(self.heard[0].url.endswith('/clubs/marathon/manage/#m%d' % neo.key.id()))
    # From then on the other one is a tap, and the rest are as shut as before.
    self.assertEqual(self.tap_club('cycling'), 'in')
    self.assertEqual(self.tap_club('chess'), 'waits')
    self.assertEqual(self.stored(self.neo).clubs, ['marathon', 'cycling'])
    # It opens the door of the page they are on, or on their profile the ones they are at.
    self.assertEqual(connect(self.carol, 'cycling', 'carolrides').clubs, ['tennis', 'cycling'])
    self.knock(self.bob, 'marathon')
    form = {'name': 'Bob', 'nickname': 'Bob', 'username': 'bob', 'garmin': 'bobruns'}
    self.client.post('/profile/', data=form)
    bob = self.stored(self.bob)
    self.assertEqual((bob.clubs, bob.garmin), (['tennis', 'marathon'], 'bobruns'))
    # The captain's no is stronger.
    self.knock(self.alice, 'cycling')
    self.open_door(self.trinity, self.alice, 'no', 'cycling')
    self.assertEqual(connect(self.alice, 'cycling', 'alicerides').clubs, ['tennis'])
    self.later(minutes=11)
    self.assertEqual(self.tap_club('cycling'), 'shut')
    self.assertNotIn('action="/clubs/cycling/connect/"', self.page('/clubs/cycling/'))

  def test_the_door_of_tennis_is_the_ranking(self):
    self.chess_door()
    self.alice.owns = ['tennis']
    self.alice.put()
    self.neo.prospect = True
    self.neo.put()
    # On the ranking's page, for whoever is signed in and not on it.
    self.assertNotIn('home-door', self.page('/'))
    self.assertNotIn('home-door', self.as_seen_by(self.alice, '/'))
    self.assertIn('home-door', self.as_seen_by(self.neo, '/'))
    self.assertIn('Περιμένεις στην πόρτα', self.page(self.knock(self.neo, 'tennis').location))
    self.assertFalse(self.stored(self.neo).is_player)
    self.assertIn(('alice', 'Neo'), self.later(minutes=2))
    self.open_door(self.alice, self.neo, 'yes', 'tennis')
    neo = self.stored(self.neo)
    self.assertEqual((neo.is_player, neo.prospect, neo.clubs), (True, False, ['tennis']))
    self.assertEqual(self.later(), [('neo', 'Τένις')])
    self.assertNotIn('home-door', self.as_seen_by(self.neo, '/'))
    # The admins' button is a yes too.
    cypher = self.member_of('cypher')
    self.knock(cypher, 'tennis')
    self.login(self.admin)
    self.client.post('/admin/user/%d/player/' % cypher.key.id())
    self.assertTrue(self.stored(cypher).is_player)
    # In the captain's place, so the captain hears who came.
    self.assertEqual(self.later(), [('alice', 'Νέο μέλος στο club Τένις'), ('cypher', 'Τένις')])
    self.assertEqual(self.later(minutes=30), [])

  def test_whoever_runs_the_clubs_sees_how_many_are_at_each_door(self):
    self.chess_door()
    for user_db, key in ((self.neo, 'chess'), (self.bob, 'chess'), (self.bob, 'padel')):
      self.knock(user_db, key)
    counted = lambda key, count: (
      r'href="/clubs/%s/manage/#requests"><img [^>]*> [^<]* <b [^>]*>%d</b>' % (key, count)
    )
    page = self.as_seen_by(self.trinity, '/clubs/')
    self.assertRegex(page, counted('chess', 2))
    self.assertNotIn('padel/manage/', page)
    page = self.as_seen_by(self.admin, '/clubs/')
    self.assertRegex(page, counted('chess', 2))
    self.assertRegex(page, counted('padel', 1))
    self.assertIn('href="/clubs/poker/manage/"', page)
    page = self.page('/admin/')
    self.assertIn('2 at the door', page)
    self.assertIn('1 at the door', page)
    # In the admins' header, only the doors that nobody else opens.
    page = self.page('/rules/')
    self.assertIn('/clubs/padel/manage/#requests', page)
    self.assertNotIn('/clubs/chess/manage/#requests', page)
    self.assertNotIn('#requests', self.as_seen_by(self.alice, '/clubs/'))

  def test_a_tap_on_a_club_on_the_profile(self):
    self.chess_door()
    self.login(self.neo)
    for on, how in ((True, 'waits'), (True, 'waits'), (False, 'out'), (False, 'out')):
      self.assertEqual(self.tap_club('chess', on), how)
    for key, on in (('nope', True), ('nope', False), ('agents', True), ('', True)):
      self.assertIsNone(self.tap_club(key, on), key)
    # Out of a club, and then back to its door: it asks before that, unless a Garmin
    # brings them straight back.
    self.neo.clubs = ['chess', 'marathon']
    self.neo.garmin = 'MrAnderson'
    self.neo.put()
    page = self.page('/profile/')
    self.assertRegex(page, r'value="chess" checked[^>]*data-leave="Να βγεις από το club Σκάκι;')
    self.assertNotRegex(page, r'value="marathon"[^>]*data-leave')
    self.assertEqual(self.tap_club('chess', on=False), 'out')
    self.assertEqual(self.tap_club('chess'), 'waits')
    self.assertEqual(self.tap_club('marathon', on=False), 'out')
    self.assertEqual(self.tap_club('marathon'), 'in')
    self.assertEqual(self.stored(self.neo).clubs, ['marathon'])

  def test_the_tour_ends_at_the_doors(self):
    visitor = self.page('/tour/')
    self.assertNotRegex(visitor, r'<button[^>]*data-tour-club')
    self.member_of('trinity', 'agents')
    neo = self.member_of('neo', 'marathon', 'poker', owns=['poker'])
    self.knock(neo, 'chess')
    page = self.page('/tour/')
    tiles = dict(re.findall(r'data-tour-club="([\w-]+)" data-stand="(\w*)"', page))
    self.assertEqual(
      {key: tiles[key] for key in ('poker', 'chess', 'marathon', 'cycling', 'tennis')},
      {'poker': 'in', 'chess': 'waits', 'marathon': 'in', 'cycling': 'out', 'tennis': 'out'},
    )
    # The ones they can knock at or walk away from. The Agents call you.
    taps = re.findall(r'<button[^>]*data-tour-club="([\w-]+)"', page)
    self.assertIn('tennis', taps)
    self.assertFalse({'poker', 'marathon', 'agents'} & set(taps))
    self.assertNotIn('data-opens', page)
    # What a club asks for is one tap away, until they have answered.
    self.assertRegex(page, r'data-tour-needs="poker" data-tour-at="in" *>')
    self.assertRegex(page, r'data-tour-needs="chess" data-tour-at="in" hidden>')
    self.assertRegex(page, r'data-tour-needs="marathon cycling" data-tour-at="in waits" *>')
    neo.poker_site, neo.garmin = 'none', 'MrAnderson'
    neo.put()
    page = self.page('/tour/')
    self.assertNotIn('data-tour-needs="poker"', page)
    self.assertNotIn('data-tour-needs="marathon cycling"', page)
    self.assertRegex(page, r'data-tour-club="cycling" data-stand="out" data-opens')
    tile = lambda html: html.rsplit('/p/img/clubs/agents.svg', 1)[1].split('</small>')[0]
    self.assertIn('Με πρόσκληση', tile(page))
    self.join_agents(neo)
    self.assertIn('Μέσα', tile(self.page('/tour/')))

  def test_a_knock_goes_with_its_member(self):
    import invites

    self.chess_door()
    cypher, tank = self.member_of('cypher'), self.member_of('tank')
    for user_db in (self.neo, self.bob, cypher, tank):
      self.knock(user_db)
    self.knock(self.neo, 'padel')
    kept = lambda key: sorted(int(one) for one in self.model.ClubInvites.get_by_id(key).people)
    # An admin put them in: there is nothing left to answer, but for the other club.
    self.login(self.admin)
    self.save_member(self.neo, clubs=['chess'])
    self.assertEqual(self.stored(self.neo).clubs, ['chess'])
    self.assertEqual(kept('chess'), sorted(db.key.id() for db in (self.bob, cypher, tank)))
    self.assertEqual(kept('padel'), [self.neo.key.id()])
    # Gone, one way or the other.
    delete = __import__('api.v1.user', fromlist=['user']).delete_user_dbs
    delete([tank.key])
    cypher.active = False
    cypher.put()
    self.assertEqual(self.later(minutes=2), [('admin', 'Neo is at the door'), ('trinity', 'Bob')])
    page = self.as_seen_by(self.trinity, '/clubs/chess/manage/')
    self.assertEqual(re.findall(r'/requests/(\d+)/', page), [str(self.bob.key.id())] * 2)
    self.assertIsNone(invites.decide('chess', self.trinity, cypher.key.id(), True, self.now))

  def test_the_doors_read_in_every_language(self):
    import i18n
    import invites
    import push

    self.chess_door()
    self.alice.owns = ['tennis']
    self.alice.put()
    self.knock(self.bob)
    self.knock(self.bob, 'marathon')
    self.open_door(self.trinity, self.bob, 'no', 'chess')
    self.later(minutes=11)
    for user_db in (self.neo, self.carol):
      self.knock(user_db)
    self.knock(self.neo, 'tennis')
    self.open_door(self.trinity, self.carol, 'no', 'chess')
    pages = ['/clubs/chess/', '/clubs/marathon/', '/clubs/poker/', '/clubs/warcraft3/', '/profile/']
    pages += ['/tour/', '/']
    for lang in i18n.LANGUAGES[1:]:
      for user_db, paths in (
        (None, pages[:4]),
        (self.neo, pages),  # waits
        (self.bob, pages[:-1]),  # had a no
        (self.trinity, ['/clubs/chess/manage/', '/clubs/', '/rules/']),
      ):
        if user_db:
          self.login(user_db)
        self.client.get('/lang/%s/' % lang)
        for path in paths:
          page = self.page(path)
          for own in ('Ελληνικά', 'Ελλάδα', 'Κύπρος'):  # languages and countries keep theirs
            page = page.replace(own, '')
          greek = re.findall(r'[^<>"]*[α-ωά-ώ][^<>"]*', page)
          self.assertEqual(greek, [], '%s %s' % (lang, path))
      self.trinity.lang = lang
      with push.in_lang(self.trinity):
        for state in (invites.YES, invites.REFUSED, invites.IN):
          for mine in (True, False):
            said = ' '.join(invites.text('chess', state, self.neo, mine))
            self.assertNotRegex(said, '[α-ωά-ώ]', lang)
      with self.client.session_transaction() as session:
        session.clear()

  def test_push_keys_are_made_once(self):
    import push

    key = push.public_key()
    self.assertEqual(len(base64_decode(key)), 65)
    self.assertEqual(len(base64_decode(self.config.CONFIG_DB.push_private_key)), 32)
    self.assertEqual(push.public_key(), key)
    self.assertNotIn('push_private_key', self.model.Config.FIELDS)

  def test_push_switch_on_the_profile_is_for_everyone(self):
    self.login(self.alice)
    self.assertIn('id="push"', self.client.get('/profile/').get_data(as_text=True))
    dave = self.make_user('dave')
    dave.clubs = ['chess']
    dave.put()
    self.login(dave)
    self.assertIn('id="push"', self.client.get('/profile/').get_data(as_text=True))

  def test_push_bell_in_the_header_of_every_member(self):
    self.assertNotIn('push-bell', self.client.get('/').get_data(as_text=True))
    self.login(self.bob)
    page = self.client.get('/').get_data(as_text=True)
    key = re.search(r'id="push-bell"[^>]* data-key="([^"]+)"', page).group(1)
    self.assertEqual(key, self.config.CONFIG_DB.push_public_key)

  def test_push_on_sends_a_first_one_and_off_deletes_the_device(self):
    sent = self.mock_webpush()
    self.assertEqual(self.turn_on_push(self.bob).get_json(), {'on': True, 'devices': True})
    [(endpoint, payload, kwargs)] = sent
    self.assertEqual(endpoint, self.SUBSCRIPTION['endpoint'])
    self.assertIn('/profile/', payload['url'])
    self.assertEqual(kwargs['vapid_claims'], {'sub': self.config.CANONICAL_ROOT})
    self.assertIn('στοιχήματα', payload['body'])
    self.turn_on_push(self.bob, quiet=True)  # the profile page re-saving it
    self.assertEqual(len(sent), 1)
    self.assertEqual(self.model.PushSubscription.query().count(), 1)
    # Someone else can't turn off Bob's phone.
    self.login(self.alice)
    self.client.post('/app/push/', json={'on': False, 'endpoint': self.SUBSCRIPTION['endpoint']})
    self.assertEqual(self.model.PushSubscription.query().count(), 1)
    self.login(self.bob)
    self.assertEqual(
      self.client.post(
        '/app/push/', json={'on': False, 'endpoint': self.SUBSCRIPTION['endpoint']}
      ).get_json(),
      {'on': False, 'devices': False},
    )
    self.assertEqual(self.model.PushSubscription.query().count(), 0)
    self.assertEqual(
      self.client.post(
        '/app/push/', json={'on': True, 'subscription': {'endpoint': 'http://x'}}
      ).status_code,
      400,
    )

  def test_first_push_to_a_member_outside_tennis(self):
    sent = self.mock_webpush()
    self.turn_on_push(self.member_of('neo', 'agents'))
    self.assertEqual(sent[0][1]['body'], 'Θα μαθαίνεις εδώ τα νέα των club.')

  def test_bet_push(self):
    sent = self.mock_webpush()
    self.turn_on_push(self.bob)
    self.offer(self.alice, self.bob)
    [bet_db] = self.saved_bets()
    self.run_tasks()
    payload = sent[-1][1]
    self.assertIn('Alice', payload['title'])
    self.assertEqual(payload['url'], '/bets/%d/' % bet_db.key.id())

  def test_a_push_is_kept_as_long_as_it_is_news(self):
    from datetime import datetime, timedelta

    import push

    now = datetime(2026, 12, 23, 19, 30)
    for left, ttl in (
      (timedelta(minutes=30), 1800),
      (timedelta(days=3), push.TTL),
      (timedelta(minutes=-1), 0),
    ):
      self.assertEqual(push.ttl_until(now + left, now), ttl)

  def test_gone_device_is_deleted(self):
    import push

    push.subscribe(self.bob, self.SUBSCRIPTION)
    self.mock_webpush(status=410)
    self.offer(self.alice, self.bob)
    self.run_tasks()
    self.assertEqual(self.model.PushSubscription.query().count(), 0)

  def test_match_logged_push_in_english(self):
    sent = self.mock_webpush()
    self.turn_on_push(self.bob)
    bob = self.bob.key.get()
    bob.lang = 'en'
    bob.put()
    self.submit(self.alice, self.alice, self.bob, 2, 1)
    self.run_tasks()
    payload = sent[-1][1]
    self.assertEqual(payload['title'], 'Alice logged your match')
    self.assertTrue(payload['body'].startswith('Bob 1-2 Alice'))
    self.assertRegex(payload['url'], r'/match/\d+/$')

  def subscribe(self, *user_dbs):
    import push

    for i, user_db in enumerate(user_dbs):
      push.subscribe(
        user_db,
        {
          'endpoint': 'https://push.example.com/%s' % user_db.username,
          'keys': {'p256dh': 'BP256', 'auth': 'AUTH'},
        },
      )

  def pushes(self, sent, username):
    return [payload for endpoint, payload, _ in sent if endpoint.endswith('/' + username)]

  def test_every_club_match_goes_to_everyone_with_notifications_on(self):
    sent = self.mock_webpush()
    self.subscribe(self.alice, self.bob, self.carol)
    self.submit(self.alice, self.alice, self.bob, 2, 1)
    self.run_tasks()
    [carol] = self.pushes(sent, 'carol')
    self.assertEqual(carol['title'], 'Alice 2-1 Bob')
    [bob] = self.pushes(sent, 'bob')  # his own one, not the club one too
    self.assertIn('Alice', bob['title'])
    self.assertEqual(self.pushes(sent, 'alice'), [])  # she logged it

  def test_no_push_for_an_edited_or_deleted_match(self):
    sent = self.mock_webpush()
    self.subscribe(self.bob)
    self.submit(self.alice, self.alice, self.bob, 2, 1)
    [match_db] = self.model.Match.query().fetch()
    self.assertEqual(len(self.pushes(sent, 'bob')), 1)
    match_db = self.fresh(match_db)
    match_db.created -= timedelta(hours=1)
    match_db.put()
    self.submit(self.alice, self.alice, self.bob, 1, 2, match_id=match_db.key.id())
    self.submit(self.admin, self.alice, self.bob, 2, 0, match_id=match_db.key.id())
    self.login(self.alice)
    self.client.post('/%d/delete/' % match_db.key.id())
    self.run_tasks()
    self.assertEqual(len(sent), 1)

  def test_admin_logged_match_push_both_players(self):
    sent = self.mock_webpush()
    self.subscribe(self.alice, self.bob)
    self.submit(self.admin, self.alice, self.bob, 2, 1)
    self.run_tasks()
    self.assertEqual(len(self.pushes(sent, 'alice')), 1)
    self.assertEqual(len(self.pushes(sent, 'bob')), 1)

  def stored(self, user_db):
    return user_db.key.get(use_cache=False, use_memcache=False)

  def save_member(self, user_db, **data):
    """The admin's edit form, saved."""
    form = {'name': user_db.name, 'nickname': user_db.nickname, 'username': user_db.username}
    form.update({'active': 'y', 'clubs': ['tennis']}, **data)
    return self.client.post('/admin/user/%d/update/' % user_db.key.id(), data=form)

  def test_members_never_change_their_email(self):
    self.login(self.alice)
    page = self.client.get('/profile/').get_data(as_text=True)
    self.assertIn('alice@example.com', page)
    self.assertNotIn('name="email"', page)
    self.client.post(
      '/profile/',
      data={'nickname': 'Ali', 'name': 'Alice', 'email': 'new@example.com', 'username': 'alice'},
    )
    alice = self.stored(self.alice)
    self.assertEqual((alice.nickname, alice.email), ('Ali', 'alice@example.com'))
    self.assertTrue(alice.verified)
    for path in ('/verify/', '/user/verify/x/'):
      self.assertEqual(self.client.get(path).status_code, 404, path)

  def test_admin_sets_the_email_until_google_locks_it(self):
    self.not_signed_in(self.bob)
    self.login(self.admin)
    url = '/admin/user/%d/update/' % self.bob.key.id()
    self.assertIn('name="email"', self.client.get(url).get_data(as_text=True))
    # Taken by Alice; free ones are fine, and good for emails at once.
    page = self.save_member(self.bob, email='alice@example.com').get_data(as_text=True)
    self.assertIn('Another member already has this email.', page)
    self.bob.verified = False
    self.bob.put()
    self.save_member(self.bob, email='Bob.Two@example.com')
    bob = self.stored(self.bob)
    self.assertEqual((bob.email, bob.verified), ('bob.two@example.com', True))
    # Bob signs in with Google: locked, for the admin too.
    bob.auth_ids = ['google_7']
    bob.put()
    page = self.client.get(url).get_data(as_text=True)
    self.assertNotRegex(page, r'<input[^>]*name="email"')
    self.assertIn('Locked: they have signed in with Google.', page)
    self.assertEqual(self.save_member(bob, email='x@example.com', nickname='B').status_code, 302)
    bob = self.stored(bob)
    self.assertEqual((bob.nickname, bob.email, bob.verified), ('B', 'bob.two@example.com', True))

  def test_google_sign_in_and_emails_members_typed_themselves(self):
    import auth

    def sign_in(sub, email):
      with self.app.test_request_context('/'):
        user_db = auth.retrieve_user_from_google({'sub': sub, 'email': email, 'name': 'Zed'})
        auth.signin_user_db(user_db)
        return user_db

    # Added by the admin before, never signed in: the sign-in finds them.
    self.not_signed_in(self.alice, self.bob)
    self.bob.verified = False
    self.bob.put()
    self.assertEqual(sign_in('1', 'Bob@example.com').key, self.bob.key)
    self.assertTrue(self.stored(self.bob).verified)
    self.assertTrue(self.stored(self.bob).email_locked)
    # A locked email stays, whatever Google says later.
    sign_in('1', 'other@example.com')
    self.assertEqual(self.stored(self.bob).email, 'bob@example.com')
    # Carol typed someone else's address: its owner doesn't land on her account...
    self.carol.email = 'dora@example.com'
    self.carol.verified = False
    self.carol.auth_ids = ['google_2']
    self.carol.put()
    self.assertNotEqual(sign_in('3', 'dora@example.com').key, self.carol.key)
    # ...and hers becomes the one from Google.
    sign_in('2', 'carol@example.com')
    carol = self.stored(self.carol)
    self.assertEqual((carol.email, carol.verified), ('carol@example.com', True))
    # Turned off by the admin before ever signing in: stays off.
    self.alice.active = False
    self.alice.put()
    self.assertEqual(sign_in('4', 'alice@example.com').key, self.alice.key)
    self.assertFalse(self.stored(self.alice).active)

  def test_merge_keeps_the_clubs_and_the_captain(self):
    self.bob.owns, self.bob.clubs = ['poker'], ['poker', 'chess']
    self.bob.put()
    self.alice.clubs = ['tennis']
    self.alice.put()
    self.login(self.admin)
    data = {
      'user_keys': ','.join(u.key.urlsafe().decode() for u in (self.alice, self.bob)),
      'user_key': self.alice.key.urlsafe().decode(),
      'name': 'Alice',
      'username': 'alice',
      'email': 'alice@example.com',
    }
    self.assertEqual(self.client.post('/admin/user/merge/', data=data).status_code, 302)
    alice, bob = self.stored(self.alice), self.stored(self.bob)
    self.assertEqual((alice.owns, alice.clubs), (['poker'], ['tennis', 'poker', 'chess']))
    self.assertEqual(alice.name, 'Alice')
    self.assertEqual((bob.active, bob.owns, bob.clubs), (False, [], []))

  def test_merge_keeps_the_google_email(self):
    # The admin added Bob with one address, he signed in with another.
    self.not_signed_in(self.bob)
    self.carol.auth_ids = ['google_9']
    self.carol.put()
    self.login(self.admin)
    keys = [u.key.urlsafe().decode() for u in (self.bob, self.carol)]
    data = {'user_keys': ','.join(keys), 'user_key': keys[0]}
    page = self.client.get('/admin/user/merge/', query_string=data).get_data(as_text=True)
    self.assertIn('From their Google sign-in.', page)
    data.update(name='Bob', username='bob', email='x@example.com')
    self.assertEqual(self.client.post('/admin/user/merge/', data=data).status_code, 302)
    bob = self.stored(self.bob)
    self.assertEqual((bob.email, bob.auth_ids), ('carol@example.com', ['google_9']))
    self.assertTrue(bob.verified)
    # The one turned off no longer takes part in sign-ins.
    self.assertEqual([u.key for u in self.model.User.with_email('carol@example.com')], [bob.key])

  def test_founders_have_no_special_treatment_in_the_admin(self):
    self.alice.founder, self.alice.auth_ids, self.alice.phone = True, ['google_2'], ''
    self.alice.put()
    # Links in the emails they already got still open History.
    self.assertTrue(self.client.get('/start/').headers['Location'].endswith('/history/'))
    self.assertEqual(self.client.get('/history/?welcome=1').status_code, 200)
    self.login(self.admin)
    self.assertNotIn('Welcome the founders', self.client.get('/admin/').get_data(as_text=True))
    page = self.client.get('/admin/user/%d/update/' % self.alice.key.id()).get_data(as_text=True)
    self.assertNotIn('Founders have their own welcome', page)

  def test_phone_save_never_goes_off_site(self):
    self.login(self.alice)
    response = self.client.post(
      '/profile/phone/', data={'phone': '6912345678', 'next': '/history/'}
    )
    self.assertTrue(response.headers['Location'].endswith('/history/'))
    response = self.client.post(
      '/profile/phone/', data={'phone': '6912345678', 'next': '//evil.example/'}
    )
    self.assertFalse(response.headers['Location'].startswith('//'))

  def test_admins_have_no_emails_to_send_by_hand(self):
    self.login(self.admin)
    form = {'name': 'Eve', 'nickname': 'Eve', 'username': 'eve', 'email': 'eve@example.com'}
    form.update({'active': 'y', 'clubs': ['poker'], 'send_welcome': 'y'})
    self.assertEqual(self.client.post('/admin/user/create/', data=form).status_code, 302)
    self.run_tasks()
    page = self.client.get('/admin/user/%d/update/' % self.bob.key.id()).get_data(as_text=True)
    self.assertNotIn('Welcome email', page)
    self.assertNotIn('bi-send', page)

  def test_tennis_leads_the_club_lists(self):
    import clubs

    self.assertEqual([key for key, _, _ in clubs.CLUBS][:3], ['tennis', 'poker', 'chess'])
    self.alice.clubs = ['chess', 'poker', 'tennis']
    self.assertEqual([key for key, _, _ in self.alice.club_tags], ['tennis', 'poker', 'chess'])
    self.assertEqual(self.client.get('/manifest.json').get_json()['categories'], ['sports'])
    self.login(self.admin)
    self.assertEqual(self.client.get('/admin/announcement/').status_code, 404)

  def test_config_saved_with_the_old_settings_still_works(self):
    from google.appengine.ext import ndb

    # The live Config still holds the settings that are gone, with old values.
    config_db = self.model.Config.get_master_db()
    secret = config_db.flask_secret_key
    for name, value in (('k', 30), ('main_club', 'chess'), ('notify_on_new_user', False)):
      prop = ndb.GenericProperty(name)
      config_db._clone_properties()
      config_db._properties[name] = prop
      prop._set_value(config_db, value)
    config_db.put()
    ndb.get_context().clear_cache()
    self.config.load_config_db(self.model.Config.get_master_db())
    self.assertIn('<strong>32', self.client.get('/rules/').get_data(as_text=True))
    self.login(self.admin)
    response = self.client.post('/admin/auth/', data={'google_client_id': 'x'})
    self.assertEqual(response.status_code, 302)
    # Saving the page leaves the hidden secrets alone.
    config_db = self.model.Config.get_master_db()
    self.assertEqual(config_db.flask_secret_key, secret)

  def test_deploy_stamp(self):
    # New on every deploy, while the App Engine version stays the same all week.
    with tempfile.TemporaryDirectory() as folder:
      path = os.path.join(folder, 'deployed.txt')
      self.assertEqual(self.config.deploy_stamp(path), '')
      with open(path, 'w', encoding='ascii') as stamp_file:
        stamp_file.write('20261224t133300\n')
      self.assertEqual(self.config.deploy_stamp(path), '20261224t133300')

  def test_poures_logo_links_carry_the_version(self):
    version = self.config.CURRENT_VERSION_ID
    home = self.client.get('/').get_data(as_text=True)
    self.assertIn('href="/p/img/apple-touch-icon.png?%s"' % version, home)
    self.assertIn('src="/p/img/logo.svg?%s"' % version, home)
    self.assertIn('href="/favicon.ico?%s"' % version, home)
    self.assertTrue(
      all(version in icon['src'] for icon in self.client.get('/manifest.json').get_json()['icons'])
    )

  # Slam ------------------------------------------------------------------------
  def slam_players(self, count):
    """The first `count` of alice, bob, carol, dave... ranked in that order."""
    names = ['alice', 'bob', 'carol', 'dave', 'eve', 'frank', 'grace', 'heidi']
    user_dbs = []
    for rank, name in enumerate(names[:count], 1):
      user_db = getattr(self, name, None) or self.make_user(name)
      user_db.rank, user_db.elo = rank, 1600 - 10 * rank
      user_db.put()
      setattr(self, name, user_db)
      user_dbs.append(user_db)
    return user_dbs

  def make_slam(
    self,
    players=(),
    by=None,
    fee=0,
    prize='winner',
    demo=False,
    name='Poures Open',
    game='knockout',
  ):
    """A Slam made with the form by `by` (the admin), with `players` signed
    up. A knockout unless `game` says otherwise ('auto': the site picks)."""
    from datetime import datetime
    import slam_store

    self.login(by or self.admin)
    when = slam_store.to_local(datetime.utcnow() + timedelta(days=3)).strftime('%Y-%m-%dT%H:%M')
    data = {'name': name, 'fee': str(fee), 'prize': prize, 'draw_at': when, 'format': game}
    if demo:
      data['demo'] = 'y'
    response = self.client.post('/slam/new/', data=data)
    self.assertEqual(response.status_code, 302, response.get_data(as_text=True)[-3000:])
    slam_db = slam_store.demo() if demo else slam_store.running()
    for user_db in players:
      self.login(user_db)
      self.assertEqual(self.client.post('/slam/%s/join/' % slam_db.ref).status_code, 302)
    return slam_db.key.get(use_cache=False)

  def draw_time(self, slam_db, minutes_ago=1):
    """Moves the draw time into the past: the draw night has come."""
    from datetime import datetime

    slam_db = slam_db.key.get(use_cache=False)
    slam_db.draw_at = datetime.utcnow() - timedelta(minutes=minutes_ago)
    slam_db.put()
    return slam_db

  def seconds_pass(self, slam_db, seconds):
    """Time goes by on the draw night: every stamp of it moves back."""
    slam_db = slam_db.key.get(use_cache=False)
    for name in ('draw_at', 'draw_started', 'draw_step_at'):
      if getattr(slam_db, name):
        setattr(slam_db, name, getattr(slam_db, name) - timedelta(seconds=seconds))
    slam_db.put()
    return slam_db

  def draw_slam(self, slam_db, by=None):
    """The whole draw at once: `by` (the admin) draws every name but the
    last, which nobody draws. It comes by itself ten seconds later."""
    import slam_store
    import slams

    slam_db = self.draw_time(slam_db)
    for _ in range(200):
      slam_db = slam_store.advance(slam_db.key, press=(by or self.admin).key)
      if slam_db.status != 'draw' or slams.is_finale(slam_db.draw_revealed, len(slam_db.steps)):
        break
    if slam_db.status == 'draw':
      slam_db = slam_store.advance(self.seconds_pass(slam_db, slams.FINALE).key)
    self.assertEqual(slam_db.status, 'playing')
    return slam_db

  def playing_slam(self, count=4, **kwargs):
    user_dbs = self.slam_players(count)
    slam_db = self.draw_slam(self.make_slam(user_dbs, **kwargs))
    self.run_tasks()
    return slam_db, user_dbs

  def slam_slots(self, slam_db):
    """(fresh slam_db, {slot key: slot}) of a drawn Slam."""
    import slam_store
    import slams

    slam_db = slam_db.key.get(use_cache=False)
    return slam_db, dict(
      (slot['key'], slot) for slot in slams.all_slots(slam_store.bracket(slam_db))
    )

  def slam_pair(self, slam_db, key):
    """The two players due to meet in a slot, as user entities."""
    slam_db, slots = self.slam_slots(slam_db)
    return self.model.User.get_by_id(slots[key]['a']), self.model.User.get_by_id(slots[key]['b'])

  def flashes(self):
    with self.client.session_transaction() as session:
      return [message for _, message in session.pop('_flashes', [])]

  def test_slam_is_made_by_admins_and_the_tennis_captain(self):
    import slam_store

    self.assertEqual(self.client.get('/slam/new/').status_code, 302)  # sign in first
    self.login(self.alice)
    self.assertEqual(self.client.get('/slam/new/').status_code, 403)
    self.assertNotIn('/slam/new/', self.client.get('/slams/').get_data(as_text=True))
    self.assertNotIn(
      '/slams/"><span class="bi bi-fw bi-diagram-3"></span> Διαχείριση',
      self.client.get('/').get_data(as_text=True),
    )
    # Bob owns the Tennis club: he's the captain.
    self.bob.owns = ['tennis']
    self.bob.put()
    self.login(self.bob)
    page = self.client.get('/slam/new/').get_data(as_text=True)
    self.assertIn('name="draw_at"', page)
    self.assertNotIn('name="demo"', page)  # demos are the admins' alone
    self.assertIn('/slam/new/', self.client.get('/slams/').get_data(as_text=True))
    # So does a founder, who isn't called for it like he is.
    self.carol.founder = True
    self.carol.put()
    self.login(self.carol)
    self.assertIn('name="draw_at"', self.client.get('/slam/new/').get_data(as_text=True))
    called = [
      u.username for u in (self.alice, self.bob, self.carol, self.admin) if slam_store.is_called(u)
    ]
    self.assertEqual(called, [self.bob.username, self.admin.username])
    self.login(self.bob)
    slam_db = self.make_slam(by=self.bob, fee=20, prize='split')
    self.assertEqual(
      (slam_db.status, slam_db.fee, slam_db.prize, slam_db.demo), ('open', 20, 'split', False)
    )
    self.assertEqual(slam_db.user_key, self.bob.key)
    # One Slam at a time, for the admin too.
    self.login(self.admin)
    response = self.client.post(
      '/slam/new/',
      data={'name': 'Second', 'fee': '0', 'prize': 'winner', 'draw_at': '2099-01-01T21:00'},
    )
    self.assertEqual(response.status_code, 200)
    self.assertIn('Ένα Slam τη φορά', response.get_data(as_text=True))
    self.assertEqual(len(slam_store.real_slams()), 1)
    # The draw can't be in the past, and the fee is one of the five.
    slam_db.key.delete()
    for data in (
      {'draw_at': '2020-01-01T21:00', 'fee': '0'},
      {'draw_at': '2099-01-01T21:00', 'fee': '15'},
    ):
      response = self.client.post('/slam/new/', data=dict({'name': 'X', 'prize': 'winner'}, **data))
      self.assertEqual(response.status_code, 200)
    self.assertEqual(slam_store.real_slams(), [])

  def test_slam_edit_and_delete(self):
    import slam_store

    slam_db = self.make_slam(self.slam_players(3), fee=10)
    self.login(self.alice)
    self.assertEqual(self.client.get('/slam/%s/edit/' % slam_db.ref).status_code, 403)
    self.assertEqual(self.client.post('/slam/%s/delete/' % slam_db.ref).status_code, 403)
    self.login(self.admin)
    response = self.client.post(
      '/slam/%s/edit/' % slam_db.ref,
      data={
        'name': 'Poures Open 2027',
        'fee': '30',
        'prize': 'split',
        'draw_at': '2099-05-01T21:00',
      },
    )
    self.assertEqual(response.status_code, 302)
    slam_db = slam_db.key.get(use_cache=False)
    self.assertEqual((slam_db.name, slam_db.fee, slam_db.prize), ('Poures Open 2027', 30, 'split'))
    self.assertEqual(
      slam_store.to_local(slam_db.draw_at).strftime('%Y-%m-%d %H:%M'), '2099-05-01 21:00'
    )
    # Once drawn only the name changes, and only an admin can delete it.
    slam_db = self.draw_slam(slam_db)
    page = self.client.get('/slam/%s/edit/' % slam_db.ref).get_data(as_text=True)
    self.assertNotIn('name="draw_at"', page)
    self.client.post('/slam/%s/edit/' % slam_db.ref, data={'name': 'Renamed', 'fee': '0'})
    slam_db = slam_db.key.get(use_cache=False)
    self.assertEqual((slam_db.name, slam_db.fee), ('Renamed', 30))
    self.bob.owns = ['tennis']
    self.bob.put()
    self.login(self.bob)
    self.assertEqual(self.client.post('/slam/%s/delete/' % slam_db.ref).status_code, 403)
    self.login(self.admin)
    self.assertEqual(self.client.post('/slam/%s/delete/' % slam_db.ref).status_code, 302)
    self.assertEqual(slam_store.real_slams(), [])
    self.assertEqual(self.client.get('/slam/%s/' % slam_db.ref).status_code, 404)

  def test_admin_lists_the_slams_and_the_finals_together(self):
    import slam_store

    self.login(self.alice)
    self.assertEqual(self.client.get('/admin/slams/').status_code, 403)
    self.login(self.admin)
    self.assertIn('href="/admin/slams/"', self.client.get('/admin/').get_data(as_text=True))
    # The Finals have their row before they are set up, and open in their season.
    with self.on_day(date(2024, 10, 31)):
      page = self.client.get('/admin/slams/').get_data(as_text=True)
      self.assertIn('Can be set up from 1 Nov', page)
      self.assertNotIn('/slam/new/?finals=1', page)
    with self.on_day(date(2024, 12, 5)):
      page = self.client.get('/admin/slams/').get_data(as_text=True)
      self.assertIn('data-href="/slam/new/?finals=1"', page)
      self.assertIn('Not set up', page)

      players = self.slam_players(4)
      self.fix_race(2024, players)
      slam_db = self.make_slam(players, fee=10)
      finals_db = self.make_finals(confirm=players[:2])
      demo_db = self.make_slam(demo=True, name='Try')
      self.login(self.admin)
      page = self.client.get('/admin/slams/').get_data(as_text=True)
      self.assertNotIn('finals=1', page)
      self.assertNotIn('New Slam', page)  # one at a time
      self.assertIn('2 of 4', page)
      self.assertIn('Demo: Try', page)
      for db in (slam_db, finals_db, demo_db):
        self.assertIn('data-href="/slam/%s/edit/?admin=1"' % db.ref, page)
        self.assertIn('action="/slam/%s/delete/"' % db.ref, page)

      # Changed and deleted from there, the admin lands there again.
      path = '/slam/%s/edit/' % finals_db.ref
      self.assertIn('name="admin"', self.client.get(path + '?admin=1').get_data(as_text=True))
      self.assertNotIn('name="admin"', self.client.get(path).get_data(as_text=True))
      data = {'name': 'The Finals', 'fee': '20', 'prize': 'split', 'places': '4', 'admin': '1'}
      response = self.client.post(path, data=dict(data, draw_at='2099-12-05T21:00'))
      self.assertTrue(response.headers['Location'].endswith('/admin/slams/'))
      finals_db = finals_db.key.get(use_cache=False)
      self.assertEqual((finals_db.name, finals_db.fee), ('The Finals', 20))
      response = self.client.post('/slam/%s/delete/' % finals_db.ref, data={'admin': '1'})
      self.assertTrue(response.headers['Location'].endswith('/admin/slams/'))
      self.assertIsNone(slam_store.finals(2024))
      self.assertIn('Not set up', self.client.get('/admin/slams/').get_data(as_text=True))

  def test_slam_is_named_after_its_season(self):
    from unittest import mock
    import seasons
    import slam_store

    names = [seasons.slam_name(date(2027, month, 15)) for month in (1, 2, 3, 5, 6, 8, 9, 11, 12)]
    self.assertEqual(
      names,
      ['Pouralian Open 2027'] * 2
      + ['Poures Garros 2027'] * 2
      + ['Wimblemash 2027'] * 2
      + ['Us Open 2027'] * 2
      + ['Pouralian Open 2028'],
    )
    self.login(self.admin)
    page = self.client.get('/slam/new/').get_data(as_text=True)
    day = datetime.strptime(
      re.search(r'name="draw_at".*?value="([^"]+)"', page).group(1)[:10], '%Y-%m-%d'
    )
    self.assertIn('value="%s"' % seasons.slam_name(day), page)
    # Every month ahead has its name in the page, for when the draw moves;
    # a second Slam of the same season gets a number.
    names = json.loads(re.search(r"data-names='([^']+)'", page).group(1))
    self.assertEqual((len(names), names[day.strftime('%Y-%m')]), (25, seasons.slam_name(day)))
    with mock.patch.object(
      slam_store,
      'real_slams',
      return_value=[self.model.Slam(name=seasons.slam_name(day), draw_at=day)],
    ):
      page = self.client.get('/slam/new/').get_data(as_text=True)
    self.assertIn('value="%s #2"' % seasons.slam_name(day), page)

  def test_slam_opens_without_a_date_and_whoever_is_in_sets_it(self):
    import slam_store

    alice, bob, carol, dave = self.slam_players(4)
    self.login(self.admin)
    data = {'name': 'Poures Open', 'fee': '0', 'prize': 'winner', 'format': 'auto'}
    # No date only when it was asked for.
    self.assertEqual(self.client.post('/slam/new/', data=data).status_code, 200)
    self.assertIsNone(slam_store.running())
    response = self.client.post('/slam/new/', data=dict(data, later='1', draw_at=''))
    self.assertEqual(response.status_code, 302)
    self.run_tasks()
    slam_db = slam_store.running()
    self.assertIsNone(slam_db.draw_at)
    self.assertEqual((slam_store.is_open(slam_db), slam_store.due(slam_db)), (True, False))
    bodies = ' '.join(message.body for message in self.heard)
    self.assertIn('Η κλήρωση θα ανακοινωθεί', bodies)
    self.assertIn('Η ημερομηνία θα ανακοινωθεί', bodies)
    url = '/slam/%s/' % slam_db.ref
    # Everything that shows a Slam stands without a date.
    self.login(self.admin)
    for path in (url, url + 'edit/', '/slams/', '/', '/race/', '/slam/new/'):
      self.assertEqual(self.client.get(path).status_code, 200, path)
    state = self.client.get(url + 'state/').get_json()
    self.assertEqual((state['phase'], state['draw_at']), ('before', None))
    # Dave isn't in: he sees no date to set, and can't.
    when = slam_store.to_local(datetime.utcnow() + timedelta(days=9)).strftime('%Y-%m-%dT%H:%M')
    self.login(dave)
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('Θα ανακοινωθεί', page)
    self.assertNotIn('data-countdown', page)
    self.assertNotIn(url + 'date/', page)
    self.assertEqual(self.client.post(url + 'date/', data={'draw_at': when}).status_code, 403)
    # Carol is in: she can, for a time to come.
    self.login(carol)
    self.client.post(url + 'join/')
    self.assertIn(url + 'date/', self.client.get(url).get_data(as_text=True))
    for wrong in ('', 'soon', '2020-01-01T21:00', '0001-01-01T00:00'):
      self.assertEqual(self.client.post(url + 'date/', data={'draw_at': wrong}).status_code, 302)
      self.assertIsNone(slam_db.key.get(use_cache=False).draw_at)
    before = len(self.heard)
    self.client.post(url + 'date/', data={'draw_at': when})
    slam_db = slam_db.key.get(use_cache=False)
    self.assertEqual(slam_store.to_local(slam_db.draw_at).strftime('%Y-%m-%dT%H:%M'), when)
    self.run_tasks()
    # Everyone hears it but her, each with what is left for them to do.
    told = dict((message.to, message.body) for message in self.heard[before:])
    self.assertNotIn('carol', told)
    self.assertIn('Επιβεβαίωσε τη θέση σου ως τότε', told['alice'])
    self.assertIn('Προλαβαίνεις να δηλώσεις συμμετοχή ως τότε', told['dave'])
    # It has its countdown, and the date is set once: the next one is too late.
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('data-countdown', page)
    self.assertNotIn(url + 'date/', page)
    planned = slam_db.draw_at
    self.client.post(
      url + 'date/',
      data={'draw_at': slam_store.to_local(planned + timedelta(days=1)).strftime('%Y-%m-%dT%H:%M')},
    )
    self.assertEqual(slam_db.key.get(use_cache=False).draw_at, planned)

  def test_slam_without_a_date_can_start_now_or_get_one_in_the_form(self):
    import slam_store

    players = self.slam_players(4)
    slam_db = self.make_slam(players)
    self.run_tasks()
    url = '/slam/%s/' % slam_db.ref
    self.login(self.admin)
    data = {'name': 'Poures Open', 'fee': '0', 'prize': 'winner', 'format': 'auto'}
    when = slam_store.to_local(slam_db.draw_at).strftime('%Y-%m-%dT%H:%M')
    # The form takes the date away, and gives one: then the players hear it.
    self.client.post(url + 'edit/', data=dict(data, later='1', draw_at=when))
    self.assertIsNone(slam_db.key.get(use_cache=False).draw_at)
    self.run_tasks()
    before = len(self.heard)
    self.client.post(url + 'edit/', data=dict(data, later='', draw_at=when))
    self.assertTrue(slam_db.key.get(use_cache=False).draw_at)
    self.run_tasks()
    told = [m for m in self.heard[before:] if ': κλήρωση ' in m.title]
    self.assertEqual(len(told), 4)
    # With no date it can start right away too.
    self.client.post(url + 'edit/', data=dict(data, later='1', draw_at=when))
    self.client.post(url + 'start/')
    slam_db = slam_db.key.get(use_cache=False)
    self.assertFalse(slam_store.is_open(slam_db))
    self.assertEqual(self.client.get(url + 'state/').get_json()['phase'], 'waiting')

  def test_slam_countdown_is_in_words(self):
    slam_db = self.make_slam()
    for lang, words in (('el', ['μέρες', 'ώρες', 'λεπτά']), ('en', ['days', 'hours', 'minutes'])):
      self.client.set_cookie('lang', lang)
      page = self.client.get('/slam/%s/' % slam_db.ref).get_data(as_text=True)
      units = json.loads(re.search(r"data-units='([^']+)'", page).group(1))
      self.assertEqual([many for _, many in units][:3], words)

  def test_slam_signups_and_default_places(self):
    alice, bob, carol, dave = self.slam_players(4)
    slam_db = self.make_slam()
    self.run_tasks()
    # The top two of the ranking have a place by default and must confirm it;
    # everyone else hears that sign-ups are open.
    self.assertEqual(slam_db.invited, [alice.key.id(), bob.key.id()])
    subjects = dict((message.to, message.title) for message in self.heard)
    self.assertIn('έχεις θέση λόγω κατάταξης', subjects['alice'])
    self.assertIn('έχεις θέση λόγω κατάταξης', subjects['bob'])
    self.assertIn('Νέο Slam: Poures Open', subjects['carol'])
    self.assertIn('Νέο Slam: Poures Open', subjects['dave'])
    url = '/slam/%s/' % slam_db.ref
    self.login(alice)
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('Έχεις θέση λόγω κατάταξης', page)
    self.assertIn('περιμένουμε επιβεβαίωση', page)
    self.client.post(url + 'join/')
    self.assertIn('Είσαι μέσα', self.client.get(url).get_data(as_text=True))
    # Bob says no: his place passes to Carol, who is told.
    self.login(bob)
    self.client.post(url + 'leave/')
    self.run_tasks()
    slam_db = slam_db.key.get(use_cache=False)
    self.assertEqual((slam_db.signed, slam_db.declined), ([alice.key.id()], [bob.key.id()]))
    self.assertEqual(slam_db.invited, [alice.key.id(), bob.key.id(), carol.key.id()])
    self.assertIn('έχεις θέση λόγω κατάταξης', self.heard[-1].title)
    self.assertEqual(self.heard[-1].to, 'carol')
    # Anyone on the ranking signs up, and pulls out freely before the draw.
    self.login(dave)
    self.assertIn('Δηλώνω συμμετοχή', self.client.get(url).get_data(as_text=True))
    self.client.post(url + 'join/')
    self.client.post(url + 'join/')
    self.assertEqual(slam_db.key.get(use_cache=False).signed, [alice.key.id(), dave.key.id()])
    self.client.post(url + 'leave/')
    self.assertEqual(slam_db.key.get(use_cache=False).signed, [alice.key.id()])
    # Bob changed his mind: he's in like anyone else.
    self.login(bob)
    self.client.post(url + 'join/')
    self.assertIn(bob.key.id(), slam_db.key.get(use_cache=False).signed)
    # Not on the ranking: no Slam.
    eve = self.make_user('eve')
    eve.clubs = ['chess']
    eve.put()
    self.login(eve)
    self.client.post(url + 'join/')
    self.assertNotIn(eve.key.id(), slam_db.key.get(use_cache=False).signed)
    # Visitors see who is in, and are asked to sign in to play.
    self.client.get('/signout/')
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('Συνδέσου για να παίξεις', page)
    self.assertIn('/alice/', page)
    self.assertEqual(self.client.post(url + 'join/').status_code, 302)
    # Sign-ups close at the draw time.
    self.draw_time(slam_db)
    self.login(dave)
    self.client.post(url + 'join/')
    self.assertNotIn(dave.key.id(), slam_db.key.get(use_cache=False).signed)
    self.login(alice)
    self.client.post(url + 'leave/')
    self.assertIn(alice.key.id(), slam_db.key.get(use_cache=False).signed)

  def test_slam_withdraw_asks_why(self):
    user_dbs = self.slam_players(4)
    dave = user_dbs[3]
    slam_db = self.make_slam([dave])
    url = '/slam/%s/' % slam_db.ref
    self.login(dave)
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('data-ask="slam-why"', page)
    self.assertIn('Γιατί αποσύρεσαι;', page)
    self.assertNotIn('Αποσύρθηκαν', page)
    # Picking a reason is the confirmation, and everyone sees it.
    self.client.post(url + 'leave/', data={'reason': 'injured'})
    fresh = slam_db.key.get(use_cache=False)
    self.assertEqual((fresh.signed, fresh.left), ([], {str(dave.key.id()): 'injured'}))
    self.client.get('/signout/')
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('Αποσύρθηκαν', page)
    self.assertIn('Τραυματίας', page)
    # Back in: the reason is gone. A made-up one is never kept.
    self.login(dave)
    self.client.post(url + 'join/')
    self.assertEqual(slam_db.key.get(use_cache=False).left, {})
    self.client.post(url + 'leave/', data={'reason': 'nonsense'})
    fresh = slam_db.key.get(use_cache=False)
    self.assertEqual((fresh.signed, fresh.left), ([], {}))

  def test_slam_managers_do_what_players_could_do_themselves(self):
    alice, bob, carol = self.slam_players(3)
    slam_db = self.make_slam()
    url = '/slam/%s/' % slam_db.ref
    # A player can't sign someone else up.
    self.login(carol)
    self.assertEqual(
      self.client.post(url + 'join/', data={'user_id': bob.key.id()}).status_code, 403
    )
    # The captain confirms Alice's place, adds Carol, takes Carol out again.
    bob.owns = ['tennis']
    bob.put()
    self.login(bob)
    page = self.client.get(url).get_data(as_text=True)
    # A name for each player with no place: a tap puts them in, no list to
    # open and no second button.
    box = page.split('id="pick-in"')[1].split('</dialog>')[0]
    self.assertIn('name="user_id" value="%d" class="pick-player"' % carol.key.id(), box)
    self.assertNotIn('<select', box)
    self.client.post(url + 'join/', data={'user_id': alice.key.id()})
    self.client.post(url + 'join/', data={'user_id': carol.key.id()})
    self.assertEqual(slam_db.key.get(use_cache=False).signed, [alice.key.id(), carol.key.id()])
    self.client.post(url + 'leave/', data={'user_id': carol.key.id()})
    self.assertEqual(slam_db.key.get(use_cache=False).signed, [alice.key.id()])

  def test_slam_draw_night(self):
    import slam_store
    import slams

    alice, bob, carol, dave, eve = self.slam_players(5)
    slam_db = self.make_slam([alice, bob, carol, dave, eve])
    self.run_tasks()
    url = '/slam/%s/' % slam_db.ref
    self.login(carol)
    self.assertEqual(self.client.get(url + 'state/').get_json()['phase'], 'before')
    self.assertEqual(self.client.post(url + 'draw/').get_json()['status'], 'open')  # too early
    before = len(self.heard)
    slam_db = self.draw_time(slam_db)
    # The page says the draw is on (and tells everyone, once).
    self.assertEqual(self.client.get(url).status_code, 200)
    self.client.get(url)
    self.run_tasks()
    called = self.heard[before:]
    self.assertEqual(len(called), 6)  # the five and the admin, who plays tennis too
    self.assertEqual(
      len([m for m in called if 'το κουμπί της κλήρωσης είναι δικό σου' in m.title]), 1
    )
    # Carol is here, but the button is for the top seed when she shows up.
    state = self.client.get(url + 'state/').get_json()
    self.assertEqual(
      (state['phase'], state['holder'], state['mine'], state['count']), ('waiting', None, False, 5)
    )
    self.assertEqual(self.client.post(url + 'draw/').get_json()['status'], 'open')
    self.login(alice)
    state = self.client.get(url + 'state/').get_json()
    self.assertEqual(
      (state['holder'], state['holder_name'], state['mine'], state['viewers']),
      (alice.key.id(), 'Alice', True, 2),
    )
    self.assertNotIn('steps', state)
    # Her first press starts the show: the seeds take their lines.
    state = self.client.post(url + 'draw/').get_json()
    self.assertEqual(
      (state['phase'], state['revealed'], state['total'], state['by']), ('live', 1, 4, 'Alice')
    )
    self.assertEqual((state['auto'], state['locked']), (False, False))
    self.assertEqual(state['steps'], [[[0, alice.key.id()], [7, bob.key.id()]]])
    self.assertEqual(state['byes'], [1, 5, 6])
    self.assertEqual(
      sorted(state['players']), sorted(str(u.key.id()) for u in (alice, bob, carol, dave, eve))
    )
    # Names that aren't drawn yet stay on the server.
    drawn = slam_db.key.get(use_cache=False).draw
    hidden = [player for step in drawn['steps'][1:] for _, player in step]
    self.assertEqual(sorted(hidden), sorted(u.key.id() for u in (carol, dave, eve)))
    self.assertNotIn('lines', state)
    # Carol watches; she can't draw. A second tap on the same name does nothing.
    self.login(carol)
    state = self.client.post(url + 'draw/').get_json()
    self.assertEqual((state['revealed'], state['mine']), (1, False))
    self.login(alice)
    state = self.client.post(url + 'draw/', data={'revealed': 1}).get_json()
    self.assertEqual(state['revealed'], 2)
    state = self.client.post(url + 'draw/', data={'revealed': 1}).get_json()
    self.assertEqual((state['revealed'], state['locked']), (2, False))
    self.assertEqual(state['steps'][1], drawn['steps'][1])
    # She has the whole ten minutes for it: the site waits until the names
    # that are left need all the time that is left.
    slam_db = slam_db.key.get(use_cache=False)
    end = slam_db.draw_at + timedelta(seconds=slams.DRAW_WINDOW)
    self.assertEqual(state['next_at'], slam_store.fine_stamp(end - timedelta(seconds=slams.FINALE)))
    # The admin can step in. One name is left then, and nobody draws that:
    # the button is locked for everyone and the name comes by itself.
    self.login(self.admin)
    state = self.client.post(url + 'draw/', data={'revealed': 2}).get_json()
    self.assertEqual(
      (state['phase'], state['revealed'], state['locked'], state['mine']), ('live', 3, True, True)
    )
    locked = slam_db.key.get(use_cache=False)
    self.assertEqual(
      state['next_at'], slam_store.fine_stamp(locked.draw_step_at + timedelta(seconds=slams.FINALE))
    )
    state = self.client.post(url + 'draw/', data={'revealed': 3}).get_json()
    self.assertEqual((state['status'], state['revealed'], state['locked']), ('draw', 3, True))
    self.login(alice)
    state = self.client.post(url + 'draw/', data={'revealed': 3}).get_json()
    self.assertEqual((state['status'], state['revealed'], state['mine']), ('draw', 3, True))
    self.assertEqual(slam_db.key.get(use_cache=False).draw_step_at, locked.draw_step_at)
    # Ten seconds later the Slam is on.
    self.seconds_pass(slam_db, slams.FINALE)
    state = self.client.get(url + 'state/').get_json()
    self.assertEqual((state['status'], state['phase'], state['revealed']), ('playing', 'done', 4))
    self.assertEqual(state['steps'], drawn['steps'])
    slam_db = slam_db.key.get(use_cache=False)
    self.assertEqual(
      (slam_db.status, slam_db.draw_by, slam_db.entrants),
      ('playing', alice.key, [u.key.id() for u in (alice, bob, carol, dave, eve)]),
    )
    # Everyone hears who they play; the replay stays on the page.
    before = len(self.heard)
    self.run_tasks()
    drawn_mail = self.heard[before:]
    self.assertEqual(len(drawn_mail), 5)
    self.assertEqual(len([m for m in drawn_mail if 'παίζεις με' in m.title]), 4)
    self.assertEqual(len([m for m in drawn_mail if 'περνάς χωρίς αγώνα' in m.title]), 1)
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('id="slam-replay"', page)
    self.assertIn('data-replay-open', page)
    self.assertIn('bracket-3', page)
    # Pressing again changes nothing: the draw is locked.
    self.client.post(url + 'draw/')
    self.assertEqual(slam_db.key.get(use_cache=False).draw, slam_db.draw)

  def test_slam_draw_starts_and_ends_on_its_own(self):
    import slam_store
    import slams

    players = self.slam_players(6)
    slam_db = self.make_slam(players)
    url = '/slam/%s/' % slam_db.ref
    # Nine minutes in and nobody pressed: still waiting. The site starts the
    # show as late as it can: the seeds, three names eight seconds apart and
    # the last one ten seconds later must fit in the ten minutes.
    slam_db = self.draw_time(slam_db, 9)
    state = self.client.get(url + 'state/').get_json()
    self.assertEqual((state['phase'], state['count_from']), ('waiting', slams.COUNTDOWN))
    wait = slams.DRAW_WINDOW - 3 * slams.AUTO_GAP - slams.FINALE
    self.assertEqual(
      state['starts_at'], slam_store.fine_stamp(slam_db.draw_at + timedelta(seconds=wait))
    )
    self.assertEqual(slam_db.key.get(use_cache=False).status, 'open')
    # Half a minute later it has started alone, and the site draws the names.
    slam_db = self.seconds_pass(slam_db, 30)
    alone = slam_db.draw_at + timedelta(seconds=wait)
    end = slam_db.draw_at + timedelta(seconds=slams.DRAW_WINDOW)
    state = self.client.get(url + 'state/').get_json()
    self.assertEqual(
      (state['phase'], state['by'], state['auto'], state['revealed'], state['locked']),
      ('live', None, True, 1, False),
    )
    self.assertEqual(
      state['next_at'], slam_store.fine_stamp(alone + timedelta(seconds=slams.AUTO_GAP))
    )
    slam_db = slam_db.key.get(use_cache=False)
    self.assertEqual((slam_db.draw_started, slam_db.draw_step_at), (alone, alone))
    slam_db = slam_store.advance(slam_db.key, alone + timedelta(seconds=slams.AUTO_GAP))
    self.assertEqual(
      (slam_db.draw_revealed, slam_db.draw_step_at), (2, alone + timedelta(seconds=slams.AUTO_GAP))
    )
    # The last name waits its ten seconds like on any draw night.
    slam_db = slam_store.advance(slam_db.key, end - timedelta(seconds=1))
    self.assertEqual((slam_db.status, slam_db.draw_revealed), ('draw', 4))
    self.assertEqual(slam_db.draw_step_at, end - timedelta(seconds=slams.FINALE))
    # Ten minutes after the draw time it's all done, whatever happened.
    slam_db = slam_store.advance(slam_db.key, end)
    self.assertEqual(
      (slam_db.status, slam_db.draw_revealed, slam_db.draw_done), ('playing', 5, end)
    )
    self.assertEqual(self.client.get(url + 'state/').get_json()['phase'], 'done')

  def test_slam_draw_nobody_watched(self):
    import slams

    players = self.slam_players(4)
    slam_db = self.make_slam(players)
    self.run_tasks()
    # Nobody opened the page all night. Whoever looks first finds the draw
    # done, with the times it was due: it ended ten minutes after its time.
    slam_db = self.draw_time(slam_db, 25)
    self.login(players[2])
    state = self.client.get('/slam/%s/state/' % slam_db.ref).get_json()
    self.assertEqual((state['status'], state['phase'], state['revealed']), ('playing', 'done', 3))
    slam_db = slam_db.key.get(use_cache=False)
    self.assertEqual(slam_db.draw_done, slam_db.draw_at + timedelta(seconds=slams.DRAW_WINDOW))
    self.assertEqual(
      slam_db.draw_started, slam_db.draw_done - timedelta(seconds=slams.AUTO_GAP + slams.FINALE)
    )
    self.assertEqual(
      (slam_db.draw_by, sorted(slam_db.entrants)), (None, sorted(u.key.id() for u in players))
    )

  def test_slam_holder_draws_at_their_own_pace(self):
    import slam_store
    import slams

    players = self.slam_players(6)
    slam_db = self.draw_time(self.make_slam(players))
    end = slam_db.draw_at + timedelta(seconds=slams.DRAW_WINDOW)
    start = slam_db.draw_at + timedelta(seconds=20)
    slam_db = slam_store.advance(slam_db.key, start, press=players[0].key)
    self.assertEqual((slam_db.status, slam_db.draw_revealed, slam_db.draw_auto), ('draw', 1, False))
    # Five minutes without a tap: the site waits, the button is theirs.
    self.assertEqual(slam_store.advance(slam_db.key, start + timedelta(minutes=5)).draw_revealed, 1)
    # It steps in only when the time that is left is what the names that are
    # left need: two eight seconds apart and the last one ten seconds later.
    call = end - timedelta(seconds=2 * slams.AUTO_GAP + slams.FINALE)
    self.assertFalse(slam_store.due(slam_db, call - timedelta(seconds=1)))
    self.assertEqual(slam_store.advance(slam_db.key, call - timedelta(seconds=1)).draw_revealed, 1)
    self.assertTrue(slam_store.due(slam_db, call))
    slam_db = slam_store.advance(slam_db.key, call)
    self.assertEqual(
      (slam_db.draw_revealed, slam_db.draw_auto, slam_db.draw_step_at), (2, True, call)
    )
    # Their next tap takes the pace back: the site waits again.
    tap = call + timedelta(seconds=2)
    slam_db = slam_store.advance(slam_db.key, tap, press=players[0].key)
    self.assertEqual((slam_db.draw_revealed, slam_db.draw_auto), (3, False))
    self.assertEqual(
      slam_store.advance(slam_db.key, tap + timedelta(seconds=slams.AUTO_GAP + 1)).draw_revealed, 3
    )
    # The last call for the name before the last comes ten seconds before the end.
    slam_db = slam_store.advance(slam_db.key, end - timedelta(seconds=slams.FINALE))
    self.assertEqual((slam_db.draw_revealed, slam_db.draw_auto), (4, True))
    # One name left: a tap does nothing, it comes by itself and that's the end.
    slam_db = slam_store.advance(slam_db.key, end - timedelta(seconds=5), press=players[0].key)
    self.assertEqual((slam_db.status, slam_db.draw_revealed), ('draw', 4))
    slam_db = slam_store.advance(slam_db.key, end)
    self.assertEqual(
      (slam_db.status, slam_db.draw_revealed, slam_db.draw_done), ('playing', 5, end)
    )

  def test_slam_press_that_comes_late_draws_nothing_extra(self):
    import slam_store
    import slams

    players = self.slam_players(6)
    slam_db = self.draw_time(self.make_slam(players))
    end = slam_db.draw_at + timedelta(seconds=slams.DRAW_WINDOW)
    alone = slams.start_alone_at(slam_db.draw_at, 6)
    # A press that comes after the site was due to start: the site started
    # the show, at its moment.
    slam_db = slam_store.advance(slam_db.key, alone + timedelta(seconds=3), press=players[0].key)
    self.assertEqual(
      (slam_db.draw_started, slam_db.draw_by, slam_db.draw_auto, slam_db.draw_revealed),
      (alone, None, True, 1),
    )
    # A tap takes the pace: that name is theirs.
    tap = alone + timedelta(seconds=4)
    slam_db = slam_store.advance(slam_db.key, tap, press=players[0].key, seen=1)
    self.assertEqual(
      (slam_db.draw_revealed, slam_db.draw_auto, slam_db.draw_step_at), (2, False, tap)
    )
    # A second tap for the same name (two devices, a slow line) draws nothing.
    slam_db = slam_store.advance(
      slam_db.key, tap + timedelta(seconds=1), press=players[0].key, seen=1
    )
    self.assertEqual((slam_db.draw_revealed, slam_db.draw_step_at), (2, tap))
    # A tap that comes after the site's last call for that name: the site
    # drew it when it was due, and the tap draws no second one.
    call = slams.last_call(slam_db.draw_at, 2, 5)
    slam_db = slam_store.advance(
      slam_db.key, call + timedelta(seconds=1), press=players[0].key, seen=2
    )
    self.assertEqual(
      (slam_db.draw_revealed, slam_db.draw_auto, slam_db.draw_step_at), (3, True, call)
    )
    # Nobody comes back for a while: it ended on time all the same.
    slam_db = slam_store.advance(
      slam_db.key, end + timedelta(minutes=3), press=players[0].key, seen=3
    )
    self.assertEqual(
      (slam_db.status, slam_db.draw_revealed, slam_db.draw_done), ('playing', 5, end)
    )
    self.assertLess(slam_db.draw_started, slam_db.draw_done)

  def test_slam_of_three_draws_one_name(self):
    import slam_store
    import slams

    players = self.slam_players(3)
    slam_db = self.draw_time(self.make_slam(players))
    url = '/slam/%s/' % slam_db.ref
    # The two seeds take their places and one name is left: the first press
    # is the only one, the button locks right after it.
    self.login(players[0])
    self.client.get(url + 'state/')
    state = self.client.post(url + 'draw/').get_json()
    self.assertEqual(
      (state['phase'], state['revealed'], state['total'], state['locked']), ('live', 1, 2, True)
    )
    slam_db = slam_db.key.get(use_cache=False)
    self.assertEqual(
      state['next_at'],
      slam_store.fine_stamp(slam_db.draw_started + timedelta(seconds=slams.FINALE)),
    )
    self.seconds_pass(slam_db, slams.FINALE)
    self.assertEqual(self.client.get(url + 'state/').get_json()['phase'], 'done')

  def test_slam_needs_three_players_for_a_draw(self):
    import slam_store

    alice, bob = self.slam_players(2)
    slam_db = self.make_slam([alice, bob])
    self.run_tasks()
    before = len(self.heard)
    slam_db = self.draw_time(slam_db, 20)
    url = '/slam/%s/' % slam_db.ref
    self.login(alice)
    self.assertEqual(self.client.get(url + 'state/').get_json()['phase'], 'short')
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('Χρειάζονται τουλάχιστον 3 παίχτες', page)
    self.assertEqual(slam_db.key.get(use_cache=False).status, 'open')
    # Whoever runs the Slams is told, once, to set a new time.
    self.client.get(url)
    self.run_tasks()
    [message] = self.heard[before:]
    self.assertEqual(message.to, 'admin')
    self.assertIn('δεν έγινε η κλήρωση', message.title)
    # A new time opens the sign-ups again.
    self.login(self.admin)
    self.client.post(
      url + 'edit/',
      data={'name': 'Poures Open', 'fee': '0', 'prize': 'winner', 'draw_at': '2099-05-01T21:00'},
    )
    slam_db = slam_db.key.get(use_cache=False)
    self.assertTrue(slam_store.is_open(slam_db))
    self.assertEqual((slam_db.reminded, slam_db.called), (None, None))

  def test_slam_draw_starts_now_for_whoever_runs_it(self):
    import slam_store
    import slams

    alice, bob, carol, dave, eve = self.slam_players(5)
    slam_db = self.make_slam([alice, carol])
    self.run_tasks()
    url = '/slam/%s/' % slam_db.ref
    planned = slam_db.draw_at
    # A player has no such button, and can't press it either.
    self.login(alice)
    self.assertNotIn('slam-start', self.client.get(url).get_data(as_text=True))
    self.assertEqual(self.client.post(url + 'start/').status_code, 403)
    self.assertEqual(self.client.get(url + 'start/').status_code, 405)
    # Two aren't a draw: the button waits for a third.
    self.login(self.admin)
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('slam-start', page)
    self.assertNotIn(url + 'start/', page)
    self.assertEqual(self.client.post(url + 'start/').status_code, 302)
    self.assertIn('Χρειάζονται τουλάχιστον 3 παίχτες', self.flashes()[-1])
    self.assertEqual(slam_db.key.get(use_cache=False).draw_at, planned)
    # Dave signs up. Carol is the captain: she is asked first, and told that
    # Bob, who never confirmed his place, would be left out.
    self.login(dave)
    self.client.post(url + 'join/')
    carol.owns = ['tennis']
    carol.put()
    self.login(carol)
    tool = self.client.get(url).get_data(as_text=True).split('slam-start')[1].split('</div>')[0]
    self.assertIn(url + 'start/', tool)
    self.assertIn('btn-confirm', tool)
    self.assertEqual(
      tool.count('Μένουν εκτός όσοι δεν επιβεβαίωσαν τη θέση τους: Bob.'), 2
    )  # asked, and said
    # She starts the draw days before its time: it's draw time from now on.
    self.flashes()
    before = len(self.heard)
    self.assertEqual(self.client.post(url + 'start/').status_code, 302)
    self.assertIn('Ήρθε η ώρα της κλήρωσης', self.flashes()[-1])
    slam_db = slam_db.key.get(use_cache=False)
    self.assertLess(slam_db.draw_at, planned - timedelta(days=2))
    self.assertEqual((slam_db.status, slam_store.is_open(slam_db)), ('open', False))
    # Everyone is called, once, as at the set time. No reminder comes first.
    self.run_tasks()
    page = self.client.get(url).get_data(as_text=True)
    self.assertNotIn('slam-start', page)
    self.run_tasks()
    called = self.heard[before:]
    self.assertEqual(len(called), 6)  # the five and the admin, who plays tennis too
    self.assertEqual(
      len([m for m in called if 'το κουμπί της κλήρωσης είναι δικό σου' in m.title]), 1
    )
    self.assertEqual(len([m for m in called if 'η κλήρωση ξεκινά' in m.title]), 5)
    # Sign-ups are closed, and the ten minutes of the draw run from now: with
    # nobody at the button the site starts it ten seconds before they end.
    self.login(eve)
    self.client.post(url + 'join/')
    self.assertEqual(
      slam_db.key.get(use_cache=False).signed, [alice.key.id(), carol.key.id(), dave.key.id()]
    )
    state = self.client.get(url + 'state/').get_json()
    self.assertEqual((state['phase'], state['count'], state['mine']), ('waiting', 3, False))
    self.assertEqual(state['draw_at'], slam_store.stamp(slam_db.draw_at))
    self.assertEqual(
      state['starts_at'], slam_store.fine_stamp(slams.start_alone_at(slam_db.draw_at, 3))
    )
    self.assertEqual(
      slams.start_alone_at(slam_db.draw_at, 3),
      slam_db.draw_at + timedelta(seconds=slams.DRAW_WINDOW - slams.FINALE),
    )
    # Pressing it again moves nothing.
    self.login(self.admin)
    self.flashes()
    self.client.post(url + 'start/')
    self.assertIn('έχει ήδη έρθει', self.flashes()[-1])
    self.assertEqual(slam_db.key.get(use_cache=False).draw_at, slam_db.draw_at)
    # Saving the form as it stands (it speaks in minutes) doesn't move it either.
    response = self.client.post(
      url + 'edit/',
      data={
        'name': 'Poures Open',
        'fee': '10',
        'prize': 'winner',
        'format': 'knockout',
        'draw_at': slam_store.to_local(slam_db.draw_at).strftime('%Y-%m-%dT%H:%M'),
      },
    )
    self.assertEqual(response.status_code, 302)
    fresh_db = slam_db.key.get(use_cache=False)
    self.assertEqual((fresh_db.fee, fresh_db.draw_at), (10, slam_db.draw_at))
    self.assertIsNotNone(fresh_db.called)
    # The top seed holds the button, as on any draw night. Bob isn't in it.
    self.login(alice)
    state = self.client.post(url + 'draw/').get_json()
    self.assertEqual((state['phase'], state['by']), ('live', 'Alice'))
    self.assertEqual(
      slam_db.key.get(use_cache=False).entrants, [alice.key.id(), carol.key.id(), dave.key.id()]
    )
    self.assertEqual(self.client.post(url + 'start/').status_code, 403)

  def test_slam_demo_draw_starts_now_and_tells_nobody(self):
    alice, bob, carol, dave = self.slam_players(4)
    demo_db = self.make_slam([alice, bob, carol, dave], demo=True, name='Demo Open')
    self.run_tasks()
    told = len(self.heard)
    url = '/slam/demo-%s/' % demo_db.token
    planned = demo_db.draw_at
    # A demo is the admins' alone: the captain has no button there.
    bob.owns = ['tennis']
    bob.put()
    self.login(bob)
    self.assertNotIn('slam-start', self.client.get(url).get_data(as_text=True))
    self.assertEqual(self.client.post(url + 'start/').status_code, 403)
    # The admin isn't asked twice: a demo tells nobody anything.
    self.login(self.admin)
    tool = self.client.get(url).get_data(as_text=True).split('slam-start')[1].split('</div>')[0]
    self.assertIn(url + 'start/', tool)
    self.assertNotIn('btn-confirm', tool)
    self.assertEqual(self.client.post(url + 'start/').status_code, 302)
    self.assertLess(demo_db.key.get(use_cache=False).draw_at, planned - timedelta(days=2))
    # The draw room is open for whoever has the link, and the admin can draw.
    self.login(dave)
    self.assertEqual(self.client.get(url + 'state/').get_json()['phase'], 'waiting')
    self.login(self.admin)
    state = self.client.get(url + 'state/').get_json()
    self.assertEqual((state['phase'], state['mine'], state['count']), ('waiting', True, 4))
    self.assertEqual(self.client.post(url + 'draw/').get_json()['phase'], 'live')
    self.run_tasks()
    self.assertEqual(len(self.heard), told)

  def test_slam_reminder_goes_out_once(self):
    import slam_store

    alice, bob, carol = self.slam_players(3)
    slam_db = self.make_slam([alice])
    self.run_tasks()
    before = len(self.heard)
    from datetime import datetime

    slam_db = slam_db.key.get(use_cache=False)
    slam_db.draw_at = datetime.utcnow() + timedelta(minutes=30)
    slam_db.put()
    slam_store.clock(slam_db)
    slam_store.clock(slam_db.key.get(use_cache=False))
    self.run_tasks()
    reminders = dict((m.to, m.body) for m in self.heard[before:])
    self.assertEqual(
      sorted(reminders),
      ['admin', 'alice', 'bob', 'carol'],
    )
    self.assertIn('ζωντανά στη σελίδα του Slam', reminders['alice'])
    self.assertIn('Επιβεβαίωσε τη θέση σου', reminders['bob'])  # default place, not confirmed
    self.assertIn('Προλαβαίνεις να δηλώσεις συμμετοχή', reminders['carol'])

  def test_slam_matches_count_by_themselves(self):
    slam_db, players = self.playing_slam(4)
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual(
      [slots[key]['state'] for key in ('0-0', '0-1', '1-0')], ['pending', 'pending', 'waiting']
    )
    a, b = self.slam_pair(slam_db, '0-0')
    c, d = self.slam_pair(slam_db, '0-1')
    elos = self.elos()
    # The form says it counts for the Slam; 1-1 leaves the match in the middle.
    self.login(a)
    page = self.client.get('/submit/?vs=%d' % b.key.id()).get_data(as_text=True)
    self.assertIn('data-log-slam', page)
    self.assertIn(b.key.urlsafe().decode(), page.split('SLAM_PAIRS')[1][:600])
    self.submit(a, a, b, 1, 1)
    self.assertIn('Μετράει για το Poures Open: Semi-final. Έμεινε στη μέση', self.flashes()[-1])
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual(
      (slots['0-0']['state'], slots['0-0']['sets_a'], slots['0-0']['sets_b']), ('suspended', 1, 1)
    )
    # Their next match carries it on: the sets add up.
    self.submit(b, b, a, 1, 0)
    self.assertIn('%s προκρίνεται' % b.nickname, self.flashes()[-1])
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual((slots['0-0']['state'], slots['0-0']['winner']), ('done', b.key.id()))
    self.assertEqual(len(slam_db.links['0-0']), 2)
    self.assertEqual(slots['1-0']['state'], 'waiting')
    # It's a normal match for everything else: Elo moved as always.
    self.assertNotEqual(self.elos(), elos)
    # A third match of the two is a friendly: the Slam match is over.
    self.submit(a, a, b, 2, 0)
    self.assertEqual(len(self.flashes()), 1)
    self.assertEqual(self.slam_slots(slam_db)[1]['0-0']['winner'], b.key.id())
    # Two who aren't due to meet: nothing to do with the Slam.
    self.submit(a, a, c, 2, 0)
    self.assertEqual(len(self.flashes()), 1)
    # The tick off the box makes it a friendly.
    self.login(c)
    response = self.client.post(
      '/submit/',
      data={
        'date': date.today().isoformat(),
        'player1_key': c.key.urlsafe(),
        'player2_key': d.key.urlsafe(),
        'surface': 'hard',
        'player1_sets': 2,
        'player2_sets': 0,
        'comments': '',
        'slam_box': '1',
      },
    )
    self.assertEqual(response.status_code, 302)
    self.run_tasks()
    self.assertEqual(len(self.flashes()), 1)
    self.assertEqual(self.slam_slots(slam_db)[1]['0-1']['state'], 'pending')
    # With the tick on it counts, and the final is set.
    response = self.client.post(
      '/submit/',
      data={
        'date': date.today().isoformat(),
        'player1_key': c.key.urlsafe(),
        'player2_key': d.key.urlsafe(),
        'surface': 'hard',
        'player1_sets': 0,
        'player2_sets': 2,
        'comments': '',
        'slam_box': '1',
        'slam': '1',
      },
    )
    self.run_tasks()
    self.assertIn('%s προκρίνεται' % d.nickname, self.flashes()[-1])
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual(
      (slots['1-0']['state'], {slots['1-0']['a'], slots['1-0']['b']}),
      ('pending', {b.key.id(), d.key.id()}),
    )
    # The label with the Slam and the round is on the match, linked to the Slam.
    semi_id = slam_db.links['0-1'][0]
    home = self.client.get('/').get_data(as_text=True)
    self.assertEqual(home.count('class="slam-label"'), 3)
    page = self.client.get('/match/%d/' % semi_id).get_data(as_text=True)
    self.assertIn('class="slam-label" href="/slam/%s/"' % slam_db.ref, page)
    self.assertIn('Semi-final', page)
    friendly_id = [
      m.key.id() for m in self.model.Match.query() if m.key.id() not in slam_store_ids(slam_db)
    ][0]
    self.assertNotIn(
      'slam-label',
      self.client.get('/match/%d/' % friendly_id).get_data(as_text=True).split('mp-rivalry')[0],
    )

  def test_slam_follows_edits_and_deletes(self):
    slam_db, players = self.playing_slam(4)
    a, b = self.slam_pair(slam_db, '0-0')
    c, d = self.slam_pair(slam_db, '0-1')
    self.submit(a, a, b, 2, 0)
    self.submit(c, c, d, 2, 1)
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual({slots['1-0']['a'], slots['1-0']['b']}, {a.key.id(), c.key.id()})
    match_id = slam_db.links['0-0'][0]
    # Fixing the score the other way: the other player goes through.
    self.login(a)
    page = self.client.get('/%d/update/' % match_id).get_data(as_text=True)
    self.assertIn('name="slam" value="1" checked', page)
    self.client.post(
      '/%d/update/' % match_id,
      data={
        'date': date.today().isoformat(),
        'player1_key': a.key.urlsafe(),
        'player2_key': b.key.urlsafe(),
        'surface': 'hard',
        'player1_sets': 0,
        'player2_sets': 2,
        'comments': '',
        'slam_box': '1',
        'slam': '1',
      },
    )
    self.run_tasks()
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual(slots['0-0']['winner'], b.key.id())
    self.assertEqual({slots['1-0']['a'], slots['1-0']['b']}, {b.key.id(), c.key.id()})
    # An admin edit that says nothing about the Slam keeps it counting.
    self.login(self.admin)
    self.client.post(
      '/%d/update/' % match_id,
      data={
        'date': date.today().isoformat(),
        'player1_key': a.key.urlsafe(),
        'player2_key': b.key.urlsafe(),
        'surface': 'clay',
        'player1_sets': 1,
        'player2_sets': 2,
        'comments': '',
      },
    )
    self.run_tasks()
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual(
      (slots['0-0']['sets_a'] + slots['0-0']['sets_b'], slots['0-0']['winner']), (3, b.key.id())
    )
    # Moved before the draw day: it can't be the Slam match.
    self.client.post(
      '/%d/update/' % match_id,
      data={
        'date': (date.today() - timedelta(days=3)).isoformat(),
        'player1_key': a.key.urlsafe(),
        'player2_key': b.key.urlsafe(),
        'surface': 'clay',
        'player1_sets': 1,
        'player2_sets': 2,
        'comments': '',
      },
    )
    self.run_tasks()
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual((slots['0-0']['state'], slots['1-0']['state']), ('pending', 'waiting'))
    # Deleting the other semi-final opens it again too.
    self.login(c)
    self.assertEqual(self.client.post('/%d/delete/' % slam_db.links['0-1'][0]).status_code, 302)
    self.run_tasks()
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual(slots['0-1']['state'], 'pending')
    self.assertEqual(slam_db.links, {})

  def test_slam_manager_picks_the_slam_match(self):
    slam_db, players = self.playing_slam(4)
    a, b = self.slam_pair(slam_db, '0-0')
    url = '/slam/%s/' % slam_db.ref
    # Logged as a friendly by mistake.
    self.login(a)
    self.client.post(
      '/submit/',
      data={
        'date': date.today().isoformat(),
        'player1_key': a.key.urlsafe(),
        'player2_key': b.key.urlsafe(),
        'surface': 'hard',
        'player1_sets': 2,
        'player2_sets': 0,
        'comments': '',
        'slam_box': '1',
      },
    )
    self.run_tasks()
    [match_db] = self.model.Match.query().fetch()
    self.assertEqual(
      self.client.post(
        url + 'link/', data={'match_id': match_db.key.id(), 'slot': '0-0'}
      ).status_code,
      403,
    )
    self.login(self.admin)
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('Μετράει για το Slam', page)
    self.client.post(url + 'link/', data={'match_id': match_db.key.id(), 'slot': '0-0'})
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual((slots['0-0']['state'], slots['0-0']['winner']), ('done', a.key.id()))
    self.client.post(url + 'link/', data={'match_id': match_db.key.id(), 'unlink': '1'})
    self.assertEqual(self.slam_slots(slam_db)[1]['0-0']['state'], 'pending')

  def test_slam_dropout_gives_a_walkover(self):
    slam_db, players = self.playing_slam(4)
    a, b = self.slam_pair(slam_db, '0-0')
    c, d = self.slam_pair(slam_db, '0-1')
    url = '/slam/%s/' % slam_db.ref
    elos = self.elos()
    self.login(a)
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('Δεν μπορείς να συνεχίσεις;', page)
    # A reason is a must, one of the club's own.
    self.client.post(url + 'dropout/', data={'reason': 'bored'})
    self.assertEqual(slam_db.key.get(use_cache=False).dropouts, None)
    before = len(self.heard)
    self.client.post(url + 'dropout/', data={'reason': 'chicken'})
    self.run_tasks()
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual((slots['0-0']['state'], slots['0-0']['winner']), ('walkover', b.key.id()))
    self.assertEqual(slam_db.dropouts[str(a.key.id())]['reason'], 'chicken')
    # No match was logged, so no Elo moved; the opponent is told.
    self.assertEqual(self.model.Match.query().count(), 0)
    self.assertEqual(self.elos(), elos)
    [message] = self.heard[before:]
    self.assertEqual(message.to, b.username)
    self.assertIn('%s αποσύρθηκε' % a.nickname, message.title)
    # The whole club sees it on the bracket.
    self.client.get('/signout/')
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('Κότα', page)
    self.assertIn('Αποσύρθηκαν', page)
    # Out is out: no second drop-out, and no button any more.
    self.login(a)
    self.assertNotIn('Δεν μπορείς να συνεχίσεις;', self.client.get(url).get_data(as_text=True))
    self.client.post(url + 'dropout/', data={'reason': 'work'})
    self.assertEqual(
      slam_db.key.get(use_cache=False).dropouts[str(a.key.id())]['reason'], 'chicken'
    )
    # A player can't drop someone else; the admin can, and can take it back.
    self.login(c)
    self.assertEqual(
      self.client.post(
        url + 'dropout/', data={'reason': 'work', 'user_id': d.key.id()}
      ).status_code,
      403,
    )
    self.login(self.admin)
    self.client.post(url + 'dropout/', data={'reason': 'away', 'user_id': d.key.id()})
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual((slots['0-1']['winner'], slots['1-0']['state']), (c.key.id(), 'pending'))
    self.client.post(url + 'dropout/undo/', data={'user_id': d.key.id()})
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual((slots['0-1']['state'], slots['1-0']['state']), ('pending', 'waiting'))
    self.assertEqual(list(slam_db.dropouts), [str(a.key.id())])

  def play_slam_out(self, slam_db):
    """Every open match goes 2-0 to the better seed, until there's a champion."""
    import slams

    for _ in range(20):
      slam_db, slots = self.slam_slots(slam_db)
      open_slots = [slot for slot in slots.values() if slot['state'] in slams.OPEN_STATES]
      if not open_slots:
        break
      for slot in open_slots:
        first, second = sorted((slot['a'], slot['b']), key=slam_db.entrants.index)
        self.submit(
          self.model.User.get_by_id(first),
          self.model.User.get_by_id(first),
          self.model.User.get_by_id(second),
          2,
          0,
        )
    return slam_db.key.get(use_cache=False)

  def test_slam_champion_trophy_and_settling_up(self):
    slam_db, players = self.playing_slam(8, fee=20, prize='split')
    alice, bob = players[0], players[1]
    before = len(self.heard)
    slam_db = self.play_slam_out(slam_db)
    self.assertEqual(
      (slam_db.status, slam_db.champion_key, slam_db.runner_up_key),
      ('finished', alice.key, bob.key),
    )
    url = '/slam/%s/' % slam_db.ref
    # Everyone hears who won, and what they owe or get.
    told = self.heard[before:]
    self.assertEqual(
      len([m for m in told if 'Alice πήρε το Poures Open!' in m.title]), 8
    )  # the admin too
    self.assertEqual(len([m for m in told if 'Πήρες το Poures Open!' in m.title]), 1)
    self.assertEqual(
      len([m for m in told if 'περιμένει' in m.title and '€ από σένα' in m.title]), 5
    )
    self.assertEqual(len([m for m in told if 'χρωστάς 10 € (Bob) και 10 € (Alice)' in m.title]), 1)
    self.assertEqual(len([m for m in told if 'παίρνεις 90 €' in m.title]), 1)
    self.assertEqual(len([m for m in told if 'παίρνεις 30 €' in m.title]), 1)
    # The plan's example: 8 x 20 = 160, the runner-up's 30% to the ten is 50.
    import slam_store

    rows = slam_store.payments(slam_db)
    self.assertEqual(len(rows), 7)
    self.assertEqual(
      sum(row['amount'] for row in rows if row['receiver'] == alice.key.id()), 90
    )  # 110 less her own 20
    self.assertEqual(sum(row['amount'] for row in rows if row['receiver'] == bob.key.id()), 30)
    self.assertEqual(set(row['state'] for row in rows), {'due'})
    # The champion: on the Slam page, the list of Slams and their own page.
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('slam-champion', page)
    self.assertIn('Λογαριασμός', page)
    self.assertIn('slam-hall-row', self.client.get('/slams/').get_data(as_text=True))
    self.assertIn('player-trophy', self.client.get('/alice/').get_data(as_text=True))
    self.assertNotIn('player-trophy', self.client.get('/bob/').get_data(as_text=True))
    # Who pays whom is the club's business: visitors don't see it.
    self.client.get('/signout/')
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('slam-champion', page)
    self.assertNotIn('Λογαριασμός', page)
    # Carol pays one of the finalists: she says so, they confirm, and it's settled.
    row = [r for r in rows if r['payer'] == players[2].key.id()][0]
    receiver = [p for p in players if p.key.id() == row['receiver']][0]
    data = {'payer': row['payer'], 'receiver': row['receiver']}
    self.login(players[3])
    self.assertEqual(self.client.post(url + 'pay/', data=dict(data, mark='paid')).status_code, 403)
    self.login(players[2])
    self.assertEqual(self.client.post(url + 'pay/', data=dict(data, mark='got')).status_code, 403)
    before = len(self.heard)
    self.assertEqual(self.client.post(url + 'pay/', data=dict(data, mark='paid')).status_code, 302)
    self.run_tasks()
    [message] = self.heard[before:]
    self.assertEqual(message.to, receiver.username)
    self.assertIn('Carol λέει ότι σου έδωσε 20 €', message.title)
    state = lambda: [
      r['state']
      for r in slam_store.payments(slam_db.key.get(use_cache=False))
      if r['key'] == row['key']
    ][0]  # noqa: E731
    self.assertEqual(state(), 'paid')
    self.login(receiver)
    self.client.post(url + 'pay/', data=dict(data, mark='got'))
    self.assertEqual(state(), 'settled')
    self.assertEqual(self.client.post(url + 'pay/', data=dict(data, mark='undo')).status_code, 403)
    self.login(self.admin)
    self.client.post(url + 'pay/', data=dict(data, mark='undo'))
    self.assertEqual(state(), 'due')
    # The Slam keeps its place in the header for two weeks, then it's history.
    self.assertIn('href="/slam/"', self.client.get('/').get_data(as_text=True))
    from datetime import datetime

    slam_db = slam_db.key.get(use_cache=False)
    slam_db.finished = datetime.utcnow() - timedelta(days=15)
    slam_db.put()
    self.assertNotIn('href="/slam/"', self.client.get('/').get_data(as_text=True))
    self.assertEqual(self.client.get(url).status_code, 200)
    # And the next Slam can start.
    self.assertEqual(self.client.get('/slam/new/').status_code, 200)
    self.assertNotIn('Ένα Slam τη φορά', self.client.get('/slam/new/').get_data(as_text=True))

  # Slam: wildcards and alternates ---------------------------------------------
  def test_slam_result_is_a_button_on_the_match(self):
    players = self.slam_players(4)
    slam_db = self.draw_slam(self.make_slam(players))
    self.run_tasks()
    url = '/slam/%s/' % slam_db.ref
    a, b = self.slam_pair(slam_db, '0-0')
    c, d = self.slam_pair(slam_db, '0-1')
    # Whoever runs the Slam gets a Result button on every open match, and a
    # box that asks who won for each of them; nothing of it behind the dots.
    self.login(self.admin)
    page = self.client.get(url).get_data(as_text=True)
    self.assertEqual(page.count('class="bm-result"'), 2)
    self.assertEqual(page.count('class="ask ask-result"'), 2)
    for key in ('0-0', '0-1'):
      self.assertIn('data-ask="result-%s"' % key, page)
      self.assertIn('id="result-%s"' % key, page)
    for tools in page.split('<details class="bm-tools">')[1:]:
      self.assertNotIn('name="score"', tools.split('</details>')[0])
    # A player has one button, on their own card, and the box of their match
    # with themselves first, whichever side of the match they are.
    for user_db in (a, b):
      self.login(user_db)
      page = self.client.get(url).get_data(as_text=True)
      self.assertNotIn('bm-result', page)
      self.assertEqual(page.count('data-ask="result-0-0"'), 1)
      self.assertEqual(page.count('class="ask ask-result"'), 1)
      box = page.split('id="result-0-0"')[1].split('</dialog>')[0]
      scores = re.findall(r'name="score" value="(\d-\d)"', box)
      mine_first = ['2-0', '2-1', '0-2', '1-2', '1-0', '1-1', '0-1']
      if user_db is b:
        mine_first = ['0-2', '1-2', '2-0', '2-1', '0-1', '1-1', '1-0']
      self.assertEqual(scores, mine_first)
      self.assertIn('Εσύ', box.split('result-win')[0])
      # Today and the usual surface go along unless they are changed; any
      # other score is on the match form.
      self.assertIn('Σήμερα', box)
      self.assertIn('/submit/?vs=', box)
    # The box sends the score in the order of the match, also when the one
    # who runs the Slam plays in it: here b gives a's 2-1.
    b.owns = ['tennis']
    b.put()
    self.login(b)
    self.assertIn('data-ask="result-0-0"', self.client.get(url).get_data(as_text=True))
    response = self.client.post(url + 'log/', data={'slot': '0-0', 'score': '2-1', 'sides': 'slot'})
    self.assertTrue(response.headers['Location'].endswith('#bracket'))
    self.run_tasks()
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual((slots['0-0']['state'], slots['0-0']['winner']), ('done', a.key.id()))
    match_db = self.model.Match.query().get()
    self.assertEqual(
      (match_db.player1_key, match_db.player1_sets, match_db.player2_sets, match_db.user_key),
      (a.key, 2, 1, b.key),
    )
    # A page from before the box sends it from their side: d gives 0-2, c wins.
    self.login(d)
    self.client.post(url + 'log/', data={'slot': '0-1', 'score': '0-2'})
    self.run_tasks()
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual((slots['0-1']['state'], slots['0-1']['winner']), ('done', c.key.id()))
    # The final is the only open match now: one button, one box.
    self.login(self.admin)
    page = self.client.get(url).get_data(as_text=True)
    self.assertEqual(page.count('class="bm-result"'), 1)
    self.assertIn('id="result-1-0"', page)
    # A match that was decided takes no second result.
    self.client.post(url + 'log/', data={'slot': '0-0', 'score': '0-2', 'sides': 'slot'})
    self.assertEqual(self.model.Match.query().count(), 2)

  def test_slam_demo_result_is_a_button_too(self):
    players = self.slam_players(4)
    demo_db = self.draw_slam(self.make_slam(players, demo=True))
    url = '/slam/demo-%s/' % demo_db.token
    a, b = self.slam_pair(demo_db, '0-0')
    # The two who play it give the pretend result: from their card and from
    # the match, the same box. No date, no surface: nothing real is saved.
    self.login(b)
    page = self.client.get(url).get_data(as_text=True)
    self.assertEqual(page.count('data-ask="result-0-0"'), 2)
    self.assertEqual(page.count('class="ask ask-result"'), 1)
    box = page.split('id="result-0-0"')[1].split('</dialog>')[0]
    self.assertIn('/result/', box)
    self.assertNotIn('name="date"', box)
    self.assertNotIn('bm-tools', page)
    self.client.post(url + 'result/', data={'slot': '0-0', 'score': '0-2', 'sides': 'slot'})
    demo_db, slots = self.slam_slots(demo_db)
    self.assertEqual(slots['0-0']['winner'], b.key.id())
    self.assertEqual(self.model.Match.query().count(), 0)

  def slam_poster(self, slam_db, **args):
    """(response, PIL image) of a Slam's poster."""
    import io
    from PIL import Image

    response = self.client.get('/slam/%s/poster.png' % slam_db.ref, query_string=args)
    image = Image.open(io.BytesIO(response.data)) if response.status_code == 200 else None
    return response, image

  def test_slam_poster_is_the_draw_of_draw_night(self):
    import slam_poster

    alice, bob, carol, dave, eve, frank = self.slam_players(6)
    slam_db = self.make_slam([alice, bob, carol, dave, eve])
    url = '/slam/%s/' % slam_db.ref
    # No draw yet: no poster, and the page offers none.
    self.assertEqual(self.slam_poster(slam_db)[0].status_code, 404)
    self.assertNotIn('slam-poster', self.client.get(url).get_data(as_text=True))
    slam_db = self.draw_slam(slam_db)
    self.run_tasks()
    # Anybody who can see the Slam gets it, signed in or not.
    with self.client.session_transaction() as session:
      session.clear()
    response, image = self.slam_poster(slam_db)
    self.assertEqual((response.status_code, response.mimetype), (200, 'image/png'))
    self.assertEqual(image.size, (slam_poster.WIDTH, slam_poster.HEIGHT))
    self.assertIn('max-age=300', response.headers['Cache-Control'])
    page = self.client.get(url).get_data(as_text=True)
    for part in ('data-ask="slam-poster"', 'id="slam-poster"', 'data-picture-share', 'download=1'):
      self.assertIn(part, page)
    self.assertIn('download="poures-open.png"', page)
    # The address on the page says the language and changes with the picture.
    address = page.split('id="slam-poster"')[1].split('<img src="')[1].split('"')[0]
    self.assertIn('lang=el', address)
    kept = self.client.get(address.replace('&amp;', '&'))
    self.assertEqual(kept.data, response.data)
    self.assertIn('max-age=86400', kept.headers['Cache-Control'])
    english, _image = self.slam_poster(slam_db, lang='en')
    self.assertNotEqual(english.data, response.data)
    saved, _image = self.slam_poster(slam_db, download=1)
    self.assertIn('poures-open.png', saved.headers['Content-Disposition'])
    # A result, a late wildcard and an alternate later it still is the draw
    # of that night.
    slam_db, slots = self.slam_slots(slam_db)
    [key] = [slot['key'] for slot in slots.values() if slot['state'] == 'pending'][:1]
    a, b = self.slam_pair(slam_db, key)
    self.submit(a, a, b, 2, 0)
    self.login(self.admin)
    self.client.post(url + 'wildcard/', data={'user_id': frank.key.id()})
    self.run_tasks()
    self.assertIn(frank.key.id(), slam_db.key.get(use_cache=False).entrants)
    self.assertEqual(self.slam_poster(slam_db)[0].data, response.data)
    # A new name on a line is a new picture at a new address.
    carol.nickname = 'Caroline'
    carol.put()
    self.assertNotEqual(self.slam_poster(slam_db)[0].data, response.data)
    page = self.client.get(url).get_data(as_text=True)
    self.assertNotIn(address, page)

  def test_slam_poster_of_every_format(self):
    from control import slam as slam_pages

    players = self.slam_players(8)
    # A knockout: the lines of the draw with its seeds, byes and wildcards.
    slam_db = self.make_slam(players[:4])
    self.login(self.admin)
    self.client.post('/slam/%s/wildcard/' % slam_db.ref, data={'user_id': players[4].key.id()})
    slam_db = self.draw_slam(slam_db)
    with self.app.test_request_context('/'):
      [(kind, tree)] = slam_pages.poster_parts(slam_db)
    self.assertEqual((kind, len(tree['entries'])), ('tree', 8))
    self.assertEqual((tree['first'], tree['end']), ('Quarter-finals', 'Final'))
    by_name = dict((entry['name'], entry) for entry in tree['entries'])
    self.assertEqual(
      (by_name['Alice']['seed'], by_name['Bob']['seed'], by_name['Carol']['seed']), (1, 2, None)
    )
    self.assertEqual((by_name['Eve']['mark'], by_name['Dave']['mark']), ('WC', ''))
    self.assertEqual(len([entry for entry in tree['entries'] if entry.get('kind') == 'bye']), 3)
    self.assertEqual(tree['entries'][0]['name'], 'Alice')  # the top seed on the first line
    self.assertEqual(self.slam_poster(slam_db)[0].status_code, 200)
    self.play_slam_out(slam_db)
    # Two groups carry the names of two greats, and their best cross over.
    slam_db = self.draw_slam(self.make_slam(players[:7], game='groups', name='Groups Open'))
    groups = self.slam_groups(slam_db)
    with self.app.test_request_context('/'):
      (kind, panels), (_tree, tree) = slam_pages.poster_parts(slam_db)
    self.assertEqual(kind, 'groups')
    self.assertEqual([panel['name'] for panel in panels], ['Sampras Group', 'Agassi Group'])
    self.assertEqual(
      [[entry['name'] for entry in panel['entries']] for panel in panels],
      [[user_db.nickname for user_db in group] for group in groups],
    )
    self.assertEqual(
      [entry['name'] for entry in tree['entries']],
      ['1ος Sampras Group', '2ος Agassi Group', '1ος Agassi Group', '2ος Sampras Group'],
    )
    self.assertEqual(self.slam_poster(slam_db)[0].status_code, 200)
    page = self.client.get('/slam/%s/' % slam_db.ref).get_data(as_text=True)
    self.assertIn('Sampras Group', page)
    self.assertIn('Agassi Group', page)
    self.play_slam_out(slam_db)
    # One group sends its two best to the final.
    slam_db = self.draw_slam(self.make_slam(players[:4], game='groups', name='Group Open'))
    with self.app.test_request_context('/', headers={'Cookie': 'lang=en'}):
      (_kind, panels), (_tree, tree) = slam_pages.poster_parts(slam_db)
    self.assertEqual([panel['name'] for panel in panels], ['Group'])
    self.assertEqual(
      [entry['name'] for entry in tree['entries']], ['Group winner', 'Group runner-up']
    )
    self.assertEqual(self.slam_poster(slam_db)[0].status_code, 200)
    self.play_slam_out(slam_db)
    # A double elimination: the main bracket, and the final under it.
    slam_db = self.draw_slam(self.make_slam(players[:6], game='double', name='Double Open'))
    with self.app.test_request_context('/'):
      (_kind, main), (_tree, final) = slam_pages.poster_parts(slam_db)
    self.assertEqual((len(main['entries']), main['trophy']), (8, False))
    self.assertEqual(
      [entry['name'] for entry in final['entries']],
      ['Νικητής Main bracket', 'Νικητής Second chance'],
    )
    self.assertEqual(self.slam_poster(slam_db)[0].status_code, 200)

  def test_slam_demo_poster_keeps_its_address_to_itself(self):
    import slam_poster

    players = self.slam_players(4)
    demo_db = self.draw_slam(self.make_slam(players, demo=True))
    seen = []
    drawn = slam_poster.poster

    def spy(**kwargs):
      seen.append(kwargs['link'])
      return drawn(**kwargs)

    slam_poster.poster = spy
    try:
      response, image = self.slam_poster(demo_db)
    finally:
      slam_poster.poster = drawn
    self.assertEqual(response.status_code, 200)
    self.assertIsNotNone(image)
    self.assertEqual(seen, ['localhost'])
    self.assertNotIn(demo_db.token, seen[0])
    self.assertIn('private', response.headers['Cache-Control'])

  def slam_heard(self, since):
    """{who it went to: the title} of what was sent after the first `since`."""
    return dict((message.to, message.title) for message in self.heard[since:])

  def test_slam_wildcard_before_the_draw(self):
    alice, bob, carol, dave, eve = self.slam_players(5)
    slam_db = self.make_slam([alice, bob, carol])
    url = '/slam/%s/' % slam_db.ref
    wildcards = lambda: slam_db.key.get(use_cache=False).wildcards  # noqa: E731
    # Only whoever runs the Slam gives one.
    self.login(carol)
    self.assertNotIn('/wildcard/', self.client.get(url).get_data(as_text=True))
    response = self.client.post(url + 'wildcard/', data={'user_id': dave.key.id()})
    self.assertEqual(response.status_code, 403)
    self.assertEqual(wildcards(), [])
    # The admin gives one from the box that adds a player.
    self.login(self.admin)
    self.assertIn('formaction="%swildcard/"' % url, self.client.get(url).get_data(as_text=True))
    self.run_tasks()  # the "new Slam" notification is out of the way
    before = len(self.heard)
    self.client.post(url + 'wildcard/', data={'user_id': dave.key.id()})
    self.run_tasks()
    self.assertIn(dave.key.id(), slam_db.key.get(use_cache=False).signed)
    self.assertEqual(wildcards(), [dave.key.id()])
    [(to, subject)] = self.slam_heard(before).items()
    self.assertEqual(to, 'dave')
    self.assertIn('πήρες wildcard', subject)
    # The Tennis captain as well.
    bob.owns = ['tennis']
    bob.put()
    self.login(bob)
    self.client.post(url + 'wildcard/', data={'user_id': eve.key.id()})
    self.assertEqual(wildcards(), [dave.key.id(), eve.key.id()])
    # Whoever signed up themselves needs none.
    self.client.post(url + 'wildcard/', data={'user_id': alice.key.id()})
    self.assertIn('έχει ήδη θέση', ' '.join(self.flashes()))
    self.assertEqual(wildcards(), [dave.key.id(), eve.key.id()])
    # It shows next to the name; giving the place back gives the wildcard back.
    self.assertEqual(self.client.get(url).get_data(as_text=True).count('class="slam-mark"'), 2)
    self.login(eve)
    self.client.post(url + 'leave/')
    self.assertEqual(wildcards(), [dave.key.id()])
    # And it is on the draw afterwards.
    slam_db = self.draw_slam(slam_db)
    self.run_tasks()
    self.assertEqual(slam_db.marks, {dave.key.id(): 'wc'})
    self.assertIn('title="Wildcard">WC</span>', self.client.get(url).get_data(as_text=True))

  def test_slam_wildcard_after_the_draw_takes_a_free_place(self):
    import slam_store

    alice, bob, carol, dave, eve = self.slam_players(5)
    slam_db = self.draw_slam(self.make_slam([alice, bob, carol], fee=10))
    self.run_tasks()
    url = '/slam/%s/' % slam_db.ref
    ids = [user_db.key.id() for user_db in (alice, bob, carol, dave)]
    slam_db, slots = self.slam_slots(slam_db)
    [bye] = [slot for slot in slots.values() if slot['state'] == 'bye']
    self.assertEqual(bye['winner'], alice.key.id())  # the top seed had it
    self.login(carol)
    self.assertNotIn('slam-bench-run', self.client.get(url).get_data(as_text=True))
    self.assertEqual(
      self.client.post(url + 'wildcard/', data={'user_id': dave.key.id()}).status_code, 403
    )
    # A late entry: the admin gives Dave the free line, so Alice has a match.
    self.login(self.admin)
    self.assertIn('slam-bench-run', self.client.get(url).get_data(as_text=True))
    before = len(self.heard)
    self.client.post(url + 'wildcard/', data={'user_id': dave.key.id()})
    self.run_tasks()
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual(slam_db.entrants, ids)
    slot = slots[bye['key']]
    self.assertEqual(
      (slot['state'], {slot['a'], slot['b']}), ('pending', {alice.key.id(), dave.key.id()})
    )
    told = self.slam_heard(before)
    self.assertEqual(len(told), 2)
    self.assertIn('πήρες wildcard', [s for to, s in told.items() if to == 'dave'][0])
    self.assertIn('επόμενος αντίπαλος Dave', [s for to, s in told.items() if to == 'alice'][0])
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('title="Wildcard">WC</span>', page)
    self.assertIn('wildcard μετά την κλήρωση', page)
    # The draw is full now: the next one is told so, and nothing changes.
    self.client.post(url + 'wildcard/', data={'user_id': eve.key.id()})
    self.assertIn('Δεν υπάρχει ελεύθερη θέση', ' '.join(self.flashes()))
    self.client.post(url + 'wildcard/', data={'user_id': dave.key.id()})
    self.assertIn('έχει ήδη θέση', ' '.join(self.flashes()))
    self.assertEqual(slam_db.key.get(use_cache=False).entrants, ids)
    # A slip is taken back while nothing was played, and given again.
    self.client.post(url + 'change/undo/')
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual((slam_db.entrants, slam_db.wildcards), (ids[:3], []))
    self.assertEqual(slots[bye['key']]['state'], 'bye')
    self.client.post(url + 'wildcard/', data={'user_id': dave.key.id()})
    # The wildcard plays like anyone, and pays like anyone: four fees in the pot.
    slam_db = self.play_slam_out(slam_db)
    self.assertEqual((slam_db.status, slam_db.champion_key), ('finished', alice.key))
    rows = slam_store.payments(slam_db)
    self.assertEqual(sorted(row['payer'] for row in rows), sorted(ids[1:]))
    self.assertEqual(sum(row['amount'] for row in rows), 30)
    # Once it has been played, it can't be taken back.
    self.client.post(url + 'change/undo/')
    self.assertEqual(slam_db.key.get(use_cache=False).entrants, ids)

  def test_slam_wildcard_joins_a_group(self):
    alice, bob, carol, dave, eve = self.slam_players(5)
    slam_db = self.draw_slam(self.make_slam([alice, bob, carol, dave], game='groups'))
    self.run_tasks()
    url = '/slam/%s/' % slam_db.ref
    self.submit(carol, carol, dave, 2, 1)
    self.login(self.admin)
    self.client.post(url + 'wildcard/', data={'user_id': eve.key.id()})
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual(slam_db.field['groups'], [5])
    self.assertEqual(slam_db.draw['groups'], [4])  # the draw itself is as it was drawn
    self.assertIn(eve.key.id(), self.slam_table(slam_db))
    # What was played stands, and she has everyone of the group to play.
    done = [slot for slot in slots.values() if slot['state'] == 'done']
    self.assertEqual(
      [(slot['winner'], slot['loser']) for slot in done], [(carol.key.id(), dave.key.id())]
    )
    hers = [slot for slot in slots.values() if eve.key.id() in (slot['a'], slot['b'])]
    self.assertEqual(len(hers), 4)
    self.assertEqual(set(slot['state'] for slot in hers), {'pending'})
    page = self.client.get(url).get_data(as_text=True)
    self.assertEqual(page.count('data-group-table'), 1)
    self.assertIn('title="Wildcard">WC</span>', page)
    # Her matches count like the others'.
    self.submit(eve, eve, alice, 2, 0)
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual(len([slot for slot in slots.values() if slot['state'] == 'done']), 2)
    # The replay has the group as it was drawn, then her arrival.
    frames = self.client.get(url + 'story/').get_json()['frames']
    self.assertIn('Eve μπήκε με wildcard', [frame.get('title') for frame in frames])

  def test_slam_alternate_takes_over_and_pays(self):
    import slam_store

    players = self.slam_players(6)
    eve, frank = players[4:]
    slam_db = self.draw_slam(self.make_slam(players[:4], fee=20))
    self.run_tasks()
    url = '/slam/%s/' % slam_db.ref
    fresh = lambda: slam_db.key.get(use_cache=False)  # noqa: E731
    a, b = self.slam_pair(slam_db, '0-0')
    drawn = list(slam_db.entrants)
    # The list is for whoever has no place: Eve puts her name down, a player can't.
    self.login(eve)
    self.assertIn('Γράψε με', self.client.get(url).get_data(as_text=True))
    self.client.post(url + 'alternate/')
    self.login(a)
    self.assertNotIn('Γράψε με', self.client.get(url).get_data(as_text=True))
    self.client.post(url + 'alternate/')
    self.assertEqual(fresh().alternates, [eve.key.id()])
    # Nobody but whoever runs the Slam puts others on it or lets them in.
    self.login(eve)
    for path, data in (('alternate/', {}), ('takeover/', {'out': a.key.id()})):
      response = self.client.post(url + path, data=dict(data, user_id=frank.key.id()))
      self.assertEqual(response.status_code, 403)
    self.login(self.admin)
    self.client.post(url + 'alternate/', data={'user_id': frank.key.id()})
    # Eve takes her name off and puts it back: she is behind Frank now.
    self.login(eve)
    self.client.post(url + 'alternate/', data={'off': '1'})
    self.assertEqual(fresh().alternates, [frank.key.id()])
    self.client.post(url + 'alternate/')
    self.assertEqual(fresh().alternates, [frank.key.id(), eve.key.id()])
    # Nobody steps in: a drop-out is a walkover, as ever.
    self.login(a)
    self.client.post(url + 'dropout/', data={'reason': 'injured'})
    self.run_tasks()
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual((slots['0-0']['state'], slots['0-0']['winner']), ('walkover', b.key.id()))
    # The admin lets Eve take the place over: the walkover is a match again.
    self.login(self.admin)
    before = len(self.heard)
    self.client.post(url + 'takeover/', data={'user_id': eve.key.id(), 'out': a.key.id()})
    self.run_tasks()
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual(
      (slots['0-0']['state'], {slots['0-0']['a'], slots['0-0']['b']}),
      ('pending', {eve.key.id(), b.key.id()}),
    )
    self.assertEqual((slam_db.dropouts, slam_db.alternates), ({}, [frank.key.id()]))
    self.assertEqual(
      slam_db.entrants, [eve.key.id() if user_id == a.key.id() else user_id for user_id in drawn]
    )
    self.assertEqual(slam_db.changes[0]['reason'], 'injured')  # why the place was free
    self.assertEqual(slam_db.marks, {eve.key.id(): 'alt'})
    told = self.slam_heard(before)
    self.assertEqual(len(told), 3)
    subject = lambda user_db: [s for to, s in told.items() if user_db.username == to][0]  # noqa: E731
    self.assertIn('μπαίνεις στη θέση του %s' % a.nickname, subject(eve))
    self.assertIn('Eve παίζει στη θέση σου', subject(a))
    self.assertIn('επόμενος αντίπαλος Eve', subject(b))
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('>ALT</span>', page)
    self.assertIn('στη θέση του %s' % a.nickname, page)
    self.assertNotIn('Αποσύρθηκαν', page)
    # A place can't be given twice, and nobody holds two.
    self.client.post(url + 'takeover/', data={'user_id': frank.key.id(), 'out': a.key.id()})
    self.assertIn('δεν έχει θέση να δώσει', ' '.join(self.flashes()))
    self.client.post(url + 'takeover/', data={'user_id': eve.key.id(), 'out': b.key.id()})
    self.assertIn('έχει ήδη θέση', ' '.join(self.flashes()))
    self.assertEqual(len(fresh().changes), 1)
    # A slip is taken back: the player is a drop-out again, Eve first in line.
    self.client.post(url + 'change/undo/')
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual((slots['0-0']['state'], slots['0-0']['winner']), ('walkover', b.key.id()))
    self.assertEqual(slam_db.dropouts[str(a.key.id())]['reason'], 'injured')
    self.assertEqual(
      (slam_db.entrants, slam_db.alternates), (drawn, [eve.key.id(), frank.key.id()])
    )
    self.client.post(url + 'takeover/', data={'user_id': eve.key.id(), 'out': a.key.id()})
    # Played out. Who pays: Eve has the fee, the player who left owes nothing,
    # and the pot is the four fees it always was.
    slam_db = self.play_slam_out(slam_db)
    self.assertEqual(slam_db.status, 'finished')
    rows = slam_store.payments(slam_db)
    part = set(row['payer'] for row in rows) | set(row['receiver'] for row in rows)
    self.assertNotIn(a.key.id(), part)
    self.assertIn(eve.key.id(), part)
    self.assertEqual(len(rows), 3)
    self.assertEqual(sum(row['amount'] for row in rows), 3 * 20)
    self.login(b)
    self.assertIn('Ταμείο 80 €', self.client.get(url).get_data(as_text=True))

  def test_slam_offers_the_first_alternate_in_one_tap(self):
    players = self.slam_players(6)
    slam_db = self.draw_slam(self.make_slam(players[:4]))
    url = '/slam/%s/' % slam_db.ref
    for user_db in players[4:]:
      self.login(user_db)
      self.client.post(url + 'alternate/')
    self.login(self.admin)
    page = self.client.get(url).get_data(as_text=True)
    self.assertNotIn('slam-step-in', page)  # nobody is out
    # Whoever runs it withdraws a player by picking why, like the player does.
    box = page.split('id="out-%d"' % players[2].key.id())[1].split('</dialog>')[0]
    self.assertIn('name="user_id" value="%d"' % players[2].key.id(), box)
    self.assertIn('name="reason" value="injured"', box)
    self.client.post(url + 'dropout/', data={'user_id': players[2].key.id(), 'reason': 'work'})
    page = self.client.get(url).get_data(as_text=True)
    form = page.split('class="slam-step-in"')[1].split('</form>')[0]
    self.assertIn('name="user_id" value="%d"' % players[4].key.id(), form)
    self.assertIn('name="out" value="%d"' % players[2].key.id(), form)
    self.client.post(
      url + 'takeover/', data={'user_id': players[4].key.id(), 'out': players[2].key.id()}
    )
    slam_db = slam_db.key.get(use_cache=False)
    self.assertIn(players[4].key.id(), slam_db.entrants)
    self.assertEqual(slam_db.changes[-1]['reason'], 'work')

  def test_slam_champion_settles_everything_in_one_tap(self):
    import slam_store

    slam_db, players = self.playing_slam(4, fee=20)
    slam_db = self.play_slam_out(slam_db)
    url = '/slam/%s/' % slam_db.ref
    champion_db = slam_db.champion_key.get()
    loser_db = next(user_db for user_db in players if user_db.key != champion_db.key)
    # Whoever has something to pay or to get finds it before the bracket.
    for user_db in (champion_db, loser_db):
      self.login(user_db)
      page = self.client.get(url).get_data(as_text=True)
      self.assertLess(page.index('id="settle"'), page.index('id="bracket"'))
      self.assertEqual('value="got_all"' in page, user_db is champion_db)
    # It only settles what comes to whoever taps.
    self.client.post(url + 'pay/', data={'mark': 'got_all'})
    states = lambda: set(  # noqa: E731
      row['state'] for row in slam_store.payments(slam_db.key.get(use_cache=False))
    )
    self.assertEqual(states(), {'due'})
    self.login(champion_db)
    self.client.post(url + 'pay/', data={'mark': 'got_all'})
    self.assertEqual(states(), {'settled'})
    page = self.client.get(url).get_data(as_text=True)
    self.assertGreater(page.index('id="settle"'), page.index('id="bracket"'))
    self.assertNotIn('value="got_all"', page)
    # The next Slam starts from the same money.
    self.login(self.admin)
    page = self.client.get('/slam/new/').get_data(as_text=True)
    self.assertIn('name="fee" value="20" checked', page)
    self.assertIn('<details class="slam-fold slam-form-fold form-columns-all" >', page)

  def test_slam_alternate_steps_in_at_a_later_round(self):
    players = self.slam_players(6)
    eve, frank = players[4:]
    slam_db = self.draw_slam(self.make_slam(players[:4]))
    self.run_tasks()
    url = '/slam/%s/' % slam_db.ref
    a, b = self.slam_pair(slam_db, '0-0')
    c, d = self.slam_pair(slam_db, '0-1')
    elos = None
    self.submit(a, a, b, 2, 0)  # a is in the final
    # d drops out, c goes through without a match and starts the final: 1-0 to a.
    self.login(d)
    self.client.post(url + 'dropout/', data={'reason': 'work'})
    self.submit(a, a, c, 1, 0)
    elos = self.elos()
    # Too late for d's place: whoever went through has played on.
    self.login(self.admin)
    self.client.post(url + 'takeover/', data={'user_id': eve.key.id(), 'out': d.key.id()})
    self.assertIn('Δεν γίνεται πια', ' '.join(self.flashes()))
    self.assertEqual(slam_db.key.get(use_cache=False).changes, None)
    # a can't finish the final: Frank takes the place over, in the last round.
    self.client.post(
      url + 'takeover/', data={'user_id': frank.key.id(), 'out': a.key.id(), 'reason': 'injured'}
    )
    slam_db, slots = self.slam_slots(slam_db)
    first, last = slots['0-0'], slots['1-0']
    self.assertEqual((first['state'], first['winner']), ('done', frank.key.id()))
    self.assertIn(a.key.id(), (first['was_a'], first['was_b']))  # the match a won shows a
    self.assertEqual(
      (last['state'], {last['a'], last['b']}), ('suspended', {frank.key.id(), c.key.id()})
    )
    self.assertEqual(sorted([last['sets_a'], last['sets_b']]), [0, 1])  # a's set is the place's
    self.assertEqual(self.elos(), elos)  # nobody's Elo moved
    # An edit of a's match keeps it in the bracket.
    match_db = self.model.Match.query().order(-self.model.Match.created).get()
    self.submit(a, a, c, 1, 0, match_id=match_db.key.id())
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual(slots['1-0']['state'], 'suspended')
    # Frank finishes it: the Slam and its trophy are his.
    self.submit(frank, frank, c, 1, 0)
    slam_db = slam_db.key.get(use_cache=False)
    self.assertEqual((slam_db.status, slam_db.champion_key), ('finished', frank.key))
    self.assertIn('player-trophy', self.client.get('/frank/').get_data(as_text=True))
    self.assertNotIn('player-trophy', self.client.get('/%s/' % a.username).get_data(as_text=True))
    # The page shows who really played what, and the replay tells the story.
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('>ALT</span>', page)
    frames = self.client.get(url + 'story/').get_json()['frames']
    self.assertIn('Frank στη θέση του %s' % a.nickname, [frame.get('title') for frame in frames])

  def test_slam_header_link(self):
    # No Slam: its place in the top bar and the phone tab bar is the Race's
    # (which the footer links to as well).
    page = self.client.get('/').get_data(as_text=True)
    self.assertNotIn('href="/slam/"', page)
    self.assertEqual(page.count('href="/race/"'), 3)
    self.assertTrue(self.client.get('/slam/').headers['Location'].endswith('/slams/'))
    slam_db = self.make_slam()
    self.client.get('/signout/')
    page = self.client.get('/').get_data(as_text=True)
    self.assertEqual(page.count('href="/slam/"'), 2)  # top bar and phone tab bar
    self.assertEqual(page.count('href="/race/"'), 1)  # the footer still has it
    self.assertTrue(
      self.client.get('/slam/').headers['Location'].endswith('/slam/%s/' % slam_db.ref)
    )
    self.assertIn('Poures Open', self.client.get('/slams/').get_data(as_text=True))

  def test_slam_demo_is_hidden_and_tells_nobody(self):
    sent = self.mock_webpush()
    import slam_store

    alice, bob, carol, dave = self.slam_players(4)
    self.turn_on_push(bob)
    pushes = len(sent)
    real_db = self.make_slam([alice, bob, carol, dave], name='Real Open')
    self.run_tasks()
    heard, pushes = len(self.heard), len(sent)
    # A demo beside the real Slam: its own hard-to-guess address.
    demo_db = self.make_slam([alice, bob, carol, dave], demo=True, name='Demo Open')
    self.assertTrue(demo_db.demo)
    self.assertEqual(len(demo_db.token), 32)
    url = '/slam/demo-%s/' % demo_db.token
    self.assertEqual(self.client.get(url).status_code, 200)
    self.assertEqual(self.client.get('/slam/%d/' % demo_db.key.id()).status_code, 404)
    self.assertEqual(self.client.get('/slam/demo-%s/' % ('0' * 32)).status_code, 404)
    self.assertEqual(slam_store.running().key, real_db.key)
    # Only one demo at a time.
    self.login(self.admin)
    response = self.client.post(
      '/slam/new/',
      data={
        'name': 'Demo 2',
        'fee': '0',
        'prize': 'winner',
        'draw_at': '2099-01-01T21:00',
        'demo': 'y',
      },
    )
    self.assertEqual(response.status_code, 200)
    self.assertEqual(len([s for s in slam_store.all_slams() if s.demo]), 1)
    # The whole of it: draw, pretend results, a champion.
    demo_db = self.draw_slam(demo_db)
    a, b = self.slam_pair(demo_db, '0-0')
    self.login(a)
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('slam-demo-bar', page)
    self.assertIn('noindex', page)
    self.assertIn('Δοκιμαστικό αποτέλεσμα', page)
    self.assertNotIn('/submit/', page.split('slam-bracket')[0].split('slam-mine')[1])
    self.assertEqual(
      self.client.post(url + 'result/', data={'slot': '0-1', 'score': '2-0'}).status_code, 403
    )  # not her match
    self.client.post(url + 'result/', data={'slot': '0-0', 'score': '1-1'})
    demo_db, slots = self.slam_slots(demo_db)
    self.assertEqual(slots['0-0']['state'], 'suspended')
    self.client.post(url + 'result/', data={'slot': '0-0', 'score': '1-0'})
    self.login(self.admin)
    self.client.post(url + 'result/', data={'slot': '0-1', 'score': '0-2'})
    demo_db, slots = self.slam_slots(demo_db)
    self.assertEqual((slots['0-0']['winner'], slots['1-0']['state']), (a.key.id(), 'pending'))
    self.client.post(url + 'result/', data={'slot': '1-0', 'score': '2-1'})
    self.client.post(
      url + 'dropout/', data={'reason': 'away', 'user_id': a.key.id()}
    )  # too late: it's over
    demo_db = demo_db.key.get(use_cache=False)
    self.assertEqual(
      (demo_db.status, demo_db.champion_key, demo_db.dropouts), ('finished', a.key, None)
    )
    self.assertEqual(
      self.client.post(
        '/slam/%s/result/' % real_db.ref, data={'slot': '0-0', 'score': '2-0'}
      ).status_code,
      404,
    )
    # Nothing real was touched and nobody heard a thing.
    self.run_tasks()
    self.assertEqual(self.model.Match.query().count(), 0)
    self.assertEqual((len(self.heard), len(sent)), (heard, pushes))
    self.assertEqual(slam_store.titles(a.key), [])
    self.assertNotIn('player-trophy', self.client.get('/%s/' % a.username).get_data(as_text=True))
    # Nothing on the site points to it, except for the admins on /slams/.
    self.assertIn('demo-' + demo_db.token, self.client.get('/slams/').get_data(as_text=True))
    self.bob.owns = ['tennis']
    self.bob.put()
    self.login(self.bob)
    for path in ('/', '/slams/', '/slam/%s/' % real_db.ref):
      self.assertNotIn('demo-', self.client.get(path).get_data(as_text=True))
    # The captain doesn't run demos; the admin deletes it without a trace.
    self.assertEqual(self.client.get(url + 'edit/').status_code, 403)
    self.assertEqual(self.client.post(url + 'delete/').status_code, 403)
    self.login(self.admin)
    self.assertEqual(self.client.post(url + 'delete/').status_code, 302)
    self.assertEqual(self.client.get(url).status_code, 404)
    self.assertIsNone(slam_store.demo())
    self.assertEqual(slam_store.running().key, real_db.key)

  def test_slam_notifications_go_to_the_phone(self):
    sent = self.mock_webpush()
    alice, bob, carol = self.slam_players(3)
    self.turn_on_push(bob)
    del sent[:]
    slam_db = self.make_slam()
    self.run_tasks()
    [(endpoint, payload, kwargs)] = sent
    self.assertIn('έχεις θέση λόγω κατάταξης', payload['title'])
    self.assertEqual(payload['url'], '/slam/%s/' % slam_db.ref)

  def test_slam_deleted_member(self):
    alice, bob, carol, dave = self.slam_players(4)
    slam_db = self.make_slam([alice, bob, dave], fee=10)
    self.run_tasks()
    url = '/slam/%s/' % slam_db.ref
    # Before the draw: simply out of it, and the default place passes on.
    before = len(self.heard)
    bob.key.delete()
    self.run_tasks()
    slam_db = slam_db.key.get(use_cache=False)
    self.assertEqual(slam_db.signed, [alice.key.id(), dave.key.id()])
    self.assertEqual(slam_db.invited, [alice.key.id(), carol.key.id()])
    [message] = self.heard[before:]
    self.assertEqual(message.to, 'carol')
    self.assertIn('έχεις θέση λόγω κατάταξης', message.title)
    self.login(carol)
    self.client.post(url + 'join/')
    page = self.client.get(url).get_data(as_text=True)
    self.assertNotIn('/bob/', page)
    # After the draw: a drop-out. Whoever is across goes through and is told.
    slam_db = self.draw_slam(slam_db)
    self.run_tasks()
    c, d = self.slam_pair(slam_db, '0-1')
    self.assertEqual({c.key, d.key}, {carol.key, dave.key})
    before = len(self.heard)
    dave.key.delete()
    # The page copes even before the clean-up ran, and does it itself.
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('Πρώην μέλος', page)
    self.assertIn('Δεν είναι πια μέλος', page)
    self.assertNotIn('/dave/', page)
    self.run_tasks()
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual(slam_db.dropouts[str(dave.key.id())]['reason'], 'gone')
    self.assertEqual(
      (slots['0-1']['state'], slots['0-1']['winner'], slots['1-0']['state']),
      ('walkover', carol.key.id(), 'pending'),
    )
    told = [m for m in self.heard[before:] if m.to == 'carol']
    self.assertEqual(len([m for m in told if 'Πρώην μέλος αποσύρθηκε' in m.title]), 1)
    # They were in at the draw, so their fee still counts.
    self.submit(alice, alice, carol, 2, 0)
    slam_db = slam_db.key.get(use_cache=False)
    self.assertEqual(slam_db.champion_key, alice.key)
    import slam_store

    self.assertEqual(
      sorted((r['payer'], r['receiver'], r['amount']) for r in slam_store.payments(slam_db)),
      sorted([(carol.key.id(), alice.key.id(), 10), (dave.key.id(), alice.key.id(), 10)]),
    )
    self.login(alice)
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('Λογαριασμός', page)
    self.assertIn('member-gone.svg', page)
    # Even the champion: the Slam keeps its page and its place in the list.
    alice.key.delete()
    self.run_tasks()
    self.login(carol)
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('<div class="slam-champion"', page)
    self.assertNotIn('/alice/', page)
    page = self.client.get('/slams/').get_data(as_text=True)
    self.assertIn('Πρώην μέλος', page)

  def test_slam_catches_up_with_a_match_changed_behind_its_back(self):
    slam_db, players = self.playing_slam(4)
    a, b = self.slam_pair(slam_db, '0-0')
    self.submit(a, a, b, 2, 0)
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual(slam_db.snapshot['0-0'][2], 'done')
    # Gone without the Slam hearing of it.
    ndb.Key(self.model.Match, slam_db.links['0-0'][0]).delete()
    self.assertEqual(slam_db.key.get(use_cache=False).snapshot['0-0'][2], 'done')
    self.assertEqual(self.client.get('/slam/%s/' % slam_db.ref).status_code, 200)
    slam_db = slam_db.key.get(use_cache=False)
    self.assertEqual((slam_db.snapshot['0-0'][2], slam_db.links), ('pending', {}))

  def test_slam_problem_never_breaks_logging_a_match(self):
    from unittest import mock
    import slam_store

    slam_db, players = self.playing_slam(4)
    a, b = self.slam_pair(slam_db, '0-0')
    broken = mock.Mock(side_effect=RuntimeError('the Slam is broken'))
    with (
      mock.patch.object(slam_store, 'update', broken),
      mock.patch.object(slam_store, 'for_match_form', broken),
    ):
      # The form opens and the match is saved all the same.
      self.login(a)
      self.assertEqual(self.client.get('/submit/').status_code, 200)
      self.assertEqual(self.submit(a, a, b, 2, 0).status_code, 302)
      [match_db] = self.model.Match.query().fetch()
      self.assertEqual(self.client.post('/%d/delete/' % match_db.key.id()).status_code, 302)
      self.assertEqual(self.model.Match.query().count(), 0)
      self.assertEqual(self.submit(a, a, b, 2, 1).status_code, 302)
      # A member who is still in is deleted while the Slam can't be read.
      other = self.slam_pair(slam_db, '0-1')[0]
      with mock.patch.object(slam_store, 'all_slams', broken):
        other.key.delete()
    self.assertGreaterEqual(broken.call_count, 4)
    [match_db] = self.model.Match.query().fetch()
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual((slam_db.links or {}, slots['0-0']['state']), ({}, 'pending'))
    # Whoever runs the Slam marks the match by hand, and the page itself
    # notices the member who left.
    self.login(self.admin)
    self.client.post(
      '/slam/%s/link/' % slam_db.ref, data={'match_id': match_db.key.id(), 'slot': '0-0'}
    )
    self.assertEqual(self.slam_slots(slam_db)[1]['0-0']['state'], 'done')
    self.assertEqual(self.client.get('/slam/%s/' % slam_db.ref).status_code, 200)
    self.assertEqual(
      slam_db.key.get(use_cache=False).dropouts[str(other.key.id())]['reason'], 'gone'
    )

  # Slam: groups, double elimination and the replay of the matches --------------
  def slam_groups(self, slam_db):
    """The players of each group of a drawn Slam, as user entities."""
    slam_db = slam_db.key.get(use_cache=False)
    lines, found, start = slam_db.draw['lines'], [], 0
    for size in slam_db.draw['groups']:
      found.append([self.model.User.get_by_id(user_id) for user_id in lines[start : start + size]])
      start += size
    return found

  def slam_table(self, slam_db, group=0):
    """The ids of a group's players in the order of its table."""
    import slam_store
    import slams

    slam_db = slam_db.key.get(use_cache=False)
    tables = slams.group_tables(slam_store.bracket(slam_db), slam_db.dropped, slam_db.entrants)
    return [row['player'] for row in tables[group][2]]

  def test_slam_format_is_chosen_until_the_draw(self):
    import slam_store

    players = self.slam_players(4)
    self.login(self.admin)
    page = self.client.get('/slam/new/').get_data(as_text=True)
    for value in ('auto', 'knockout', 'double', 'groups'):
      self.assertIn('name="format" value="%s"' % value, page)
    # A format the site doesn't know is turned down.
    data = {'name': 'Poures Open', 'fee': '0', 'prize': 'winner', 'draw_at': '2099-01-01T21:00'}
    self.assertEqual(
      self.client.post('/slam/new/', data=dict(data, format='swiss')).status_code, 200
    )
    self.assertEqual(slam_store.real_slams(), [])
    # Left alone, the site picks: it can't tell before enough players are in.
    self.assertEqual(self.client.post('/slam/new/', data=data).status_code, 302)
    slam_db = slam_store.running()
    self.assertEqual(slam_db.format, 'auto')
    url = '/slam/%s/' % slam_db.ref
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('Τρόπος ανάλογα με τις συμμετοχές', page)
    self.assertNotIn('slam-format-note', page)
    for user_db in players:
      self.login(user_db)
      self.client.post(url + 'join/')
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('Με 4 παίχτες: ένα Group, όλοι με όλους, και οι 2 πρώτοι παίζουν το Final.', page)
    self.assertIn('Αν αλλάξει ο αριθμός ως την κλήρωση, μπορεί να αλλάξει κι αυτό.', page)
    self.assertIn('Groups then knockout', page)
    # Whoever runs it changes the format until the draw; players can't.
    self.assertEqual(
      self.client.post(url + 'edit/', data=dict(data, format='double')).status_code, 403
    )
    self.login(self.admin)
    self.assertIn(
      'name="format" value="auto" checked', self.client.get(url + 'edit/').get_data(as_text=True)
    )
    self.assertEqual(
      self.client.post(url + 'edit/', data=dict(data, format='double')).status_code, 302
    )
    self.assertEqual(slam_db.key.get(use_cache=False).format, 'double')
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('Με 4 παίχτες: Double elimination, όπου βγαίνεις στη δεύτερη ήττα.', page)
    self.assertNotIn('Αν αλλάξει ο αριθμός', page)
    # The draw settles it for good.
    slam_db = self.draw_slam(slam_db)
    self.assertEqual((slam_db.game, slam_db.draw['format']), ('double', 'double'))
    self.assertNotIn('name="format"', self.client.get(url + 'edit/').get_data(as_text=True))
    self.client.post(url + 'edit/', data={'name': 'Renamed', 'format': 'groups'})
    slam_db = slam_db.key.get(use_cache=False)
    self.assertEqual((slam_db.name, slam_db.format, slam_db.game), ('Renamed', 'double', 'double'))
    self.assertIn('Double elimination', self.client.get(url).get_data(as_text=True))

  def test_slam_site_picks_the_format_by_how_many_are_in(self):
    players = self.slam_players(8)
    ids = [user_db.key.id() for user_db in players]
    cases = (
      (3, 'auto', 'groups', [3]),
      (5, 'auto', 'groups', [5]),
      (6, 'auto', 'groups', [3, 3]),
      (7, 'auto', 'groups', [4, 3]),
      (8, 'auto', 'knockout', None),
      # A second bracket needs four players: three get a plain knockout.
      (3, 'double', 'knockout', None),
      (4, 'double', 'double', None),
      (8, 'groups', 'groups', [4, 4]),
    )
    for count, choice, game, groups in cases:
      slam_db = self.draw_slam(self.make_slam(players[:count], game=choice))
      self.run_tasks()
      self.assertEqual((slam_db.game, slam_db.draw.get('groups')), (game, groups), (count, choice))
      self.assertEqual(
        sorted(line for line in slam_db.draw['lines'] if line is not None), sorted(ids[:count])
      )
      if groups:
        # No byes in a group, and the two seeds head a group each when there are two.
        self.assertEqual(slam_db.draw['lines'][0], ids[0])
        self.assertEqual(slam_db.draw['lines'][groups[0] if len(groups) > 1 else 1], ids[1])
      self.assertEqual(self.client.get('/slam/%s/' % slam_db.ref).status_code, 200)
      self.login(self.admin)
      self.assertEqual(self.client.post('/slam/%s/delete/' % slam_db.ref).status_code, 302)

  def test_slam_group_draw_night(self):
    players = self.slam_players(7)
    alice, bob = players[0], players[1]
    slam_db = self.draw_time(self.make_slam(players, game='auto'))
    self.run_tasks()
    url = '/slam/%s/' % slam_db.ref
    # The show knows about the groups from the first press on.
    self.login(alice)
    self.client.get(url + 'state/')
    state = self.client.post(url + 'draw/').get_json()
    self.assertEqual((state['phase'], state['revealed'], state['total']), ('live', 1, 6))
    self.assertEqual(
      (state['groups'], state['group_names'], state['byes']),
      ([4, 3], ['Sampras Group', 'Agassi Group'], []),
    )
    self.assertEqual(state['steps'], [[[0, alice.key.id()], [4, bob.key.id()]]])
    before = len(self.heard)
    slam_db = self.draw_slam(slam_db, by=alice)
    self.run_tasks()
    # Everyone hears who is in their group, best seed first.
    drawn = [m for m in self.heard[before:] if 'βγήκαν τα Groups' in m.title]
    self.assertEqual(len(drawn), 7)
    group_a, group_b = self.slam_groups(slam_db)
    self.assertEqual(
      (len(group_a), len(group_b), group_a[0].key, group_b[0].key), (4, 3, alice.key, bob.key)
    )
    [message] = [m for m in drawn if m.to == 'bob']
    others = sorted(group_b[1:], key=lambda user_db: user_db.rank)
    self.assertIn(
      'Agassi Group: παίζεις με %s και %s.' % (others[0].nickname, others[1].nickname),
      message.body,
    )
    # The page: two tables, every match of the groups, and the semi-finals to come.
    page = self.client.get(url).get_data(as_text=True)
    self.assertEqual(
      (page.count('data-group-table='), page.count('id="mG0-'), page.count('id="mG1-')), (2, 6, 3)
    )
    for text in (
      'Sampras Group',
      'Agassi Group',
      'Knockout stage',
      'Semi-finals',
      'Οι αγώνες σου',
      'id="mS-0"',
      'id="mS-1"',
      'id="mF"',
    ):
      self.assertIn(text, page)
    self.assertEqual(page.count('bm bm-pending bm-mine'), 3)
    self.assertIn('"groups": [4, 3]', page)

  def test_slam_one_group_then_a_final(self):
    alice, bob, carol, dave = self.slam_players(4)
    slam_db, _ = self.playing_slam(4, game='groups', fee=10, prize='split')
    self.assertEqual((slam_db.game, slam_db.draw['groups']), ('groups', [4]))
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual(
      sorted(slots), ['F', 'G0-0-1', 'G0-0-2', 'G0-0-3', 'G0-1-2', 'G0-1-3', 'G0-2-3']
    )
    self.assertEqual([slots[key]['state'] for key in sorted(slots)], ['waiting'] + ['pending'] * 6)
    url = '/slam/%s/' % slam_db.ref
    # The match form knows every pair of the group.
    self.login(alice)
    form = self.client.get('/submit/?vs=%d' % bob.key.id()).get_data(as_text=True)
    self.assertIn('data-log-slam', form)
    self.assertEqual(
      form.split('SLAM_PAIRS')[1][:3000].count('"round": %s' % json.dumps('Group')), 6
    )
    # A group match counts like any Slam match; nobody goes through yet.
    self.submit(alice, alice, bob, 2, 1)
    self.assertIn('Μετράει για το Poures Open: Group.', self.flashes()[-1])
    match_db = self.model.Match.query().get()
    page = self.client.get('/match/%d/' % match_db.key.id()).get_data(as_text=True)
    self.assertIn('class="slam-label" href="%s"' % url, page)
    self.assertIn('Group', page.split('class="slam-label"')[1][:400])
    # Carol upsets Bob; everyone else loses to the better seed.
    self.submit(alice, alice, carol, 2, 0)
    self.submit(alice, alice, dave, 2, 0)
    self.submit(carol, carol, bob, 2, 1)
    self.submit(bob, bob, dave, 2, 0)
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual(slots['F']['state'], 'waiting')  # one group match to go
    self.login(alice)
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('Τα έπαιξες όλα στο Group. Περιμένεις να τελειώσουν και οι άλλοι.', page)
    self.assertNotIn('gt-mark-through', page)
    before = len(self.heard)
    self.submit(carol, carol, dave, 2, 0)
    # The table is final: the top two play the final, and they are told.
    self.assertEqual(self.slam_table(slam_db), [u.key.id() for u in (alice, carol, bob, dave)])
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual(
      (slots['F']['state'], slots['F']['a'], slots['F']['b']),
      ('pending', alice.key.id(), carol.key.id()),
    )
    told = self.heard[before:]
    self.assertEqual(
      sorted(m.to for m in told if 'επόμενος αντίπαλος' in m.title),
      sorted(m.to for m in told if 'Final' in m.body),
    )
    self.assertEqual(len([m for m in told if 'επόμενος αντίπαλος' in m.title]), 2)
    page = self.client.get(url).get_data(as_text=True)
    self.assertEqual(page.count('gt-mark-through'), 2)
    self.assertEqual(page.count('class="gt-through'), 2)
    self.assertIn('Knockout stage', page)
    # They met in the group already: their next match is the final.
    self.submit(carol, carol, alice, 2, 1)
    self.assertIn('Μετράει για το Poures Open: Final. Carol πήρε το Slam!', self.flashes()[-1])
    slam_db = slam_db.key.get(use_cache=False)
    self.assertEqual(
      (slam_db.status, slam_db.champion_key, slam_db.runner_up_key),
      ('finished', carol.key, alice.key),
    )
    self.assertEqual(len(slam_db.links['G0-0-2']), 1)
    self.assertEqual(len(slam_db.links['F']), 1)
    # 4 x 10: the runner-up's 30% to the ten is 10.
    import slam_store

    rows = slam_store.payments(slam_db)
    self.assertEqual(
      sorted((row['payer'], row['receiver'], row['amount']) for row in rows),
      sorted([(bob.key.id(), carol.key.id(), 10), (dave.key.id(), carol.key.id(), 10)]),
    )

  def test_slam_group_order_and_dropouts(self):
    slam_db, players = self.playing_slam(6, game='groups')
    alice, bob = players[0], players[1]
    (a1, a2, a3), (b1, b2, b3) = self.slam_groups(slam_db)
    self.assertEqual((a1.key, b1.key), (alice.key, bob.key))
    url = '/slam/%s/' % slam_db.ref
    # a2 wins a match and then leaves while the group is still on.
    self.submit(a2, a2, a3, 2, 0)
    self.login(a2)
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('Όσα έπαιξες στο Group μένουν', page)
    before = len(self.heard)
    self.client.post(url + 'dropout/', data={'reason': 'work'})
    self.run_tasks()
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual(slam_db.dropouts[str(a2.key.id())]['group'], True)
    # What was played stands; the match that was left is a win for Alice.
    self.assertEqual((slots['G0-1-2']['state'], slots['G0-1-2']['winner']), ('done', a2.key.id()))
    self.assertEqual(
      (slots['G0-0-1']['state'], slots['G0-0-1']['winner']), ('walkover', alice.key.id())
    )
    [message] = self.heard[before:]
    self.assertEqual(message.to, 'alice')
    self.assertIn('Το ματς σας στο Group μετράει για νίκη σου.', message.body)
    # a3 beats Alice: level on wins, so the match between them decides. The
    # one who left has a win too, but can't go through.
    self.submit(a3, a3, alice, 2, 1)
    self.assertEqual(self.slam_table(slam_db, 0), [a3.key.id(), alice.key.id(), a2.key.id()])
    # The other group goes by the seeds.
    self.submit(b1, b1, b2, 2, 0)
    self.submit(b1, b1, b3, 2, 0)
    first, second = sorted((b2, b3), key=lambda user_db: user_db.rank)
    self.submit(first, first, second, 2, 0)
    self.assertEqual(self.slam_table(slam_db, 1), [bob.key.id(), first.key.id(), second.key.id()])
    # Crossed semi-finals: each group's winner plays the other's runner-up.
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual(
      (slots['S-0']['a'], slots['S-0']['b'], slots['S-0']['state']),
      (a3.key.id(), first.key.id(), 'pending'),
    )
    self.assertEqual(
      (slots['S-1']['a'], slots['S-1']['b'], slots['S-1']['state']),
      (bob.key.id(), alice.key.id(), 'pending'),
    )
    page = self.client.get(url).get_data(as_text=True)
    self.assertEqual(page.count('gt-mark-through'), 4)
    self.assertIn('gt-gone', page)
    # Leaving after the groups keeps the place: the semi-final is a walkover.
    self.login(first)
    self.assertNotIn('Όσα έπαιξες στο Group μένουν', self.client.get(url).get_data(as_text=True))
    self.client.post(url + 'dropout/', data={'reason': 'away'})
    self.run_tasks()
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual(slam_db.dropouts[str(first.key.id())]['group'], False)
    self.assertEqual((slots['S-0']['state'], slots['S-0']['winner']), ('walkover', a3.key.id()))
    self.assertEqual(self.slam_table(slam_db, 1), [bob.key.id(), first.key.id(), second.key.id()])
    self.submit(bob, bob, alice, 2, 0)
    self.assertIn('Μετράει για το Poures Open: Semi-final. Bob προκρίνεται.', self.flashes()[-1])
    self.submit(bob, bob, a3, 2, 0)
    slam_db = slam_db.key.get(use_cache=False)
    self.assertEqual(
      (slam_db.status, slam_db.champion_key, slam_db.runner_up_key), ('finished', bob.key, a3.key)
    )

  def test_slam_double_elimination(self):
    import slams

    slam_db, players = self.playing_slam(4, game='double')
    alice, bob = players[0], players[1]
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual(sorted(slots), ['0-0', '0-1', '1-0', 'F', 'L0-0', 'L1-0'])
    url = '/slam/%s/' % slam_db.ref
    page = self.client.get(url).get_data(as_text=True)
    for text in (
      'Main bracket',
      'Second chance',
      'Όποιος χάνει στο Main bracket συνεχίζει εδώ.',
    ):
      self.assertIn(text, page)
    # The seeds win the first round: the two who lost aren't out, they meet
    # in the second bracket.
    a, b = self.slam_pair(slam_db, '0-0')
    c, d = self.slam_pair(slam_db, '0-1')
    lost_a, lost_b = (b if a.key == alice.key else a), (d if c.key == bob.key else c)
    self.submit(alice, alice, lost_a, 2, 0)
    self.assertIn(
      'Μετράει για το Poures Open: Main bracket, round 1. Alice προκρίνεται. %s συνεχίζει στο Second chance.'
      % lost_a.nickname,
      self.flashes()[-1],
    )
    self.submit(bob, bob, lost_b, 2, 0)
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual({slots['L0-0']['a'], slots['L0-0']['b']}, {lost_a.key.id(), lost_b.key.id()})
    self.assertEqual(slots['L0-0']['state'], 'pending')
    self.assertEqual(
      set(slams.alive(self.slam_rounds(slam_db), slam_db.dropped)), set(u.key.id() for u in players)
    )
    self.login(lost_a)
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('Second chance, round 1', page.split('slam-mine')[1][:1500])
    # A second defeat and you're out.
    self.submit(lost_a, lost_a, lost_b, 2, 1)
    slam_db, slots = self.slam_slots(slam_db)
    self.assertNotIn(lost_b.key.id(), slams.alive(self.slam_rounds(slam_db), slam_db.dropped))
    self.assertEqual(slots['L1-0']['state'], 'waiting')
    self.login(lost_b)
    self.assertNotIn('Δεν μπορείς να συνεχίσεις;', self.client.get(url).get_data(as_text=True))
    # Bob wins the main bracket; Alice drops to the second one and comes back.
    self.submit(bob, bob, alice, 2, 1)
    self.assertIn(
      'Main bracket final. Bob προκρίνεται. Alice συνεχίζει στο Second chance.',
      self.flashes()[-1],
    )
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual({slots['L1-0']['a'], slots['L1-0']['b']}, {lost_a.key.id(), alice.key.id()})
    self.assertEqual(
      (slots['F']['a'], slots['F']['b'], slots['F']['state']), (bob.key.id(), None, 'waiting')
    )
    self.submit(alice, alice, lost_a, 2, 0)
    self.assertIn('Second chance final. Alice προκρίνεται.', self.flashes()[-1])
    # One final between the winners of the two brackets, their second meeting.
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual(
      (slots['F']['a'], slots['F']['b'], slots['F']['state']),
      (bob.key.id(), alice.key.id(), 'pending'),
    )
    self.submit(alice, alice, bob, 2, 0)
    self.assertIn('Μετράει για το Poures Open: Final. Alice πήρε το Slam!', self.flashes()[-1])
    slam_db = slam_db.key.get(use_cache=False)
    self.assertEqual(
      (slam_db.status, slam_db.champion_key, slam_db.runner_up_key),
      ('finished', alice.key, bob.key),
    )
    self.assertEqual((len(slam_db.links['1-0']), len(slam_db.links['F'])), (1, 1))
    # The labels on the matches name the bracket.
    labels = self.client.get('/').get_data(as_text=True)
    for text in (
      'Main bracket, round 1',
      'Second chance, round 1',
      'Main bracket final',
      'Second chance final',
    ):
      self.assertIn(text, labels)

  def slam_rounds(self, slam_db):
    import slam_store

    return slam_store.bracket(slam_db.key.get(use_cache=False))

  def test_slam_replay_carries_on_through_the_matches(self):
    slam_db = self.make_slam(self.slam_players(4), game='groups')
    url = '/slam/%s/' % slam_db.ref
    alice, bob, carol, dave = self.alice, self.bob, self.carol, self.dave
    self.assertEqual(self.client.get(url + 'story/').status_code, 404)  # nothing drawn yet
    slam_db = self.draw_slam(slam_db)
    self.run_tasks()
    # Right after the draw the replay is the draw alone.
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('"story": null', page)
    self.assertIn('Δες την κλήρωση', page)
    [frame] = self.client.get(url + 'story/').get_json()['frames']
    self.assertEqual(
      (sorted(frame['boxes']), sorted(frame['tables']), frame['lit']),
      (['F', 'G0-0-1', 'G0-0-2', 'G0-0-3', 'G0-1-2', 'G0-1-3', 'G0-2-3'], ['0'], []),
    )
    # A match, one left in the middle and a drop-out: a frame each, in the
    # order they happened, with what changed on the page.
    self.submit(alice, alice, bob, 2, 0)
    self.submit(carol, carol, dave, 1, 1)
    self.login(dave)
    self.client.post(url + 'dropout/', data={'reason': 'chicken'})
    self.run_tasks()
    self.client.get('/signout/')
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('"story": "%sstory/"' % url, page)
    self.assertIn('Επανάληψη', page)
    self.assertIn('data-replay-skip', page)
    response = self.client.get(url + 'story/')
    self.assertEqual(response.headers['Cache-Control'], 'no-store')
    frames = response.get_json()['frames']
    self.assertEqual(len(frames), 4)
    # (Carol and Dave were drawn onto the last two lines, in either order.)
    third, fourth = self.slam_groups(slam_db)[0][2:]
    line = 2 if third.key == dave.key else 3
    self.assertEqual(
      [frame['lit'] for frame in frames],
      [[], ['G0-0-1'], ['G0-2-3'], sorted(['G0-0-%d' % line, 'G0-1-%d' % line, 'G0-2-3'])],
    )
    self.assertEqual(
      [frame.get('title') for frame in frames],
      [None, 'Alice 2–0 Bob', '%s 1–1 %s' % (third.nickname, fourth.nickname), 'Dave αποσύρθηκε'],
    )
    self.assertEqual(
      [frame.get('note') for frame in frames],
      [None, None, 'Έμεινε στη μέση', 'Τα υπόλοιπα ματς μετράνε νίκες για τους αντιπάλους'],
    )
    self.assertEqual(set(frame['kicker'] for frame in frames[1:]), {'Group'})
    self.assertTrue(all(frame['day'] for frame in frames[1:]))
    self.assertEqual(sorted(frames[1]['boxes']), ['G0-0-1'])
    self.assertEqual(sorted(frames[1]['tables']), ['0'])
    self.assertIn('id="mG0-0-1"', frames[1]['boxes']['G0-0-1'])
    self.assertNotIn('bm-tools', ''.join(frames[0]['boxes'].values()))
    # The table of each frame is the table of that moment.
    self.assertIn('gt-gone', frames[3]['tables']['0'])
    self.assertNotIn('gt-gone', frames[2]['tables']['0'])
    # A finished Slam ends on its final.
    slam_db = self.play_slam_out(slam_db)
    self.assertEqual(slam_db.status, 'finished')
    last = self.client.get(url + 'story/').get_json()['frames'][-1]
    self.assertEqual((last['lit'], last['kicker']), (['F'], 'Final'))
    self.assertIn('πήρε το Slam!', last['note'])

  def test_slam_demo_replay_and_formats(self):
    import slam_store

    players = self.slam_players(5)
    demo_db = self.draw_slam(self.make_slam(players, demo=True, game='auto'))
    self.assertEqual((demo_db.game, demo_db.draw['groups']), ('groups', [5]))
    url = '/slam/demo-%s/' % demo_db.token
    alice = players[0]
    # Pretend results on the group's boxes, each with its time.
    self.login(alice)
    page = self.client.get(url).get_data(as_text=True)
    self.assertEqual(
      page.split('slam-bracket')[0].split('slam-mine-many')[1].count('Δοκιμαστικό αποτέλεσμα'), 4
    )
    self.client.post(url + 'result/', data={'slot': 'G0-0-1', 'score': '2-1'})
    self.login(self.admin)
    self.client.post(url + 'result/', data={'slot': 'G0-1-2', 'score': '0-2'})
    demo_db, slots = self.slam_slots(demo_db)
    third = self.slam_groups(demo_db)[0][2]  # whoever was drawn onto the third line
    self.assertEqual([len(row) for rows in demo_db.results.values() for row in rows], [5, 5])
    self.assertEqual(
      (slots['G0-0-1']['winner'], slots['G0-1-2']['winner']), (alice.key.id(), third.key.id())
    )
    # The replay of a demo lives behind the same hard-to-guess address.
    frames = self.client.get(url + 'story/').get_json()['frames']
    self.assertEqual([frame['lit'] for frame in frames], [[], ['G0-0-1'], ['G0-1-2']])
    self.assertEqual(
      [frame.get('title') for frame in frames[1:]], ['Alice 2–1 Bob', '%s 2–0 Bob' % third.nickname]
    )
    self.assertEqual(self.client.get('/slam/%d/story/' % demo_db.key.id()).status_code, 404)
    # A demo made before results kept their time still plays back.
    demo_db.results = dict(
      (key, [row[:4] for row in rows]) for key, rows in demo_db.results.items()
    )
    demo_db.put()
    slam_store.forget()
    self.assertEqual(len(self.client.get(url + 'story/').get_json()['frames']), 3)
    self.assertEqual(self.model.Match.query().count(), 0)

  # The Race to the Poures Finals ---------------------------------------------------
  def race_rows(self, year):
    """{username: row} of a year's Race."""
    import slam_store

    return dict((row['player'].get().username, row) for row in slam_store.race(year))

  def race_names(self, page):
    """The names down the standings of a Race page."""
    board = page.split('rc-table')[1].split('</table>')[0]
    return re.findall(r'slam-who-name">(?:<span[^>]*>)?([^<]+)', board)

  def test_race_counts_every_set_won_in_its_year(self):
    self.submit(
      self.alice, self.alice, self.carol, 2, 0, day=date(2023, 12, 31)
    )  # the December before
    self.submit(self.alice, self.alice, self.bob, 2, 1, day=date(2024, 3, 1))
    self.submit(self.bob, self.bob, self.carol, 2, 0, day=date(2024, 11, 30))
    self.submit(
      self.carol, self.carol, self.alice, 3, 0, day=date(2024, 12, 1)
    )  # the Race is closed
    rows = self.race_rows(2024)
    self.assertEqual(
      [(rows[name]['matches'], rows[name]['sets']) for name in ('alice', 'bob', 'carol')],
      [(1, 2), (2, 3), (1, 0)],
    )
    # A lost set costs nothing: nobody goes below zero, and Carol's lost match leaves her at 0.
    self.assertEqual(rows['carol']['points'], 0)
    # A 2-0 is worth exactly what it moved the winner's Elo.
    last = self.model.Match.query(self.model.Match.date == date(2024, 11, 30)).get()
    one_set = rows['bob']['set_points'] - last.elo1_diff
    self.assertGreater(one_set, 15)  # his set off Alice, who was the stronger of the two by then
    # ... and a set between two players is worth the K factor to the two of them together.
    self.assertAlmostEqual(rows['alice']['set_points'] / 2 + one_set, self.config.K_FACTOR)
    # The standings count in whole points.
    self.assertEqual(
      [rows[name]['points'] for name in ('alice', 'bob')],
      [int(round(rows[name]['set_points'])) for name in ('alice', 'bob')],
    )
    self.assertEqual(self.race_rows(2023), {})
    # Nobody's Elo heard of it.
    elos = self.elos()
    page = self.client.get('/race/2024/').get_data(as_text=True)
    self.assertEqual(self.elos(), elos)
    self.assertIn('Race 2024', page)
    self.assertIn('Τελική κατάταξη', page)
    self.assertEqual(self.race_names(page), ['Bob', 'Alice', 'Carol'])
    # Each year with matches that counted has its Race; December alone is no Race.
    self.assertIn('href="/race/2024/"', self.client.get('/race/').get_data(as_text=True))
    self.assertEqual(self.client.get('/race/2023/').status_code, 404)
    self.assertEqual(self.client.get('/race/2099/').status_code, 404)
    self.client.get('/lang/en/')
    page = self.client.get('/race/2024/').get_data(as_text=True)
    self.assertIn('Race standings', page)
    self.assertNotIn('κατάταξη', page)

  def test_race_this_year_and_who_can_reach_the_finals(self):
    from unittest import mock
    import slam_store

    dave = self.make_user('dave')
    with mock.patch.object(slam_store, 'today', return_value=date(2024, 6, 1)):
      # Nothing played yet: the page is there, and a player can start it.
      page = self.client.get('/race/').get_data(as_text=True)
      self.assertIn('Race 2024', page)
      self.assertIn('Κανένας αγώνας ακόμα φέτος', page)
      self.assertNotIn('href="/submit/"', page.split('rc-board')[1])
      self.login(self.alice)
      self.assertIn(
        'href="/submit/"', self.client.get('/race/').get_data(as_text=True).split('rc-board')[1]
      )
      # Others have played and she hasn't: the page tells her how to get on it.
      self.submit(self.carol, self.carol, dave, 1, 0, day=date(2024, 3, 3))
      self.login(self.alice)
      self.assertIn(
        'Δεν έχεις παίξει ακόμα φέτος', self.client.get('/race/').get_data(as_text=True)
      )
      self.submit(self.alice, self.alice, self.bob, 2, 0, day=date(2024, 3, 1))
      self.submit(self.bob, self.bob, self.carol, 2, 1, day=date(2024, 3, 2))
      self.submit(self.alice, self.alice, dave, 2, 0, day=date(2024, 3, 4))
      self.login(self.alice)
      page = self.client.get('/race/').get_data(as_text=True)
      self.assertIn('Σε εξέλιξη', page)
      self.assertIn('Μένουν 182 μέρες', page)
      self.assertTrue(re.search('Είσαι στην κορυφή του Race με \\d+ πόντους\\.', page))
      self.assertEqual(self.race_names(page), ['Alice', 'Bob', 'Carol', 'Dave'])
      self.assertEqual(page.count('rc-me'), 1)
      self.login(self.bob)
      self.assertIn('Είσαι στη θέση 2 με', self.client.get('/race/').get_data(as_text=True))
      # Bob leaves the ranking and Carol is deleted: they keep their rows, not their places.
      bob = self.bob.key.get()
      bob.clubs = []
      bob.put()
      self.carol.key.delete()
      page = self.client.get('/race/').get_data(as_text=True)
      self.assertEqual(page.count('rc-out'), 2)
      self.assertIn('Αποσυρμένος', page)
      self.assertIn('Πρώην μέλος', page)
      self.assertNotIn('Είσαι στη θέση', page)
      self.assertEqual(re.findall(r'rc-badge">([^<]+)', page), ['1', '–', '–', '2'])
    # December: the Race is closed and stays up until the next one starts.
    with mock.patch.object(slam_store, 'today', return_value=date(2024, 12, 5)):
      page = self.client.get('/race/').get_data(as_text=True)
      self.assertIn('Race 2024', page)
      self.assertIn('Τελική κατάταξη', page)
      self.assertNotIn('Μένουν', page)
    # A year later it is history, and stays as it was played.
    with mock.patch.object(slam_store, 'today', return_value=date(2025, 2, 1)):
      self.assertIn('Race 2025', self.client.get('/race/').get_data(as_text=True))
      page = self.client.get('/race/2024/').get_data(as_text=True)
      self.assertEqual(re.findall(r'rc-badge">([^<]+)', page), ['1', '2', '3', '4'])
      self.assertNotIn('rc-out', page)

  def test_race_slam_bonus(self):
    from unittest import mock
    import slam_race
    import slam_store

    slam_db, players = self.playing_slam(4)
    alice, bob = players[0], players[1]
    self.assertIn(
      'μετράει και για το Race', self.client.get('/slam/%s/' % slam_db.ref).get_data(as_text=True)
    )
    # The draw was five days ago; the semi-finals four days ago, the final the day before yesterday.
    slam_db = slam_db.key.get(use_cache=False)
    back = timedelta(days=5)
    slam_db.populate(
      draw_at=slam_db.draw_at - back,
      draw_started=slam_db.draw_started - back,
      draw_done=slam_db.draw_done - back,
    )
    slam_db.put()
    for key in ('0-0', '0-1'):
      first, second = sorted(
        self.slam_pair(slam_db, key), key=lambda user_db: slam_db.entrants.index(user_db.key.id())
      )
      self.submit(first, first, second, 2, 0, day=date.today() - timedelta(days=4))
    self.assertEqual(slam_store.race_results(), [])  # nothing before the final
    final_day = date.today() - timedelta(days=2)
    self.submit(alice, alice, bob, 2, 1, day=final_day)
    slam_db = slam_db.key.get(use_cache=False)
    self.assertEqual((slam_db.status, slam_db.champion_key), ('finished', alice.key))
    self.assertNotIn(
      'μετράει και για το Race', self.client.get('/slam/%s/' % slam_db.ref).get_data(as_text=True)
    )
    # It ended on the day of the final, whenever that was logged.
    ((day, found_db, places),) = slam_store.race_results()
    self.assertEqual((day, found_db.key), (final_day, slam_db.key))
    self.assertEqual(sorted(places.values()), ['champion', 'runner_up', 'semi', 'semi'])
    self.assertEqual((places[alice.key], places[bob.key]), ('champion', 'runner_up'))
    # The whole year counts here, so the test doesn't mind the day it runs.
    with (
      mock.patch.object(slam_race, 'END', (12, 31)),
      mock.patch.object(slam_store, 'today', return_value=final_day),
    ):
      rows = self.race_rows(final_day.year)
      self.assertEqual([rows[user_db.username]['bonus'] for user_db in players], [150, 90, 45, 45])
      self.assertEqual(rows['alice']['points'], int(round(rows['alice']['set_points'] + 150)))
      self.assertEqual(list(rows)[:2], ['alice', 'bob'])
      page = self.client.get('/race/').get_data(as_text=True)
      self.assertIn('Τα μπόνους των Slam', page)
      self.assertEqual(len(re.findall(r'rc-bonus"', page)), 4)
      self.assertIn('Poures Open', page)
      self.assertIn('+150', page)
    # Take the final away and the bonuses go with it.
    self.login(self.admin)
    final_db = self.model.Match.query(self.model.Match.date == final_day).get()
    final_db.key.delete()
    slam_store.match_deleted(final_db.key.id())
    self.run_tasks()
    self.assertEqual(slam_store.race_results(), [])

  def test_race_gets_nothing_from_a_demo_slam(self):
    import slam_store

    players = self.slam_players(4)
    demo_db = self.draw_slam(self.make_slam(players, demo=True))
    url = '/slam/demo-%s/' % demo_db.token
    self.assertNotIn('μετράει και για το Race', self.client.get(url).get_data(as_text=True))
    self.login(self.admin)
    for key in ('0-0', '0-1', '1-0'):
      self.client.post(url + 'result/', data={'slot': key, 'score': '2-0'})
    demo_db = demo_db.key.get(use_cache=False)
    self.assertEqual(demo_db.status, 'finished')
    self.assertEqual(slam_store.race_results(), [])
    self.assertEqual(slam_store.race(slam_store.today().year), [])

  ###########################################################################
  # The Poures Finals: a Slam for the best of a year's Race
  ###########################################################################
  def on_day(self, day):
    """`with self.on_day(day):` the site believes it is that day in Greece."""
    from unittest import mock
    import slam_store

    return mock.patch.object(slam_store, 'today', return_value=day)

  def fix_race(self, year, user_dbs):
    """From now on the Race of `year` stands in this order, the first with
    the most points, without a match played. Returns its rows: reorder them
    to move the Race."""
    from unittest import mock
    import slam_store

    table = [
      dict(player=user_db.key, points=0, set_points=0.0, bonus=0, sets=0, matches=10, slams=[])
      for user_db in user_dbs
    ]

    def standings(found):
      if found != year:
        return real(found)
      for place, row in enumerate(table):
        row.update(points=200 - 10 * place, set_points=200.0 - 10 * place, sets=20 - place)
      return table

    real = slam_store.race
    patcher = mock.patch.object(slam_store, 'race', side_effect=standings)
    patcher.start()
    self.addCleanup(patcher.stop)
    return table

  def make_finals(self, places=4, by=None, demo=False, confirm=(), name='Poures Finals 2024'):
    """The Finals set up with the form by `by` (the admin), with `confirm`
    having said yes. For a day of their season (on_day)."""
    from datetime import datetime
    import slam_store

    self.login(by or self.admin)
    when = slam_store.to_local(datetime.utcnow() + timedelta(days=3)).strftime('%Y-%m-%dT%H:%M')
    data = {
      'finals': '1',
      'name': name,
      'fee': '0',
      'prize': 'winner',
      'draw_at': when,
      'places': str(places),
    }
    if demo:
      data['demo'] = 'y'
    response = self.client.post('/slam/new/', data=data)
    self.assertEqual(response.status_code, 302, response.get_data(as_text=True)[-3000:])
    finals_db = slam_store.demo() if demo else slam_store.running_finals()
    for user_db in confirm:
      self.login(user_db)
      self.assertEqual(self.client.post('/slam/%s/join/' % finals_db.ref).status_code, 302)
    return finals_db.key.get(use_cache=False)

  def heard_since(self, before):
    """[(who, subject)] of the emails sent after the first `before`."""
    return [(message.to, message.title) for message in self.heard[before:]]

  def test_finals_are_set_up_in_the_run_up(self):
    from datetime import datetime
    import slam_store

    alice, bob, carol, dave, eve = players = self.slam_players(5)
    captain = self.make_user('zoe')
    captain.owns = ['tennis']
    captain.put()
    # The Race of 2024, by the sets each of them won: Alice, Bob, Carol, Dave, Eve.
    for day, (winner, loser, sets) in enumerate(
      [
        (alice, bob, 2),
        (alice, carol, 2),
        (alice, dave, 2),
        (bob, carol, 2),
        (bob, dave, 2),
        (carol, dave, 2),
        (dave, eve, 1),
      ],
      1,
    ):
      self.submit(winner, winner, loser, sets, 0, day=date(2024, 3, day))
    self.assertEqual(slam_store.race_order(2024), [user_db.key.id() for user_db in players])
    when = slam_store.to_local(datetime.utcnow() + timedelta(days=3)).strftime('%Y-%m-%dT%H:%M')
    data = {
      'finals': '1',
      'name': 'Poures Finals',
      'fee': '0',
      'prize': 'winner',
      'draw_at': when,
      'places': '4',
    }

    # Before November nothing says "Finals" to whoever runs the Slams.
    with self.on_day(date(2024, 10, 31)):
      self.login(captain)
      self.assertNotIn('finals=1', self.client.get('/slams/').get_data(as_text=True))
      page = self.client.get('/slam/new/?finals=1').get_data(as_text=True)
      self.assertIn('Τα Finals στήνονται από την 1η Νοεμβρίου ως το τέλος Ιανουαρίου.', page)
      self.assertNotIn('name="draw_at"', page)
      self.assertEqual(self.client.post('/slam/new/', data=data).status_code, 200)
      self.assertEqual(slam_store.all_slams(), [])

    with self.on_day(date(2024, 11, 10)):
      # The run-up: the way to set them up is on the Slam list and on the Race, for whoever runs the Slams.
      self.login(alice)
      self.assertNotIn('finals=1', self.client.get('/slams/').get_data(as_text=True))
      self.assertNotIn('finals=1', self.client.get('/race/').get_data(as_text=True))
      self.assertEqual(self.client.get('/slam/new/?finals=1').status_code, 403)
      self.login(captain)
      self.assertIn('/slam/new/?finals=1', self.client.get('/slams/').get_data(as_text=True))
      page = self.client.get('/race/').get_data(as_text=True)
      self.assertIn('/slam/new/?finals=1', page)
      self.assertEqual(
        re.findall(r'rc-line rc-line-(\d)', page), ['4']
      )  # five in it: the 8 has nobody under it
      page = self.client.get('/slam/new/?finals=1').get_data(as_text=True)
      self.assertIn('Τα Finals του Race 2024', page)
      self.assertIn('value="%s"' % slam_store.finals_name(2024), page)
      self.assertIn('name="finals" value="1"', page)
      self.assertTrue(re.search(r'name="places" value="4" checked', page))
      self.assertNotIn('name="format"', page)
      # A Slam that is on doesn't stand in their way.
      slam_db = self.make_slam([alice, bob, carol])
      self.run_tasks()
      before = len(self.heard)
      finals_db = self.make_finals(4, by=captain)
      self.run_tasks()
      self.assertIn('Το Poures Finals 2024 στήθηκε. Οι παίχτες μόλις το έμαθαν.', self.flashes())
      self.assertEqual(
        (finals_db.finals_year, finals_db.places, finals_db.format, finals_db.demo),
        (2024, 4, 'groups', False),
      )
      self.assertEqual(
        (slam_store.running().key, slam_store.running_finals().key), (slam_db.key, finals_db.key)
      )
      # Everyone hears that they are coming; nobody is called for a place while the Race is on.
      told = dict(self.heard_since(before))
      self.assertEqual(set(told.values()), {'Έρχεται το Poures Finals 2024'})
      self.assertTrue({'alice', 'bob', 'carol', 'dave', 'eve'} <= set(told))
      self.assertIn('Παίζουν οι 4 πρώτοι του Race.', self.heard[-1].body)
      self.assertEqual(finals_db.invited, [])
      # Once a year.
      response = self.client.post('/slam/new/', data=data)
      self.assertEqual(response.status_code, 200)
      self.assertIn('Τα Finals του Race 2024 έχουν ήδη στηθεί.', response.get_data(as_text=True))
      self.assertNotIn('finals=1', self.client.get('/slams/').get_data(as_text=True))
      # The Slam list and the Race link to them, and the Race draws the one line they have.
      self.assertIn('slam-now-finals', self.client.get('/slams/').get_data(as_text=True))
      page = self.client.get('/race/').get_data(as_text=True)
      self.assertIn('slam-now-finals', page)
      self.assertIn('οι 4 πρώτοι στις 30 Νοεμβρίου παίζουν τα Finals', page)
      # The header keeps the Slam that is on until the Race closes.
      self.assertEqual(slam_store.current().key, slam_db.key)
      self.assertIn('<span class="tabbar-label">Slam</span>', page)
      # The size can still change, and so can the time: never to a day before the Race closes.
      self.login(captain)
      edit = '/slam/%s/edit/' % finals_db.ref
      page = self.client.get(edit).get_data(as_text=True)
      self.assertTrue(re.search(r'name="places" value="4" checked', page))
      self.assertNotIn('name="format"', page)
      self.assertEqual(
        self.client.post(edit, data=dict(data, name='Poures Finals 2024', places='8')).status_code,
        302,
      )
      finals_db = finals_db.key.get(use_cache=False)
      self.assertEqual(
        (finals_db.places, finals_db.format, len(slam_store.holders(finals_db))), (8, 'groups', 5)
      )
      self.assertEqual(
        re.findall(r'rc-line rc-line-(\d)', self.client.get('/race/').get_data(as_text=True)), []
      )

    # January: the Finals of last year's Race can still be set up. From February no more.
    finals_db.key.delete()
    slam_store.forget()
    with self.on_day(date(2025, 1, 31)):
      self.login(captain)
      page = self.client.get('/slam/new/?finals=1').get_data(as_text=True)
      self.assertIn('value="%s"' % slam_store.finals_name(2024), page)
      self.assertIn('name="draw_at"', page)
    with self.on_day(date(2025, 2, 1)):
      self.assertNotIn(
        'name="draw_at"', self.client.get('/slam/new/?finals=1').get_data(as_text=True)
      )

    # The draw is for after the Race: a time before December 1 is turned down.
    this_year = date.today().year
    with self.on_day(date(this_year + 1, 11, 10)):
      response = self.client.post('/slam/new/', data=data)
      self.assertEqual(response.status_code, 200)
      self.assertIn(
        'Η κλήρωση των Finals γίνεται από την 1η Δεκεμβρίου, όταν έχει κλείσει το Race.',
        response.get_data(as_text=True),
      )
      self.assertIsNone(slam_store.running_finals())

  def test_finals_places_go_down_the_race(self):
    from datetime import datetime
    import slam_store

    alice, bob, carol, dave, eve, frank = players = self.slam_players(6)
    table = self.fix_race(2024, players)

    def ids(*user_dbs):
      return [user_db.key.id() for user_db in user_dbs]

    with self.on_day(date(2024, 11, 10)):
      finals_db = self.make_finals(4)
      self.run_tasks()
      url = '/slam/%s/' % finals_db.ref
      # The four best of the Race hold the places, as it stands; the next two are in line.
      self.assertEqual(slam_store.holders(finals_db), ids(alice, bob, carol, dave))
      page = self.client.get(url).get_data(as_text=True)
      self.assertIn('Ποιοι προκρίνονται', page)
      self.assertIn('Το Race κλείνει στις 30 Νοεμβρίου', page)
      self.assertIn('0 από 4 επιβεβαίωσαν', page)
      field = page.split('id="players"')[1].split('</section>')[0]
      self.assertEqual(re.findall(r'slam-field-place"[^>]*>(\d+)<', field), ['1', '2', '3', '4'])
      self.assertEqual(
        re.findall(r'slam-who-name">(?:<span[^>]*>)?([^<]+)', field),
        ['Alice', 'Bob', 'Carol', 'Dave'],
      )
      self.assertIn('<b>Eve</b>, <b>Frank</b>', field)
      self.assertIn('200 πόντοι', field)
      # A place can be confirmed before the Race closes...
      self.login(alice)
      page = self.client.get(url).get_data(as_text=True)
      self.assertIn('Είσαι στη θέση 1 του Race, μέσα στους 4 που προκρίνονται', page)
      self.client.post(url + 'join/')
      self.assertIn('Είσαι μέσα', self.client.get(url).get_data(as_text=True))
      # ... by whoever holds one, and by nobody else.
      self.login(eve)
      page = self.client.get(url).get_data(as_text=True)
      self.assertIn('Στα Finals παίζουν οι 4 πρώτοι του Race.', page)
      self.assertIn('Εσύ είσαι στη θέση 5.', page)
      self.assertNotIn('/join/', page)
      self.flashes()
      self.client.post(url + 'join/')
      self.assertEqual(self.flashes(), ['Στα Finals παίζουν οι 4 πρώτοι του Race.'])
      self.assertEqual(finals_db.key.get(use_cache=False).signed, ids(alice))
      # Nobody is called for a place yet, and there is nothing to draw.
      self.assertEqual(finals_db.key.get(use_cache=False).invited, [])
      self.login(self.admin)
      page = self.client.get(url).get_data(as_text=True)
      self.assertIn('Η κλήρωση των Finals γίνεται από την 1η Δεκεμβρίου', page)
      self.assertNotIn('/start/', page)
      self.client.post(url + 'start/')
      self.assertEqual(
        self.flashes(),
        ['Η κλήρωση των Finals γίνεται από την 1η Δεκεμβρίου, όταν έχει κλείσει το Race.'],
      )
      self.assertGreater(finals_db.key.get(use_cache=False).draw_at, datetime.utcnow())
      # The Race moves before it closes: Eve passes Dave, and his place is hers.
      table[3], table[4] = table[4], table[3]
      finals_db = finals_db.key.get(use_cache=False)
      self.assertEqual(slam_store.holders(finals_db), ids(alice, bob, carol, eve))
      field = (
        self.client.get(url).get_data(as_text=True).split('id="players"')[1].split('</section>')[0]
      )
      self.assertIn('<b>Dave</b>, <b>Frank</b>', field)

    # December 1: the Race is closed, and whoever holds a place is called to confirm it.
    with self.on_day(date(2024, 12, 1)):
      before = len(self.heard)
      self.login(self.admin)
      self.assertEqual(
        self.client.get('/admin/cron/slam/').get_data(as_text=True),
        'cron.slam nudged=0 called=3 asked=0',
      )
      self.run_tasks()
      self.assertEqual(
        sorted(self.heard_since(before)),
        [(name, 'Poures Finals 2024: προκρίθηκες!') for name in ('bob', 'carol', 'eve')],
      )
      self.assertEqual(
        self.client.get('/admin/cron/slam/').get_data(as_text=True),
        'cron.slam nudged=0 called=0 asked=0',
      )
      page = self.client.get(url).get_data(as_text=True)
      self.assertIn('Ποιοι προκρίθηκαν', page)
      self.assertNotIn('Το Race κλείνει', page)
      # The header's place is the Finals' now.
      home = self.client.get('/').get_data(as_text=True)
      self.assertIn('<span class="tabbar-icon"><span class="bi bi-award"></span></span>', home)
      self.assertIn('<span class="tabbar-label">Finals</span>', home)
      self.assertTrue(self.client.get('/slam/').headers['Location'].endswith(url))
      # Bob says no: his place goes down the Race to Dave, who is told.
      before = len(self.heard)
      self.login(bob)
      page = self.client.get(url).get_data(as_text=True)
      self.assertIn('Προκρίθηκες: τελείωσες στη θέση 2 του Race.', page)
      self.flashes()
      self.client.post(url + 'leave/')
      self.assertEqual(
        self.flashes(),
        ['Εντάξει, δεν παίζεις στο Poures Finals 2024. Η θέση σου πάει στον επόμενο του Race.'],
      )
      self.run_tasks()
      self.assertEqual(self.heard_since(before), [('dave', 'Poures Finals 2024: προκρίθηκες!')])
      finals_db = finals_db.key.get(use_cache=False)
      self.assertEqual(slam_store.holders(finals_db), ids(alice, carol, eve, dave))
      # A "no" is for good: he can't take the place back himself.
      page = self.client.get(url).get_data(as_text=True)
      self.assertIn('Είπες ότι δεν θα παίξεις', page)
      self.assertNotIn('/join/', page)
      self.client.post(url + 'join/')
      self.assertEqual(finals_db.key.get(use_cache=False).signed, ids(alice))
      self.login(dave)
      self.assertIn(
        'Πήρες θέση: κάποιος πιο πάνω στο Race είπε όχι.',
        self.client.get(url).get_data(as_text=True),
      )
      # Whoever runs the Finals can take a "no" back, and say it for a player.
      self.assertEqual(
        self.client.post(url + 'back/', data={'user_id': bob.key.id()}).status_code, 403
      )
      self.login(self.admin)
      page = self.client.get(url).get_data(as_text=True)
      self.assertIn('Είπαν όχι', page)
      self.assertIn('/back/', page)
      self.client.post(url + 'back/', data={'user_id': bob.key.id()})
      self.assertEqual(
        slam_store.holders(finals_db.key.get(use_cache=False)), ids(alice, bob, carol, eve)
      )
      self.client.post(url + 'leave/', data={'user_id': bob.key.id()})
      self.assertEqual(
        slam_store.holders(finals_db.key.get(use_cache=False)), ids(alice, carol, eve, dave)
      )
      # Carol is confirmed by the admin and Dave by himself. Eve never answers.
      self.client.post(url + 'join/', data={'user_id': carol.key.id()})
      self.login(dave)
      self.client.post(url + 'join/')
      self.run_tasks()
      finals_db = finals_db.key.get(use_cache=False)
      self.assertEqual(finals_db.signed, ids(alice, carol, dave))
      self.assertIn('3 από 4 επιβεβαίωσαν', self.client.get(url).get_data(as_text=True))
      self.assertEqual(
        self.heard_since(before), [('dave', 'Poures Finals 2024: προκρίθηκες!')]
      )  # nobody was called twice
      # The Race is closed and three are in: whoever runs the Finals can start the draw.
      self.login(self.admin)
      page = self.client.get(url).get_data(as_text=True)
      self.assertIn('/start/', page)
      self.assertIn('Παίζουν οι 4 πρώτοι του Race 2024.', page)

    # The draw: whoever confirmed, in the order of the Race. Three of them: one group, then a final.
    finals_db = self.draw_slam(finals_db)
    self.run_tasks()
    self.assertEqual(finals_db.entrants, ids(alice, carol, dave))
    self.assertEqual((finals_db.game, finals_db.draw['groups']), ('groups', [3]))
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('👑', page)
    self.assertIn('href="/race/2024/"', page)
    self.assertIn(
      'Παίζουν οι καλύτεροι του Race 2024: όσοι προκρίθηκαν και το επιβεβαίωσαν πριν την κλήρωση.',
      page,
    )
    self.assertNotIn('μετράει και για το Race', page)
    # Played like any Slam. Its champion gets the trophy of the Finals, and no Race gets a bonus from it.
    self.submit(alice, alice, carol, 2, 0)
    self.submit(alice, alice, dave, 2, 0)
    self.submit(carol, carol, dave, 2, 0)
    self.submit(alice, alice, carol, 2, 1)
    finals_db = finals_db.key.get(use_cache=False)
    self.assertEqual(
      (finals_db.status, finals_db.champion_key, finals_db.runner_up_key),
      ('finished', alice.key, carol.key),
    )
    self.assertEqual(slam_store.race_results(), [])
    self.assertIn(
      '<span class="bi bi-award-fill"></span> <span>Poures Finals 2024</span>',
      self.client.get('/alice/').get_data(as_text=True),
    )
    self.assertIn(
      '<span class="bi bi-award-fill"></span> Alice',
      self.client.get('/slams/').get_data(as_text=True),
    )

  def test_finals_of_eight_play_two_groups(self):
    import slam_store
    import slams

    players = self.slam_players(8) + [self.make_user('ivan'), self.make_user('judy')]
    self.fix_race(2024, players)
    ids = [user_db.key.id() for user_db in players]
    with self.on_day(date(2024, 12, 2)):
      finals_db = self.make_finals(8, confirm=players[:8])
      url = '/slam/%s/' % finals_db.ref
      # The ninth of the Race has no place to confirm.
      self.login(players[8])
      self.client.post(url + 'join/')
      finals_db = finals_db.key.get(use_cache=False)
      self.assertEqual(finals_db.signed, ids[:8])
      page = self.client.get(url).get_data(as_text=True)
      self.assertIn('8 από 8 επιβεβαίωσαν', page)
      self.assertIn('Με 8 παίχτες: δύο Groups', page)
      self.assertIn('Οι 2 πρώτοι του Race μπαίνουν σε διαφορετικό Group', page)
      self.assertIn('Εσύ είσαι στη θέση 9.', page)
    # Like the real thing: two groups of four, the two best of the Race apart, then semi-finals and a final.
    finals_db = self.draw_slam(finals_db)
    self.assertEqual(finals_db.entrants, ids[:8])
    self.assertEqual((finals_db.draw['groups'], finals_db.draw['seeds']), ([4, 4], ids[:2]))
    first, second = self.slam_groups(finals_db)
    self.assertIn(players[0].key, [user_db.key for user_db in first])
    self.assertIn(players[1].key, [user_db.key for user_db in second])
    parts = [slot['part'] for slot in slams.all_slots(slam_store.bracket(finals_db))]
    self.assertEqual((parts.count('group'), parts.count('main'), parts.count('final')), (12, 2, 1))

  def test_finals_beside_a_slam_that_is_still_on(self):
    import slam_store

    slam_db, players = self.playing_slam(4)  # Poures Open: its semi-finals are due
    self.fix_race(2024, players)
    with self.on_day(date(2024, 12, 2)):
      finals_db = self.make_finals(4, confirm=players)
    finals_db = self.draw_slam(finals_db)
    self.run_tasks()
    self.assertEqual(finals_db.draw['groups'], [4])
    # Both are on. The header's place is the Finals', and each page has the way to the other.
    self.assertEqual(
      (slam_store.running().key, slam_store.running_finals().key, slam_store.current().key),
      (slam_db.key, finals_db.key, finals_db.key),
    )
    page = self.client.get('/slam/%s/' % finals_db.ref).get_data(as_text=True)
    self.assertIn('Poures Open', page.split('slam-beside')[1][:500])
    page = self.client.get('/slam/%s/' % slam_db.ref).get_data(as_text=True)
    self.assertIn('Poures Finals 2024', page.split('slam-beside')[1][:500])
    page = self.client.get('/slams/').get_data(as_text=True)
    self.assertIn('slam-now-finals', page)
    self.assertIn('Poures Open', page)
    # Two players who are due to meet in both: the form names the one their match counts for, the first drawn.
    first, second = self.slam_pair(slam_db, '0-0')
    pair = {first.key.urlsafe().decode(), second.key.urlsafe().decode()}
    self.login(first)
    form = self.client.get('/submit/').get_data(as_text=True)
    pairs = json.loads(re.search(r'SLAM_PAIRS = (\[.*?\]);', form, re.S).group(1))
    names = [found['name'] for found in pairs]
    self.assertEqual((names.count('Poures Open'), names.count('Poures Finals 2024')), (2, 4))
    self.assertEqual(
      [found['name'] for found in pairs if set(found['keys']) == pair], ['Poures Open']
    )
    # Their match counts for the Slam, and the next one for the Finals.
    self.flashes()
    self.submit(first, first, second, 2, 0)
    self.assertIn('Poures Open', self.flashes()[-1])
    slam_db, slots = self.slam_slots(slam_db)
    finals_db, finals_slots = self.slam_slots(finals_db)
    key = next(
      key
      for key, slot in finals_slots.items()
      if {slot['a'], slot['b']} == {first.key.id(), second.key.id()}
    )
    self.assertEqual((slots['0-0']['state'], finals_slots[key]['state']), ('done', 'pending'))
    self.submit(first, first, second, 2, 1)
    self.assertIn('Poures Finals 2024', self.flashes()[-1])
    slam_db, slots = self.slam_slots(slam_db)
    finals_db, finals_slots = self.slam_slots(finals_db)
    self.assertEqual(
      (slots['0-0']['sets_a'] + slots['0-0']['sets_b'], finals_slots[key]['state']), (2, 'done')
    )
    # One match, one tournament.
    self.assertEqual((len(slam_store_ids(slam_db)), len(slam_store_ids(finals_db))), (1, 1))
    self.assertEqual(slam_store_ids(slam_db) & slam_store_ids(finals_db), set())
    # "Log the match" on the page of the Finals: the match is for the Finals first.
    third, fourth = self.slam_pair(slam_db, '0-1')
    pair = {third.key.urlsafe().decode(), fourth.key.urlsafe().decode()}
    self.login(third)
    page = self.client.get('/slam/%s/' % finals_db.ref).get_data(as_text=True)
    link = '/submit/?vs=%d&amp;slam_id=%d' % (fourth.key.id(), finals_db.key.id())
    self.assertIn(link, page)
    form = self.client.get(link.replace('&amp;', '&')).get_data(as_text=True)
    self.assertIn('name="slam_id" value="%d"' % finals_db.key.id(), form)
    pairs = json.loads(re.search(r'SLAM_PAIRS = (\[.*?\]);', form, re.S).group(1))
    self.assertEqual(
      [found['name'] for found in pairs if set(found['keys']) == pair], ['Poures Finals 2024']
    )
    self.flashes()
    self.submit(third, third, fourth, 2, 0, slam_id=finals_db.key.id())
    self.assertIn('Poures Finals 2024', self.flashes()[-1])
    slam_db, slots = self.slam_slots(slam_db)
    finals_db, finals_slots = self.slam_slots(finals_db)
    key = next(
      key
      for key, slot in finals_slots.items()
      if {slot['a'], slot['b']} == {third.key.id(), fourth.key.id()}
    )
    self.assertEqual((slots['0-1']['state'], finals_slots[key]['state']), ('pending', 'done'))
    # From anywhere else their next match is for the Slam, which was drawn first.
    self.submit(third, third, fourth, 2, 1)
    self.assertIn('Poures Open', self.flashes()[-1])
    slam_db, slots = self.slam_slots(slam_db)
    self.assertEqual(slots['0-1']['state'], 'done')

  def test_finals_demo_takes_the_race_as_it_stands(self):
    from datetime import datetime
    import slam_store

    players = self.slam_players(5)
    self.fix_race(2024, players)
    ids = [user_db.key.id() for user_db in players]
    when = slam_store.to_local(datetime.utcnow() + timedelta(days=3)).strftime('%Y-%m-%dT%H:%M')
    data = {
      'finals': '1',
      'name': 'Poures Finals 2024',
      'fee': '0',
      'prize': 'winner',
      'draw_at': when,
      'places': '4',
    }
    # Out of season an admin can only rehearse them, with the last Race.
    with self.on_day(date(2025, 6, 1)):
      self.login(self.admin)
      page = self.client.get('/slam/new/?finals=1').get_data(as_text=True)
      self.assertIn('value="%s"' % slam_store.finals_name(2024), page)
      self.assertIn('Τα Finals στήνονται από την 1η Νοεμβρίου ως το τέλος Ιανουαρίου.', page)
      self.assertTrue(re.search(r'<input checked[^>]*name="demo"', page))
      response = self.client.post('/slam/new/', data=data)
      self.assertEqual(response.status_code, 200)
      self.assertEqual(slam_store.all_slams(), [])
    # In the run-up the Race is still on: the real Finals wait for it, their demo doesn't.
    with self.on_day(date(2024, 11, 10)):
      demo_db = self.make_finals(4, demo=True)
      self.run_tasks()
      self.assertEqual(self.heard, [])
      self.assertEqual((demo_db.demo, demo_db.finals_year, demo_db.format), (True, 2024, 'groups'))
      self.assertEqual(
        (slam_store.finals(2024), slam_store.finals(2024, demo=True).key), (None, demo_db.key)
      )
      self.assertEqual(slam_store.holders(demo_db), ids[:4])
      url = '/slam/demo-%s/' % demo_db.token
      page = self.client.get(url).get_data(as_text=True)
      self.assertIn('Ποιοι προκρίθηκαν', page)
      self.assertNotIn('Το Race κλείνει', page)
      # Nothing links to it and the header knows nothing of it.
      self.assertIsNone(slam_store.current())
      self.login(players[0])
      for path in ('/slams/', '/race/', '/'):
        self.assertNotIn(demo_db.token, self.client.get(path).get_data(as_text=True))
      self.assertNotIn('slam-now-finals', self.client.get('/slams/').get_data(as_text=True))
      # The admin answers for the players and starts the draw, there and then.
      self.login(self.admin)
      for user_db in players[:3]:
        self.client.post(url + 'join/', data={'user_id': user_db.key.id()})
      self.flashes()
      self.client.post(url + 'start/')
      self.assertEqual(self.flashes(), ['Ήρθε η ώρα της κλήρωσης.'])
      demo_db = self.draw_slam(demo_db)
      self.run_tasks()
      self.assertEqual(demo_db.entrants, ids[:3])
      self.assertEqual(self.heard, [])
      # The real ones are still there to set up.
      self.assertIn('/slam/new/?finals=1', self.client.get('/slams/').get_data(as_text=True))
      finals_db = self.make_finals(4)
      self.assertEqual((finals_db.demo, finals_db.finals_year), (False, 2024))

  def test_slam_speed_up_before_the_finals(self):
    slam_db, players = self.playing_slam(4)
    self.run_tasks()

    def cron(day):
      self.login(self.admin)
      with self.on_day(day):
        line = self.client.get('/admin/cron/slam/').get_data(as_text=True)
        self.run_tasks()
      return line

    before = len(self.heard)
    self.assertEqual(cron(date(2024, 10, 31)), 'cron.slam nudged=0 called=0 asked=0')
    self.assertEqual(self.heard_since(before), [])
    # November 1: whoever has a Slam match to play hears that the Finals are coming. Once that day.
    self.assertEqual(cron(date(2024, 11, 1)), 'cron.slam nudged=4 called=0 asked=0')
    self.assertEqual(
      sorted(self.heard_since(before)),
      [(name, 'Poures Open: τα Finals πλησιάζουν') for name in ('alice', 'bob', 'carol', 'dave')],
    )
    first, second = self.slam_pair(slam_db, '0-0')
    body = next(message for message in self.heard[before:] if first.username == message.to).body
    self.assertIn('Σου μένει ο αγώνας με %s (Semi-final).' % second.nickname, body)
    self.assertIn('Παίξτε τον πριν την 1η Δεκεμβρίου, που ξεκινούν τα Poures Finals.', body)
    self.assertEqual(cron(date(2024, 11, 1)), 'cron.slam nudged=0 called=0 asked=0')
    # Once a week, and only to those who still have a match they can play.
    self.assertEqual(cron(date(2024, 11, 5)), 'cron.slam nudged=0 called=0 asked=0')
    self.submit(first, first, second, 2, 0)
    before = len(self.heard)
    self.assertEqual(cron(date(2024, 11, 8)), 'cron.slam nudged=2 called=0 asked=0')
    other = sorted(user_db.username for user_db in self.slam_pair(slam_db, '0-1'))
    self.assertEqual(sorted(name for name, _ in self.heard_since(before)), other)
    # A week before the Finals nobody has set them up: whoever runs the Slams is asked to. Once that day.
    captain = players[3]
    captain.owns = ['tennis']
    captain.put()
    before = len(self.heard)
    self.assertEqual(cron(date(2024, 11, 24)), 'cron.slam nudged=0 called=0 asked=2')
    self.assertEqual(
      sorted(self.heard_since(before)),
      [(name, 'Ώρα να στηθούν τα Finals του Race 2024') for name in ('admin', captain.username)],
    )
    self.assertEqual(self.heard[-1].url, '/slam/new/?finals=1')
    self.assertEqual(cron(date(2024, 11, 24)), 'cron.slam nudged=0 called=0 asked=0')
    # Set up: nobody is asked again. And from December nobody is hurried: the Slam carries on beside the Finals.
    with self.on_day(date(2024, 11, 25)):
      self.make_finals(4)
    self.run_tasks()
    before = len(self.heard)
    self.assertEqual(cron(date(2024, 11, 29)), 'cron.slam nudged=2 called=0 asked=0')
    self.assertEqual(cron(date(2024, 12, 1)), 'cron.slam nudged=0 called=0 asked=0')
    self.assertEqual(cron(date(2024, 12, 6)), 'cron.slam nudged=0 called=0 asked=0')
    self.assertEqual(len(self.heard_since(before)), 2)
    # Only whoever is signed in as an admin can stand in for the cron.
    self.login(players[0])
    self.assertEqual(self.client.get('/admin/cron/slam/').status_code, 403)

  # Poker nights ###############################################################
  def poker_players(self):
    for user_db in (self.alice, self.bob):
      user_db.clubs = ['tennis', 'poker']
      user_db.put()

  def new_night(self, user_db=None, **data):
    self.login(user_db or self.alice)
    form = {
      'starts_at': '2026-12-26T21:00',
      'place': 'Kalamaria',
      'blinds': '0.25/0.50',
      'max_buy_in': '30',
    }
    form.update(data)
    response = self.client.post('/poker/new/', data=form)
    self.assertEqual(response.status_code, 302, response.get_data(as_text=True)[:400])
    return self.model.PokerNight.query().order(-self.model.PokerNight.created).get()

  def new_year_night(self, user_db=None, real=True):
    """The New Year's night of 2026 as its host opens it: a rehearsal, or
    switched to the real one with nobody on its list yet."""
    from datetime import datetime

    import poker_notify
    import poker_store

    night_db = poker_store.open_new_year(user_db or self.alice, datetime(2027, 1, 1))
    if real:
      self.assertIsNone(poker_notify.go_official(night_db, datetime.utcnow()))
    return night_db

  def send_news(self, night_db):
    """The quiet minutes after the last change are over. How many heard."""
    import poker_notify

    self.assertEqual(poker_notify.send_news(night_db.key), 0)  # not yet
    at = night_db.key.get(use_cache=False).news_at
    return poker_notify.send_news(night_db.key, at) if at else 0

  def send_answers(self, night_db):
    """The quiet minutes after the last answer are over: {who: (title, body)}
    of whoever hears of it."""
    import poker_notify

    sent = self.mock_webpush()
    self.assertEqual(poker_notify.send_answers(night_db.key), 0)  # not yet
    at = night_db.key.get(use_cache=False).answers_at
    for _twice in range(2 if at else 0):
      poker_notify.send_answers(night_db.key, at)
    return dict((where.split('/')[-1], (data['title'], data['body'])) for where, data, _m in sent)

  def big_button(self, url, **data):
    """The host starts a special night, whatever day the tests run on."""
    from unittest import mock

    import poker_notify

    with mock.patch.object(poker_notify, 'ready', return_value='start'):
      return self.act(url, do='begin', **data)

  def act(self, url, **data):
    """A tap the way the phones send it: the live part comes back."""
    response = self.client.post(url + 'act/', data=data, headers={'X-Poker': '1'})
    self.assertEqual(response.status_code, 200)
    return response.get_data(as_text=True)

  def test_poker_night_set_up_tells_nobody(self):
    sent = self.mock_webpush()
    self.poker_players()
    self.turn_on_push(self.bob)
    # Only Poker members (and admins) set nights up.
    self.login(self.carol)
    self.assertEqual(self.client.get('/poker/new/').status_code, 403)
    self.login(self.alice)
    page = self.client.get('/poker/new/').get_data(as_text=True)
    self.assertIn('Νέα βραδιά πόκερ', page)
    self.assertIn('value="20"', page)
    self.assertNotIn('name="demo"', page)  # only for whoever runs the club
    pushes = len(sent)
    night_db = self.new_night(place='Kalamaria', max_buy_in='40', blinds='0.25/0.25')
    self.assertEqual(night_db.user_key, self.alice.key)
    self.assertEqual(night_db.starts_at, datetime(2026, 12, 26, 19, 0))  # Athens -> UTC
    self.assertEqual((night_db.max_buy_in, night_db.blinds), (40, '0.25/0.25'))
    self.assertEqual([p['id'] for p in night_db.players], ['u%d' % self.alice.key.id()])
    self.assertEqual(len(night_db.token), 32)
    self.run_tasks()
    # Nobody is notified (issue 226): the host sends the invite.
    self.assertEqual(len(sent), pushes)
    # The next night starts from the last one's settings, but not its place,
    # and the max is 20 again.
    page = self.client.get('/poker/new/').get_data(as_text=True)
    self.assertIn('value="0.25/0.25" checked', page)
    self.assertIn('value="20"', page)
    self.assertNotIn('value="40"', page)
    self.assertEqual(self.poker_where(), ('Alicoσπιτο', ''))
    # Members see it coming; the rest of the site doesn't.
    url = '/poker/%d/' % night_db.key.id()
    self.login(self.bob)
    self.assertIn('Είμαι μέσα', self.client.get(url).get_data(as_text=True))
    self.assertIn(url, self.client.get('/clubs/poker/').get_data(as_text=True))
    self.login(self.carol)
    self.assertEqual(self.client.get(url).status_code, 403)
    self.assertNotIn(url, self.client.get('/clubs/poker/').get_data(as_text=True))
    self.client.get('/signout/')
    with self.client.session_transaction() as session:
      session.clear()
    self.assertEqual(self.client.get(url).status_code, 302)
    self.assertEqual(self.client.get(url + 'qr.svg').status_code, 404)

  def test_poker_cash_night(self):
    from datetime import datetime
    from datetime import timedelta

    self.poker_players()
    night_db = self.new_night()
    url = '/poker/%d/' % night_db.key.id()
    alice, bob = 'u%d' % self.alice.key.id(), 'u%d' % self.bob.key.id()
    # Bob is in; Alice brings a guest.
    self.login(self.bob)
    self.act(url, do='in')
    self.login(self.alice)
    self.act(url, do='guest', name='Nikos')
    night_db = night_db.key.get(use_cache=False)
    self.assertEqual([p['id'] for p in night_db.players], [alice, bob, 'g1'])
    self.assertEqual(night_db.status, 'open')
    # Buy-ins: a quick amount, a typed one, and the host for the guest.
    self.assertNotIn('data-poker-timer', self.act(url))
    page = self.act(url, do='buy', amount='20')
    self.assertIn('20\u00a0€', page)
    self.assertIn('data-poker-timer', page)  # the first buy-in starts the timer
    self.login(self.bob)
    # Tens only, up to the max: no other amount (Lipis, 2026-12-20).
    page = self.act(url)
    self.assertNotIn('Άλλο ποσό', page)
    self.assertIn('Buy-in και top up γίνονται ανά 10 €', self.act(url, do='buy', custom='35'))
    self.assertIn('Πάνω από το max buy-in', self.act(url, do='buy', amount='40'))
    self.act(url, do='buy', amount='20')
    self.act(url, do='buy', player='g1', amount='30')  # a member playing taps for a guest
    self.assertIn('Αυτό δεν το κάνεις εσύ', self.act(url, do='buy', player=alice, amount='10'))
    night_db = night_db.key.get(use_cache=False)
    self.assertEqual((night_db.status, night_db.pot), ('live', 7000))
    page = self.act(url, do='out', player='g1', custom='80')
    self.assertIn('Τόσα δεν έχει το pot', page)
    # Bob takes back his last tap, within the minute.
    self.assertIn('name="n" value="3"', page)
    self.act(url, do='undo', n='3')
    self.assertEqual(night_db.key.get(use_cache=False).pot, 4000)
    page = self.act(url, do='buy', player='g1', amount='30')
    self.assertIn('Έξω, χωρίς μάρκες', page)  # out of chips: one tap
    # Out: the guest busts, Bob wins, the last one takes the rest.
    page = self.act(url, do='out', player='g1', custom='0')
    # Who is out waits folded underneath the table.
    self.assertIn('id="poker-out-list"', page)
    self.assertLess(page.index('Bob'), page.index('poker-out-list'))
    self.assertGreater(page.index('Nikos'), page.index('poker-out-list'))
    self.assertIn('Όποιος φεύγει παίρνει ποσό ανά 5 €', self.act(url, do='out', custom='42'))
    self.act(url, do='out', custom='40')
    self.login(self.alice)
    page = self.act(url)
    self.assertIn('value="30"', page)  # what's left for Alice
    self.assertNotIn('Έξω, χωρίς μάρκες', page)  # the last one takes the pot
    self.assertNotIn('Κλείσε τη βραδιά', page)
    self.act(url, do='out', custom='30')
    page = self.act(url)
    self.assertIn('Κλείσε τη βραδιά', page)
    self.assertNotIn('data-poker-timer', page)  # everyone is out: it stopped
    # As if the first buy-in was three hours and 25 minutes ago.
    night_db = night_db.key.get(use_cache=False)
    last = datetime.strptime(night_db.actions[-1]['at'], '%Y-%m-%dT%H:%M:%S')
    night_db.actions[0]['at'] = (last - timedelta(minutes=205)).strftime('%Y-%m-%dT%H:%M:%S')
    night_db.put()
    self.assertIn('3:25 ώρες', self.act(url, do='close'))
    night_db = night_db.key.get(use_cache=False)
    self.assertEqual(night_db.seconds, 205 * 60)
    page = self.client.get('/clubs/poker/').get_data(as_text=True)
    self.assertIn('<b>3:25</b><span>ώρες στο τραπέζι', page)
    self.assertEqual((night_db.status, night_db.pot), ('closed', 0))
    # Closed: everyone sees who played, only the club the money and the address.
    self.login(self.carol)
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('Nikos', page)
    self.assertNotIn('€', page)
    self.assertNotIn('Kalamaria', page)
    self.login(self.bob)
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('+20\u00a0€', page)
    self.assertIn('Blinds', page)
    self.assertIn('Kalamaria', page)
    self.assertEqual(self.act(url, do='buy', amount='10').count('Η βραδιά έκλεισε'), 1)
    # The host opens it again to fix a mistake; only the host.
    self.assertEqual(self.act(url, do='reopen').count('Αποτελέσματα'), 1)
    self.login(self.alice)
    self.act(url, do='reopen')
    night_db = night_db.key.get(use_cache=False)
    self.assertEqual((night_db.status, night_db.seconds), ('live', 205 * 60))  # the time stays
    # A night with money in it stays.
    self.assertEqual(self.client.post(url + 'delete/').status_code, 302)
    self.assertIsNotNone(night_db.key.get(use_cache=False))

  def test_poker_table_link_lets_anyone_sit_down(self):
    self.poker_players()
    night_db = self.new_night()
    url = '/poker/%d/' % night_db.key.id()
    with self.client.session_transaction() as session:
      session.clear()
    # A wrong key is no key.
    self.client.get(url + '?k=nope')
    self.assertEqual(self.client.get(url).status_code, 302)
    # The table's link: in, without an account.
    response = self.client.get(url + '?k=' + night_db.token)
    self.assertEqual(response.headers['Location'], url)
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('Ποιος είσαι;', page)
    self.assertEqual(self.client.get(url + 'qr.svg').headers['Content-Type'], 'image/svg+xml')
    page = self.act(url, do='guest', name='Maria')
    self.assertIn('Δεν είμαι εγώ', page)
    self.act(url, do='buy', amount='20')
    # Only for herself.
    alice = 'u%d' % self.alice.key.id()
    self.assertIn('Αυτό δεν το κάνεις εσύ', self.act(url, do='buy', player=alice, amount='10'))
    self.assertIn('Αυτό το κάνει ο οικοδεσπότης', self.act(url, do='seats'))
    night_db = night_db.key.get(use_cache=False)
    self.assertEqual(night_db.pot, 2000)
    # The phones only get the page again when something changed.
    step = night_db.step
    self.assertEqual(self.client.get(url + 'live/?step=%d' % step).status_code, 204)
    self.assertEqual(self.client.get(url + 'live/?step=%d' % (step - 1)).status_code, 200)
    # Another phone with the link picks the name the host added.
    self.login(self.alice)
    self.act(url, do='guest', name='Petros')
    self.client.get('/signout/')
    with self.client.session_transaction() as session:
      session.clear()
    self.client.get(url + '?k=' + night_db.token)
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('name="player" value="g2"', page)
    self.act(url, do='me', player='g2')
    self.act(url, do='buy', amount='10')
    self.assertEqual(night_db.key.get(use_cache=False).pot, 3000)

  def test_poker_guests_see_the_money_only_while_their_night_is_on(self):
    self.poker_players()
    other_db = self.new_night()
    night_db = self.new_tournament()
    url, other = ('/poker/%d/' % db.key.id() for db in (night_db, other_db))

    def read(path=''):
      return self.client.get(url + path).get_data(as_text=True)

    def new_phone():
      with self.client.session_transaction() as session:
        session.clear()

    # Maria has the link: her own night with its money, no other one.
    new_phone()
    self.client.get(url + '?k=' + night_db.token)
    self.act(url, do='guest', name='Maria')
    self.assertIn('10\u00a0€', self.act(url, do='buy', times='1'))
    self.assertIn('Buy-in 10 €', read())
    self.assertIn('data-status="live"', read())
    self.assertEqual(self.client.get(other).status_code, 302)
    self.assertEqual(self.client.get(other + 'live/').status_code, 403)
    with self.client.session_transaction() as session:
      marias = dict(session)
    # Carol has an account, isn't in the Poker club and plays too.
    self.login(self.carol)
    self.client.get(url + '?k=' + night_db.token)
    self.act(url, do='in')
    self.act(url, do='buy', times='1')
    self.assertIn('€', read())
    self.assertEqual(self.client.get(other).status_code, 403)

    # Over: the places, and not one euro, for both of them.
    night_db = night_db.key.get(use_cache=False)
    night_db.status = 'closed'
    night_db.put()

    def sees_no_money():
      for path in ('', 'live/', 'clock/', 'live/?view=clock'):
        page = read(path)
        self.assertEqual(self.client.get(url + path).status_code, 200, path)
        self.assertNotIn('€', page, path)
      self.assertIn('Maria', read())
      self.assertIn('data-poker-status="closed"', read('live/'))

    sees_no_money()
    new_phone()
    with self.client.session_transaction() as session:
      session.update(marias)
    sees_no_money()
    # The members still see it; a Prospect only with the link.
    self.login(self.bob)
    self.assertIn('Buy-in 10 €', read())
    self.bob.prospect = True
    self.bob.put()
    new_phone()
    self.login(self.bob)
    self.assertNotIn('€', read())
    self.client.get(url + '?k=' + night_db.token)
    self.assertIn('Buy-in 10 €', read())

  def test_poker_a_closed_demo_hides_its_money_too(self):
    self.poker_players()
    demo_db = self.new_night(self.admin, demo='y')
    url = '/poker/%s/' % demo_db.ref
    self.act(url, do='buy', amount='20')
    self.act(url, do='out', custom='20')
    self.login(self.carol)
    self.assertIn('€', self.client.get(url).get_data(as_text=True))
    self.login(self.admin)
    self.act(url, do='close')
    self.assertIn('€', self.client.get(url).get_data(as_text=True))
    self.login(self.carol)
    self.assertNotIn('€', self.client.get(url).get_data(as_text=True))

  def played_out(self, **data):
    """A night of Alice's with Bob at it, everybody paid and the night closed."""
    self.poker_players()
    night_db = self.new_night(**data)
    url = '/poker/%s/' % night_db.ref
    bob = 'u%d' % self.bob.key.id()
    self.login(self.bob)
    self.act(url, do='in')
    self.act(url, do='buy', amount='20')
    self.login(self.alice)
    self.act(url, do='buy', amount='20')
    self.act(url, do='out', player=bob, custom='40')
    self.act(url, do='out', custom='0')
    return night_db, url

  def next_hand(self, key):
    """The hand that Gus Hansen gives next is this one."""
    from unittest import mock

    import poker_gus

    hand = poker_gus.BY_KEY[key]
    for how in ('pick', 'pick_demo'):
      picking = mock.patch.object(poker_gus, how, return_value=hand)
      picking.start()
      self.addCleanup(picking.stop)
    return hand

  def test_poker_the_host_plays_a_hand_against_gus_hansen(self):
    night_db, url = self.played_out()
    hand = self.next_hand('boatman-a9')
    self.assertNotIn('data-gus', self.act(url))
    self.assertIn('value="gus-deal"', self.act(url, do='close'))

    def sees(user_db):
      self.login(user_db)
      return self.client.get(url).get_data(as_text=True)

    # Whoever was there waits for it, and only the host sits down.
    page = sees(self.bob)
    self.assertIn('data-gus="offer"', page)
    self.assertNotIn('value="gus-deal"', page)
    self.assertNotIn('data-gus', sees(self.carol))
    self.login(self.bob)
    self.assertIn('Αυτό δεν το κάνεις εσύ', self.act(url, do='gus-deal'))
    self.assertEqual(self.client.get(url + 'gus/').status_code, 404)
    self.heard.clear()
    self.login(self.alice)
    hers = self.act(url, do='gus-deal')
    self.act(url, do='gus-deal')  # a second tap
    self.run_tasks()
    self.assertEqual(
      [(heard.to, heard.title, heard.url) for heard in self.heard],
      [('bob', 'Alice απέναντι στον Gus Hansen', url + '#gus')],
    )

    # Until she moves the page doesn't know what's coming, for her or for anybody else.
    secret = ('Boatman', 'fi-gb-eng', hand.told, '♥', '♠', 'data-gus-over')
    for page in (hers, sees(self.bob), sees(self.carol)):
      self.assertIn('data-gus="thinking"', page)
      self.assertIn(hand.scene, page)
      self.assertEqual(page.count('gus-card is-down'), 2)
      self.assertIn('style="--back: url(/deck/alice.svg?v=', page)  # it's her deck
      for word in secret:
        self.assertNotIn(word, page)
    self.assertEqual(self.client.get(url + 'gus/').status_code, 404)
    self.assertEqual(self.client.get(url + 'gus/story.jpg').status_code, 404)

    # Bob shouts, and changes his mind. Nobody else has a say, and nobody else moves.
    voice = 'data-gus-voice="u%d-%s"' % (self.bob.key.id(), '%s')
    self.assertNotIn('gus-shout', page)
    self.assertIn('Αυτό δεν το κάνεις εσύ', self.act(url, do='gus-shout', move='go'))
    self.login(self.bob)
    self.assertIn(voice % 'go', self.act(url, do='gus-shout', move='go'))
    page = self.act(url, do='gus-shout', move='stay')
    self.assertIn(voice % 'stay', page)
    self.assertNotIn(voice % 'go', page)
    self.assertIn('Αυτό δεν το κάνεις εσύ', self.act(url, do='gus-move', move='go'))
    self.login(self.alice)
    self.assertIn(voice % 'stay', self.act(url))
    self.assertIn('Αυτό δεν το κάνεις εσύ', self.act(url, do='gus-shout', move='go'))

    # One move, for good. Then it's all on the table.
    page = self.act(url, do='gus-move', move='go')
    self.act(url, do='gus-move', move='stay')
    for word in ('data-gus="done"', 'Alice κέρδισε τον Gus Hansen!', 'Every Hand Revealed'):
      self.assertIn(word, page)
    for word in secret:
      self.assertIn(word, page)
    self.assertNotIn('2007: Call', page)
    self.assertNotIn('value="gus-deal"', page)
    self.login(self.bob)
    self.assertIn('δεν προλαβαίνεις', self.act(url, do='gus-shout', move='go'))
    gus = night_db.key.get(use_cache=False).gus
    self.assertEqual((gus['move'], gus['won']), ('go', True))
    self.assertEqual(gus['shouts'], {'u%d' % self.bob.key.id(): 'stay'})

    # The night opens for a mistake and closes again: it was the one hand it had.
    self.login(self.alice)
    self.assertNotIn('data-gus', self.act(url, do='reopen'))
    page = self.act(url, do='close')
    self.assertIn('data-gus="done"', page)
    self.assertNotIn('value="gus-deal"', page)

  def test_poker_whoever_lives_there_plays_the_hand_against_gus_hansen(self):
    _night_db, url = self.played_out(where='Boboσπιτο', place='')
    self.next_hand('boatman-a9')
    self.assertNotIn('value="gus-deal"', self.act(url, do='close'))  # Alice only hosted it
    self.assertIn('data-gus="offer"', self.act(url))
    self.assertIn('Αυτό δεν το κάνεις εσύ', self.act(url, do='gus-deal'))
    self.login(self.bob)
    self.assertIn('Boboσπιτο', self.act(url))
    self.act(url, do='gus-deal')
    self.assertIn('Bob κέρδισε τον Gus Hansen!', self.act(url, do='gus-move', move='go'))
    self.login(self.alice)
    self.assertIn('Τώρα αλλάζει ένα φύλλο.', self.act(url))

  def test_poker_beating_gus_hansen_swaps_a_card_of_the_house(self):
    import poker_house

    self.poker_players()
    for user_db in (self.alice, self.bob):
      poker_house.save(user_db, [], {})
    self.poker_hand_of(self.alice, 'As', '7h', '6d', '4c', '2s')
    self.poker_hand_of(self.bob, 'Kh', '9h', '8d', '5c', '3s')

    def play(key, move):
      night_db, url = self.played_out()
      self.next_hand(key)
      self.assertIn('Με μια νίκη αλλάζει ένα φύλλο.', self.act(url, do='close'))
      self.act(url, do='gus-deal')
      return night_db, url, self.act(url, do='gus-move', move=move)

    # Nothing for whoever loses.
    _night_db, _url, page = play('nelson-k9', 'go')
    self.assertIn('Τα φύλλα μένουν όπως είναι.', page)
    self.assertNotIn('/poker/house/swap/', page)
    self.assertEqual(poker_house.of(self.alice).waiting, [])

    night_db, url, page = play('nelson-k9', 'stay')
    self.act(url, do='gus-move', move='stay')  # a second tap
    self.assertEqual(poker_house.of(self.alice).waiting, [night_db.key.id()])
    swap = '/poker/house/swap/'
    self.assertIn('href="%s"' % swap, page)
    # The rest of the club sees that it's coming, and nobody else hears of the place.
    self.login(self.bob)
    page = self.act(url)
    self.assertIn('Τώρα αλλάζει ένα φύλλο.', page)
    self.assertNotIn('href="%s"' % swap, page)
    self.login(self.carol)
    self.assertNotIn('Alicoσπιτο', self.client.get(url).get_data(as_text=True))
    # Before the new card, what they did and his book.
    self.login(self.alice)
    page = self.client.get(swap).get_data(as_text=True)
    for word in ('Alice γλίτωσε από τον Gus Hansen!', 'Fold', '2007: Call', 'Every Hand Revealed'):
      self.assertIn(word, page)
    step = night_db.key.get(use_cache=False).step
    self.client.post(swap, data={'out': '2s', 'card': 'Ah'})
    # Whoever still looks at the table gets it again, with the two cards on it.
    self.login(self.bob)
    page = self.client.get(url + 'live/?step=%d' % step).get_data(as_text=True)
    self.assertRegex(page, r'(?s)gus-swap.*aria-label="2 μπαστούνι".*aria-label="A κούπα"')
    self.assertIn('Ζευγάρι άσοι', page)

  def test_poker_the_hand_against_gus_hansen_as_a_story(self):
    from PIL import Image
    from io import BytesIO

    night_db, url = self.played_out()
    hand = self.next_hand('nelson-k9')
    self.act(url, do='close')
    self.act(url, do='gus-deal')
    self.login(self.bob)
    self.act(url, do='gus-shout', move='go')
    self.login(self.alice)
    self.assertIn(url + 'gus/', self.act(url, do='gus-move', move='stay'))
    # Whoever has the link plays it again, without an account too.
    self.client.get('/signout/')
    page = self.client.get(url + 'gus/').get_data(as_text=True)
    self.assertEqual(
      re.findall(r'data-tour-slide="(\w+)"', page),
      ['cover', 'ask', 'shouts', 'move', 'then', 'end'],
    )
    for word in ('noindex', hand.scene, hand.told, 'Lee Nelson', 'Alice: Fold', 'Nice hand!'):
      self.assertIn(word, page)
    self.assertIn('2007: Call', page)  # Gus had nothing to answer this time
    for word in ('€', 'Kalamaria'):
      self.assertNotIn(word, page)
    # What a chat shows of the link asks, and doesn't answer.
    card = '\n'.join(re.findall(r'<meta [^>]*>', page))
    self.assertIn('Alice απέναντι στον Gus Hansen', card)
    self.assertNotIn('γλίτωσε', card)
    link = re.search(r'og:image" content="[^"]*?(/poker/[^"]+)"', card).group(1)
    self.assertIn('/gus/link.jpg?', link)
    for path, size in ((link, (1200, 630)), (url + 'gus/story.jpg', (1080, 1920))):
      response = self.client.get(path.replace('&amp;', '&'))
      self.assertEqual(response.headers['Content-Type'], 'image/jpeg')
      self.assertEqual(Image.open(BytesIO(response.data)).size, size)
      self.assertLess(len(response.data), 600 * 1000)  # WhatsApp
    # The same door as the night's own.
    night_db = night_db.key.get(use_cache=False)
    night_db.private, night_db.special = True, 'new-year'
    night_db.closed = None
    night_db.put()
    for path in ('', 'gus/', 'gus/link.jpg', 'gus/story.jpg'):
      self.assertEqual(self.client.get(url + path).status_code, 404, path)

  def test_poker_who_gets_no_hand_against_gus_hansen(self):
    from datetime import datetime
    from datetime import timedelta

    night_db, url = self.played_out()
    self.assertIn('data-gus="offer"', self.act(url, do='close'))
    fresh = night_db.key.get(use_cache=False)
    for changes in (
      {'closed': datetime.utcnow() - timedelta(hours=25)},  # yesterday's
      {'forgotten': True},  # nobody closed it
      {'players': fresh.players[:1]},  # and nobody lost
    ):
      before = dict((name, getattr(fresh, name)) for name in changes)
      fresh.populate(**changes)
      fresh.put()
      self.assertNotIn('data-gus', self.act(url), changes)
      self.assertIn('σηκώθηκε από το τραπέζι', self.act(url, do='gus-deal'), changes)
      fresh.populate(**before)
      fresh.put()
    self.assertIn('data-gus="thinking"', self.act(url, do='gus-deal'))

  def test_poker_the_demo_plays_gus_hansen_again_and_again(self):
    import poker_gus

    self.poker_players()
    demo_db = self.new_night(self.admin, demo='y')
    url = '/poker/%s/' % demo_db.ref
    self.act(url, do='buy', amount='20')
    self.act(url, do='out', custom='20')
    self.assertIn('value="gus-deal"', self.act(url, do='close'))
    self.heard.clear()
    for _again in range(3):
      self.assertIn('data-gus="thinking"', self.act(url, do='gus-deal'))
      page = self.act(url, do='gus-move', move='go')
      self.assertIn('Άλλο ένα', page)
      # It counts for nothing, not even for whoever finds what is under the face.
      self.assertNotIn('data-gus-counts', page)
      self.assertNotIn('/poker/house/swap/', page)
    self.run_tasks()
    self.assertEqual(self.heard, [])
    gus = demo_db.key.get(use_cache=False).gus
    self.assertEqual(len(set(gus['seen'])), 3)
    self.assertLessEqual(set(gus['seen']), set(poker_gus.DEMO))
    self.login(self.alice)
    self.assertIn('data-gus="done"', self.act(url))
    self.assertIn('Αυτό δεν το κάνεις εσύ', self.act(url, do='gus-deal'))
    self.login(self.admin)
    self.assertNotIn('against Gus Hansen <small>', self.page('/admin/eggs/'))

  def test_admin_page_with_the_hands_against_gus_hansen(self):
    self.poker_players()
    for key, move in (('boatman-a9', 'go'), ('nelson-k9', 'go'), ('vogl-jj', 'stay')):
      _night_db, url = self.played_out()
      self.next_hand(key)
      self.act(url, do='close')
      self.act(url, do='gus-deal')
      self.act(url, do='gus-move', move=move)
    self.login(self.admin)
    page = self.page('/admin/eggs/')
    self.assertIn('Hands against Gus Hansen', page)
    self.assertIn('3 hands: 1 won, 2 lost', page)

  def test_poker_the_same_tap_never_counts_twice(self):
    import poker

    def seen(page, player):
      """The mark that a player's buttons carry on this screen."""
      found = re.search(
        r'name="player" value="%s">\s*<input[^>]*"seen" value="(\d+)"' % player, page
      )
      return found.group(1)

    said = 'Μόλις άλλαξε από άλλο κινητό'
    self.poker_players()
    # A cash game: the answer to a buy-in is lost, so the phone sends it again.
    night_db = self.new_night()
    url = '/poker/%d/' % night_db.key.id()
    alice = 'u%d' % self.alice.key.id()
    data = {'do': 'buy', 'player': alice, 'amount': '20', 'seen': seen(self.act(url), alice)}
    self.assertNotIn(said, self.act(url, **data))
    self.assertNotIn(said, self.act(url, again='1', **data))
    self.assertEqual(night_db.key.get(use_cache=False).pot, 2000)
    # A second phone with the old screen hears why nothing happened.
    self.assertIn(said, self.act(url, **data))
    self.assertEqual(night_db.key.get(use_cache=False).pot, 2000)
    # From the new screen it's a top up like any other, and so is a page with no mark.
    page = self.act(url)
    self.act(url, **dict(data, seen=seen(page, alice)))
    self.act(url, do='buy', player=alice, amount='10')
    self.assertEqual(night_db.key.get(use_cache=False).pot, 5000)
    # Taking one back changes the mark too, and can be sent twice.
    self.act(url, do='undo', n='3')
    self.assertNotIn('Αυτό δεν παίρνεται πίσω πια', self.act(url, do='undo', n='3', again='1'))
    self.assertEqual(night_db.key.get(use_cache=False).pot, 4000)

    # A tournament: rebuys, and the host's fix of who went out first.
    night_db = self.new_tournament()
    url = '/poker/%d/' % night_db.key.id()
    for name in ('Nikos', 'Petros', 'Sakis'):
      self.act(url, do='guest', name=name)
    for player in ('g1', 'g2', 'g3'):
      page = self.act(url)
      for _ in range(2):
        self.act(url, do='buy', player=player, times='1', seen=seen(page, player), again='1')
    self.assertEqual(night_db.key.get(use_cache=False).pot, 3000)
    self.act(url, do='bust', player='g1')
    self.act(url, do='bust', player='g2')
    actions = night_db.key.get(use_cache=False).actions
    for _ in range(2):
      self.act(url, do='swap', player='g1', seen=poker.mark(actions, 'g1'), again='1')
    import poker_tour

    out = poker_tour.replay(night_db.key.get(use_cache=False).actions)[2]
    self.assertEqual(out, ['g2', 'g1'])

  def test_poker_two_phones_start_the_next_level_once(self):
    self.poker_players()
    night_db = self.new_tournament()
    url = '/poker/%d/' % night_db.key.id()
    self.act(url, do='guest', name='Nikos')
    for player in ('u%d' % self.alice.key.id(), 'g1'):
      self.act(url, do='buy', player=player, times='1')
    self.act(url, do='start')
    self.act(url, do='level', level='4')
    self.act(url, do='minutes', minutes='0')
    page = self.act(url)
    self.assertIn('Διάλειμμα', page)
    self.assertNotIn('value="next"', page)
    for _ in range(2):
      page = self.act(url, do='level', level='5')
    self.assertIn('Level 5', page)
    self.assertIn('data-running="1"', page)

  def test_poker_a_page_open_for_hours_still_taps(self):
    import time
    from unittest import mock

    self.poker_players()
    night_db = self.new_night()
    url = '/poker/%d/' % night_db.key.id()
    self.app.config['WTF_CSRF_ENABLED'] = True
    self.addCleanup(self.app.config.update, WTF_CSRF_ENABLED=False)
    page = self.client.get(url).get_data(as_text=True)
    token = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', page).group(1)
    later = time.time() + 10 * 3600
    with mock.patch('itsdangerous.timed.time.time', return_value=later):
      self.act(url, do='buy', amount='20', csrf_token=token)
    self.assertEqual(night_db.key.get(use_cache=False).pot, 2000)
    # Without a token of its own it's still nobody's tap.
    response = self.client.post(url + 'act/', data={'do': 'buy', 'amount': '20'})
    self.assertEqual(response.status_code, 400)

  def test_poker_host_seats_and_max(self):
    self.poker_players()
    night_db = self.new_night()
    url = '/poker/%d/' % night_db.key.id()
    self.login(self.bob)
    self.act(url, do='in')
    self.assertIn('Αυτό το κάνει ο οικοδεσπότης', self.act(url, do='max', max='50'))
    # The club's owner acts as host on every night.
    self.bob.owns = ['poker']
    self.bob.put()
    self.act(url, do='max', max='50')
    self.bob.owns = []
    self.bob.put()
    self.login(self.alice)
    page = self.act(url, do='seats')
    night_db = night_db.key.get(use_cache=False)
    self.assertEqual(night_db.max_buy_in, 50)  # dealing the seats leaves the max alone
    self.assertIn('value="50"', page)
    self.assertIn('data-poker-autosave', page)  # a changed max saves itself
    self.act(url, do='max', max='45')  # in tens
    self.assertEqual(night_db.key.get(use_cache=False).max_buy_in, 40)
    self.act(url, do='max', max='50')
    self.assertEqual(sorted(p['seat'] for p in night_db.players), [1, 2])
    # Bob changes his mind before buying in.
    self.login(self.bob)
    self.act(url, do='leave')
    self.assertEqual(len(night_db.key.get(use_cache=False).players), 1)
    # A night with no money in it can go.
    self.login(self.alice)
    self.assertEqual(self.client.post(url + 'delete/').status_code, 302)
    self.assertIsNone(night_db.key.get(use_cache=False))

  def test_poker_demo_night_is_hidden_and_tells_nobody(self):
    sent = self.mock_webpush()
    self.poker_players()
    self.turn_on_push(self.bob)
    pushes = len(sent)
    self.login(self.admin)
    self.assertIn('name="demo"', self.client.get('/poker/new/').get_data(as_text=True))
    demo_db = self.new_night(self.admin, demo='y')
    self.assertTrue(demo_db.demo)
    self.run_tasks()
    self.assertEqual(len(sent), pushes)
    url = '/poker/demo-%s/' % demo_db.token
    self.assertEqual(self.client.get('/poker/%d/' % demo_db.key.id()).status_code, 404)
    self.assertIn('Demo', self.client.get(url).get_data(as_text=True))
    # Always one demo: a new one takes the old one's place, and its address.
    self.login(self.admin)
    self.assertIn('Νέο demo', self.client.get(url).get_data(as_text=True))
    response = self.client.post(
      '/poker/new/',
      data={
        'starts_at': '2026-12-26T21:00',
        'blinds': '0.25/0.50',
        'max_buy_in': '30',
        'demo': 'y',
      },
    )
    self.assertEqual(response.headers['Location'], url)
    self.assertGreater(demo_db.key.get(use_cache=False).created, demo_db.created)
    # Not on the lists, nor a setting for the next night.
    self.login(self.alice)
    self.assertNotIn('demo-', self.client.get('/clubs/poker/').get_data(as_text=True))
    self.login(self.admin)
    self.assertIn(url, self.client.get('/clubs/poker/').get_data(as_text=True))
    # Only whoever runs the club runs it, not any member at the table.
    self.login(self.bob)
    self.act(url, do='in')
    self.assertIn('Αυτό το κάνει ο οικοδεσπότης', self.act(url, do='seats'))
    self.login(self.admin)
    self.act(url, do='buy', amount='20')
    self.assertEqual(self.client.post(url + 'delete/').status_code, 302)
    self.assertIsNone(demo_db.key.get(use_cache=False))
    # No demo left: the Demo button makes one.
    self.assertIn('/poker/new/?demo=1', self.client.get('/clubs/poker/').get_data(as_text=True))

  def test_poker_set_up_says_demo_or_real(self):
    self.poker_players()
    # A member who can't make a demo has nothing to mix up.
    self.login(self.alice)
    page = self.client.get('/poker/new/').get_data(as_text=True)
    self.assertIn('Στήσε τη βραδιά', page)
    self.assertNotIn('Στήσε το demo', page)
    self.login(self.admin)
    page = self.client.get('/poker/new/').get_data(as_text=True)
    self.assertIn('data-makes="demo" hidden', page)
    self.assertNotIn('data-makes="night" hidden', page)
    self.assertNotIn('demo=1', page)
    page = self.client.get('/poker/new/?demo=1').get_data(as_text=True)
    self.assertIn('data-makes="night" hidden', page)
    self.assertNotIn('data-makes="demo" hidden', page)
    self.assertIn('/poker/new/?kind=rebuy&amp;demo=1', page)
    # Sent back with a mistake in it, it is still a demo.
    page = self.client.post('/poker/new/', data={'demo': 'y'}).get_data(as_text=True)
    self.assertIn('data-makes="night" hidden', page)
    self.assertIn('/poker/new/?kind=rebuy&amp;demo=1', page)

  def test_poker_captain_runs_the_one_demo(self):
    import poker_store

    self.poker_players()
    self.alice.owns = ['poker']
    self.alice.put()
    self.login(self.alice)
    self.assertIn('/poker/new/?demo=1', self.client.get('/clubs/poker/').get_data(as_text=True))
    self.assertIn('name="demo"', self.client.get('/poker/new/?demo=1').get_data(as_text=True))
    setup = {
      'kind': 'freezeout',
      'buy_in': '20',
      'stack': '3000',
      'minutes': '20',
      'tables': '1',
      'levels': '25/50, 50/100, 75/150',
      'demo': 'y',
    }
    first_db = self.new_night(self.admin, **setup)
    # The captain finds the admin's demo and runs it, and a new one replaces it.
    self.login(self.alice)
    page = self.client.get('/clubs/poker/').get_data(as_text=True)
    self.assertIn('/poker/%s/' % first_db.ref, page)
    self.assertEqual(self.client.get('/poker/%s/edit/' % first_db.ref).status_code, 200)
    second_db = self.new_night(self.alice, **setup)
    demos = self.model.PokerNight.query(self.model.PokerNight.demo == True).fetch()  # noqa: E712
    self.assertEqual([db.key for db in demos], [second_db.key])
    self.assertTrue(second_db.tournament)
    self.assertIn('Νέο demo', self.client.get('/poker/%s/' % second_db.ref).get_data(as_text=True))
    # The admin shares it.
    self.login(self.admin)
    page = self.client.get('/clubs/poker/').get_data(as_text=True)
    self.assertIn('/poker/%s/' % second_db.ref, page)
    # A plain member or another club's captain gets no demo, not even by
    # posting it: that's a real night and the demo stays.
    self.bob.owns = ['chess']
    self.bob.put()
    self.login(self.bob)
    self.assertNotIn('demo', self.client.get('/clubs/poker/').get_data(as_text=True).lower())
    self.assertEqual(self.client.get('/poker/%s/edit/' % second_db.ref).status_code, 403)
    self.assertFalse(self.new_night(self.bob, **setup).demo)
    self.assertEqual(poker_store.demo().key, second_db.key)

  def test_poker_whoever_runs_the_club_hosts_every_night(self):
    import poker_store

    host = self.member_of('host', 'poker')
    runs = {
      'the captain': self.member_of('captain', 'poker', owns=['poker']),
      'a founder': self.member_of('founder', 'poker', founder=True),
      'a founder outside the club': self.member_of('outsider', 'chess', founder=True),
      'an admin outside the club': self.member_of('boss', 'chess', admin=True),
    }
    others = {
      'a member': self.member_of('member', 'poker'),
      'a Prospect': self.member_of('prospect', 'poker', prospect=True),
      'the captain of another club': self.member_of('other', 'poker', owns=['chess']),
      'a founder no longer active': self.member_of('gone', 'poker', founder=True, active=False),
      'nobody': None,
    }
    values = {'user_key': host.key, 'starts_at': datetime(2026, 12, 26)}
    night_db = self.model.PokerNight(**values)
    demo_db = self.model.PokerNight(demo=True, **values)
    ndb.put_multi([night_db, demo_db])
    self.assertTrue(poker_store.is_host(host, night_db))
    for people, expected in ((runs, True), (others, False)):
      for who, user_db in people.items():
        self.assertEqual(poker_store.is_host(user_db, night_db), expected, who)
        self.assertEqual(poker_store.is_host(user_db, demo_db), expected, who)
        self.assertEqual(poker_store.can_demo(user_db), expected, who)
    with self.app.test_request_context('/'):
      for who, user_db in runs.items():
        self.assertTrue(poker_store.can_host(user_db), who)
        self.assertTrue(poker_store.can_view(user_db, night_db), who)
      # Running its nights is not being in the club: the money stays there.
      night_db.status = 'closed'
      sees = [who for who, user_db in runs.items() if poker_store.sees_money(user_db, night_db)]
      self.assertEqual(sees, ['the captain', 'a founder', 'an admin outside the club'])

  def test_poker_a_founder_takes_over_the_table(self):
    """On every night, the demo too, a founder taps for anyone and has all of
    the host's buttons; a member only taps for themselves and the guests
    (Lipis, 2026-12-24)."""
    import poker_tour

    self.poker_players()
    self.carol.founder, self.carol.clubs = True, ['poker']
    self.carol.put()
    alice, bob, carol = ('u%d' % u.key.id() for u in (self.alice, self.bob, self.carol))
    not_yours, host_only = 'Αυτό δεν το κάνεις εσύ', 'Αυτό το κάνει ο οικοδεσπότης'

    def sit_down(**setup):
      """The admin's night, with Alice, Bob, Carol and a guest at the table."""
      night_db = self.new_night(self.admin, **setup)
      url = '/poker/%s/' % night_db.ref
      for player in night_db.players[1:]:  # whoever a demo sat down by itself
        self.act(url, do='leave', player=player['id'])
      for user_db in (self.alice, self.bob, self.carol):
        self.login(user_db)
        self.act(url, do='in')
      self.act(url, do='guest', name='Nikos')
      return url, lambda: night_db.key.get(use_cache=False)

    def taps_for(page):
      return re.findall('Ενέργειες για ([A-Z][a-z]+)', page)

    def cash(**demo):
      url, night = sit_down(**demo)
      self.assertEqual((night().demo, night().kind), (bool(demo), 'cash'))
      self.login(self.bob)
      self.assertEqual(taps_for(self.act(url, do='buy', player='g1', amount='10')), ['Nikos'])
      self.assertIn(not_yours, self.act(url, do='buy', player=alice, amount='10'))
      self.assertIn(host_only, self.act(url, do='seats'))
      self.login(self.carol)
      page = self.act(url)
      self.assertEqual(taps_for(page), ['Admin', 'Alice', 'Bob', 'Nikos'])
      self.assertIn('poker-host', page)
      # What somebody else tapped goes back, and she taps for them all.
      self.act(url, do='undo', n='1')
      for player in (alice, bob, 'g1'):
        self.act(url, do='buy', player=player, amount='20')
      self.assertEqual(night().pot, 6000)
      self.act(url, do='seats')
      self.assertTrue(all(player['seat'] for player in night().players))
      self.act(url, do='max', max='50')
      self.assertEqual(night().max_buy_in, 50)
      self.act(url, do='leave', player='u%d' % self.admin.key.id())
      self.assertEqual(len(night().players), 4)
      self.assertEqual(self.client.get(url + 'edit/').status_code, 200)
      for player, euros in ((alice, '0'), ('g1', '0'), (bob, '60')):
        self.act(url, do='out', player=player, custom=euros)
      self.act(url, do='close')
      self.assertEqual(night().status, 'closed')
      self.act(url, do='reopen')
      self.assertEqual(night().status, 'live')

    def tournament(**demo):
      url, night = sit_down(
        kind='rebuy',
        buy_in='10',
        stack='1500',
        minutes='15',
        addon='2500',
        levels='25/50, 50/100, 75/150, 100/200, 150/300, 200/400',
        **demo,
      )
      self.assertEqual((night().demo, night().kind), (bool(demo), 'rebuy'))
      self.login(self.bob)
      self.assertEqual(taps_for(self.act(url)), ['Nikos'])
      self.assertIn(not_yours, self.act(url, do='buy', player=alice, times='1'))
      self.assertIn(host_only, self.act(url, do='start'))
      self.login(self.carol)
      page = self.act(url)
      self.assertEqual(taps_for(page), ['Admin', 'Alice', 'Bob', 'Nikos'])
      self.assertIn('poker-host', page)
      for player in (alice, bob, carol, 'g1'):
        self.act(url, do='buy', player=player, times='1')
      self.assertIn('data-running="1"', self.act(url, do='start'))
      # Bob goes out and comes back with a double; then the add-on break.
      self.act(url, do='bust', player=bob)
      self.act(url, do='buy', player=bob, times='2')
      self.act(url, do='level', level='4')
      self.wind_clock(night(), 16)
      self.act(url, do='addon', player=alice)
      self.act(url, do='max', player=bob)
      self.act(url, do='next')
      self.assertEqual(night().pot, 4000 + 2000 + 1000 + 3000)
      # The split, the order they went out, a deal and its undoing, the end.
      self.act(url, do='payouts', place=['70', '30'])
      self.assertEqual(night().payouts, [7000, 3000])
      for player in ('g1', carol):
        self.act(url, do='bust', player=player)
      self.act(url, do='swap', player='g1')
      deal = {'deal-' + alice: '50', 'deal-' + bob: '50'}
      self.assertIn('με μοιρασιά', self.act(url, do='deal', **deal))
      self.act(url, do='nodeal')
      self.act(url, do='bust', player=alice)
      places = [pids for _place, pids in poker_tour.standings(night().actions, night().deal)]
      self.assertEqual(places, [[bob], [alice], ['g1'], [carol]])
      self.act(url, do='close')
      self.assertEqual(night().status, 'closed')
      self.act(url, do='reopen')
      self.assertEqual(night().status, 'live')

    for play in (cash, tournament):
      for demo in ({'demo': 'y'}, {}):
        with self.subTest(play.__name__, **demo):
          play(**demo)

  def test_poker_founders_share_the_one_demo(self):
    import poker_store

    first_db = self.new_night(self.admin, demo='y')
    self.carol.founder = True
    for club_keys in (['poker'], ['chess']):
      self.carol.clubs = club_keys
      self.carol.put()
      self.login(self.carol)
      # The nights on the Poker page are for the club; the demo's own link is
      # enough for a founder who isn't in it.
      page = self.client.get('/clubs/poker/').get_data(as_text=True)
      self.assertEqual('/poker/%s/' % first_db.ref in page, 'poker' in club_keys)
      page = self.client.get('/poker/%s/' % first_db.ref).get_data(as_text=True)
      self.assertIn('href="/poker/new/?kind=cash&amp;demo=1"', page)
      page = self.client.get('/poker/new/?kind=cash&demo=1').get_data(as_text=True)
      self.assertIn('data-makes="night" hidden', page)
      # A new one takes the old one's place, whoever made that.
      second_db = self.new_night(self.carol, demo='y')
      self.assertEqual((second_db.demo, second_db.user_key), (True, self.carol.key))
      self.assertEqual(poker_store.demo().key, second_db.key)
      self.assertEqual(self.model.PokerNight.query().count(), 1)
      first_db = second_db
    # A real night of hers opens for her, even after she stands up.
    night_db = self.new_night(self.carol)
    self.assertFalse(night_db.demo)
    url = '/poker/%s/' % night_db.ref
    self.act(url, do='leave')
    self.assertEqual(night_db.key.get(use_cache=False).players, [])
    self.assertEqual(self.client.get(url).status_code, 200)

  def test_poker_phones_move_to_the_new_demo(self):
    """A new demo goes in the old one's place, at the same address: a phone
    with the old one open shows it at its next question, its owner is already
    at the table and has nothing to tap (Lipis, 2026-12-24)."""
    from unittest import mock

    import poker_store

    self.poker_players()
    old_db = self.new_night(self.admin, demo='y')
    url = '/poker/%s/' % old_db.ref
    self.login(self.bob)
    self.act(url, do='in')
    self.act(url, do='buy', amount='20')
    guest = self.app.test_client()
    guest.post(url + 'act/', data={'do': 'guest', 'name': 'Nikos'}, headers={'X-Poker': '1'})

    def read(phone, path=''):
      response = phone.get(url + path)
      self.assertEqual(response.status_code, 200, path)
      return response.get_data(as_text=True)

    def mark(page, name):
      return re.search(' data-%s="([^"]*)"' % name, page).group(1)

    def asks(phone, page):
      return phone.get(url + 'live/?step=' + mark(page, 'step'))

    # Bob's phone and the guest's, open on the old demo: nothing new.
    phones = [(self.client, read(self.client)), (guest, read(guest))]
    old_act = mark(phones[0][1], 'act').replace('&amp;', '&')
    for phone, page in phones:
      self.assertEqual(asks(phone, page).status_code, 204)

    # Alice, the captain, sets a new one up: a tournament this time.
    self.alice.owns = ['poker']
    self.alice.put()
    new_db = self.new_night(
      self.alice,
      kind='rebuy',
      buy_in='10',
      stack='1500',
      late='4',
      minutes='15',
      levels='25/50, 50/100, 75/150, 100/200, 150/300',
      demo='y',
    )
    self.assertEqual((new_db.key, new_db.ref), (old_db.key, old_db.ref))
    self.assertEqual((new_db.kind, new_db.user_key), ('rebuy', self.alice.key))
    self.assertEqual((new_db.status, new_db.actions), ('open', []))
    ids = ['u%d' % user_db.key.id() for user_db in (self.alice, self.admin, self.bob)]
    # The two guests a demo starts with, and Nikos: no more of them the second time.
    self.assertEqual([player['id'] for player in new_db.players], ids + ['g1', 'g2', 'g3'])
    names = [player['name'] for player in new_db.players[3:]]
    self.assertEqual(names, ['Guest 1', 'Guest 2', 'Nikos'])
    self.login(self.bob)
    for phone, page in phones:
      answer = asks(phone, page)
      self.assertEqual(answer.status_code, 200)
      # Another demo than the page's own, so the page asks for itself again.
      made = mark(answer.get_data(as_text=True), 'poker-made')
      self.assertNotEqual(made, mark(page, 'made'))
      page = read(phone)
      self.assertEqual(made, mark(page, 'made'))
      self.assertIn('Rebuy', page)
      self.assertIn('Είσαι μέσα. Κάνε buy-in όταν κάτσεις.', page)
      self.assertNotIn('Ποιος είσαι;', page)
      self.assertEqual(asks(phone, page).status_code, 204)

    # A tap on a screen that still shows the old one doesn't land on the new.
    def tap(address):
      self.client.post(address, data={'do': 'buy', 'times': '1'}, headers={'X-Poker': '1'})
      return new_db.key.get(use_cache=False).pot

    self.assertEqual(tap(old_act), 0)
    self.assertEqual(tap(mark(read(self.client), 'act').replace('&amp;', '&')), 1000)

    # A screen with the big clock follows too; a cash game has none, so then it
    # shows the night. Another evening starts with a table of its own, and the
    # first guest of the last one isn't taken for the first of this one.
    self.assertEqual(mark(read(guest, 'clock/'), 'made'), new_db.made)
    with mock.patch.object(poker_store, 'SAME_EVENING', timedelta()):
      last_db = self.new_night(self.admin, demo='y')
    self.assertEqual(last_db.ref, new_db.ref)
    self.assertEqual(guest.get(url + 'clock/').headers['Location'], url)
    self.assertIn(last_db.made, read(guest, 'live/?view=clock'))
    self.assertEqual(
      [player['name'] for player in last_db.players if not player['user']], ['Guest 1', 'Guest 2']
    )
    self.act(url, do='guest', name='Takis')
    self.assertIn('Ποιος είσαι;', read(guest))
    self.assertEqual(self.model.PokerNight.query().count(), 1)

  def test_poker_a_demo_starts_with_four_members_and_two_guests(self):
    import poker_store

    self.poker_players()
    dave, erin, frank = (self.make_user(name) for name in ('dave', 'erin', 'frank'))
    for user_db in (dave, erin, frank):
      user_db.clubs = ['poker']
    dave.prospect = True
    for user_db in (dave, erin, frank):
      user_db.put()
    ids = dict((u.username, 'u%d' % u.key.id()) for u in (self.admin, self.alice, self.bob))
    ids.update((u.username, 'u%d' % u.key.id()) for u in (dave, erin, frank))

    def table(night_db):
      return [player['id'] for player in night_db.players]

    def names(*usernames):
      return [ids[username] for username in usernames]

    # Nobody has played yet: the host and the club's first members.
    demo_db = self.new_night(self.admin, demo='y')
    self.assertEqual(table(demo_db), names('admin', 'alice', 'bob', 'erin') + ['g1', 'g2'])
    self.assertEqual([p['name'] for p in demo_db.players[4:]], ['Guest 1', 'Guest 2'])
    self.assertEqual((demo_db.status, demo_db.actions), ('open', []))
    # The next one the same evening has the same table, nobody twice.
    demo_db = self.new_night(self.admin, demo='y', kind='cash')
    self.assertEqual(table(demo_db), names('admin', 'alice', 'bob', 'erin') + ['g1', 'g2'])
    self.assertEqual(self.client.post('/poker/%s/delete/' % demo_db.ref).status_code, 302)
    # Whoever played the last nights comes first, an invitation only one that is
    # over too.
    self.closed_night('cash', [(ids['frank'], '')], [], datetime(2026, 1, 10))
    private_db = self.closed_night('cash', [(ids['dave'], '')], [], datetime(2026, 1, 11))
    private_db.private = True
    private_db.put()
    self.assertEqual(poker_store.demo_regulars()[:2], [dave.key.id(), frank.key.id()])
    demo_db = self.new_night(self.admin, demo='y')
    self.assertEqual(table(demo_db), names('admin', 'dave', 'frank', 'alice') + ['g1', 'g2'])
    # A real night still starts with its host alone.
    self.assertEqual(table(self.new_night(self.alice)), names('alice'))

  def new_tournament(self, kind='rebuy', **data):
    self.login(self.alice)
    form = {
      'kind': kind,
      'starts_at': '2026-12-26T21:00',
      'place': 'Kalamaria',
      'buy_in': '10',
      'stack': '1500',
      'minutes': '15',
      'tables': '1',
      'levels': '25/50, 50/100, 75/150, 100/200, 150/300, 200/400',
    }
    form.update(data)
    response = self.client.post('/poker/new/?kind=' + kind, data=form)
    self.assertEqual(response.status_code, 302, response.get_data(as_text=True)[:600])
    return self.model.PokerNight.query().order(-self.model.PokerNight.created).get()

  def wind_clock(self, night_db, minutes):
    """The clock started `minutes` ago (more) than it says."""
    night_db = night_db.key.get(use_cache=False)
    clock = dict(night_db.clock)
    if clock.get('since'):
      since = datetime.strptime(clock['since'], '%Y-%m-%dT%H:%M:%S') - timedelta(minutes=minutes)
      clock['since'] = since.strftime('%Y-%m-%dT%H:%M:%S')
    night_db.clock = clock
    night_db.put()

  def test_poker_tournament_set_up(self):
    self.poker_players()
    self.login(self.alice)
    page = self.client.get('/poker/new/?kind=rebuy').get_data(as_text=True)
    self.assertIn('value="1500"', page)
    self.assertIn('25/50, 50/100, 75/150', page)
    self.assertNotIn('name="blinds"', page)
    page = self.client.get('/poker/new/?kind=freezeout').get_data(as_text=True)
    self.assertIn('value="3000"', page)
    self.assertIn('name="blinds"', self.client.get('/poker/new/').get_data(as_text=True))
    # Levels that make no sense are sent back.
    self.login(self.alice)
    response = self.client.post(
      '/poker/new/?kind=freezeout',
      data={
        'kind': 'freezeout',
        'starts_at': '2026-12-26T21:00',
        'buy_in': '20',
        'stack': '3000',
        'minutes': '20',
        'tables': '1',
        'levels': '50/25',
      },
    )
    self.assertEqual(response.status_code, 200)
    night_db = self.new_tournament('rebuy', stack='2000', buy_in='20')
    self.assertEqual(
      (night_db.kind, night_db.setup['stack'], night_db.setup['addon']), ('rebuy', 2000, 3000)
    )
    self.assertEqual(night_db.setup['levels'][0], [25, 50])
    # The next rebuy night starts from this one, but with the club's levels.
    self.assertEqual(len(night_db.setup['levels']), 6)
    page = self.client.get('/poker/new/?kind=rebuy').get_data(as_text=True)
    self.assertRegex(page, r'name="stack" value="2000" [^>]*checked')
    self.assertIn('3000/6000, 4000/8000"', page)
    page = self.client.get('/poker/%d/' % night_db.key.id()).get_data(as_text=True)
    self.assertIn('Rebuy', page)
    self.assertIn('Buy-in 20 €', page)
    self.assertIn('Ξεκίνα το ρολόι', page)

  def poker_stacks(self, url):
    """The chips to tap on the set-up form: ({stack: its add-on}, the one picked)."""
    page = self.client.get(url).get_data(as_text=True)
    found = re.findall(r'name="stack" value="(\d+)" data-addon="([\d.]+)" (checked)?', page)
    (picked,) = [int(stack) for stack, _addon, on in found if on]
    return {int(stack): addon for stack, addon, _on in found}, picked

  def test_poker_the_stack_brings_its_add_on(self):
    self.poker_players()
    self.login(self.alice)
    usual = {1500: '2.500', 2000: '3.000', 2500: '4.000', 3000: '5.000'}
    self.assertEqual(self.poker_stacks('/poker/new/?kind=rebuy'), (usual, 1500))
    self.assertEqual(self.poker_stacks('/poker/new/?kind=freezeout'), (usual, 3000))
    page = self.client.get('/poker/new/?kind=rebuy').get_data(as_text=True)
    self.assertIn('Add-on <b data-addon-text>2.500</b>', page)
    self.assertNotIn('Deepstack', page)
    self.assertNotIn('name="addon"', page)
    page = self.client.get('/poker/new/?kind=freezeout').get_data(as_text=True)
    self.assertNotIn('data-addon-text', page)
    self.assertIn('Deepstack 3.000', page)
    # Late registration is in the rules, not here.
    self.assertNotIn('ate registration', page)
    # Minutes and buy-in are a tap too; the levels under the form follow.
    self.assertRegex(page, r'name="minutes" value="20" checked')
    self.assertRegex(page, r'name="buy_in" value="20" checked')
    query = '/poker/levels/?kind=rebuy&stack=1500&levels=25/50,50/100,75/150,100/200,150/300,'
    query += '200/400,300/600,400/800,500/1000&minutes=%d'
    part = self.client.get(query % 25).get_data(as_text=True)
    self.assertIn('Με 8 παίχτες κρατάει', part)
    # A break after 4 and 8; the rebuys end with the first, and good night in
    # the last box.
    self.assertEqual((part.count('Διάλειμμα'), part.count('Διάλειμμα 10′')), (2, 1))
    self.assertEqual((part.count('10′ · Τέλος rebuy'), part.count('Καληνύχτα')), (1, 1))
    part_of_freezeout = self.client.get(query.replace('rebuy', 'freezeout') % 25).text
    self.assertEqual(part_of_freezeout.count('Διάλειμμα 10′'), 2)
    self.assertNotIn('Τέλος rebuy', part_of_freezeout)
    self.assertNotEqual(part, self.client.get(query % 15).get_data(as_text=True))
    self.assertEqual(self.client.get('/poker/levels/?kind=cash').status_code, 404)
    self.assertEqual(self.client.get('/poker/levels/?kind=rebuy').status_code, 400)
    # The add-on of a night is worked out, whatever is sent.
    for stack, addon in ((1500, 2500), (2000, 3000), (2500, 4000), (3000, 5000)):
      night_db = self.new_tournament(stack=str(stack), addon='9000')
      self.assertEqual((night_db.setup['stack'], night_db.setup['addon']), (stack, addon))

  def test_poker_late_registration_goes_by_the_rules(self):
    self.poker_players()
    for kind, levels in (('rebuy', 4), ('freezeout', 2)):
      night_db = self.new_tournament(kind, late='8')
      self.assertEqual(night_db.setup['late'], levels)
      page = self.client.get('/poker/%d/' % night_db.key.id()).get_data(as_text=True)
      self.assertIn('ate registration ως το τέλος του level %d.' % levels, page)
    page = self.client.get('/rules/poker/').get_data(as_text=True)
    self.assertIn('τα πρώτα τέσσερα levels στο rebuy', page)
    self.assertIn('τα πρώτα δύο στο freezeout', page)
    self.client.set_cookie('lang', 'en')
    page = self.client.get('/rules/poker/').get_data(as_text=True)
    self.assertIn('the first four levels in a rebuy', page)
    self.assertIn('the first two in a freezeout', page)

  def test_poker_a_night_from_before_keeps_its_own_numbers(self):
    self.poker_players()
    night_db = self.new_tournament()
    # Set up when a host could still type the chips and pick the levels.
    night_db.setup = dict(night_db.setup, stack=4000, addon=9000, late=5)
    night_db.put()
    edit = '/poker/%d/edit/' % night_db.key.id()
    stacks, picked = self.poker_stacks(edit)
    self.assertEqual(
      (sorted(stacks), stacks[4000], picked), ([1500, 2000, 2500, 3000, 4000], '9.000', 4000)
    )
    page = self.client.get(edit).get_data(as_text=True)
    self.assertIn('Add-on <b data-addon-text>9.000</b>', page)
    self.assertIn('Διάλειμμα 10′', page)  # after 4
    self.assertIn('10′ · Τέλος rebuy', page)  # after its own 5
    form = {
      'starts_at': '2026-12-27T21:00',
      'place': 'Kalamaria',
      'buy_in': '10',
      'minutes': '15',
      'levels': '25/50, 50/100, 75/150, 100/200, 150/300, 200/400',
    }

    def save(stack):
      self.assertEqual(self.client.post(edit, data=dict(form, stack=stack)).status_code, 302)
      setup = night_db.key.get(use_cache=False).setup
      return setup['stack'], setup['addon'], setup['late']

    self.assertEqual(save('4000'), (4000, 9000, 5))
    # A new one starts with the usual ones, and so does this one with other chips.
    self.assertEqual(self.poker_stacks('/poker/new/?kind=rebuy')[1], 1500)
    self.assertEqual(save('2000'), (2000, 3000, 5))

  def test_poker_seats_over_two_tables(self):
    self.poker_players()
    night_db = self.new_tournament()
    url = '/poker/%d/' % night_db.key.id()
    self.login(self.alice)
    for name in ('Nikos', 'Maria', 'Kostas'):
      self.act(url, do='guest', name=name)
    page = self.act(url, do='seats', tables='2')
    self.assertIn('Τραπέζι 1', page)
    self.assertIn('Τραπέζι 2', page)
    self.assertIn('<b>A</b>', page)  # seat 1 is an ace
    self.assertEqual(
      page.count('aria-label="Θέση 2"'), 2 + (night_db.key.get().players[0]['seat'] == 2)
    )
    self.assertNotIn('Χωρίς θέση ακόμα', page)
    self.assertIn('Χωρίς θέση ακόμα', self.act(url, do='guest', name='Late'))
    self.assertNotIn('Τραπέζι 2', self.act(url, do='seats', tables='1'))
    # Left alone, the tables follow the players: nine at each.
    for n in range(6):
      self.act(url, do='guest', name='Guest %d' % n)
      self.act(url, do='buy', player='g%d' % (n + 1), times='1')
    page = self.act(url)
    self.assertIn('2 τραπέζια', page)
    self.assertIn('Τραπέζι 2', self.act(url, do='seats'))
    self.assertEqual(night_db.key.get(use_cache=False).setup['tables'], 2)

  def test_poker_rebuy_tournament(self):
    self.poker_players()
    self.carol.clubs = ['poker']
    self.carol.put()
    night_db = self.new_tournament()
    url = '/poker/%d/' % night_db.key.id()
    alice, bob, carol = ('u%d' % u.key.id() for u in (self.alice, self.bob, self.carol))
    for user_db in (self.bob, self.carol):
      self.login(user_db)
      self.act(url, do='in')
    self.login(self.alice)
    self.act(url, do='guest', name='Nikos')
    for player in (alice, bob, carol, 'g1'):
      self.act(url, do='buy', player=player, times='1')
    # Two buy-ins each at most until it starts, for the host too.
    early = 'Ως δύο buy-in ο καθένας πριν ξεκινήσει το ρολόι'
    self.assertIn(early, self.act(url, do='buy', player='g1', times='2'))
    self.assertNotIn(early, self.act(url))
    self.assertIn(early, self.act(url, do='buy', player='g1', times='1'))
    self.act(url, do='buy', player='g1', times='1')
    taps = night_db.key.get(use_cache=False).actions
    self.assertEqual(len(taps), 5)
    self.assertNotIn(early, self.act(url, do='undo', n=taps[-1]['n']))
    # Only the host starts the clock; it deals the seats too.
    self.login(self.bob)
    self.assertIn('Αυτό το κάνει ο οικοδεσπότης', self.act(url, do='start'))
    self.login(self.alice)
    self.assertNotIn('ETA', self.act(url))
    # The levels are there until the clock starts; then the clock is enough.
    self.assertIn('id="poker-levels"', self.client.get(url).get_data(as_text=True))
    page = self.act(url, do='start')
    self.assertNotIn('id="poker-levels"', page)
    self.assertIn('data-running="1"', page)
    self.assertRegex(page, r'ETA \d\d:(00|15|30|45)<')
    self.assertIn('ETA ', self.client.get(url + 'clock/').get_data(as_text=True))
    night_db = night_db.key.get(use_cache=False)
    self.assertTrue(all(p['seat'] for p in night_db.players))
    # Anyone playing pauses the clock or sets the minutes.
    self.login(self.bob)
    self.assertIn('data-running="0"', self.act(url, do='pause'))
    self.act(url, do='minutes', minutes='2')
    self.assertIn('data-left="120"', self.act(url))
    self.assertIn('data-left="300"', self.act(url, do='minutes', minutes='5'))
    # A tap on the time offers a few choices; only to who plays (or hosts).
    page = self.act(url)
    self.assertIn('id="poker-time-pick"', page)
    # One sets it, one adds to it, one starts over: each looks different.
    for does in ('set', 'add', 'reset'):
      self.assertEqual(page.count('poker-time-' + does), 1, does)
    self.assertIn('data-left="600"', self.act(url, do='minutes', minutes='+5'))
    dave = self.make_user('dave')  # in the club, not playing
    dave.clubs = ['poker']
    dave.put()
    self.login(dave)
    self.assertNotIn('poker-time-pick', self.act(url))
    self.login(self.bob)
    self.act(url, do='resume')
    # A double rebuy for Bob after a bad beat; the guest goes out and back.
    self.act(url, do='buy', times='2')
    self.act(url, do='bust', player='g1')
    self.act(url, do='buy', player='g1', times='1')
    # The last rebuy level: add-ons.
    self.login(self.alice)
    self.act(url, do='level', level='4')
    self.assertIn('Add-on', self.act(url))
    self.act(url, do='addon')
    self.assertIn('Add-on δεν γίνεται τώρα', self.act(url, do='addon'))
    # The fourth level runs out: the break.
    self.wind_clock(night_db, 16)
    page = self.act(url)
    self.assertIn('Διάλειμμα', page)
    self.assertIn('Τελευταία ευκαιρία για add-on', page)
    self.assertNotIn('Πάρε add-on', page)  # Alice has hers
    self.login(self.carol)
    page = self.act(url)
    self.assertIn('Πάρε add-on', page)
    # The most in one go, small under it (and for the guest); it asks with the total.
    self.assertEqual(page.count('value="max"'), 2)
    self.assertIn('Διπλό rebuy και add-on: 30\u00a0€ για 5.500 μάρκες;', page)
    page = self.act(url, do='max')
    self.assertEqual(page.count('value="max"'), 1)
    self.assertNotIn('Πάρε add-on', page)
    # Taken back in two taps, the add-on first.
    for _ in range(2):
      taps = night_db.key.get(use_cache=False).actions
      self.act(url, do='undo', n=max(a['n'] for a in taps if not a.get('undone')))
    self.assertEqual(night_db.key.get(use_cache=False).pot, 4000 + 2000 + 1000 + 1000)
    self.assertIn('Πάρε add-on', self.act(url))
    self.assertNotIn('Πάρε add-on', self.act(url, do='addon'))
    self.act(url, do='next')
    self.assertIn('Το late registration έκλεισε', self.act(url, do='buy', times='1'))
    night_db = night_db.key.get(use_cache=False)
    self.assertEqual(night_db.pot, 4000 + 2000 + 1000 + 2000)
    self.assertEqual(night_db.clock['level'], 4)
    # The field is closed: 4 entrants, winner takes all.
    self.login(self.alice)
    for player in ('g1', carol, bob):
      self.act(url, do='bust', player=player)
    page = self.act(url)
    self.assertIn('Αποτελέσματα', page)
    self.assertNotIn('ETA', page)
    self.assertIn('90\u00a0€', page)
    import poker_tour

    night_db = night_db.key.get(use_cache=False)
    self.assertEqual(poker_tour.standings(night_db.actions)[1], (2, [bob]))
    # The host fixes the order: Carol went out after Bob.
    self.act(url, do='swap', player=carol)
    night_db = night_db.key.get(use_cache=False)
    self.assertEqual(poker_tour.standings(night_db.actions)[1], (2, [carol]))
    self.act(url, do='close')
    night_db = night_db.key.get(use_cache=False)
    self.assertEqual(night_db.status, 'closed')
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('Elo +', page)
    import poker_store

    ratings, _ = poker_store.elo()
    self.assertGreater(ratings[alice], 1500)
    self.assertNotIn('g1', ratings)
    # Outside the club: the places and the Elo, not the money.
    self.client.get('/signout/')
    with self.client.session_transaction() as session:
      session.clear()
    self.login(self.make_user('dave'))
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('Elo', page)
    self.assertIn('1.500 μάρκες', page)
    self.assertNotIn('€', page)
    self.assertNotIn('€', self.client.get(url + 'clock/').get_data(as_text=True))

  def test_poker_nobody_leaves_a_tournament_that_has_started(self):
    self.poker_players()
    self.carol.clubs = ['poker']
    self.carol.put()
    night_db = self.new_tournament()
    url = '/poker/%d/' % night_db.key.id()
    alice, bob, carol = ('u%d' % u.key.id() for u in (self.alice, self.bob, self.carol))
    leave, lost, on = 'Τελικά δεν έρχομαι', 'Αν βγεις τώρα, χάνεις το παιχνίδι.', 'βγαίνεις μόνο αν'

    def players():
      return [p['id'] for p in night_db.key.get(use_cache=False).players]

    # Before the clock anyone who hasn't paid can still change their mind.
    self.login(self.carol)
    self.assertIn(leave, self.act(url, do='in'))
    self.act(url, do='leave')
    self.assertNotIn(carol, players())
    self.act(url, do='in')
    self.login(self.bob)
    self.act(url, do='in')
    self.assertNotIn(lost, self.act(url, do='buy', times='1'))
    self.login(self.alice)
    self.act(url, do='buy', times='1')
    self.act(url, do='start')
    # From then on nobody gets up: Bob can only lose, and is asked first.
    self.login(self.bob)
    page = self.act(url)
    self.assertNotIn(leave, page)
    self.assertIn(lost, page)
    self.assertIn('Έχει ήδη βάλει λεφτά', self.act(url, do='leave'))
    self.login(self.carol)
    self.assertNotIn(leave, self.act(url))
    self.assertIn(on, self.act(url, do='leave'))
    self.assertIn(carol, players())
    # The host takes off the list who never showed up, but not themselves.
    self.login(self.alice)
    self.act(url, do='leave', player=carol)
    self.assertEqual(sorted(players()), sorted([alice, bob]))
    self.act(url, do='leave')
    self.assertIn(alice, players())

  def test_poker_freezeout_deal(self):
    self.poker_players()
    night_db = self.new_tournament('freezeout', buy_in='20', stack='3000', minutes='20', tables='1')
    url = '/poker/%d/' % night_db.key.id()
    alice, bob = 'u%d' % self.alice.key.id(), 'u%d' % self.bob.key.id()
    self.login(self.bob)
    self.act(url, do='in')
    self.login(self.alice)
    for name in ('Nikos', 'Petros', 'Sakis', 'Mitsos'):
      self.act(url, do='guest', name=name)
    night_db = night_db.key.get(use_cache=False)
    for player in night_db.players:
      self.act(url, do='buy', player=player['id'], times='2')  # never double in a freezeout
    self.assertIn('Στο freezeout δεν έχει rebuy', self.act(url, do='buy', times='1'))
    self.act(url, do='start')
    self.wind_clock(night_db, 41)
    page = self.act(url)
    self.assertIn('late registration έκλεισε', page)
    self.assertIn('κλείδωσαν', page)
    # 6 entrants, 120 euros: 65/35 rounds to 80/40.
    self.assertIn('value="80"', page)
    # Three left and two paid: the payouts stand out more on the bubble only.
    for player, bubble in (('g1', False), ('g2', False), ('g3', True), ('g4', False)):
      page = self.act(url, do='bust', player=player)
      self.assertIn('poker-payouts', page)
      self.assertEqual('is-bubble' in page, bubble, player)
    self.assertIn('data-poker-deal="12000"', page)  # what the last amount is worked out from
    self.assertIn(
      'Η μοιρασιά πρέπει', self.act(url, do='deal', **{'deal-' + alice: '60', 'deal-' + bob: '50'})
    )
    page = self.act(url, do='deal', **{'deal-' + alice: '65', 'deal-' + bob: '55'})
    self.assertIn('με μοιρασιά', page)
    self.act(url, do='close')
    import poker_store

    changes = poker_store.elo_of(night_db.key.get(use_cache=False))
    self.assertEqual(changes[alice], changes[bob])  # a deal is a tie

  def closed_night(self, kind, players, actions, starts_at, demo=False):
    """A night played and closed, straight into the datastore."""
    import poker_tour

    night_db = self.model.PokerNight(
      kind=kind,
      user_key=self.alice.key,
      starts_at=starts_at,
      blinds='0.25/0.50',
      max_buy_in=30,
      status='closed',
      demo=demo,
      token='t%d' % len(actions),
      setup=dict(poker_tour.default_setup(kind), kind=kind) if kind != 'cash' else None,
      players=[
        {
          'id': pid,
          'user': int(pid[1:]) if pid[0] == 'u' else None,
          'name': name,
          'seat': None,
          'at': '',
        }
        for pid, name in players
      ],
      actions=[
        dict({'cents': 0}, **action, n=n + 1, by=action['player'], at='2026-01-10T20:00:00')
        for n, action in enumerate(actions)
      ],
    )
    night_db.put()
    return night_db

  def test_admin_poker_lists_edits_and_deletes_every_night(self):
    from datetime import datetime
    from importlib import import_module

    import poker_store

    # Days as everywhere else, with a year only when it isn't this one.
    day_time = import_module('control.poker').day_time
    now = datetime(2026, 12, 24, 1, 30)
    for value, text in (
      (datetime(2026, 12, 24, 1, 32), 'Thu 24 Dec, 03:32'),
      (datetime(2026, 12, 31, 22), 'Fri 1 Jan 2027, 00:00'),
    ):
      self.assertEqual(day_time(value, now).replace('\u00a0', ' '), text)

    self.poker_players()
    alice, bob = 'u%d' % self.alice.key.id(), 'u%d' % self.bob.key.id()
    # One being played, with money on the table: its own page can't delete it.
    real_db = self.new_night()
    self.act('/poker/%d/' % real_db.key.id(), do='buy', amount='20')
    self.client.post('/poker/%d/delete/' % real_db.key.id())
    self.assertEqual(real_db.key.get(use_cache=False).status, 'live')
    demo_db = self.new_night(self.admin, demo='y')
    secret_db = self.model.PokerNight(
      id=2027,
      user_key=self.alice.key,
      starts_at=datetime(2027, 1, 1),
      private=True,
      special='new-year',
    )
    secret_db.put()
    done_db = self.closed_night(
      'freezeout',
      [(alice, ''), (bob, '')],
      [
        {'kind': 'in', 'player': alice, 'cents': 2000},
        {'kind': 'in', 'player': bob, 'cents': 2000},
        {'kind': 'bust', 'player': bob},
      ],
      datetime(2026, 1, 10, 19),
    )
    nights = [real_db, demo_db, secret_db, done_db]

    # Admins only, the captain neither.
    self.alice.owns = ['poker']
    self.alice.put()
    self.login(self.alice)
    path = '/admin/poker/%d/' % real_db.key.id()
    self.assertEqual(self.client.get('/admin/poker/').status_code, 403)
    self.assertEqual(self.client.get(path).status_code, 403)
    self.assertEqual(self.client.post(path + 'delete/', data={'step': 0}).status_code, 403)

    self.login(self.admin)
    self.assertIn('/admin/poker/', self.client.get('/admin/').get_data(as_text=True))
    # Somebody else's invitation only night isn't here before it ends.
    path = '/admin/poker/%d/' % secret_db.key.id()
    page = self.client.get('/admin/poker/').get_data(as_text=True)
    self.assertNotIn(path, page)
    self.assertNotIn('Invitation only', page)
    self.assertEqual(self.client.get(path).status_code, 404)
    self.assertEqual(self.client.post(path + 'delete/').status_code, 404)
    self.assertNotIn('/poker/2026/', self.client.get('/admin/').get_data(as_text=True))
    secret_db.populate(status='closed', official=datetime(2026, 12, 28))
    secret_db.put()
    page = self.client.get('/admin/poker/').get_data(as_text=True)
    for night_db in nights:
      self.assertIn('data-href="/admin/poker/%d/"' % night_db.key.id(), page)
      self.assertIn('href="/poker/%s/"' % night_db.ref, page)
      self.assertIn('/admin/poker/%d/delete/' % night_db.key.id(), page)
    self.assertIn('Invitation only', page)
    self.assertIn('Finished', page)
    # Where each one is, in the order of the list: what its host typed, their
    # own place too when they never said where the New Year's game was.
    self.assertEqual(
      re.findall(r'data-label="Yavka"[^>]*>([^<]*)<', page),
      ['Alicoσπιτο', 'Alicoσπιτο', 'Kalamaria', 'Kalamaria'],
    )

    # Only the date and the place change, on a finished night too.
    path = '/admin/poker/%d/' % done_db.key.id()
    page = self.client.get(path).get_data(as_text=True)
    self.assertIn('2026-01-10T21:00', page)
    self.assertIn('value="Alicoσπιτο"', page)
    data = {'starts_at': '2026-01-11T21:30', 'place': 'Kalamaria', 'status': 'open', 'buy_in': '5'}
    self.assertEqual(self.client.post(path, data=data).status_code, 302)
    saved_db = done_db.key.get(use_cache=False)
    self.assertEqual(saved_db.starts_at, datetime(2026, 1, 11, 19, 30))
    self.assertEqual((saved_db.place, saved_db.status), ('Kalamaria', 'closed'))
    self.assertEqual((saved_db.setup, saved_db.actions), (done_db.setup, done_db.actions))

    # Everything goes, a night with money in it too, and counts no more.
    self.assertEqual([db.key for db in poker_store.played()], [done_db.key, secret_db.key])
    for night_db in nights:
      url = '/admin/poker/%d/delete/' % night_db.key.id()
      self.assertEqual(self.client.post(url).status_code, 302)
      self.assertIsNone(night_db.key.get(use_cache=False))
    self.assertEqual(poker_store.played(), [])
    # One that is already gone (a second tap) just lands on the list again.
    self.assertEqual(self.client.post(url).status_code, 302)
    self.assertEqual(self.client.get(path).status_code, 404)
    self.assertEqual(self.model.DeletedNight.query().count(), len(nights))

  def test_poker_a_deleted_night_can_come_back_for_30_days(self):
    from datetime import datetime
    from unittest import mock

    import poker_store

    self.poker_players()
    alice, bob = 'u%d' % self.alice.key.id(), 'u%d' % self.bob.key.id()
    done_db = self.closed_night(
      'freezeout',
      [(alice, ''), (bob, '')],
      [
        {'kind': 'in', 'player': alice, 'cents': 2000},
        {'kind': 'in', 'player': bob, 'cents': 2000},
        {'kind': 'bust', 'player': bob},
      ],
      datetime(2026, 1, 10, 19),
    )
    url = '/poker/%s/' % done_db.ref
    pages = ('/clubs/poker/', '/alice/', '/admin/')
    before = done_db.key.get(use_cache=False).to_dict(exclude=['modified', 'touched'])
    self.login(self.admin)

    def look():
      return [self.client.get(path).get_data(as_text=True) for path in pages]

    shown, ratings = look(), poker_store.elo()
    self.assertIn(url, shown[0])
    self.assertEqual(len(ratings[0]), 2)

    # Deleted, it shows and counts nowhere, as if it was never played.
    self.client.post('/admin/poker/%d/delete/' % done_db.key.id())
    (deleted_db,) = self.model.DeletedNight.query().fetch()
    page = self.client.get('/admin/poker/').get_data(as_text=True)
    back_url = '/admin/poker/deleted/%d/restore/' % deleted_db.key.id()
    self.assertEqual(page.count(back_url), 2)  # the Undo and the list
    self.assertIn('Freezeout, Sat\u00a010\u00a0Jan', page)
    self.assertIn('30 days left', page)
    self.assertIn('deleted by Admin', page)
    self.assertEqual(self.client.get(url).status_code, 404)
    self.assertNotIn(url, ''.join(look()))
    self.assertEqual((poker_store.played(), poker_store.elo()), ([], ({}, {})))
    self.assertEqual(poker_store.recent(), [])

    # Only the admins, and whoever deleted it, can bring it back.
    self.login(self.alice)
    own_url = '/poker/deleted/%d/restore/' % deleted_db.key.id()
    self.assertEqual(self.client.post(back_url).status_code, 403)
    self.assertEqual(self.client.post(own_url).status_code, 403)

    # One tap and everything is as it was, at the same address.
    self.login(self.admin)
    self.client.post(back_url)
    self.assertIn('is back.', self.client.get('/admin/poker/').get_data(as_text=True))
    self.assertEqual(
      done_db.key.get(use_cache=False).to_dict(exclude=['modified', 'touched']), before
    )
    self.assertEqual((look(), poker_store.elo()), (shown, ratings))
    self.assertIsNone(deleted_db.key.get(use_cache=False))
    self.assertEqual(self.client.post(back_url).status_code, 302)  # a second tap
    self.assertNotIn(back_url, self.client.get('/admin/poker/').get_data(as_text=True))

    # Deleted from its own page: the host gets the Undo, and lands back on it.
    night_db = self.new_night(self.alice)
    url = '/poker/%d/' % night_db.key.id()
    self.assertNotIn('btn-confirm', self.client.get(url).get_data(as_text=True))
    response = self.client.post(url + 'delete/')
    (deleted_db,) = self.model.DeletedNight.query().fetch()
    own_url = '/poker/deleted/%d/restore/' % deleted_db.key.id()
    page = self.client.get(response.headers['Location']).get_data(as_text=True)
    self.assertIn('Η βραδιά σβήστηκε.', page)
    self.assertIn(own_url, page)
    self.assertEqual(self.client.get(url).status_code, 404)
    response = self.client.post(own_url)
    self.assertTrue(response.headers['Location'].endswith(url))
    self.assertEqual(self.client.get(url).status_code, 200)

    # After 30 days it's off the list, and the morning's job lets go of it.
    self.client.post(url + 'delete/')
    (deleted_db,) = self.model.DeletedNight.query().fetch()
    days = lambda n: deleted_db.created + timedelta(days=n)  # noqa: E731
    left = poker_store.days_left
    self.assertEqual([left(deleted_db, days(n)) for n in (0, 0.5, 1, 29.5)], [30, 30, 29, 1])
    self.assertEqual(len(poker_store.deleted(self.admin, days(29.9))), 1)
    self.assertEqual(poker_store.deleted(self.admin, days(30)), [])
    self.assertEqual(poker_store.clear_deleted(days(29.9)), 0)
    cron = {'X-Appengine-Cron': 'true'}
    self.client.get('/admin/cron/poker/', headers=cron)
    self.assertIsNotNone(deleted_db.key.get(use_cache=False))
    with mock.patch.object(poker_store, 'KEEP_DAYS', 0):
      self.client.get('/admin/cron/poker/', headers=cron)
    self.assertIsNone(deleted_db.key.get(use_cache=False))

  def close_forgotten(self, hours):
    """The hourly job, `hours` from now."""
    import poker_store

    return poker_store.close_forgotten(datetime.utcnow() + timedelta(hours=hours))

  def started_night(self, **data):
    """A night that started an hour ago."""
    night_db = self.new_night(self.alice, **data)
    night_db.starts_at = datetime.utcnow() - timedelta(hours=1)
    night_db.put()
    return night_db

  def test_poker_a_forgotten_cash_night_closes_by_itself(self):
    import poker_stats

    self.poker_players()
    night_db = self.started_night()
    url = '/poker/%d/' % night_db.key.id()
    alice, bob = 'u%d' % self.alice.key.id(), 'u%d' % self.bob.key.id()
    self.act(url, do='guest', user=self.bob.key.id())
    self.act(url, do='buy', player=alice, amount='30')
    self.act(url, do='buy', player=bob, amount='10')
    self.act(url, do='guest', name='Nikos')
    self.act(url, do='buy', player='g1', amount='20')
    self.act(url, do='out', player='g1', custom='40')
    self.assertEqual(self.close_forgotten(23), (0, 0))
    self.assertEqual(self.close_forgotten(24.1), (1, 0))
    self.assertEqual(self.close_forgotten(24.1), (0, 0))
    night_db = night_db.key.get(use_cache=False)
    self.assertEqual((night_db.status, night_db.forgotten, night_db.pot), ('closed', True, 0))
    # 20 were left for the 30 and the 10 behind them.
    self.assertEqual(
      poker_stats.money_of(night_db), {alice: (3000, 1500), bob: (1000, 500), 'g1': (2000, 4000)}
    )
    self.assertLess(night_db.seconds, 60)  # to the last tap, not the day after

    # The admins read about it on their home page and in the list of nights.
    self.login(self.admin)
    self.assertIn('Closed by itself', self.client.get('/admin/').get_data(as_text=True))
    self.assertIn('Closed by itself', self.client.get('/admin/poker/').get_data(as_text=True))
    self.login(self.alice)

    # Its host can't open it again, only an admin; what the site did goes.
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('Έκλεισε μόνη της', page)
    self.assertIn('αυτόματα', page)
    self.assertNotIn('value="reopen"', page)
    self.assertIn('Αυτό το κάνουν μόνο οι admins.', self.act(url, do='reopen'))
    self.login(self.admin)
    self.assertIn('value="reopen"', self.client.get(url).get_data(as_text=True))
    self.act(url, do='reopen')
    night_db = night_db.key.get(use_cache=False)
    self.assertEqual((night_db.status, night_db.forgotten, night_db.pot), ('live', False, 2000))
    # And it has a day again.
    self.assertEqual(self.close_forgotten(23), (0, 0))

  def test_poker_a_forgotten_night_nobody_paid_into_is_set_aside(self):
    import poker_store

    self.poker_players()
    night_db = self.started_night()
    coming_db = self.new_night(self.alice)
    coming_db.starts_at = datetime.utcnow() + timedelta(days=3)
    coming_db.put()
    self.client.post('/poker/new/', data={'demo': 'y', 'blinds': '0.25/0.50', 'max_buy_in': '30'})
    self.assertEqual(self.close_forgotten(30), (0, 1))
    self.assertIsNone(night_db.key.get(use_cache=False))
    self.assertIsNotNone(coming_db.key.get(use_cache=False))
    self.login(self.admin)
    self.assertIn('nobody played', self.client.get('/admin/poker/').get_data(as_text=True))
    self.assertIn('Removed by itself', self.client.get('/admin/').get_data(as_text=True))
    (deleted_db,) = self.model.DeletedNight.query().fetch()
    self.assertTrue(poker_store.restore(deleted_db))
    # New Year's can be played until 7 January, so it waits for that.
    new_year_db = poker_store.open_new_year(self.admin, datetime(2031, 1, 1))
    for day, forgotten in ((3, False), (8, False), (9, True)):
      now = datetime(2031, 1, day, 12)
      self.assertEqual(poker_store.is_forgotten(new_year_db, now), forgotten, day)

  def test_poker_a_forgotten_tournament_closes_by_itself(self):
    import poker_stats
    import poker_store

    self.poker_players()

    def play(outs):
      night_db = self.started_night(
        kind='freezeout', buy_in='20', stack='3000', minutes='20', levels='25/50, 50/100, 75/150'
      )
      url = '/poker/%d/' % night_db.key.id()
      ids = ['u%d' % db.key.id() for db in (self.alice, self.bob, self.carol)]
      for db in (self.bob, self.carol):
        self.act(url, do='guest', user=db.key.id())
      for pid in ids:
        self.act(url, do='buy', player=pid, times='1')
      self.act(url, do='start')
      for pid in ids[:outs]:
        self.act(url, do='bust', player=pid)
      self.assertEqual(self.close_forgotten(24.1), (1, 0))
      return night_db.key.get(use_cache=False), url, ids

    # One left: they won, somebody only had to press the button.
    night_db, url, ids = play(2)
    self.assertEqual(poker_stats.winners(night_db), [ids[2]])
    self.assertEqual(poker_stats.money_of(night_db)[ids[2]], (2000, 6000))
    self.assertFalse(poker_stats.undecided(night_db))

    # Two left: they share what is left, ahead of who went out, and nobody won.
    night_db, url, ids = play(1)
    self.assertEqual(night_db.status, 'closed')
    self.assertEqual(poker_stats.winners(night_db), [])
    self.assertEqual(
      poker_stats.money_of(night_db),
      {ids[0]: (2000, 0), ids[1]: (2000, 3000), ids[2]: (2000, 3000)},
    )
    changes = poker_store.elo_of(night_db)
    self.assertLess(changes[ids[0]], 0)
    self.assertGreater(changes[ids[1]], 0)
    self.assertLess(night_db.seconds, 60)
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('Έκλεισε μόνη της', page)
    self.assertNotIn('με μοιρασιά', page)
    rows = dict((r['user'], r) for r in poker_stats.money_table([night_db]))
    self.assertEqual(rows[self.bob.key.id()]['paid'], 0)
    self.assertEqual(self.client.get('/clubs/poker/').status_code, 200)

    self.login(self.admin)
    self.act(url, do='reopen')
    night_db = night_db.key.get(use_cache=False)
    self.assertEqual((night_db.status, night_db.deal), ('live', None))
    night_db.key.delete()

    # Nobody went out: everyone has their own money back and no Elo moves.
    night_db, url, ids = play(0)
    self.assertEqual(set(poker_stats.money_of(night_db).values()), {(2000, 2000)})
    self.assertEqual(poker_store.elo_of(night_db), {})

  def test_poker_the_host_and_the_admins_hear_before_a_night_closes(self):
    import poker_store
    import push

    self.poker_players()
    sent = self.mock_webpush()
    self.subscribe(self.alice, self.bob, self.admin)
    night_db = self.started_night()
    url = '/poker/%d/' % night_db.key.id()
    self.started_night()  # nobody paid: nothing to close

    def quiet(hours):
      del sent[:]
      count = push.poker_quiet(datetime.utcnow() + timedelta(hours=hours))
      return count, sorted(endpoint.split('/')[-1] for endpoint, _payload, _more in sent)

    me = 'u%d' % self.alice.key.id()
    self.act(url, do='buy', player=me, amount='20')
    before = night_db.key.get(use_cache=False).touched
    self.assertEqual(quiet(11.9), (0, []))
    self.assertEqual(quiet(12.1), (2, ['admin', 'alice']))
    self.assertIn(url, sent[0][1]['url'])
    self.assertIn('κλείνει μόνη της', sent[0][1]['body'])
    self.assertEqual(quiet(13.1), (0, []))  # once
    # Telling them is not a tap: it still closes a day after the last one.
    self.assertEqual(night_db.key.get(use_cache=False).touched, before)
    # A tap starts the day, and the reminder, again.
    self.act(url, do='buy', player=me, amount='10')
    self.assertEqual(quiet(12.1)[0], 2)
    self.assertEqual(quiet(24.1), (0, []))
    self.assertEqual(poker_store.close_forgotten(datetime.utcnow() + timedelta(hours=24.1)), (1, 1))
    self.assertEqual(quiet(12.1), (0, []))

  def test_poker_the_forgotten_nights_job_runs_every_hour(self):
    self.login(self.alice)
    self.assertEqual(self.client.get('/admin/cron/poker-forgotten/').status_code, 403)
    response = self.client.get('/admin/cron/poker-forgotten/', headers={'X-Appengine-Cron': 'true'})
    self.assertEqual(
      response.get_data(as_text=True), 'cron.poker-forgotten closed=0 deleted=0 told=0'
    )

  def test_poker_a_demo_or_new_year_night_comes_back_only_if_there_is_no_other(self):
    from datetime import datetime

    import poker_store

    self.poker_players()
    opened = [
      self.new_night(self.admin, demo='y'),
      poker_store.open_new_year(self.admin, datetime(2027, 1, 1)),
    ]
    self.login(self.admin)
    for old_db in opened:
      self.client.post('/admin/poker/%d/delete/' % old_db.key.id())
      deleted_db = self.model.DeletedNight.query().order(-self.model.DeletedNight.created).get()
      back_url = '/admin/poker/deleted/%d/restore/' % deleted_db.key.id()
      if old_db.demo:
        new_db = self.new_night(self.admin, demo='y')
      else:
        new_db = poker_store.open_new_year(self.bob, datetime(2027, 1, 1))
      self.login(self.admin)
      self.client.post(back_url)
      self.assertIn('stays deleted', self.client.get('/admin/poker/').get_data(as_text=True))
      self.assertIsNotNone(deleted_db.key.get(use_cache=False))
      self.assertEqual(new_db.key.get(use_cache=False).user_key, new_db.user_key)
      # The newer one out of the way, it comes back. An invitation only one is
      # for its host to delete.
      if not old_db.demo:
        self.login(self.bob)
      self.client.post('/poker/%s/delete/' % new_db.ref)
      self.login(self.admin)
      self.client.post(back_url)
      self.assertEqual(old_db.key.get(use_cache=False).user_key, self.admin.key)
      self.assertIsNone(deleted_db.key.get(use_cache=False))

  def test_poker_a_new_night_is_today_tomorrow_or_saturday_at_eight(self):
    from datetime import datetime
    from importlib import import_module

    poker = import_module('control.poker')

    def picks(*args):  # UTC, two hours behind Athens in December
      found = poker.start_picks(datetime(2026, 12, *args))
      return [(label, value.strftime('%d %H:%M')) for label, value in found]

    self.assertEqual(
      picks(23, 1, 40),
      [('Σήμερα', '23 20:00'), ('Αύριο', '24 20:00'), ('Σάββατο', '26 20:00')],
    )
    # Already past eight: the next quarter of an hour.
    self.assertEqual(picks(23, 18, 20)[0], ('Σήμερα', '23 20:30'))
    # Saturday is said once, as tomorrow or today.
    self.assertEqual(picks(25, 10), [('Σήμερα', '25 20:00'), ('Αύριο', '26 20:00')])
    self.assertEqual(picks(26, 10), [('Σήμερα', '26 20:00'), ('Αύριο', '27 20:00')])

  def poker_where(self, url='/poker/new/'):
    """Where the set-up form has the night: the place picked, and the box's."""
    page = self.client.get(url).get_data(as_text=True)
    picked = re.findall(r'name="where" value="([^"]*)" checked', page)
    typed = re.search(r'name="place"[^>]* value="([^"]*)"', page)
    self.assertLessEqual(len(picked), 1)
    return ''.join(picked), typed.group(1) if typed else ''

  def poker_places(self, url='/poker/new/'):
    """The places to tap on it, those behind the "+3" in brackets."""
    page = self.client.get(url).get_data(as_text=True)
    places = re.findall(
      r'<label class="(poker-more)?">\s*<input type="radio" name="where" value="([^"]*)"', page
    )
    self.assertEqual(
      '+%d<' % len([1 for more, _place in places if more]) in page, 'data-more' in page
    )
    return ' '.join('(%s)' % place if more else place for more, place in places)

  def test_poker_a_night_is_at_its_hosts_own_place(self):
    self.poker_players()
    self.login(self.alice)
    form = {'starts_at': '2026-12-26T21:00', 'blinds': '0.25/0.50', 'max_buy_in': '30'}
    for kind in ('cash', 'freezeout', 'rebuy'):
      self.assertEqual(self.poker_where('/poker/new/?kind=' + kind), ('Alicoσπιτο', ''))
    # Hers, also when nothing is said about it at all.
    for place in ({'where': 'Alicoσπιτο', 'place': 'Not this one'}, {'place': ''}):
      url = '/poker/%d/' % self.new_night(**place).key.id()
      page = self.client.get(url).get_data(as_text=True)
      self.assertIn('Γιάφκα: Alicoσπιτο</li>', page)
      self.assertEqual(self.poker_where(url + 'edit/'), ('Alicoσπιτο', ''))
    self.assertIn('Γιάφκα: Alicoσπιτο', self.client.get('/clubs/poker/').get_data(as_text=True))
    # Elsewhere says where.
    response = self.client.post('/poker/new/', data=dict(form, where='other', place=' '))
    self.assertEqual(response.status_code, 200)
    self.assertIn('Γράψε πού παίζετε.', response.get_data(as_text=True))
    url = '/poker/%d/' % self.new_night(where='other', place=' The club ').key.id()
    self.assertIn('Γιάφκα: The club</li>', self.client.get(url).get_data(as_text=True))
    self.assertEqual(self.poker_where(url + 'edit/'), ('other', 'The club'))
    # The next night is at her own again, and that one is a tap.
    self.assertEqual(self.poker_where(), ('Alicoσπιτο', ''))
    self.assertEqual(self.poker_places(), 'Alicoσπιτο The club Boboσπιτο')
    # An admin puts this one back at hers, not at theirs.
    self.login(self.admin)
    self.assertEqual(self.poker_where(url + 'edit/'), ('other', 'The club'))
    self.assertEqual(self.poker_places(url + 'edit/'), 'Alicoσπιτο Boboσπιτο')
    self.client.post(url + 'edit/', data=dict(form, where='Alicoσπιτο'))
    self.assertIn('Γιάφκα: Alicoσπιτο</li>', self.client.get(url).get_data(as_text=True))

  def test_poker_the_places_to_tap_are_those_of_the_last_nights(self):
    self.poker_players()
    self.login(self.alice)
    self.assertEqual(self.poker_places(), 'Alicoσπιτο Boboσπιτο')
    # Not a member of the club, and one who left the site: no place of theirs.
    self.make_user('dan')
    for name, more in (
      ('zoi', {}),
      ('nikos', {'prospect': True}),
      ('petros', {'founder': True}),
      ('maria', {'owns': ['poker']}),
      ('sakis', {'active': False}),
    ):
      user_db = self.make_user(name)
      user_db.populate(clubs=['poker'], **more)
      user_db.put()
    # No nights yet: the others wait behind the "+5", by name and nothing else.
    others = '(Boboσπιτο) (Marioσπιτο) (Nikoσπιτο) (Petroσπιτο) (Zooσπιτο)'
    self.assertEqual(self.poker_places(), 'Alicoσπιτο ' + others)
    # One of them is a tap away, and shows wherever it is the one picked.
    night_db = self.new_night(where='Zooσπιτο', place='')
    url = '/poker/%d/' % night_db.key.id()
    self.assertIn('Γιάφκα: Zooσπιτο</li>', self.client.get(url).get_data(as_text=True))
    self.assertEqual(self.poker_where(url + 'edit/'), ('Zooσπιτο', ''))
    picked = 'Alicoσπιτο ' + others.replace('(Zooσπιτο)', 'Zooσπιτο')
    self.assertEqual(self.poker_places(url + 'edit/'), picked)
    data = {'starts_at': '', 'blinds': '0.25/0.50', 'max_buy_in': '30', 'where': 'Petroσπιτο'}
    page = self.client.post('/poker/new/', data=data).get_data(as_text=True)
    self.assertRegex(page, r'<label class="">\s*<input [^>]* value="Petroσπιτο" checked')
    # The next form starts from there, whoever hosted, the newest night first.
    self.assertEqual(
      self.poker_places(),
      'Alicoσπιτο Zooσπιτο (Boboσπιτο) (Marioσπιτο) (Nikoσπιτο) (Petroσπιτο)',
    )
    self.new_night(where='other', place='The club', starts_at='2026-12-27T21:00')
    self.new_night(place='', starts_at='2026-12-28T21:00')
    self.new_night(self.bob, place='', starts_at='2026-12-29T21:00')
    self.login(self.alice)
    self.assertEqual(
      self.poker_places(),
      'Alicoσπιτο Boboσπιτο The club Zooσπιτο (Marioσπιτο) (Nikoσπιτο) (Petroσπιτο)',
    )
    # Three of them at the most.
    self.new_night(where='Petroσπιτο', place='', starts_at='2026-12-30T21:00')
    self.assertEqual(
      self.poker_places(),
      'Alicoσπιτο Petroσπιτο Boboσπιτο The club (Zooσπιτο) (Marioσπιτο) (Nikoσπιτο)',
    )

  def test_poker_the_places_to_tap_give_no_address_away(self):
    self.poker_players()
    # An invitation only night is a secret, and so is where it is.
    night_db = self.new_night(where='other', place='Secret street 1')
    night_db.populate(private=True, invited={})
    night_db.put()
    self.assertIn('Secret street 1', self.poker_places())  # its host
    self.login(self.bob)
    self.assertNotIn('Secret', self.poker_places())
    # A founder who isn't in the club can host, without the old addresses.
    night_db = self.new_night(where='other', place='Old street 2')
    founder = self.make_user('founder')
    founder.founder = True
    founder.put()
    self.login(founder)
    self.assertIn('Old street 2', self.poker_places())
    night_db.status = 'closed'
    night_db.put()
    self.assertNotIn('Old street 2', self.poker_places())
    self.login(self.bob)
    self.assertIn('Old street 2', self.poker_places())

  def test_poker_the_name_of_a_hosts_own_place(self):
    import poker_store

    for name, place in (
      ('Geo', 'Geoσπιτο'),
      ('Nikos', 'Nikoσπιτο'),
      ('Maria', 'Marioσπιτο'),
      ('Mike', 'Mikoσπιτο'),
      ('Alex', 'Alexoσπιτο'),
      ('Λύπης', 'Λυπόσπιτο'),
      ('Μαρία', 'Μαριόσπιτο'),
      ('Γέο', 'Γεόσπιτο'),
    ):
      self.alice.nickname = name
      self.alice.put()
      self.assertEqual(poker_store.own_place(self.alice.key), place)
    self.alice.key.delete()
    self.assertEqual(poker_store.own_place(self.alice.key), '')
    self.assertEqual(poker_store.own_place(None), '')

  def played_at(self, host_db, *guest_dbs, day=10, place='', **more):
    """A cash night that is over, where everybody put money in."""
    players = [('u%d' % db.key.id(), db.nickname) for db in (host_db, *guest_dbs)]
    night_db = self.closed_night(
      'cash',
      players,
      [{'kind': 'in', 'player': pid, 'cents': 2000, 'times': 1} for pid, _name in players],
      datetime(2026, 1, day, 20),
    )
    night_db.populate(user_key=host_db.key, place=place, **more)
    night_db.put()
    return night_db

  def poker_hand_of(self, user_db, *cards):
    """Puts this hand in a member's place, as if they had won it."""
    houses_db = self.model.PokerHouses.get_by_id('poker')
    houses_db.houses[str(user_db.key.id())]['cards'] = list(cards)
    houses_db.put()

  def test_poker_house_rules_are_set_with_taps(self):
    import poker_house

    self.poker_players()
    url = '/poker/house/'
    self.assertIn('/signin/', self.client.get(url).location)
    self.login(self.carol)  # not in the Poker club
    self.assertEqual(self.client.get(url).status_code, 403)
    self.assertEqual(self.client.post(url, data={'rule': 'smoke-no'}).status_code, 403)
    self.login(self.alice)
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('<h1>Alicoσπιτο</h1>', page)
    self.assertEqual(page.count('name="rule"'), 35)
    self.assertNotIn('checked', page)
    # Looking changes nothing.
    self.assertIsNone(self.model.PokerHouses.get_by_id('poker'))
    # The cards go in the order of the taps, five of them, one for each topic.
    data = {
      'rule': ['smoke-out', 'smoke-in', 'shoes-off', 'food-felt', 'pets-dog', 'late-wait', 'nope'],
      'order': 'late-wait,pets-dog,smoke-out',
      'chips': 'yes',
      'deck': 'no',
    }
    response = self.client.post(url, data=data)
    self.assertTrue(response.location.endswith('/clubs/poker/#houses'))
    house = poker_house.of(self.alice)
    self.assertEqual(
      [rule.key for rule in house.rules],
      ['late-wait', 'pets-dog', 'smoke-out', 'shoes-off', 'food-felt'],
    )
    self.assertEqual([has for _key, has, _words in house.supplies], [True, False])
    # Its first hand came with that, and no other save changes it.
    self.assertEqual(len(house.cards), 5)
    self.assertTrue(house.hand.startswith('Ψηλό φύλλο'))
    page = self.client.get('/clubs/poker/').get_data(as_text=True)
    self.assertIn('Τα πρώτα σου φύλλα: ' + house.hand, page)
    page = self.client.get(url).get_data(as_text=True)
    self.assertEqual(page.count('checked'), 7)
    self.assertIn('name="order" value="late-wait,pets-dog,smoke-out,shoes-off,food-felt"', page)
    # Back to the night they came from, and never to another site.
    for back, where in (('/poker/12/', '/poker/12/'), ('https://evil.example/', None)):
      response = self.client.post(url, data={'rule': 'smoke-no', 'next': back})
      self.assertNotIn('evil', response.location)
      if where:
        self.assertTrue(response.location.endswith(where), response.location)
    again = poker_house.of(self.alice)
    self.assertEqual([rule.key for rule in again.rules], ['smoke-no'])
    self.assertEqual((again.supplies, again.cards), ([], house.cards))

  def test_poker_house_rules_show_on_the_nights_there(self):
    import poker_house

    self.poker_players()
    title, set_them = 'Κανόνες του σπιτιού', 'Βάλε τους κανόνες του σπιτιού σου'
    url = '/poker/%d/' % self.new_night(place='').key.id()

    def page_of(user_db, url=url):
      self.login(user_db)
      return self.client.get(url).get_data(as_text=True)

    # Nothing there yet: only whoever lives there is asked for them.
    self.assertIn(set_them, page_of(self.alice))
    self.assertNotIn(set_them, page_of(self.bob))
    self.assertNotIn(title, page_of(self.bob))
    poker_house.save(self.alice, ['smoke-out'], {'chips': False})
    page = page_of(self.bob)
    for words in (title, 'Κάπνισμα', 'Στο μπαλκόνι', 'Φέρε μάρκες', '/p/img/house/smoke-out.svg'):
      self.assertIn(words, page)
    self.assertNotIn('/poker/house/', page)
    self.assertIn('/poker/house/?next=' + url, page_of(self.alice))
    # A guest with the table's link reads them too, and whoever hasn't got it doesn't.
    night_db = self.model.PokerNight.get_by_id(int(url.split('/')[2]))
    self.client.get('/signout/')
    self.assertNotIn(title, self.client.get(url).get_data(as_text=True))
    self.client.get(url + '?k=' + night_db.token)
    self.assertIn(title, self.client.get(url).get_data(as_text=True))
    # At somebody else's, theirs hold and not the host's; elsewhere there are none.
    poker_house.save(self.bob, ['pets-cat'], {})
    night_db.place = 'Boboσπιτο'
    night_db.put()
    page = page_of(self.alice)
    self.assertIn('Έχει γάτα', page)
    self.assertNotIn('Στο μπαλκόνι', page)
    self.assertNotIn('/poker/house/', page)
    night_db.place = 'The club'
    night_db.put()
    self.assertNotIn(title, page_of(self.alice))
    # And none once it is over.
    over_db = self.played_at(self.alice, self.bob)
    self.assertNotIn(title, page_of(self.bob, '/poker/%d/' % over_db.key.id()))

  def test_poker_houses_are_ranked_by_their_hands(self):
    import poker_house

    self.poker_players()
    self.login(self.bob)
    page = self.client.get('/clubs/poker/').get_data(as_text=True)
    self.assertIn('Καμία γιάφκα δεν έχει κανόνες ακόμα.', page)
    self.assertIn('Βάλε τους κανόνες του σπιτιού σου', page)
    poker_house.save(self.alice, ['smoke-out'], {'chips': True}, now=datetime(2026, 1, 1))
    poker_house.save(self.bob, ['pets-cat'], {}, now=datetime(2026, 1, 2))
    poker_house.save(self.admin, [], {}, now=datetime(2026, 1, 3))
    self.poker_hand_of(self.alice, '7s', '5h', '4d', '3c', '2s')
    self.poker_hand_of(self.bob, 'Js', 'Jh', '4s', '4c', 'Ad')
    self.poker_hand_of(self.admin, '7d', '5c', '4h', '3s', '2d')

    def table():
      return [(house.number, house.user.username, house.hand) for house in poker_house.everyone()]

    seven = 'Ψηλό φύλλο, εφτάρι'
    two_pair = 'Δύο ζευγάρια, βαλέδες και τεσσάρια'
    # Two that are worth the same: whoever got there first.
    self.assertEqual(table(), [(1, 'bob', two_pair), (2, 'alice', seven), (3, 'admin', seven)])
    page = self.client.get('/clubs/poker/').get_data(as_text=True)
    self.assertLess(page.index('Boboσπιτο'), page.index('Alicoσπιτο'))
    for words in (two_pair, 'aria-label="J μπαστούνι"', 'Στο μπαλκόνι', 'Έχει μάρκες'):
      self.assertIn(words, page)
    # Only for whoever can have one: it tells who is in the club.
    self.login(self.carol)
    self.assertNotIn('Boboσπιτο', self.client.get('/clubs/poker/').get_data(as_text=True))
    # Whoever leaves the club is off it, and their cards are back in the deck.
    self.bob.clubs = ['tennis']
    self.bob.put()
    self.assertEqual(table(), [(1, 'alice', seven), (2, 'admin', seven)])
    poker_house.save(self.alice, [], {})
    self.assertNotIn(
      'cards', self.model.PokerHouses.get_by_id('poker').houses[str(self.bob.key.id())]
    )

  def test_poker_house_swaps_a_card_for_a_night_that_was_won(self):
    import poker_house

    self.poker_players()
    self.login(self.alice)
    url = '/poker/house/swap/'
    self.assertTrue(self.client.get(url).location.endswith('/clubs/poker/#houses'))
    night_db = self.played_at(self.alice, self.bob)
    self.assertEqual(poker_house.owner(night_db).key, self.alice.key)
    self.assertTrue(poker_house.won(night_db))
    self.assertFalse(poker_house.won(night_db))  # one swap for each night
    # It wasn't set up yet: it got its cards with the win.
    poker_house.save(self.bob, [], {})
    self.poker_hand_of(self.alice, 'As', '7h', '6d', '4c', '2s')
    self.poker_hand_of(self.bob, 'Ah', '9h', '8d', '5c', '3s')
    self.assertIn('Άλλαξε ένα φύλλο', self.client.get('/clubs/poker/').get_data(as_text=True))
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('10 Ιανουαρίου', page)
    self.assertIn('name="out" value="2s" aria-label="2 μπαστούνι" required checked', page)
    # Theirs are not for the taking; those that Bob has on loan are.
    taken = re.findall(r'name="card" value="(\w+)"[^>]* disabled', page)
    self.assertEqual(sorted(taken), ['2s', '4c', '6d', '7h', 'As'])
    # What cannot be: a card they don't have, one that is taken, one that isn't.
    for out, card in (('Kd', 'Ah'), ('2s', '7h'), ('2s', '1x'), ('', '')):
      response = self.client.post(url, data={'out': out, 'card': card})
      self.assertTrue(response.location.endswith(url), (out, card))
    self.assertEqual(poker_house.of(self.alice).cards, ['As', '7h', '6d', '4c', '2s'])
    # Bob's ace comes, and Bob gets what they left.
    response = self.client.post(url, data={'out': '2s', 'card': 'Ah'})
    self.assertTrue(response.location.endswith('/clubs/poker/#houses'))
    self.assertEqual(poker_house.of(self.alice).cards, ['As', 'Ah', '7h', '6d', '4c'])
    self.assertEqual(poker_house.of(self.bob).cards, ['9h', '8d', '5c', '3s', '2s'])
    # It is used, and the next one comes with another night.
    self.assertEqual(poker_house.of(self.alice).waiting, [])
    self.client.post(url, data={'out': '4c', 'card': 'Ks'})
    self.assertEqual(poker_house.of(self.alice).hand, 'Ζευγάρι άσοι')
    nights = [self.played_at(self.alice, self.bob, day=day) for day in (11, 12)]
    self.assertEqual([poker_house.won(night_db) for night_db in nights], [True, True])
    self.assertEqual(poker_house.of(self.alice).waiting, [db.key.id() for db in nights])
    self.assertIsNone(poker_house.swap(self.alice, '4c', 'Ks'))
    self.assertEqual(poker_house.of(self.alice).waiting, [nights[1].key.id()])
    # With a win of his own, Bob's cards are nobody else's any more.
    self.assertTrue(poker_house.won(self.played_at(self.bob, self.alice, day=13)))
    self.assertEqual(poker_house.swap(self.alice, '6d', '9h'), poker_house.TAKEN)

  def test_poker_house_counts_the_nights_that_were_played(self):
    import poker_house

    self.poker_players()
    owner_of = lambda night_db: getattr(poker_house.owner(night_db), 'username', None)
    self.assertEqual(owner_of(self.played_at(self.alice, self.bob)), 'alice')
    # At somebody's place it is theirs, whoever ran it; at nobody's, its host's.
    self.assertEqual(owner_of(self.played_at(self.alice, self.bob, place='Boboσπιτο')), 'bob')
    self.assertEqual(owner_of(self.played_at(self.alice, self.bob, place='The club')), 'alice')
    for night_db in (
      self.played_at(self.alice, self.bob, demo=True),
      self.played_at(self.alice, self.bob, status='live'),
      self.played_at(self.alice),  # alone
      self.played_at(self.carol, self.alice),  # out of the club since
    ):
      self.assertIsNone(owner_of(night_db))
      self.assertFalse(poker_house.won(night_db))
    self.assertIsNone(self.model.PokerHouses.get_by_id('poker'))

  def test_poker_house_one_deck_for_ten(self):
    import poker_house

    self.poker_players()
    member_dbs = [self.member_of('m%d' % n, 'poker') for n in range(12)]
    at = datetime(2026, 1, 1)
    dealt = [
      poker_house.save(db, [], {}, now=at + timedelta(days=n)) for n, db in enumerate(member_dbs)
    ]
    self.assertEqual(dealt, [True] * 10 + [False] * 2)
    houses = poker_house.everyone()
    cards = [card for house in houses for card in house.cards]
    self.assertEqual((len(cards), len(set(cards))), (50, 50))
    self.assertEqual([house.number for house in houses], [*range(1, 11), None, None])
    self.login(self.alice)
    page = self.client.get('/clubs/poker/').get_data(as_text=True)
    self.assertEqual(page.count('Η τράπουλα τελείωσε. Φύλλα με την πρώτη νίκη.'), 2)
    # The tenth hasn't won yet, so its cards go to the one after it that has.
    tenth = poker_house.of(member_dbs[9]).cards
    self.assertTrue(poker_house.won(self.played_at(member_dbs[10], self.alice)))
    self.assertEqual(poker_house.of(member_dbs[10]).cards, tenth)
    self.assertEqual(poker_house.of(member_dbs[9]).cards, [])
    # It can have any card but its own: the rest are free or on loan.
    self.login(member_dbs[10])
    page = self.client.get('/poker/house/swap/').get_data(as_text=True)
    self.assertEqual(len(re.findall(r'name="card"[^>]* disabled', page)), 5)

  def test_poker_house_goes_with_its_member(self):
    import poker_house

    self.poker_players()
    dan = self.member_of('dan', 'poker')
    poker_house.save(self.bob, ['pets-cat'], {'deck': True})
    poker_house.save(dan, ['smoke-no'], {})
    cards = poker_house.of(self.bob).cards
    # Two accounts of the same person: the one that is kept gets it.
    self.login(self.admin)
    keys = [user_db.key.urlsafe().decode() for user_db in (self.alice, self.bob)]
    data = {'user_keys': ','.join(keys), 'user_key': keys[0], 'name': 'A', 'username': 'alice'}
    self.assertEqual(
      self.client.post('/admin/user/merge/', data=dict(data, email='a@example.com')).status_code,
      302,
    )
    house = poker_house.of(self.stored(self.alice))
    self.assertEqual(([rule.key for rule in house.rules], house.cards), (['pets-cat'], cards))
    # Whoever is deleted leaves nothing behind.
    self.client.delete(
      '/api/v1/admin/user/', query_string={'user_keys': dan.key.urlsafe().decode()}
    )
    self.assertIsNone(self.stored(dan))
    self.assertEqual(
      list(self.model.PokerHouses.get_by_id('poker').houses), [str(self.alice.key.id())]
    )

  def back_of(self, user_db):
    """The back of this member's cards: where the picture is, and the picture itself."""
    from control import card_back

    with self.app.test_request_context('/'):
      css = card_back.card_back_css(user_db.key.get(use_cache=False))
    url = re.match(r'url\((/deck/%s\.svg\?v=\w+)\) .*#\w{6}$' % user_db.username, css)[1]
    return url, self.client.get(url)

  def test_card_back_is_a_picture_of_its_own(self):
    (url, hers), (_url, his) = self.back_of(self.alice), self.back_of(self.bob)
    self.assertNotEqual(hers.data, his.data)
    for response in (hers, his):
      self.assertEqual((response.status_code, response.mimetype), (200, 'image/svg+xml'))
      self.assertIn('immutable', response.headers['Cache-Control'])
    # It changes with its member and gets a new address. At the old one there is what they
    # have now, and nobody keeps it for good.
    self.alice.clubs = ['tennis', 'chess']
    self.alice.put()
    self.assertNotEqual(self.back_of(self.alice)[0], url)
    old = self.client.get(url)
    self.assertNotEqual(old.data, hers.data)
    self.assertNotIn('immutable', old.headers['Cache-Control'])
    self.assertEqual(self.client.get('/deck/nobody.svg').status_code, 404)

  def test_card_back_has_what_they_did_in_the_club(self):
    import card_backs
    import card_shapes

    drawn = lambda user_db: self.back_of(user_db)[1].get_data(as_text=True)
    stars = lambda svg: re.findall(r'href="#star"[^>]* fill="(#\w+)"', svg)
    neo = drawn(
      self.member_of('neo', 'poker', 'warcraft3', race='orc', owns=['poker'], founder=True)
    )
    for shape in ('poker', 'orc'):
      self.assertIn(card_shapes.SIGNS[shape], neo)
    for shape in (card_shapes.SIGNS['warcraft3'], card_shapes.MIDDLE):
      self.assertNotIn(shape, neo)
    self.assertIn(card_shapes.CROWN, neo)
    self.assertIn(card_shapes.POTATO, neo)
    # Whoever is in no club yet has the four suits.
    self.assertIn(card_shapes.SIGNS['heart'], drawn(self.member_of('trinity')))
    # Tennis: a pearl for every ten matches, and a star for a Slam and for the end of a
    # year in the first three. The one that isn't over has none yet.
    today = date.today()
    self.model.Slam(
      name='Autumn Slam',
      user_key=self.alice.key,
      draw_at=datetime(2026, 1, 1),
      status='finished',
      champion_key=self.bob.key,
    ).put()
    self.assertNotIn('pathLength="80"', drawn(self.alice))
    for n in range(12):
      self.model.Match(
        user_key=self.alice.key,
        date=today if n == 11 else date(today.year - 1, 5, n + 1),
        player1_key=self.alice.key,
        player2_key=self.bob.key,
        player1_sets=2,
        elo1=1500.0 + 10 * n,
        elo2=1500.0 - 10 * n,
        elo1_diff=10.0,
        elo2_diff=-10.0,
      ).put()
    self.assertIn('pathLength="80"', drawn(self.alice))
    metals = card_backs.METALS
    self.assertEqual(stars(drawn(self.alice)), [metals['gold']])
    self.assertEqual(stars(drawn(self.bob)), [metals['gold'], metals['silver']])

  def test_poker_the_new_year_night_is_opened_from_20_december(self):
    from datetime import date
    from datetime import datetime
    from unittest import mock

    import poker_store
    import push
    import slam_store

    self.poker_players()
    self.alice.owns = ['poker']
    self.alice.put()
    start = datetime(2027, 1, 1)  # 02:00 in Athens
    opens = datetime(2026, 12, 19, 22)  # midnight in Athens
    when = poker_store.new_year_start
    self.assertIsNone(when(self.alice, opens - timedelta(minutes=1)))
    self.assertEqual(when(self.alice, opens), start)
    self.assertEqual(when(self.alice, start - timedelta(minutes=30)), start)
    # Not opened by then, it still can be until the end of 7 January.
    self.assertEqual(when(self.alice, start), datetime(2027, 1, 1, 18))  # 20:00 in Athens
    self.assertEqual(when(self.alice, datetime(2027, 1, 7, 21, 50)), datetime(2027, 1, 7, 22))
    self.assertIsNone(when(self.alice, datetime(2027, 1, 7, 22)))
    self.assertIsNone(when(self.bob, opens))  # neither the captain nor an admin

    button = 'action="/poker/new-year/"'
    self.login(self.alice)
    with mock.patch.object(poker_store, 'new_year_start', return_value=start):
      page = self.client.get('/clubs/poker/').get_data(as_text=True)
      self.assertIn(button, page)
      self.assertIn('Άνοιξε την Πρωτοχρονιάτικη Πόκα 2026', page)
      url = self.client.post('/poker/new-year/').headers['Location']
    night_db = poker_store.by_ref(url.split('/')[-2])
    self.assertEqual((night_db.kind, night_db.starts_at), ('cash', start))
    self.assertEqual(night_db.user_key, self.alice.key)
    self.assertIsNone(when(self.alice, opens))  # opened: the button is gone
    # One a season, even when two press together.
    self.assertEqual(poker_store.open_new_year(self.bob, start).user_key, self.alice.key)
    self.assertEqual(url[-6:], '/2026/')
    self.assertIsNone(when(self.alice, datetime(2027, 1, 5)))
    # Opened late or moved, it is still the night of the year before.
    self.assertEqual(self.client.get('/poker/2027/').status_code, 200)  # its first address
    self.assertEqual(self.client.get('/poker/2025/').status_code, 404)
    self.assertEqual(when(self.alice, datetime(2027, 12, 21)), datetime(2028, 1, 1))
    with mock.patch.object(slam_store, 'today', return_value=date(2026, 12, 23)):
      page = self.client.get(url).get_data(as_text=True)
      self.assertIn('<h1>Η Πρωτοχρονιάτικη Πόκα 2026!</h1>', page)
      self.assertIn('Παρασκευή 1 Ιανουαρίου 2027, 02:00', page)
      self.assertIn('Η τελευταία πόκα του 2026</span>', page)
      self.assertIn('Η γιάφκα επιβεβαιώνεται ως Τετάρτη 30 Δεκεμβρίου', page)
      page = self.client.get('/clubs/poker/').get_data(as_text=True)
      self.assertIn('Η Πρωτοχρονιάτικη Πόκα 2026', page)
    # The next cash game doesn't start from it.
    self.assertIsNone(poker_store.last_of_kind('cash'))

    # Two days before, the host is asked where; once it has a place, nobody.
    # While it is a rehearsal not even they are.
    sent = []
    with mock.patch.object(push, 'send', side_effect=lambda *args, **kw: sent.append(args) or True):
      self.assertEqual(push.poker_places(date(2026, 12, 30)), 0)
      self.act(url, do='official')
      self.assertEqual(push.poker_places(date(2026, 12, 29)), 0)
      self.assertEqual(push.poker_places(date(2026, 12, 30)), 1)
      self.assertEqual(sent[0][1], 'Η Πρωτοχρονιάτικη Πόκα 2026')
      self.assertTrue(sent[0][3].endswith(url + 'edit/'))
      # No place is picked for the host: saving something else leaves it open.
      self.assertEqual(self.poker_where(url + 'edit/'), ('', ''))
      form = {'starts_at': '2027-01-01T02:00', 'blinds': '0.25/0.50', 'max_buy_in': '50'}
      self.client.post(url + 'edit/', data=form)
      self.assertEqual(push.poker_places(date(2026, 12, 30)), 1)
      self.client.post(url + 'edit/', data=dict(form, where='Alicoσπιτο'))
      self.assertEqual(push.poker_places(date(2026, 12, 30)), 0)
    self.assertIn('Γιάφκα: Alicoσπιτο</li>', self.client.get(url).get_data(as_text=True))
    self.assertEqual(self.poker_where(url + 'edit/'), ('Alicoσπιτο', ''))
    self.assertEqual(self.client.get('/admin/cron/poker/').status_code, 403)
    self.login(self.bob)
    self.assertEqual(self.client.post('/poker/new-year/').status_code, 403)

    # The max is 50, and 100 once they have played for three hours.
    self.login(self.alice)
    me = 'u%d' % self.alice.key.id()
    self.assertIn(
      'Max buy-in 50 € · 100 € μετά από 3 ώρες', self.client.get(url).get_data(as_text=True)
    )
    self.act(url, do='guest', name='Nikos')
    self.big_button(url)
    self.assertIn('Πάνω από το max buy-in', self.act(url, do='buy', player=me, amount='60'))
    self.act(url, do='buy', player=me, amount='50')
    live_url = url + 'live/?step=%d'
    step = night_db.key.get().step
    self.assertEqual(self.client.get(live_url % step).status_code, 204)
    night_db = night_db.key.get()
    night_db.actions[0]['at'] = (datetime.utcnow() - timedelta(hours=3, minutes=1)).isoformat(
      timespec='seconds'
    )
    night_db.put()
    live = self.client.get(live_url % step)  # moves on without a tap
    self.assertEqual(live.status_code, 200)
    self.assertIn('Max buy-in 100 €<', live.get_data(as_text=True))
    self.act(url, do='buy', player=me, amount='100')
    self.assertEqual(night_db.key.get().pot, 15000)
    # The host's own number replaces it.
    self.client.post(url + 'edit/', data=dict(form, max_buy_in='70'))
    self.assertEqual(poker_store.max_now(night_db.key.get()), 70)

  def test_poker_a_special_night_is_a_rehearsal_first(self):
    from datetime import date
    from datetime import datetime

    import poker_store
    import push

    sent = self.mock_webpush()
    self.poker_players()
    self.alice.admin = True
    self.alice.put()
    everyone = (self.alice, self.bob, self.carol, self.admin)
    self.subscribe(*everyone)
    night_db = self.new_year_night(real=False)
    url, link = '/poker/2026/', '/invitation/%s/' % night_db.token
    name = 'Η Πρωτοχρονιάτικη Πόκα 2026'
    alice, bob, carol = ('u%d' % db.key.id() for db in everyone[:3])
    fresh = lambda: night_db.key.get(use_cache=False)  # noqa: E731

    # The host clicks through all of it, to the very end.
    self.login(self.alice)
    self.assertIn('Τέλος το demo', self.client.get(url).get_data(as_text=True))
    page = self.client.get('/clubs/poker/').get_data(as_text=True)
    self.assertIn(name, page)
    self.assertIn('bi-cone-striped"></span> Demo</span>', page)
    form = {'starts_at': '2027-01-01T03:00', 'blinds': '0.25/0.50', 'max_buy_in': '50'}
    self.client.post(url + 'edit/', data=dict(form, where='Alicoσπιτο'))
    for member in (bob, carol):
      live = self.act(url, do='guest', user=member[1:])
    self.assertNotIn('Φεύγουν στις', live)
    self.assertNotIn('wa.me', live)
    self.act(url, do='guest', name='Nikos')
    self.act(url, do='yes', user=bob[1:])
    self.act(url, do='no', user=carol[1:])
    self.client.post(url + 'edit/', data=dict(form, where='Alicoσπιτο', seats='y'))
    self.assertEqual(sorted(p['seat'] for p in fresh().players), [1, 2, 3])
    self.act(url, do='begin')
    self.act(url, do='buy', player=alice, amount='50')
    self.act(url, do='buy', player=bob, amount='50')
    self.assertEqual(push.poker_quiet(datetime(2027, 1, 1, 14)), 0)
    self.act(url, do='out', player=bob, custom='80')
    self.act(url, do='out', player=alice, custom='20')
    self.act(url, do='close')
    self.assertEqual(fresh().status, 'closed')

    # Nobody hears of it or finds it, and it counts nowhere, over or not.
    self.run_tasks()
    self.assertEqual(push.poker_places(date(2026, 12, 30)), 0)
    self.assertEqual((sent, fresh().news_at, fresh().told), ([], None, None))
    self.assertEqual(poker_store.played(), [])
    self.assertEqual(self.close_forgotten(23), (0, 0))
    for user_db in everyone[1:]:
      self.login(user_db)
      self.assertNotIn(name, self.client.get('/clubs/poker/').get_data(as_text=True))
      for path in (url, link, url + 'live/'):
        self.assertEqual(self.client.get(path).status_code, 404, path)
      self.assertEqual(self.client.post(url + 'act/', data={'do': 'official'}).status_code, 404)
    self.assertNotIn(url, self.client.get('/admin/poker/').get_data(as_text=True))

    # The host's switch: what was clicked never happened, and everybody on the
    # list is asked. The list, the place and the time stay.
    self.login(self.alice)
    self.act(url, do='official')
    night_db = fresh()
    self.assertEqual((night_db.status, night_db.actions, night_db.seconds), ('open', [], None))
    self.assertEqual(night_db.invited, {bob[1:]: 'asked', carol[1:]: 'asked'})
    self.assertEqual([p['id'] for p in night_db.players], [alice, 'g1'])
    self.assertEqual([p['seat'] for p in night_db.players], [None, None])
    self.assertEqual((night_db.place, night_db.starts_at.hour), ('Alicoσπιτο', 1))
    page = self.client.get(url).get_data(as_text=True)
    self.assertNotIn('Τέλος το demo', page)
    self.assertIn('Φεύγουν στις', page)
    self.assertRegex(page, r'<b>«Έχεις πρόσκληση»</b> Bob, Carol')

    # It turns back for as long as nobody has heard, and then nothing leaves.
    self.assertIn('Πίσω στο demo', page)
    self.act(url, do='rehearsal')
    self.assertIn('Τέλος το demo', self.client.get(url).get_data(as_text=True))
    self.assertEqual(self.send_news(night_db), 0)
    self.act(url, do='official')
    self.assertEqual(self.send_news(night_db), 2)
    self.assertNotIn('Πίσω στο demo', self.client.get(url).get_data(as_text=True))
    self.assertIn('Το έμαθαν ήδη', self.act(url, do='rehearsal'))
    self.assertFalse(fresh().rehearsal)
    self.assertEqual(self.pushes(sent, 'alice') + self.pushes(sent, 'admin'), [])

    # One nobody switched goes by itself after 7 January, whatever is in it.
    old_db = poker_store.open_new_year(self.alice, datetime(2031, 1, 1))
    self.act('/poker/2030/', do='guest', name='Nikos')
    self.act('/poker/2030/', do='begin')
    self.act('/poker/2030/', do='buy', player=alice, amount='50')
    self.assertFalse(poker_store.is_forgotten(old_db.key.get(), datetime(2031, 1, 8, 12)))
    self.assertEqual(poker_store.close_forgotten(datetime(2031, 1, 9, 12)), (0, 2))
    self.assertIsNone(old_db.key.get(use_cache=False))

  def test_poker_news_of_a_special_night_waits_for_ten_quiet_minutes(self):
    from datetime import datetime
    from unittest import mock

    import poker_notify
    import poker_store

    sent = self.mock_webpush()
    self.poker_players()
    dave = self.make_user('dave')
    self.subscribe(self.alice, self.bob, self.carol, dave)
    night_db = self.new_year_night()
    url, link = '/poker/2026/', '/invitation/%s/' % night_db.token
    bob, carol, daves = (str(db.key.id()) for db in (self.bob, self.carol, dave))
    fresh = lambda: night_db.key.get(use_cache=False)  # noqa: E731
    waiting = lambda: poker_notify.waiting(fresh())  # noqa: E731
    form = {'starts_at': '2027-01-01T02:00', 'blinds': '0.25/0.50', 'max_buy_in': '50'}

    def edit(**data):
      self.assertEqual(self.client.post(url + 'edit/', data=dict(form, **data)).status_code, 302)

    def heard():
      """Whose phone says what once the quiet minutes are over."""
      del sent[:]
      self.send_news(night_db)
      self.run_tasks()
      return sorted((where.split('/')[-1], data['title']) for where, data, _more in sent)

    # Every change starts the ten minutes again, and a slip taken back in them
    # is never said.
    self.login(self.alice)
    with mock.patch.object(poker_notify, 'datetime', wraps=datetime) as clock:
      for minute, member in ((0, bob), (7, carol), (9, daves)):
        clock.utcnow.return_value = datetime(2026, 12, 28, 10, minute)
        self.act(url, do='guest', user=member)
      self.assertEqual(fresh().news_at, datetime(2026, 12, 28, 10, 19))
      # What they don't hear of holds nobody up.
      clock.utcnow.return_value = datetime(2026, 12, 28, 10, 12)
      self.act(url, do='guest', name='Nikos')
      edit(seats='y')
      self.assertEqual(fresh().news_at, datetime(2026, 12, 28, 10, 19))
      live = self.act(url, do='forget', user=daves)
      self.assertEqual(fresh().news_at, datetime(2026, 12, 28, 10, 22))
      self.assertIn('Φεύγουν στις 12:22', live)  # in Athens
      self.assertEqual(poker_notify.send_news(night_db.key, datetime(2026, 12, 28, 10, 21)), 0)
    self.assertEqual(sent, [])

    # Until their phone says so they don't find it, unless they come with the
    # link the host sent.
    def finds(user_db):
      self.login(user_db)
      return self.client.get(url).status_code == 200

    self.assertEqual([finds(db) for db in (self.bob, self.carol, dave)], [False, False, False])
    self.assertEqual(self.client.get(link).status_code, 404)  # dave is off it again
    self.login(self.carol)
    self.assertEqual(self.client.get(link).headers['Location'], url)
    self.assertTrue(finds(self.carol))
    self.assertEqual(waiting(), {'invited': [bob, carol]})
    self.act(url, do='yes')  # so there is no need to tell her
    self.assertEqual(waiting(), {'invited': [bob]})
    self.assertEqual(poker_notify.send_answers(night_db.key, fresh().answers_at), 1)  # the host
    self.assertEqual(heard(), [('bob', 'Έχεις πρόσκληση')])
    # What it says, and not what it is for.
    ((_where, data, more),) = sent
    self.assertEqual(data['body'], poker_store.INVITATION)
    self.assertTrue(data['url'].endswith(link))
    self.assertEqual([finds(db) for db in (self.bob, self.carol, dave)], [True, True, False])
    self.assertEqual((waiting(), heard()), ({}, []))

    # Whatever changes, those who come and those who haven't said hear what, once.
    self.login(self.alice)
    both = lambda title: [('bob', title), ('carol', title)]  # noqa: E731
    edit(where='Alicoσπιτο')
    self.assertEqual(heard(), both('Βγήκε η γιάφκα'))
    self.assertIn('Γιάφκα: Alicoσπιτο', sent[0][1]['body'])
    edit(where='Boboσπιτο')
    self.assertIn('«Άλλαξε η γιάφκα»</b> σε όσους', self.client.get(url).get_data(as_text=True))
    edit(where='Alicoσπιτο')  # a slip
    self.assertEqual((waiting(), fresh().news_at, heard()), ({}, None, []))
    edit(where='Alicoσπιτο', starts_at='2027-01-01T03:00')
    self.assertEqual(heard(), both('Άλλαξε η ώρα'))
    self.assertIn('Παρασκευή 1 Ιανουαρίου 2027, 03:00', sent[0][1]['body'])
    edit(where='Alicoσπιτο', starts_at='2027-01-02T03:00')
    self.assertEqual(heard(), both('Άλλαξε η μέρα'))
    form.update(starts_at='2027-01-02T03:00', max_buy_in='70')
    edit(where='Alicoσπιτο')
    self.assertEqual(heard(), both('Κάτι άλλαξε'))
    self.assertNotIn('70', sent[0][1]['body'])  # no money on a locked screen
    # A task that got lost: the job of every hour has it.
    edit(where='Boboσπιτο')
    due = fresh().news_at
    del sent[:]
    self.assertEqual(poker_notify.send_late(due), 0)
    self.assertEqual(poker_notify.send_late(due + timedelta(minutes=30)), 2)
    self.assertEqual((waiting(), len(sent)), ({}, 2))
    edit(where='Alicoσπιτο')
    heard()
    # An answer is no news to the others.
    self.login(self.bob)
    self.act(url, do='yes')
    self.assertEqual((waiting(), heard()), ({}, []))

    # Off the list: they lose it at once and hear it later, with no reason.
    # Back by then, they are where they were and hear nothing.
    self.login(self.alice)
    live = self.act(url, do='forget', user=bob)
    self.assertRegex(live, r'<b>«Είσαι εκτός λίστας»</b> Bob')
    self.assertFalse(finds(self.bob))
    self.login(self.alice)
    self.act(url, do='guest', user=bob)
    self.assertTrue(poker_store.at_table(self.bob, fresh()))
    self.assertEqual((waiting(), heard()), ({}, []))
    self.act(url, do='forget', user=bob)
    self.assertEqual(heard(), [('bob', 'Είσαι εκτός λίστας')])
    self.assertEqual(sent[0][1]['body'], 'Χωρίς εξηγήσεις. Μίλα με τον οικοδεσπότη.')
    self.assertTrue(sent[0][1]['url'].endswith('/alice/'))
    # Asked again, it is an invitation like the first one.
    self.act(url, do='guest', user=bob)
    self.assertEqual(heard(), [('bob', 'Έχεις πρόσκληση')])

    # Whoever said no themselves hears of nothing more, not even that they are
    # off the list.
    self.login(self.bob)
    self.act(url, do='no')
    self.login(self.alice)
    edit(where='Boboσπιτο')
    self.assertEqual(heard(), [('carol', 'Άλλαξε η γιάφκα')])
    self.act(url, do='forget', user=bob)
    self.assertEqual((waiting(), heard()), ({}, []))

    # Called off: whoever knows hears, unless it is back within the minutes.
    def deleted():
      self.assertEqual(self.client.post(url + 'delete/').status_code, 302)
      return self.model.DeletedNight.query().order(-self.model.DeletedNight.created).get()

    def off(deleted_db):
      del sent[:]
      later = deleted_db.created + timedelta(minutes=10)
      poker_notify.send_off(deleted_db.key, later)
      poker_notify.send_off(deleted_db.key, later)  # a task that runs twice
      return [(where.split('/')[-1], data['title']) for where, data, _more in sent]

    deleted_db = deleted()
    self.assertTrue(poker_store.restore(deleted_db))
    self.assertEqual((off(deleted_db), waiting()), ([], {}))
    deleted_db = deleted()
    self.assertEqual(off(deleted_db), [('carol', 'Ακυρώθηκε')])
    self.assertTrue(poker_store.restore(deleted_db.key.get(use_cache=False)))
    self.assertEqual(heard(), [('carol', 'Έχεις πρόσκληση')])

  def test_poker_the_invitation_to_a_special_night(self):
    self.poker_players()
    dave = self.make_user('dave')
    night_db = self.new_year_night()
    url, look = '/poker/2026/', '/poker/2026/invitation/'
    bob, carol, daves = (str(db.key.id()) for db in (self.bob, self.carol, dave))
    read = lambda path=url: self.client.get(path).get_data(as_text=True)  # noqa: E731
    self.login(self.alice)
    form = {'starts_at': '2027-01-01T02:00', 'blinds': '0.25/0.50', 'max_buy_in': '50'}
    self.client.post(url + 'edit/', data=dict(form, where='Alicoσπιτο'))
    for member in (bob, carol, daves):
      self.act(url, do='guest', user=member)
    self.act(url, do='guest', name='Nikos')
    self.act(url, do='yes', user=daves)
    self.send_news(night_db)

    # In a sealed envelope: who asks, when, where, how much, and the rules. Not
    # who else, and no map: everybody knows the house.
    self.login(self.bob)
    page = read()
    for said in (
      'Επίσημη πρόσκληση',
      '<h1>Η Πρωτοχρονιάτικη Πόκα 2026</h1>',
      'Παρασκευή 1 Ιανουαρίου 2027',
      '02:00',
      'Alicoσπιτο',
      'Ξέρεις πού είναι.',
      'έως 50 €',
      'έως 100 € μετά από 3 ώρες',
      'κανείς δεν μιλάει για το Fight Club',
      'Δεν φέρνεις κανέναν.',
      'Δέχομαι',
      'Αρνούμαι',
      'Μετά μόνο ο οικοδεσπότης μπορεί να σε ξανακαλέσει.',
      'class="invite-envelope"',
    ):
      self.assertIn(said, page)
    for hidden in ('Carol', 'Dave', 'Nikos', 'maps', night_db.token):
      self.assertNotIn(hidden, page)

    # Yes: who is coming, not who was asked.
    live = self.act(url, do='yes')
    coming = re.findall(r'<b>(\w+)</b>\s*</li>', live)
    self.assertEqual(sorted(coming), ['Alice', 'Bob', 'Dave', 'Nikos'])
    self.assertNotIn('Carol', live)
    page = read()
    self.assertIn('Είσαι μέσα', page)
    self.assertNotIn('invite-envelope', page)

    # No: it never happened, and only the host can ask again.
    self.login(self.carol)
    live = self.act(url, do='no')
    for page in (live, read(), self.act(url, do='yes')):
      self.assertIn('Δεν υπήρξε ποτέ πρόσκληση.', page)
      for hidden in ('Πόκα', 'Alic', '02:00', 'name="do" value="yes"'):
        self.assertNotIn(hidden, page)
    self.login(self.alice)
    self.act(url, do='guest', user=carol)
    self.login(self.carol)
    self.assertIn('Δέχομαι', read())

    # The host looks at it as they do, and at both answers. Nothing is saved.
    self.login(self.alice)
    before = night_db.key.get(use_cache=False).step
    page = read(look)
    self.assertIn('invite-envelope', page)
    self.assertIn('href="%s?said=in"' % look, page)
    self.assertNotIn('data-poker-form', page)
    self.assertIn('Είσαι μέσα', read(look + '?said=in'))
    self.assertIn('Δεν υπήρξε ποτέ πρόσκληση.', read(look + '?said=no'))
    self.assertEqual(night_db.key.get(use_cache=False).step, before)
    for user_db in (self.bob, self.admin):
      self.login(user_db)
      self.assertEqual(self.client.get(look).status_code, 404)
    self.client.get('/signout/')
    self.assertEqual(self.client.get(look).status_code, 404)
    open_db = self.new_night()
    self.assertEqual(self.client.get('/poker/%s/invitation/' % open_db.ref).status_code, 404)

  def test_poker_whoever_said_yes_is_at_the_table_and_not_on_the_list(self):
    self.poker_players()
    night_db = self.new_year_night()
    url = '/poker/2026/'
    bob, carol = str(self.bob.key.id()), str(self.carol.key.id())
    self.login(self.alice)

    def where(live):
      """{name: (what it says, what the host can tap)} on the list, and at the
      table."""
      found = []
      for section in ('poker-invited', 'poker-players'):
        part = live.split('poker-panel %s"' % section)[1].split('</section>')[0]
        found.append({})
        for row in part.split('</ol>')[0].split('<li class="poker-row')[1:]:
          name = re.search(r'poker-row-name">(\w+)', row)[1]
          said = re.search(r'<small[^>]*>(?:<span.*?</span>)?\s*(.*?)\s*</small>', row, re.S)[1]
          found[-1][name] = (said, re.findall(r'name="do" value="(\w+)"', row))
      return found

    host = {'Alice': ('έρχεται', [])}
    self.act(url, do='guest', user=bob)
    live = self.act(url, do='guest', user=carol)
    self.assertEqual([row[1] for row in where(live)[0].values()], [['yes', 'no', 'forget']] * 2)
    self.send_news(night_db)
    waits = ('περιμένουμε απάντηση · χωρίς ειδοποιήσεις στο κινητό', ['yes', 'no', 'forget'])
    self.assertEqual(where(self.act(url)), [{'Bob': waits, 'Carol': waits}, host])

    # A yes leaves the list for the table, with what the host can still tap. A
    # no stays on it.
    for user_db, said in ((self.bob, 'yes'), (self.carol, 'no')):
      self.login(user_db)
      self.act(url, do=said)
    self.login(self.alice)
    comes = ('έρχεται · χωρίς ειδοποιήσεις στο κινητό', ['no', 'forget'])
    refused = ('αρνήθηκε', ['guest', 'yes', 'forget'])
    self.assertEqual(where(self.act(url)), [{'Carol': refused}, dict(host, Bob=comes)])

    # The host's word counts the same, and from the table one goes back to it.
    live = self.act(url, do='yes', user=carol)
    self.assertEqual(where(live), [{}, dict(host, Bob=comes, Carol=comes)])
    live = self.act(url, do='no', user=bob)
    self.assertEqual(where(live), [{'Bob': refused}, dict(host, Carol=comes)])
    live = self.act(url, do='forget', user=carol)
    gone = ('εκτός λίστας · χωρίς ειδοποιήσεις στο κινητό', ['guest'])
    self.assertEqual(where(live), [{'Bob': refused, 'Carol': gone}, host])
    live = self.act(url, do='guest', user=carol)
    self.assertEqual(where(live), [{'Bob': refused}, dict(host, Carol=comes)])
    # A guest has no invitation to go back to.
    live = self.act(url, do='guest', name='Nikos')
    self.assertEqual(where(live)[1]['Nikos'], ('έρχεται', ['leave']))
    guest = night_db.key.get(use_cache=False).players[-1]['id']
    self.assertNotIn('Nikos', where(self.act(url, do='leave', player=guest))[1])

    # Once it has started, for as long as they haven't bought in.
    self.big_button(url)
    self.assertEqual(
      where(self.act(url))[1]['Carol'], ('δεν έκατσε ακόμα', ['buy', 'no', 'forget'])
    )
    live = self.act(url, do='buy', player='u%s' % carol, amount='20')
    self.assertEqual(where(live)[1]['Carol'], ('παίζει', ['buy', 'out']))
    self.assertIn('poker-error', self.act(url, do='no', user=carol))

  def test_poker_the_host_and_the_admins_hear_who_said_what(self):
    from datetime import datetime
    from unittest import mock

    import poker_notify

    self.poker_players()
    dave, erin = self.make_user('dave'), self.make_user('erin')
    dave.admin = True
    dave.put()
    self.subscribe(self.alice, self.bob, self.carol, self.admin, dave, erin)
    night_db = self.new_year_night(real=False)
    url = '/poker/2026/'
    fresh = lambda: night_db.key.get(use_cache=False)  # noqa: E731

    def say(user_db, **data):
      self.login(user_db)
      self.act(url, **data)

    # In the rehearsal the host reads it, and nobody hears.
    say(self.alice, do='guest', user=self.bob.key.id())
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('10 λεπτά μετά την απάντηση, εσύ και οι admins', page)
    self.assertIn('<b>Bob δέχτηκε την πρόσκληση</b> Έρχονται: 2 · Απάντησαν όλοι', page)
    for said in ('yes', 'no', 'yes'):
      say(self.alice, do=said, user=self.bob.key.id())
    self.assertEqual((fresh().answers, self.send_answers(night_db)), (None, {}))
    say(self.alice, do='official')
    for user_db in (self.carol, dave, erin):
      say(self.alice, do='guest', user=user_db.key.id())
    self.send_news(night_db)
    self.assertEqual((fresh().answers, self.send_answers(night_db)), (None, {}))

    # Ten quiet minutes after the last answer, all of them together: to its host,
    # to an admin who isn't on the list and to one who is. The last word counts.
    with mock.patch.object(poker_notify, 'datetime', wraps=datetime) as clock:
      for minute, user_db, said in (
        (0, self.bob, 'no'),
        (4, erin, 'yes'),
        (9, erin, 'leave'),
      ):
        clock.utcnow.return_value = datetime(2026, 12, 28, 10, minute)
        say(user_db, do=said)
      self.assertEqual(fresh().answers_at, datetime(2026, 12, 28, 10, 19))
      # What the host changes meanwhile holds nobody up, and is no answer.
      clock.utcnow.return_value = datetime(2026, 12, 28, 10, 15)
      say(self.alice, do='guest', user=self.bob.key.id())
      self.assertEqual(fresh().answers_at, datetime(2026, 12, 28, 10, 19))
      clock.utcnow.return_value = datetime(2026, 12, 28, 10, 16)
      say(self.bob, do='yes')
      self.assertEqual(fresh().answers_at, datetime(2026, 12, 28, 10, 26))
      clock.utcnow.return_value = datetime(2026, 12, 28, 10, 25)
      two = (
        '2 απαντήσεις στην πρόσκληση',
        'Ναι: Bob · Όχι: Erin · Έρχονται: 2 · Περιμένουμε: 2',
      )
      self.assertEqual(self.send_answers(night_db), {'alice': two, 'admin': two, 'dave': two})
    self.assertEqual((fresh().answers, fresh().answers_at), (None, None))

    # Said twice, or by the host for them: nothing new.
    say(self.bob, do='yes')
    say(self.alice, do='no', user=self.bob.key.id())
    say(self.alice, do='yes', user=self.bob.key.id())
    self.assertEqual(self.send_answers(night_db), {})

    # An admin doesn't hear their own answer, and nothing more after a no.
    say(dave, do='yes')
    one = ('Dave δέχτηκε την πρόσκληση', 'Έρχονται: 3 · Περιμένουμε: 1')
    self.assertEqual(self.send_answers(night_db), {'alice': one, 'admin': one})
    say(dave, do='leave')
    one = ('Dave αρνήθηκε την πρόσκληση', 'Έρχονται: 2 · Περιμένουμε: 1')
    self.assertEqual(self.send_answers(night_db), {'alice': one, 'admin': one})
    say(self.carol, do='yes')
    one = ('Carol δέχτηκε την πρόσκληση', 'Έρχονται: 3 · Απάντησαν όλοι')
    self.assertEqual(self.send_answers(night_db), {'alice': one, 'admin': one})

    # It opens the night for whoever can see it, and its host's page for the
    # rest. What it is for is nowhere in it.
    sent = self.mock_webpush()
    say(self.carol, do='leave')
    at = fresh().answers_at
    self.assertEqual(poker_notify.send_late(at), 0)
    self.assertEqual(poker_notify.send_late(at + timedelta(minutes=30)), 2)  # a lost task
    urls = dict((where.split('/')[-1], data['url']) for where, data, _more in sent)
    self.assertTrue(urls['alice'].endswith('/invitation/%s/' % night_db.token))
    self.assertTrue(urls['admin'].endswith('/alice/'))
    for _where, data, _more in sent:
      self.assertNotRegex(data['title'] + data['body'], '(?i)πόκ|poker|τραπέζι')
    self.login(self.admin)
    self.assertEqual(self.client.get(url).status_code, 404)

    # Whoever the host moved since is no news, and neither is anything once it
    # is over.
    for user_db in (self.carol, erin):
      say(self.alice, do='guest', user=user_db.key.id())
    say(self.carol, do='yes')
    say(self.alice, do='forget', user=self.carol.key.id())
    self.assertEqual(self.send_answers(night_db), {})
    say(erin, do='yes')
    say(self.alice, do='no', user=self.bob.key.id())
    self.big_button(url)
    for player in fresh().players:
      self.act(url, do='buy', player=player['id'], amount='20')
    for player in fresh().players:
      self.act(url, do='out', player=player['id'], custom='20')
    self.act(url, do='close')
    self.assertEqual(fresh().status, 'closed')
    self.assertEqual(self.send_answers(night_db), {})

  def test_poker_a_special_night_starts_with_its_hosts_button(self):
    from datetime import datetime
    from importlib import import_module
    from unittest import mock

    sent = self.mock_webpush()
    self.poker_players()
    dave = self.make_user('dave')
    self.subscribe(self.alice, self.bob, self.carol, dave)
    night_db = self.new_year_night()
    url = '/poker/2026/'
    alice = 'u%d' % self.alice.key.id()
    fresh = lambda: night_db.key.get(use_cache=False)  # noqa: E731
    read = lambda: self.client.get(url).get_data(as_text=True)  # noqa: E731
    self.login(self.alice)
    for user_db in (self.bob, self.carol, dave):
      self.act(url, do='guest', user=user_db.key.id())
    self.assertEqual(self.send_news(night_db), 3)
    self.login(dave)
    self.act(url, do='no')

    with mock.patch.object(import_module('control.poker'), 'datetime', wraps=datetime) as clock:
      # Nothing opens before the start: no button and no money on the table. In
      # the last half hour there is only what to check.
      self.login(self.alice)
      steps = []
      for hour, minute, checks in ((22, 0, False), (23, 29, False), (23, 30, True), (23, 59, True)):
        clock.utcnow.return_value = datetime(2026, 12, 31, hour, minute)
        page = read()
        steps.append(re.search(r'data-poker-step="(\w+)"', page)[1])
        self.assertIn('Στις 02:00 βγαίνει εδώ το μεγάλο κουμπί', page)
        self.assertNotIn('value="begin"', page)
        self.assertEqual('Δεν έχεις πει γιάφκα' in page, checks)
        self.assertEqual('Δεν απάντησαν: Bob, Carol' in page, checks)
        self.assertIn('την ώρα που ξεκινάμε', self.act(url, do='begin'))
        said = self.act(url, do='buy', player=alice, amount='20')
        self.assertIn('Πρώτα ο οικοδεσπότης πατάει το μεγάλο κουμπί.', said)
      # At the start time it is there, on a page that was open all along too.
      clock.utcnow.return_value = datetime(2027, 1, 1)
      live = self.client.get(url + 'live/?step=%s' % steps[-1])
      self.assertIn('value="begin"', live.get_data(as_text=True))
      self.assertEqual(steps, [steps[0]] * 2 + [steps[0] + 'check'] * 2)
      page = read()
      self.assertIn('value="begin"', page)
      self.assertIn('Δεν απάντησαν: Bob, Carol', page)
      self.assertIn('Χρειάζονται τουλάχιστον δύο.', self.act(url, do='begin'))
      self.login(self.bob)
      self.act(url, do='yes')
      self.act(url, do='begin')  # not his to press
      self.assertEqual((fresh().status, fresh().actions), ('open', []))
      self.run_tasks()
      del sent[:]
      # From there on everybody who is coming hears it, once, and sees the table.
      self.login(self.alice)
      self.assertIn('Έρχονται 2: Alice, Bob', read())
      self.act(url, do='begin')
      self.act(url, do='begin')
      self.run_tasks()
      self.assertEqual(fresh().status, 'live')
      ((where, data, _more),) = sent
      self.assertTrue(where.endswith('/bob'))
      self.assertEqual((data['title'], data['body']), ('Shuffle up and deal!', 'Ξεκινήσαμε'))
      self.act(url, do='buy', player=alice, amount='20')
      self.assertEqual(fresh().pot, 2000)
      self.login(self.bob)
      self.assertIn('class="poker-table', read())
      # Whoever hasn't said yet still can.
      self.login(self.carol)
      self.assertIn('Επίσημη πρόσκληση', read())
      self.assertIn('class="poker-table', self.act(url, do='yes'))

  def test_poker_the_seats_and_the_max_of_a_special_night_are_behind_the_edit_button(self):
    self.poker_players()
    self.alice.admin = True
    self.alice.put()
    night_db = self.new_year_night()
    url = '/poker/2026/'
    fresh = lambda: night_db.key.get(use_cache=False)  # noqa: E731
    seats = lambda: [player['seat'] for player in fresh().players]  # noqa: E731
    form = {'starts_at': '2027-01-01T02:00', 'blinds': '0.25/0.50', 'max_buy_in': '50'}

    def refused():
      page = self.client.get(url).get_data(as_text=True)
      for what in ('seats', 'max'):
        self.assertNotIn('name="do" value="%s"' % what, page)
        # Not from a page that was open since before either.
        said = self.act(url, do=what, max='80')
        self.assertIn('Αυτό αλλάζει μόνο από τις «Αλλαγές».', said)
      return page

    self.login(self.alice)
    page = refused()
    self.assertNotIn('poker-panel poker-host', page)
    self.assertIn('href="%sedit/"' % url, page)
    # One at the table has nobody to share the seats with.
    edit = self.client.get(url + 'edit/').get_data(as_text=True)
    self.assertRegex(edit, r'name="seats" value="y"\s+disabled')
    self.act(url, do='guest', user=self.bob.key.id())
    self.act(url, do='yes', user=self.bob.key.id())
    self.act(url, do='guest', name='Nikos')
    self.assertEqual((fresh().max_buy_in, seats()), (50, [None] * 3))

    # They change there, together with everything else, and only if asked to.
    edit = self.client.get(url + 'edit/').get_data(as_text=True)
    self.assertRegex(edit, r'name="seats" value="y"\s*>')
    self.assertIn('</i> Μοίρασε θέσεις', edit)
    self.client.post(url + 'edit/', data=dict(form, max_buy_in='60', seats='y'))
    self.assertEqual((fresh().max_buy_in, sorted(seats())), (60, [1, 2, 3]))
    before = seats()
    self.assertIn('</i> Ξαναμοίρασε θέσεις', self.client.get(url + 'edit/').get_data(as_text=True))
    self.client.post(url + 'edit/', data=dict(form, max_buy_in='70'))
    self.assertEqual((fresh().max_buy_in, seats()), (70, before))

    # Once it is on, the host's card has only its end.
    self.big_button(url)
    page = refused()
    self.assertIn('poker-panel poker-host', page)
    self.assertIn('Κλείνει όταν βγουν όλοι και το pot είναι 0.', page)
    self.assertEqual((fresh().max_buy_in, seats()), (70, before))

    # Every other night keeps them on its own page.
    other_db = self.new_night()
    url = '/poker/%s/' % other_db.ref
    self.act(url, do='guest', name='Nikos')
    page = self.client.get(url).get_data(as_text=True)
    for what in ('seats', 'max'):
      self.assertIn('name="do" value="%s"' % what, page)
    self.assertNotIn('name="seats"', self.client.get(url + 'edit/').get_data(as_text=True))
    self.client.post(url + 'edit/', data=dict(form, seats='y'))
    self.assertEqual([player['seat'] for player in other_db.key.get().players], [None, None])
    self.assertNotIn('Αλλαγές».', self.act(url, do='seats'))
    self.assertEqual(sorted(player['seat'] for player in other_db.key.get().players), [1, 2])

  def test_poker_a_start_in_the_small_hours_says_it_is_after_midnight(self):
    from datetime import datetime
    from unittest import mock

    import i18n
    import poker_store

    self.poker_players()
    night_db = self.new_year_night()
    url = '/poker/2026/'
    late = '02:00\u00a0μετά\u00a0τα\u00a0μεσάνυχτα'
    full = 'Μετά τα μεσάνυχτα, αφού αλλάξει ο χρόνος'
    self.login(self.alice)
    self.act(url, do='guest', user=str(self.bob.key.id()))
    self.send_news(night_db)

    def pages():
      """What the host reads on the night's page, and Bob in the invitation."""
      self.login(self.alice)
      mine = self.client.get(url).get_data(as_text=True)
      self.login(self.bob)
      return mine, self.client.get(url).get_data(as_text=True)

    mine, asked = pages()
    self.assertIn('Παρασκευή 1 Ιανουαρίου 2027, ' + late, mine)
    self.assertIn('<span class="poker-pot-meta">%s</span>' % full, mine)
    self.assertIn('Παρασκευή 1 Ιανουαρίου 2027 <small class="invite-late">%s<' % full, asked)
    self.assertRegex(asked, r'>02:00\s+<small [^>]*><span class="bi bi-moon-stars-fill"')
    self.assertIn('</span> 2 το πρωί</small>', asked)
    for path in ('/clubs/poker/', url + 'edit/'):
      self.login(self.alice)
      self.assertIn(late, self.client.get(path).get_data(as_text=True), path)
    # Any other hour is only an hour.
    form = {'starts_at': '2027-01-01T21:00', 'blinds': '0.25/0.50', 'max_buy_in': '50'}
    self.client.post(url + 'edit/', data=form)
    for page in pages():
      self.assertIn('21:00', page)
      for word in ('μεσάνυχτα', 'το πρωί', 'moon-stars'):
        self.assertNotIn(word, page)

    # Which night it is and what hour, in every language.
    new_year = datetime(2027, 1, 1, 2)
    for lang, clock, words in (
      ('el', late, (full, '2 το πρωί')),
      (
        'en',
        '02:00, after midnight',
        ('After midnight, once the year has changed', '2 in the morning'),
      ),
      (
        'es',
        '02:00 de la madrugada',
        ('Pasada la medianoche, ya en el año nuevo', '2 de la madrugada'),
      ),
      ('da', '02:00 om natten', ('Efter midnat, når det nye år er begyndt', '2 om natten')),
    ):
      with mock.patch.object(i18n, 'get_lang', return_value=lang):
        self.assertEqual(poker_store.clock_text(new_year), clock.replace(' ', '\u00a0'))
        self.assertEqual(poker_store.small_hours(new_year), words)
    for start, words in (
      (datetime(2027, 1, 1), (full, '')),
      (datetime(2027, 1, 2, 1, 30), ('Μετά τα μεσάνυχτα', '1:30 το πρωί')),
      (datetime(2027, 1, 1, 6), ('', '')),
    ):
      self.assertEqual(poker_store.small_hours(start), words)

  def test_poker_the_first_to_say_yes_has_no_1_on_the_stamp(self):
    self.poker_players()
    dave, erin = self.make_user('dave'), self.make_user('erin')
    night_db = self.new_year_night(real=False)
    url, look = '/poker/2026/', '/poker/2026/invitation/?said=in'
    everyone = (self.bob, self.carol, dave, erin)

    def read(user_db, path=url):
      self.login(user_db)
      return self.client.get(path).get_data(as_text=True)

    def number(user_db, path=url):
      found = re.search(r'invite-stamp.*?<b>Νο (\d+)</b>', read(user_db, path))
      return found and int(found[1])

    def say(user_db, **data):
      self.login(user_db)
      self.act(url, **data)

    def host(what, user_db):
      say(self.alice, do=what, user=user_db.key.id())

    # What was clicked in the rehearsal leaves no number behind. Its host sees
    # the one that goes to the next.
    for user_db in everyone:
      host('guest', user_db)
    self.assertEqual(number(self.alice, look), 1)
    host('yes', erin)
    self.assertEqual(number(self.alice, look), 2)
    say(self.alice, do='official')
    self.assertEqual(number(self.alice, look), 1)
    self.send_news(night_db)

    # In the order they say yes, also when the host says it for them.
    self.assertIsNone(number(self.carol))
    say(self.carol, do='yes')
    say(self.bob, do='yes')
    host('yes', dave)
    self.assertEqual([number(db) for db in everyone], [2, 1, 3, None])
    self.client.set_cookie('lang', 'en')
    self.assertIn('<b>No. 1</b>', read(self.carol))
    self.client.set_cookie('lang', 'el')

    # It stays theirs whoever leaves. Off the list by mistake and back, it does too.
    say(self.carol, do='no')
    host('forget', self.bob)
    host('guest', self.bob)
    self.assertEqual([number(db) for db in everyone], [2, None, 3, None])
    self.assertEqual(number(self.alice, look), 4)
    # The last one given goes to the next, so a slip of the host costs nobody.
    host('yes', erin)
    host('no', erin)
    host('yes', self.carol)
    host('yes', erin)
    self.assertEqual([number(db) for db in everyone], [2, 1, 3, 4])

  def test_poker_half_an_hour_before_a_special_night(self):
    from datetime import datetime
    from unittest import mock

    import poker_notify

    sent = self.mock_webpush()
    self.poker_players()
    dave = self.make_user('dave')
    self.subscribe(self.alice, self.bob, self.carol, dave)
    night_db = self.new_year_night(real=False)
    url = '/poker/2026/'
    start = datetime(2027, 1, 1)
    soon = start - timedelta(minutes=30)
    form = {'starts_at': '2027-01-01T02:00', 'blinds': '0.25/0.50', 'max_buy_in': '50'}

    def heard(at):
      del sent[:]
      poker_notify.send_hurry(night_db.key, at)
      return sorted((where.split('/')[-1], data['title']) for where, data, _more in sent)

    self.login(self.alice)
    for user_db in (self.bob, self.carol, dave):
      self.act(url, do='guest', user=user_db.key.id())
    self.client.post(url + 'edit/', data=dict(form, where='Alicoσπιτο'))
    self.assertEqual(heard(soon), [])  # a rehearsal
    self.act(url, do='official')
    self.send_news(night_db)
    self.act(url, do='yes', user=self.bob.key.id())
    self.act(url, do='no', user=dave.key.id())

    # Whoever is coming, and the host to check everything. Once.
    self.assertEqual(heard(soon - timedelta(seconds=30)), [])
    both = [('alice', 'Ξεκινάμε στις 02:00'), ('bob', 'Βιάσου, ξεκινάμε στις 02:00')]
    self.assertEqual(heard(soon), both)
    bodies = dict((where.split('/')[-1], data['body']) for where, data, _more in sent)
    self.assertEqual(bodies['alice'], 'Τσέκαρέ τα όλα. Τότε βγαίνει και το μεγάλο κουμπί.')
    self.assertEqual(bodies['bob'], 'Σε λίγο shuffle up and deal · Γιάφκα: Alicoσπιτο')
    self.assertEqual(heard(soon + timedelta(minutes=1)), [])

    # An hour later after all. They hear that first, then the call for the new
    # hour. A place that still waits for its ten minutes isn't in it.
    form['starts_at'] = '2027-01-01T03:00'
    self.client.post(url + 'edit/', data=dict(form, where='Alicoσπιτο'))
    soon += timedelta(hours=1)
    self.assertEqual(heard(soon), [])
    self.send_news(night_db)
    self.client.post(url + 'edit/', data=dict(form, where='Boboσπιτο'))
    self.assertEqual([title[-5:] for _who, title in heard(soon)], ['03:00', '03:00'])
    self.assertIn('Σε λίγο shuffle up and deal', [data['body'] for _w, data, _m in sent])

    # The job of every hour plans it, for the hour ahead of it.
    start += timedelta(hours=1)
    with mock.patch.object(poker_notify.deferred, 'defer') as defer:
      for minutes, planned in ((125, 0), (65, 1), (29, 1)):
        poker_notify.plan_hurries(start - timedelta(minutes=minutes))
        self.assertEqual(defer.call_count, planned, minutes)
      self.assertEqual(defer.call_args.kwargs['_countdown'], 35 * 60 + poker_notify.SLACK)

    # It has started already: nobody has to hurry.
    self.big_button(url)
    night_db = night_db.key.get(use_cache=False)
    night_db.told = dict(night_db.told, hurry=None)
    night_db.put()
    self.assertEqual(heard(soon), [])

  def test_the_header_shows_the_special_night_to_whoever_is_invited(self):
    from unittest import mock

    import model
    import poker_store

    self.poker_players()
    dave = self.make_user('dave')
    night_db = self.new_year_night(real=False)
    url, bob, carol = '/poker/2026/', self.bob.key.id(), self.carol.key.id()
    # Whatever day the tests run on.
    tonight = mock.patch.object(
      poker_store, 'special_night', lambda now=None: model.PokerNight.get_by_id(2027)
    )
    tonight.start()
    self.addCleanup(tonight.stop)

    def tap(user_db, **data):
      self.login(user_db)
      return self.act(url, **data)

    def box(user_db, path='/rules/'):
      self.login(user_db)
      page = self.client.get(path).get_data(as_text=True)
      found = re.search(r'<a class="night-chip ?(.*?)".*?bi-(\w+)-fill.*?</a>', page)
      return found and (found[1], found[2])

    # A rehearsal is the host's alone, whoever is clicked in it.
    self.login(self.alice)
    self.act(url, do='guest', user=bob)
    self.assertEqual(box(self.alice), ('', 'pause'))
    self.assertIsNone(box(self.bob))

    # For real: everybody invited, once their invitation is out. The same before
    # and after a yes.
    tap(self.alice, do='official')
    tap(self.alice, do='guest', user=carol)
    self.assertIsNone(box(self.bob))
    self.send_news(night_db)
    tap(self.bob, do='yes')
    for user_db in (self.alice, self.bob, self.carol):
      self.assertEqual(box(user_db), ('', 'pause'))
    self.assertIsNone(box(dave))
    self.assertNotIn('night-chip', self.app.test_client().get('/rules/').text)

    # It leads to the night and says nothing of it, not even what it is.
    self.login(self.bob)
    page = self.client.get('/rules/').get_data(as_text=True)
    part = re.search(r'<a class="night-chip.*?</a>', page)[0]
    self.assertIn('href="/poker/2026/"', part)
    self.assertIn('title="Πρόσκληση"', part)
    for hidden in ('Πόκα', 'πόκερ', 'Alic', '02:00'):
      self.assertNotIn(hidden, part)

    # Not on the night's own pages.
    self.assertIsNone(box(self.bob, url))
    for path in (url, url + 'edit/', url + 'invitation/', '/poker/2027/'):
      self.assertIsNone(box(self.alice, path))

    # Nothing after a no, or for whoever is taken off the list.
    tap(self.carol, do='no')
    self.assertIsNone(box(self.carol))
    tap(self.alice, do='forget', user=carol)
    tap(self.alice, do='guest', user=dave.key.id())
    self.send_news(night_db)
    self.assertEqual(box(dave), ('', 'pause'))
    tap(self.alice, do='forget', user=dave.key.id())
    self.assertIsNone(box(dave))

    # On: until the first buy-in there is no time to count.
    self.login(self.alice)
    self.big_button(url)
    self.assertEqual(box(self.bob), ('is-on', 'play'))
    part = self.client.get('/poker/header/')
    self.assertIn('<time>Τώρα</time>', part.text)
    self.assertNotIn('data-since', part.text)
    self.assertEqual(part.headers['Cache-Control'], 'no-store')
    players = [player['id'] for player in night_db.key.get(use_cache=False).players]
    for player in players:
      tap(self.alice, do='buy', player=player, amount='20')
    part = self.client.get('/poker/header/').text
    self.assertIn('<time>0λ</time>', part)
    self.assertIn('data-since="', part)
    for player in players:
      tap(self.alice, do='out', player=player, custom='20')
    part = self.client.get('/poker/header/').text
    self.assertIn('<time>0λ</time>', part)
    self.assertNotIn('data-since', part)  # everybody is out: it stopped

    # Over: for nobody, not even once it is opened again to fix something.
    self.login(self.alice)
    self.act(url, do='close')
    for _again in range(2):
      for user_db in (self.alice, self.bob):
        self.assertIsNone(box(user_db))
        self.assertEqual(self.client.get('/poker/header/').status_code, 204)
      tap(self.alice, do='reopen')

  def test_what_the_header_says_of_the_special_night(self):
    from datetime import datetime
    from unittest import mock

    import poker_store

    night_db = self.new_year_night()
    # There is one a year, found without a query in the days around it.
    for when, found in (
      (datetime(2026, 11, 30, 12), False),
      (datetime(2026, 12, 20, 12), True),
      (datetime(2026, 12, 31, 23), True),
      (datetime(2027, 1, 8, 12), True),
      (datetime(2027, 2, 1, 12), False),
      (datetime(2027, 12, 27, 12), False),
    ):
      special_db = poker_store.special_night(when)
      self.assertEqual(bool(special_db and special_db.key == night_db.key), found, when)

    self.login(self.alice)
    for left, said, english in (
      (timedelta(days=4, hours=18), '4 μέρες', '4 days'),
      (timedelta(days=1, hours=1), '1 μέρα', '1 day'),
      (timedelta(hours=5, minutes=20, seconds=30), '5ω 20λ', '5h 20m'),
      (timedelta(minutes=42, seconds=30), '42:', '42:'),
      (timedelta(minutes=-3), '00:00', '00:00'),
    ):
      night_db.starts_at = datetime.utcnow() + left
      night_db.put()
      with mock.patch.object(poker_store, 'special_night', return_value=night_db):
        self.assertIn('<time>' + said, self.client.get('/poker/header/').text)
        self.client.set_cookie('lang', 'en')
        self.assertIn('<time>' + english, self.client.get('/poker/header/').text)
        self.client.set_cookie('lang', 'el')

  def test_poker_the_rehearsal_starts_over(self):
    import poker_store

    self.poker_players()
    night_db = self.new_year_night(real=False)
    url = '/poker/2026/'
    bob = str(self.bob.key.id())
    fresh = lambda: night_db.key.get(use_cache=False)  # noqa: E731
    self.login(self.alice)
    self.act(url, do='guest', user=bob)
    page = self.client.get(url).get_data(as_text=True)
    self.assertNotIn('value="over"', page)  # nothing to take back yet
    # It says in order what the phones will.
    said = [page.index(line) for line in ('Έχεις πρόσκληση', 'Βιάσου, ξεκινάμε στις 02:00')]
    self.assertEqual(said, sorted(said))
    self.act(url, do='yes', user=bob)
    self.act(url, do='begin')
    self.act(url, do='buy', player='u%s' % bob, amount='20')
    self.assertEqual((fresh().status, fresh().pot), ('live', 2000))
    self.assertIn('value="over"', self.client.get(url).get_data(as_text=True))
    self.act(url, do='over')
    self.assertEqual((fresh().status, fresh().pot), ('open', 0))
    self.assertEqual(fresh().invited, {bob: 'asked'})
    self.assertTrue(fresh().rehearsal)
    # The real one has no way back like that.
    self.act(url, do='official')
    self.act(url, do='yes', user=bob)
    self.assertIn('poker-error', self.act(url, do='over'))
    self.assertTrue(poker_store.at_table(self.bob, fresh()))

  def test_poker_an_invitation_only_night_is_known_only_to_the_invited(self):
    carol = self.carol
    dave = self.make_user('dave')
    for user_db in (self.alice, self.bob, carol, dave):
      user_db.clubs = ['poker']
      user_db.put()
    dave.founder = True
    dave.put()
    night_db = self.new_year_night()
    url = '/poker/%s/' % night_db.ref
    name = 'Η Πρωτοχρονιάτικη Πόκα 2026'
    state = lambda: night_db.key.get().invited  # noqa: E731

    import poker_store

    def sees(user_db):
      self.login(user_db)
      listed = name in self.client.get('/clubs/poker/').get_data(as_text=True)
      self.assertEqual(self.client.get(url).status_code, 200 if listed else 404)
      return listed

    # Only the host knows: not the founders, not the admins, not the rest of
    # the club, not even with its token.
    everyone = (self.alice, dave, self.admin, self.bob, carol)
    self.assertEqual([sees(u) for u in everyone], [True, False, False, False, False])
    for link in (url + '?k=' + night_db.token, '/invitation/%s/' % night_db.token):
      self.assertEqual(self.client.get(link).status_code, 404)
    for path in ('live/', 'edit/', 'qr.svg', 'link.jpg'):
      self.assertEqual(self.client.get(url + path).status_code, 404, path)
    self.assertEqual(self.client.post(url + 'act/', data={'do': 'in'}).status_code, 404)
    self.client.get('/signout/')
    self.assertEqual(self.client.get(url).status_code, 404)

    # The host asks bob: he isn't in until he says so.
    self.login(self.alice)
    bob, carols = str(self.bob.key.id()), str(carol.key.id())
    self.assertIn('φεύγει στις', self.act(url, do='guest', user=bob))
    self.assertNotIn('περιμένουμε απάντηση', self.act(url, do='guest', user=bob))
    self.assertEqual(len(night_db.key.get().players), 1)
    self.send_news(night_db)
    self.assertIn('περιμένουμε απάντηση', self.client.get(url).get_data(as_text=True))
    self.assertEqual([sees(u) for u in (self.bob, carol)], [True, False])

    # Bob says yes, then can't after all; he can't invite anyone or answer for
    # others.
    self.login(self.bob)
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('Επίσημη πρόσκληση', page)
    self.assertNotIn('poker-invited', page)
    self.act(url, do='yes')
    self.assertTrue(poker_store.at_table(self.bob, night_db.key.get()))
    self.act(url, do='guest', user=carols)
    self.act(url, do='guest', name='Nikos')
    self.act(url, do='yes', user=carols)
    self.assertEqual(state(), {bob: 'asked'})
    self.assertEqual(len(night_db.key.get().players), 2)
    self.act(url, do='leave')
    self.assertEqual(state(), {bob: 'no'})
    # A no stays: only the host can ask him again.
    for again in ('yes', 'in'):
      self.assertNotIn('Είσαι μέσα', self.act(url, do=again))
    self.assertEqual(state(), {bob: 'no'})
    self.assertNotIn(name, self.client.get('/clubs/poker/').get_data(as_text=True))
    self.assertEqual(self.client.get(url).status_code, 200)

    # The host answers for them, and takes them off the list.
    self.login(self.alice)
    self.act(url, do='guest', user=bob)
    self.assertEqual(state(), {bob: 'asked'})
    self.act(url, do='yes', user=bob)
    self.assertTrue(poker_store.at_table(self.bob, night_db.key.get()))
    self.act(url, do='guest', user=carols)
    self.act(url, do='guest', user=dave.key.id())
    self.send_news(night_db)
    self.assertEqual([sees(u) for u in everyone], [True, True, False, True, True])
    # Only the host: a founder on the list is one more player.
    self.login(dave)
    self.assertNotIn('poker-invited', self.client.get(url).get_data(as_text=True))
    before = state()
    self.act(url, do='forget', user=carols)
    self.act(url, do='yes', user=carols)
    self.act(url, do='guest', user=self.admin.key.id())
    self.assertEqual(state(), before)
    self.assertEqual(self.client.get(url + 'edit/').status_code, 403)
    self.assertEqual(self.client.post(url + 'delete/').status_code, 403)
    self.login(self.alice)
    self.act(url, do='forget', user=carols)
    self.act(url, do='forget', user=dave.key.id())
    self.assertEqual([sees(u) for u in everyone], [True, False, False, True, False])

  def test_poker_the_picture_of_a_special_night(self):
    from unittest import mock

    import og_cards

    self.poker_players()
    night_db = self.new_year_night()
    url, picture = '/poker/2026/', '/poker/2026/link.jpg'
    shown = lambda path: re.search(  # noqa: E731
      'og:image" content="http://localhost([^"?]+)', self.client.get(path).get_data(as_text=True)
    )[1]
    self.login(self.alice)
    self.assertEqual(shown(url), picture)
    # With lights, until the holidays are over.
    for day, lights in ((date(2026, 12, 30), True), (date(2027, 1, 8), False)):
      draw = mock.patch.object(
        og_cards, 'night_card', autospec=True, side_effect=og_cards.night_card
      )
      with self.on_day(day), draw as card:
        response = self.client.get(picture)
      self.assertEqual(response.mimetype, 'image/jpeg')
      self.assertIn('private', response.headers['Cache-Control'])
      name, *_words, on = card.call_args.args
      self.assertEqual((name, on), ('Η Πρωτοχρονιάτικη Πόκα 2026', lights))

    # Whoever is asked gets the one of the site: theirs would give the link away.
    self.act(url, do='guest', user=str(self.bob.key.id()))
    self.send_news(night_db)
    self.login(self.bob)
    self.assertIn('Επίσημη πρόσκληση', self.client.get(url).get_data(as_text=True))
    self.assertEqual(shown(url), '/og/page/default.png')
    self.assertEqual(self.client.get(picture).status_code, 404)
    self.client.get('/signout/')
    self.assertEqual(self.client.get(picture).status_code, 404)
    # A chat with the link shows its envelope, and that says nothing else.
    link = '/invitation/%s/' % night_db.token
    self.assertEqual(shown(link), link + 'card.jpg')
    draw = mock.patch.object(
      og_cards, 'sealed_card', autospec=True, side_effect=og_cards.sealed_card
    )
    with self.on_day(date(2026, 12, 30)), draw as card:
      response = self.client.get(link + 'card.jpg')
    self.assertEqual(response.mimetype, 'image/jpeg')
    self.assertIn('private', response.headers['Cache-Control'])
    self.assertEqual(card.call_args.args, ('Έχεις πρόσκληση', 'Για τα μάτια σου μόνο', True))
    self.assertEqual(self.client.get('/invitation/nope/card.jpg').status_code, 404)
    # The others have the one of all the nights.
    other_db = self.new_night(self.alice)
    self.assertEqual(shown('/poker/%s/' % other_db.ref), '/og/page/poker-night-page.png')
    self.assertEqual(self.client.get('/poker/%s/link.jpg' % other_db.ref).status_code, 404)

  def test_poker_the_host_hands_out_the_invitation(self):
    from datetime import datetime
    from urllib.parse import quote

    import poker_store
    import push

    self.poker_players()
    self.bob.phone = '+306912345678'
    self.bob.put()
    night_db = self.new_year_night()
    url = '/poker/2026/'
    link = 'http://localhost/invitation/%s/' % night_db.token
    words = poker_store.INVITATION
    for said in ('Μην το πεις σε κανέναν', 'αν δέχεσαι ή όχι', 'Χωρίς ερωτήσεις'):
      self.assertIn(said, words)
    self.login(self.alice)
    self.act(url, do='guest', user=self.bob.key.id())
    live = self.act(url, do='guest', user=self.carol.key.id())
    # Whoever hasn't answered is a tap away on WhatsApp, straight to their
    # number if there is one, with the words and the link.
    text = '?text=' + quote('%s %s' % (words, link), safe='/')
    self.assertIn('href="https://wa.me/306912345678%s"' % text, live)
    self.assertIn('href="https://wa.me/%s"' % text, live)
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('data-poker-copy="%s" data-text="%s"' % (link, words), page)
    self.assertIn('data-share-link="%s" data-share-text="%s"' % (link, words), page)
    self.assertIn('src="%sqr.svg"' % url, page)
    # Its code comes with lights and champagne, and not a word of what it is.
    code = self.client.get(url + 'qr.svg')
    self.assertEqual(code.mimetype, 'image/svg+xml')
    self.assertIn('id="glasses"', code.get_data(as_text=True))
    self.assertNotIn('<text', code.get_data(as_text=True))
    self.assertNotRegex(code.get_data(as_text=True), '(?i)poker|##')
    self.assertEqual(self.act(url, do='yes', user=self.bob.key.id()).count('wa.me'), 1)
    self.act(url, do='forget', user=self.carol.key.id())

    # Those on the list can't hand it on.
    self.login(self.bob)
    self.assertNotIn(night_db.token, self.client.get(url).get_data(as_text=True))
    self.assertEqual(self.client.get(url + 'qr.svg').status_code, 404)
    # The link opens for them, and for nobody else who has it.
    self.assertEqual(self.client.get(link).headers['Location'], url)
    for user_db in (self.carol, self.admin):
      self.login(user_db)
      self.assertEqual(self.client.get(link).status_code, 404)
    # Not signed in yet: the link asks who it is, and says nothing of poker, in
    # its preview on WhatsApp neither. It looks like the sign-in page always does,
    # without the lights of the poker ones.
    self.client.get('/signout/')
    self.assertEqual(self.client.get('/invitation/nope/').status_code, 404)
    with self.on_day(date(2026, 12, 30)):
      response = self.client.get(link)
      self.assertIn('class="xmas"', self.client.get('/clubs/poker/').get_data(as_text=True))
    self.assertEqual(response.status_code, 200)
    self.assertIn('no-store', response.headers['Cache-Control'])
    self.assertIn('noindex', response.headers['X-Robots-Tag'])
    page = response.get_data(as_text=True)
    self.assertIn('<h1>Είσοδος</h1>', page)
    self.assertIn('og:title" content="Έχεις πρόσκληση"', page)
    self.assertIn('og:url" content="%s"' % link, page)
    for word in ('Πρωτοχρον', 'Πόκα', 'πόκερ', '/poker/', 'class="xmas"'):
      self.assertNotIn(word, page)
    # Either button there, the page's own or the header's, goes on to it.
    ways = re.findall(r'href="(/signin/gae/[^"]*)"', page)
    self.assertEqual([way.split('next=')[-1] for way in ways], [link, link])
    # A night like any other has no such link.
    open_db = self.new_night()
    self.assertEqual(self.client.get('/invitation/%s/' % open_db.token).status_code, 404)

    # The night is quiet for too long: only its host hears.
    sent = self.mock_webpush()
    self.subscribe(self.alice, self.bob, self.admin)
    self.login(self.alice)
    self.big_button(url)
    self.act(url, do='buy', player='u%d' % self.alice.key.id(), amount='20')
    self.act(url, do='buy', player='u%d' % self.bob.key.id(), amount='20')
    self.run_tasks()
    del sent[:]
    self.assertEqual(push.poker_quiet(datetime(2027, 1, 1, 12, 30)), 1)
    self.assertTrue(sent[0][0].endswith('alice'))

  def test_poker_an_invitation_only_night_counts_once_it_ends(self):
    from datetime import date
    from importlib import import_module
    from unittest import mock

    import poker_store

    self.poker_players()
    self.carol.clubs = ['poker']
    self.carol.put()
    night_db = self.new_year_night()
    url, name = '/poker/2026/', 'Η Πρωτοχρονιάτικη Πόκα 2026'
    alice, bob = 'u%d' % self.alice.key.id(), 'u%d' % self.bob.key.id()
    self.login(self.alice)
    self.act(url, do='guest', user=self.bob.key.id())
    self.act(url, do='yes', user=self.bob.key.id())
    self.big_button(url)
    self.act(url, do='buy', player=alice, amount='50')
    self.act(url, do='buy', player=bob, amount='50')

    def club(user_db):
      self.login(user_db)
      return self.client.get('/clubs/poker/').get_data(as_text=True)

    # While they play, nobody else finds it, whoever they are.
    for user_db in (self.carol, self.admin):
      self.assertNotIn(name, club(user_db))
      self.assertEqual(self.client.get(url).status_code, 404)
    self.assertEqual(poker_store.played(), [])

    self.login(self.alice)
    self.act(url, do='out', player=bob, custom='80')
    self.act(url, do='out', player=alice, custom='20')
    self.act(url, do='close')
    self.assertEqual(night_db.key.get(use_cache=False).status, 'closed')

    # Over: on the Poker page for all, its money in the tables of the club, in
    # the year that ended.
    self.assertEqual([db.key for db in poker_store.played()], [night_db.key])
    self.assertEqual(poker_store.year_of(night_db), 2026)
    history = import_module('control.history')
    with mock.patch.object(history, 'date') as today:
      today.today.return_value = date(2026, 12, 31)
      page = club(self.carol)
      self.assertIn(name, page)
      before = page.count('+30')
      today.today.return_value = date(2027, 1, 2)
      after = club(self.carol).count('+30')
      self.assertTrue(before > after > 0, (before, after))  # all time has it still
    self.assertEqual(self.client.get(url).status_code, 200)
    self.client.get('/signout/')
    link = '/invitation/%s/' % night_db.token
    self.assertEqual(self.client.get(link).headers['Location'], url)
    # Nothing to hide any more: a chat shows the night's own picture.
    self.assertEqual(self.client.get(link + 'card.jpg').status_code, 404)
    self.assertEqual(self.client.get(url + 'link.jpg').mimetype, 'image/jpeg')
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn('og:image" content="http://localhost%slink.jpg"' % url, page)
    self.assertNotIn('+30', page)  # the money stays in the club
    self.assertIn(name, self.client.get('/clubs/poker/').get_data(as_text=True))

    # Opened again for a mistake, it doesn't hide again, and its list holds.
    self.login(self.alice)
    self.act(url, do='reopen')
    self.assertEqual(night_db.key.get(use_cache=False).status, 'live')
    self.assertIn(name, club(self.carol))
    self.act(url, do='in')
    self.assertFalse(poker_store.at_table(self.carol, night_db.key.get(use_cache=False)))

  def test_poker_each_kind_has_its_icon(self):
    self.poker_players()
    self.login(self.alice)
    for kind, icon in (('cash', 'cash-coin'), ('freezeout', 'snow'), ('rebuy', 'fire')):
      page = self.client.get('/poker/new/?kind=' + kind).get_data(as_text=True)
      self.assertEqual(page.count('bi-%s"' % icon), 2)  # over the title, on its button
      self.assertIn('name="start_pick"', page)

  def test_poker_page(self):
    from datetime import datetime

    self.poker_players()
    self.carol.clubs = ['tennis', 'poker']
    self.carol.prospect = True
    self.carol.put()
    alice, bob = 'u%d' % self.alice.key.id(), 'u%d' % self.bob.key.id()
    year = datetime.utcnow().year
    # A freezeout: Nikos out first, then bob; alice takes the 60 euros.
    self.closed_night(
      'freezeout',
      [(alice, ''), (bob, ''), ('g1', 'Nikos')],
      [{'kind': 'in', 'player': pid, 'cents': 2000, 'times': 1} for pid in (alice, bob, 'g1')]
      + [{'kind': 'bust', 'player': 'g1'}, {'kind': 'bust', 'player': bob}],
      datetime(year, 1, 10, 20),
    )
    # A cash night last year: bob up 45 euros, so 25 up in all.
    self.closed_night(
      'cash',
      [(alice, ''), (bob, '')],
      [
        {'kind': 'in', 'player': alice, 'cents': 5000},
        {'kind': 'in', 'player': bob, 'cents': 3000},
        {'kind': 'out', 'player': alice, 'cents': 500},
        {'kind': 'out', 'player': bob, 'cents': 7500},
      ],
      datetime(year - 1, 6, 1, 20),
    )
    # A demo never shows.
    self.closed_night(
      'freezeout',
      [(bob, ''), ('g1', 'Demo guest')],
      [{'kind': 'in', 'player': pid, 'cents': 2000, 'times': 1} for pid in (bob, 'g1')]
      + [{'kind': 'bust', 'player': bob}],
      datetime(year, 2, 1, 20),
      demo=True,
    )
    # Everyone: the Elo ranking and the nights played, no money.
    page = self.client.get('/clubs/poker/').get_data(as_text=True)
    self.assertNotIn('Έρχεται σύντομα', page)
    self.assertEqual(page.count('class="poker-card"'), 5)  # still new to them
    self.assertIn('id="elo"', page)
    self.assertLess(page.index('href="/alice/"'), page.index('href="/bob/"'))
    self.assertNotIn('/rules/poker/', page)  # the rules are the club's
    self.assertIn('href="/rules/#elo-poker"', page)  # but not how the Elo moves
    self.assertIn('Nikos', page)
    self.assertNotIn('Demo guest', page)
    self.assertNotIn('id="money"', page)
    self.assertNotIn('Pot ', page)
    self.assertIn('poker-seats-hidden', page)  # who is in the club stays hidden
    # A Prospect: no money yet.
    self.login(self.carol)
    page = self.client.get('/clubs/poker/').get_data(as_text=True)
    self.assertNotIn('id="money"', page)
    # A member: this year and all time, by net result.
    self.login(self.bob)
    page = self.client.get('/clubs/poker/').get_data(as_text=True)
    self.assertIn('id="money"', page)
    self.assertIn('/rules/poker/#elo', page)
    self.assertNotIn('class="poker-card"', page)
    money = page[page.index('id="money"') : page.index('id="past"')]
    year_part = money[
      money.index('class="poker-money-year"') : money.index('class="poker-money-all"')
    ]
    all_part = money[money.index('class="poker-money-all"') :]
    self.assertLess(year_part.index('href="/alice/"'), year_part.index('href="/bob/"'))
    self.assertLess(all_part.index('href="/bob/"'), all_part.index('href="/alice/"'))
    self.assertIn('+25', all_part)
    self.assertIn('Pot 60', page)
    # The rules explain it.
    rules = self.client.get('/rules/').get_data(as_text=True)
    self.assertIn('id="elo-poker"', rules)
    self.assertIn('+16', rules)

  def test_poker_bubble_out(self):
    """The bubble badge shows where the poker money does, and nowhere else."""
    from datetime import datetime

    self.poker_players()
    self.carol.clubs, self.carol.prospect = ['poker'], True
    self.carol.put()
    alice, bob = 'u%d' % self.alice.key.id(), 'u%d' % self.bob.key.id()
    # Five in, two are paid: bob goes out third.
    order = ['g1', 'g2', bob, 'g3', alice]
    taps = [{'kind': 'in', 'player': pid, 'cents': 2000, 'times': 1} for pid in order]
    taps += [{'kind': 'bust', 'player': pid} for pid in order[:-1]]
    people = [(pid, '' if pid[0] == 'u' else 'Guest') for pid in order]
    for demo in (False, True):
      self.closed_night('freezeout', people, taps, datetime(2026, 1, 10, 20), demo=demo)
    night_db = self.model.PokerNight.query(self.model.PokerNight.demo == False).get()  # noqa: E712
    places = ('/poker/%s/' % night_db.ref, '/bob/', '/clubs/poker/')

    def shown():
      pages = [self.client.get(url).get_data(as_text=True) for url in places]
      self.assertNotIn('Bubble', self.client.get('/alice/').get_data(as_text=True))
      return ['Bubble' in pages[0], 'Bubble<' in pages[1], '1 bubble' in pages[2]]

    self.assertEqual(shown(), [False] * 3)  # a visitor
    self.login(self.carol)  # a Prospect
    self.assertEqual(shown(), [False] * 3)
    page = self.client.get(places[0]).get_data(as_text=True)
    self.assertNotIn('poker-winners', page)
    # Everyone reads who went out first, but not how many chips went in.
    self.assertIn('Πρώτη έξοδος', page)
    self.assertNotIn('Μάρκες στο τραπέζι', page)
    self.login(self.alice)
    self.assertEqual(shown(), [True] * 3)
    # The paid places, in the green box, first place first.
    page = self.client.get(places[0]).get_data(as_text=True)
    winners = page[page.index('poker-winners') :]
    winners = winners[: winners.index('</ol>')]
    self.assertEqual(re.findall('winner-name">([^<]+)', winners), ['Alice', 'Guest'])

  def test_poker_faces_on_the_bubble(self):
    """The faces still in, only while the next one out gets nothing."""
    self.poker_players()
    night_db = self.new_tournament('freezeout')
    url = '/poker/%s/' % night_db.ref
    self.act(url, do='in')
    for name in ('Nikos', 'Petros', 'Sakis', 'Takis'):
      self.act(url, do='guest', name=name)
    for player in night_db.key.get(use_cache=False).players:
      self.act(url, do='buy', player=player['id'], times='1')
    self.act(url, do='start')
    self.act(url, do='bust', player='g1')
    # Three are left and two are paid, but anyone can still sit down.
    self.assertNotIn('data-bubble-faces', self.act(url, do='bust', player='g2'))
    page = self.act(url, do='level', level='3')
    faces = page[page.index('data-bubble-faces') :]
    faces = faces[: faces.index('</span>')]
    self.assertEqual((faces.count('<img'), faces.count('<b>')), (1, 2))
    clock = self.client.get(url + 'clock/').get_data(as_text=True)
    self.assertIn('data-bubble-faces', clock)
    # It bursts.
    self.assertNotIn('data-bubble-faces', self.act(url, do='bust', player='g3'))

  def test_poker_christmas(self):
    from unittest import mock

    import slam_store

    self.poker_players()
    night_db = self.new_tournament('freezeout')
    night = '/poker/%d/' % night_db.key.id()
    poker_pages = ['/clubs/poker/', '/rules/poker/', '/poker/new/', night, night + 'clock/']
    with mock.patch.object(slam_store, 'today', return_value=date(2026, 12, 1)):
      for url in poker_pages:
        self.assertIn('class="xmas"', self.client.get(url).get_data(as_text=True), url)
      for url in ('/', '/clubs/', '/clubs/chess/', '/rules/'):
        self.assertNotIn('class="xmas"', self.client.get(url).get_data(as_text=True), url)
      # The part the phones ask for every few seconds has no trees in it.
      self.assertNotIn('xmas', self.client.get(night + 'live/').get_data(as_text=True))
    with mock.patch.object(slam_store, 'today', return_value=date(2027, 1, 7)):
      self.assertIn('class="xmas"', self.client.get('/clubs/poker/').get_data(as_text=True))
    with mock.patch.object(slam_store, 'today', return_value=date(2027, 1, 8)):
      for url in poker_pages:
        self.assertNotIn('xmas', self.client.get(url).get_data(as_text=True), url)

  def test_tennis_pages_wear_the_season(self):
    from unittest import mock

    import slam_store

    self.submit(self.alice, self.alice, self.bob, 2, 0)
    match_id = self.model.Match.query().get().key.id()
    self.login(self.alice)
    tennis_pages = [
      '/',
      '/match/%d/' % match_id,
      '/alice/',
      '/alice/bob/',
      '/progress/',
      '/records/',
      '/race/',
      '/slams/',
      '/bets/',
      '/rules/',
    ]
    other_pages = ['/clubs/', '/clubs/chess/', '/clubs/poker/', '/history/', '/profile/']

    def look(url):
      page = self.client.get(url).get_data(as_text=True)
      found = re.search(r'class="season season-(\w+)"', page)
      return (found.group(1) if found else None), page

    # Clay until the Sunday of the Roland Garros final, then grass.
    with mock.patch.object(slam_store, 'today', return_value=date(2027, 6, 6)):
      for url in tennis_pages:
        self.assertEqual(look(url)[0], 'clay', url)
      for url in other_pages:
        self.assertIsNone(look(url)[0], url)
      page = look('/')[1]
      # The season's name stays in English (Lipis: "keep the english terms").
      self.assertIn('<b>Clay season</b>', page)
      self.assertIn('έως Κυριακή 6 Ιουνίου', page)
      # Any look can be seen on any day.
      self.assertEqual(look('/?season=hard')[0], 'hard')
      self.assertEqual(look('/clubs/?season=hard')[0], None)
    with mock.patch.object(slam_store, 'today', return_value=date(2027, 6, 7)):
      self.assertEqual(look('/')[0], 'grass')
    # The hard courts go on after the US Open, to the Sunday of the ATP Finals.
    with mock.patch.object(slam_store, 'today', return_value=date(2026, 11, 22)):
      kind, page = look('/')
      self.assertEqual(kind, 'hard')
      self.assertIn('<b>Hard court season</b>', page)
    # Then it is winter, into the new year.
    with mock.patch.object(slam_store, 'today', return_value=date(2026, 11, 23)):
      self.assertEqual(look('/')[0], 'off')
    with mock.patch.object(slam_store, 'today', return_value=date(2026, 12, 22)):
      kind, page = look('/alice/')
      self.assertEqual(kind, 'off')
      self.assertIn('<b>Off season</b>', page)
      self.assertIn('bi-snow2', page)
      self.assertIn('έως Πέμπτη 7 Ιανουαρίου', page)
      # In English too.
      self.client.get('/lang/en/')
      page = look('/')[1]
      self.assertIn('<b>Off season</b>', page)
      self.assertIn('until Thursday 7 January', page)

  def test_poker_extras(self):
    from datetime import datetime

    self.poker_players()
    # The set-up form says how long it runs (8 players, the plan's 3 to 4 hours).
    self.login(self.alice)
    form = self.client.get('/poker/new/?kind=freezeout').get_data(as_text=True)
    self.assertIn('Με 8 παίχτες κρατάει', form)
    # A rebuy night: the big clock, the estimate and the stack in chips.
    night_db = self.new_tournament('rebuy')
    url = '/poker/%d/' % night_db.key.id()
    for name in ('Nikos', 'Petros', 'Sakis'):
      self.act(url, do='guest', name=name)
    page = self.client.get(url).get_data(as_text=True)
    self.assertIn(url + 'clock/', page)
    self.assertIn('Με 4 παίχτες κρατάει', page)
    self.assertIn('<b>8</b> × 25', page)  # 1500 = 8 × 25, 8 × 100, 1 × 500
    self.assertEqual(page.count('class="poker-pile"'), 1)  # on the felt, and only there
    big = self.client.get(url + 'clock/').get_data(as_text=True)
    self.assertIn('poker-big-page', big)
    self.assertIn('poker-big-blinds', big)
    self.assertIn('view=clock', big)
    live = self.client.get(url + 'live/?view=clock').get_data(as_text=True)
    self.assertIn('poker-big-clock', live)
    self.assertNotIn('poker-players', live)
    # A cash game has no big clock, only its own page.
    cash_url = '/poker/%d/' % self.new_night().key.id()
    self.assertEqual(self.client.get(cash_url + 'clock/').headers['Location'], cash_url)
    self.assertIn('Max buy-in', self.client.get(cash_url).get_data(as_text=True))
    # A guest who made an account later: only an admin links them.
    alice, bob = 'u%d' % self.alice.key.id(), 'u%d' % self.bob.key.id()
    closed_db = self.closed_night(
      'freezeout',
      [(alice, ''), (bob, ''), ('g1', 'Carol')],
      [{'kind': 'in', 'player': pid, 'cents': 2000, 'times': 1} for pid in (alice, bob, 'g1')]
      + [{'kind': 'bust', 'player': alice}, {'kind': 'bust', 'player': bob}],
      datetime(2026, 1, 10, 20),
    )
    link = '/poker/%d/link/' % closed_db.key.id()
    data = {'player': 'g1', 'user': str(self.carol.key.id())}
    self.login(self.bob)
    self.assertNotIn(
      'poker-link-guest', self.client.get('/poker/%d/' % closed_db.key.id()).get_data(as_text=True)
    )
    self.assertEqual(self.client.post(link, data=data).status_code, 403)
    self.login(self.admin)
    self.assertIn(
      'poker-link-guest', self.client.get('/poker/%d/' % closed_db.key.id()).get_data(as_text=True)
    )
    self.assertEqual(
      self.client.post(link, data={'player': 'g1', 'user': str(self.bob.key.id())}).status_code, 302
    )
    self.assertEqual(
      closed_db.key.get(use_cache=False).players[2]['id'], 'g1'
    )  # bob is there already
    self.assertEqual(self.client.post(link, data=data).status_code, 302)
    linked = closed_db.key.get(use_cache=False)
    carol = 'u%d' % self.carol.key.id()
    self.assertEqual(linked.players[2]['id'], carol)
    self.assertEqual(linked.actions[-1]['player'], bob)
    # Carol won it: she leads the Elo now, and the records say so.
    page = self.client.get('/clubs/poker/').get_data(as_text=True)
    elo = page[page.index('id="elo"') : page.index('</section>', page.index('id="elo"'))]
    self.assertLess(elo.index('href="/carol/"'), elo.index('href="/alice/"'))
    self.assertIn('id="records"', page)
    self.assertIn('Το μεγαλύτερο pot', page)  # an admin sees the money records
    with self.client.session_transaction() as session:
      session.clear()
    page = self.client.get('/clubs/poker/').get_data(as_text=True)
    self.assertIn('id="records"', page)
    self.assertNotIn('Το μεγαλύτερο pot', page)  # no money for everyone else

  def jpeg(self, size=(2400, 1600), **more):
    import io
    from PIL import Image

    out = io.BytesIO()
    Image.new('RGB', size, (20, 120, 90)).save(out, 'JPEG', **more)
    return out.getvalue()

  def add_summits(self):
    from summit_samples import SAMPLES

    ndb.put_multi([self.model.Summit(**sample._asdict()) for sample in SAMPLES])

  def test_summits_are_listed_latest_first(self):
    # None is in the code: the page works empty, and History leaves them out.
    self.login(self.admin)
    self.assertEqual(self.client.get('/summits/').status_code, 200)
    self.assertNotIn('#summits', self.client.get('/history/').get_data(as_text=True))
    self.add_summits()
    # Each has one name, the English one, in Greek pages too.
    self.assertIn('Madrid<', self.client.get('/summits/').get_data(as_text=True))
    # The latest comes first, on the page and on History.
    for path, part in (
      ('/summits/', 'class="summit-cards"'),
      ('/history/', 'class="summit-chips"'),
    ):
      page = self.client.get(path).get_data(as_text=True)
      page = page[page.index(part) :]
      places = [page.index('/summits/%s/' % ref) for ref in ('vienna', 'madrid', 'malta', 'davos')]
      self.assertEqual(places, sorted(places))

  def test_only_founders_know_about_the_vote_for_the_next_summit(self):
    self.assertEqual(self.client.get('/summits/vote/').status_code, 302)
    for user_db in (self.bob, self.admin):
      self.login(user_db)
      for path in ('/summits/vote/', '/summits/vote/live/'):
        self.assertEqual(self.client.get(path).status_code, 404)
      for path in ('', 'cities/', 'cities/remove/'):
        answer = self.client.post('/summits/vote/' + path, data={'city': 'vienna'})
        self.assertEqual(answer.status_code, 404)
    # The admin sees the summits, but no door to the vote.
    self.assertNotIn('/summits/vote/', self.client.get('/summits/').get_data(as_text=True))
    self.admin.founder = True
    self.admin.put()
    self.assertIn('/summits/vote/', self.client.get('/summits/').get_data(as_text=True))

  def vote_open_for(self, days):
    from unittest import mock

    import slam_store
    import summit_cities

    # The view has the name of its module, and takes its place in control.
    summit_vote = sys.modules['control.summit_vote']
    last_day = slam_store.today() + timedelta(days=days)
    self.enterContext(mock.patch.object(summit_vote, 'LAST_DAY', last_day))
    thursday = summit_cities.long_weekend(slam_store.today() + timedelta(days=41))[0]
    weekends = [thursday + timedelta(weeks=week) for week in range(6)]
    self.enterContext(mock.patch.object(summit_vote, 'WEEKENDS', weekends))
    return [str(day) for day in weekends]

  def test_the_vote_for_a_summit_closes(self):
    for user_db in (self.alice, self.bob):
      user_db.founder = True
      user_db.put()
    self.login(self.alice)

    def page():
      return self.client.get('/summits/vote/').get_data(as_text=True)

    def vote(city, **data):
      self.client.post('/summits/vote/', data={'city': city, **data})

    self.vote_open_for(3)
    self.client.post('/summits/vote/cities/', data={'city': ['vienna', 'zagreb']})
    vote('vienna')
    self.assertIn('Ψηφίζουμε μέχρι τις', page())
    self.assertIn('· 3 μέρες', page())
    vote('zagreb')
    self.vote_open_for(-1)  # a tie: it goes on
    self.assertIn('Ισοπαλία!', page())
    vote('zagreb', back=1)
    closed = page()
    self.assertIn('Πάμε Vienna!', closed)
    self.assertIn('Η ψηφοφορία έκλεισε', closed)
    self.assertNotIn('Ψηφίζω', closed)
    vote('zagreb')
    self.client.post('/summits/vote/cities/', data={'city': 'milan'})
    self.assertEqual(self.model.SummitBallot.get_by_id('next').cities, ['vienna', 'zagreb'])
    self.assertIn('Πάμε Vienna!', page())

  def test_founders_vote_for_the_next_summit(self):
    self.vote_open_for(9)
    model = self.model
    for user_db in (self.alice, self.bob):
      user_db.founder = True
      user_db.put()

    def post(path='', **data):
      return self.client.post('/summits/vote/' + path, data=data).status_code

    def ballot():
      return model.SummitBallot.get_by_id('next', use_cache=False).cities

    def votes(user_db):
      return model.SummitVote.get_by_id(user_db.key.id(), use_cache=False).cities

    def page():
      return self.client.get('/summits/vote/').get_data(as_text=True)

    self.login(self.alice)
    # Nothing is on the ballot, and opening the page doesn't change that.
    fresh = self.client.get('/summits/vote/?cities=vienna,atlantis').get_data(as_text=True)
    self.assertEqual(fresh.count(' checked>'), 1)
    self.assertNotIn('data-vote-live', fresh)
    self.assertIsNone(model.SummitBallot.get_by_id('next'))
    self.assertEqual(post('cities/', city=['vienna', 'zagreb', 'atlantis']), 302)
    self.assertEqual(ballot(), ['vienna', 'zagreb'])

    self.assertEqual(post(city='vienna'), 302)
    self.assertIn('1 από 2 ψήφισαν', page())
    self.assertEqual(post(city='zagreb'), 302)  # as many as they like
    self.assertEqual(post(city='zagreb'), 302)  # a tap that arrives twice
    self.assertEqual(post(city='vienna', back='1'), 302)
    self.assertEqual(post(city='sofia'), 302)  # not on the ballot
    self.assertEqual(votes(self.alice), ['zagreb'])
    self.assertEqual(post(), 400)

    # The open phones hear only what is new.
    step = re.search(r'data-vote-step="(\w+)"', page()).group(1)
    live = '/summits/vote/live/?step=' + step
    self.assertEqual(self.client.get(live).status_code, 204)
    self.login(self.bob)
    post(city='vienna')
    self.assertEqual(self.client.get(live).status_code, 200)
    self.assertIn('Ισοπαλία', page())
    post(city='zagreb')
    self.assertEqual(votes(self.bob), ['vienna', 'zagreb'])
    self.assertIn('Πάμε Zagreb!', page())
    post(city='vienna', back='1')

    # A city with votes stays on the ballot.
    post('cities/remove/', city=['vienna', 'zagreb'])
    self.assertEqual(ballot(), ['zagreb'])
    post(city='zagreb', back='1')
    self.assertIn('1 από 2 ψήφισαν', page())

  def test_the_summit_vote_leaves_out_where_we_have_been(self):
    self.vote_open_for(9)
    self.add_summits()
    self.alice.founder = True
    self.alice.put()
    self.login(self.alice)
    url = '/summits/vote/?cities=vienna,zagreb'
    page = self.client.get(url).get_data(as_text=True)
    self.assertNotIn('value="vienna"', page)
    self.assertIn('value="zagreb" checked', page)
    # Already on the ballot it stays, and says so to whoever knows of the summits.
    self.client.post('/summits/vote/cities/', data={'city': 'vienna'})
    self.assertNotIn('Έχουμε ξαναπάει:', self.client.get(url).get_data(as_text=True))
    self.alice.admin = True
    self.alice.put()
    self.assertIn('Έχουμε ξαναπάει: 2020', self.client.get(url).get_data(as_text=True))

  def test_the_founders_vote_for_the_dates(self):
    first, second = self.vote_open_for(-1)[:2]  # with no votes yet it goes on
    self.alice.country = 'gr'
    for user_db in (self.alice, self.bob):
      user_db.founder = True
      user_db.put()
    self.login(self.alice)

    def post(weekend, **data):
      data['weekend'] = weekend
      return self.client.post('/summits/vote/weekend/', data=data).status_code

    def get(path='/summits/vote/'):
      return self.client.get(path).get_data(as_text=True)

    self.client.post('/summits/vote/cities/', data={'city': 'vienna'})
    self.assertEqual(post('2020-01-02'), 400)
    self.assertNotIn('data-countdown', get())
    self.assertIn('SKG-VIE/%s/' % first, get())
    self.vote_open_for(3)
    self.assertEqual(post(second), 302)
    self.assertEqual(post(second), 302)  # a tap that arrives twice
    self.assertEqual(
      self.model.SummitVote.get_by_id(self.alice.key.id(), use_cache=False).weekends, [second]
    )
    # The clock and the flights follow the weekend ahead.
    self.assertIn('data-countdown', get())
    self.assertNotIn('SKG-VIE/%s/' % first, get())
    self.login(self.bob)
    step = re.search(r'data-vote-step="(\w+)"', get()).group(1)
    post(first)
    self.assertEqual(self.client.get('/summits/vote/live/?step=' + step).status_code, 200)
    self.assertIn('Ισοπαλία!', get())
    self.assertNotIn('data-countdown', get())
    self.vote_open_for(-1)  # a tie: it goes on
    self.assertNotIn('Μέχρι το πρώτο χέρι', get('/rules/'))
    post(first, back='1')
    self.assertIn('Μέχρι το πρώτο χέρι: ', get('/rules/'))
    post(first)  # it closed
    self.assertNotIn('Ισοπαλία!', get())
    self.assertNotIn('Μπορώ', get())
    self.admin.founder = False
    self.admin.put()
    self.login(self.admin)
    self.assertEqual(post(first), 404)
    self.assertNotIn('Μέχρι το πρώτο χέρι', get('/rules/'))

  def test_the_founders_count_down_to_the_end_of_the_vote(self):
    self.alice.founder = True
    self.alice.put()
    self.login(self.alice)
    weekend = self.vote_open_for(9)[0]
    not_yet = 'Δεν ψήφισες ακόμα για το επόμενο summit: 9 μέρες'
    voted = 'Ψηφίζουμε για το επόμενο summit: 9 μέρες'

    def home():
      return self.client.get('/rules/').get_data(as_text=True)

    self.assertNotIn(not_yet, home())  # no cities yet
    self.client.post('/summits/vote/cities/', data={'city': ['vienna', 'zagreb']})
    self.client.post('/summits/vote/weekend/', data={'weekend': weekend})
    self.assertIn(not_yet, home())  # not for a city
    self.assertNotIn('Μέχρι το πρώτο χέρι', home())
    self.client.post('/summits/vote/', data={'city': 'vienna'})
    self.assertIn(voted, home())
    self.client.post('/summits/vote/', data={'city': 'vienna', 'back': '1'})
    self.assertIn(not_yet, home())
    self.vote_open_for(0)
    self.assertIn('summit: Σήμερα', home())
    self.vote_open_for(-1)
    self.assertNotIn('επόμενο summit: ', home())
    self.assertRegex(home(), r'Μέχρι το πρώτο χέρι: \d\d μέρες')
    self.login(self.bob)
    self.vote_open_for(9)
    self.assertNotIn('επόμενο summit: ', home())

  def test_the_tennis_players_count_down_to_the_draw(self):
    at = datetime.now() + timedelta(days=9, hours=12)
    slam_db = self.model.Slam(name='Open', draw_at=at)
    slam_db.put()
    label = 'Μέχρι την κλήρωση του Slam: 9 μέρες'
    self.login(self.alice)
    self.assertIn(label, self.client.get('/rules/').get_data(as_text=True))
    self.alice.clubs = []
    self.alice.put()
    self.assertNotIn(label, self.client.get('/rules/').get_data(as_text=True))
    self.alice.clubs = ['tennis']
    self.alice.put()
    slam_db.status = 'draw'
    slam_db.put()
    self.assertNotIn(label, self.client.get('/rules/').get_data(as_text=True))

  def test_the_first_votes_for_a_summit_had_one_city(self):
    self.vote_open_for(9)

    class OldVote(ndb.Model):
      city = ndb.StringProperty()

      @classmethod
      def _get_kind(cls):
        return 'SummitVote'

    OldVote(id=7, city='vienna').put(use_cache=False, use_memcache=False)
    ndb.Model._kind_map['SummitVote'] = self.model.SummitVote
    vote_db = self.model.SummitVote.get_by_id(7, use_cache=False, use_memcache=False)
    self.assertEqual(vote_db.cities, ['vienna'])

  def test_summits_are_for_whoever_has_been_to_one(self):
    self.add_summits()
    summit_db = self.model.Summit.get_by_id('camp-2014')
    summit_db.user_keys = [self.bob.key]
    summit_db.tagline = 'What happens at camp'
    summit_db.put()
    pages = ('/history/', '/whats-new/', '/clubs/', '/sitemap.xml', '/')
    addresses = ('/summits/', '/summits/camp-2014/', '/summits/atlantis/', '/summits/porto/')

    def outside():
      for path in pages:
        page = self.client.get(path).get_data(as_text=True)
        for secret in ('ummit', 'Tennis Camp', 'Porto'):
          self.assertNotIn(secret, page, (path, secret))
      self.assertEqual(self.client.get('/og/page/summits-page.png').status_code, 404)

    # Signed out: the sign-in page, the same for one that exists and one that doesn't.
    outside()
    for path in addresses:
      response = self.client.get(path)
      self.assertEqual(response.status_code, 302, path)
      self.assertIn('/signin/', response.headers['Location'])
      page = self.client.get(path, follow_redirects=True).get_data(as_text=True)
      self.assertNotIn('Tennis Camp', page)
    # A member who has been to none: a page that doesn't exist.
    self.login(self.alice)
    outside()
    for path in addresses:
      response = self.client.get(path)
      self.assertEqual(response.status_code, 404, path)
      self.assertNotIn('Tennis Camp', response.get_data(as_text=True))
    for path in ('camp-2014', 'atlantis'):
      for tail in ('photos/', 'photos/1/delete/'):
        self.assertEqual(self.client.post('/summits/%s/%s' % (path, tail)).status_code, 404)

    # Bob was at one, so he is in all of them.
    def inside():
      for path in ('/history/', '/whats-new/', '/summits/'):
        self.assertIn('Summits', self.client.get(path).get_data(as_text=True), path)
      self.assertIn('title="Bob"', self.client.get('/summits/').get_data(as_text=True))
      self.assertEqual(self.client.get('/summits/porto/').status_code, 200)
      page = self.client.get('/summits/camp-2014/').get_data(as_text=True)
      for text in ('Ιούλιος 2014', 'Bob', 'What happens at camp'):
        self.assertIn(text, page)
      self.assertNotIn('/admin/summits/', page)
      self.assertEqual(self.client.get('/summits/atlantis/').status_code, 404)

    self.login(self.bob)
    inside()
    # The account menu has them on every page, also for somebody in no club.
    self.bob.player = False
    self.bob.clubs = []
    self.bob.put()
    link = '<a class="account-item " href="/summits/">'
    for path in ('/', '/clubs/', '/profile/'):
      self.assertIn(link, self.client.get(path).get_data(as_text=True), path)
    # A founder who has been to none knows nothing of them.
    self.alice.founder = True
    self.alice.put()
    self.login(self.alice)
    outside()
    self.assertEqual(self.client.get('/summits/').status_code, 404)
    # Taken out of it, Bob sees them no more.
    summit_db.user_keys = []
    summit_db.put()
    self.login(self.bob)
    outside()
    self.assertEqual(self.client.get('/summits/').status_code, 404)

  def test_the_picture_of_a_summit(self):
    from unittest import mock

    import og_cards

    self.add_summits()
    self.login(self.admin)
    data = {'name': 'Race', 'year': '2021', 'ongoing': 'y', 'apart': 'y', 'tagline': 'Run'}
    data['user_keys'] = str(self.carol.key.id())
    self.client.post('/admin/summits/new/', data=data)
    draw = lambda name: mock.patch.object(  # noqa: E731
      og_cards, name, autospec=True, side_effect=getattr(og_cards, name)
    )
    page = self.client.get('/summits/').get_data(as_text=True)
    self.assertIn('og:image" content="http://localhost/summits/link.jpg"', page)
    with draw('summits_card') as card:
      response = self.client.get('/summits/link.jpg')
    self.assertEqual(response.mimetype, 'image/jpeg')
    self.assertIn('private', response.headers['Cache-Control'])
    pins = [pin['name'] for pin in card.call_args.args[3]['pins']]
    self.assertIn('Vienna', pins)
    self.assertNotIn('Race', pins)

    # The peaks of its year, until it has a big photo.
    url = '/summits/race-2021/'
    self.assertIn(url + 'link.jpg', self.client.get(url).get_data(as_text=True))
    with draw('summit_card') as card:
      peaks = self.client.get(url + 'link.jpg').data
    self.assertEqual(
      card.call_args.args[:-1], ('Race', 'Από το 2021', 'Run', None, 2021, [(None, 'Carol')])
    )
    photo_db = self.model.SummitPhoto(summit='race-2021')
    photo_db.put()
    self.model.SummitImage(id='%d-full' % photo_db.key.id(), data=self.jpeg((300, 200))).put()
    race = self.model.Summit.get_by_id('race-2021')
    race.cover = photo_db.key.id()
    race.put()
    self.assertNotEqual(self.client.get(url + 'link.jpg').data, peaks)

    # Each for the ones who open its page.
    vienna = self.model.Summit.get_by_id('vienna')
    vienna.user_keys = [self.bob.key]
    vienna.put()
    pages = ('/summits/', '/summits/vienna/', url)
    for user_db, opens in ((self.bob, pages[:2]), (self.carol, pages[2:]), (self.alice, ())):
      self.login(user_db)
      for path in pages:
        for one in (path, path + 'link.jpg'):
          status = 200 if path in opens else 404
          self.assertEqual(self.client.get(one).status_code, status, (user_db.username, one))
    self.client.get('/signout/')
    for path in pages:
      self.assertIn('/signin/', self.client.get(path + 'link.jpg').location)
    self.login(self.admin)
    self.assertEqual(self.client.get('/summits/nowhere/link.jpg').status_code, 404)

  def test_one_apart_is_only_for_who_was_there(self):
    self.add_summits()
    model = self.model
    vienna = model.Summit.get_by_id('vienna')
    vienna.user_keys = [self.bob.key]
    vienna.put()
    self.login(self.admin)
    data = {'name': 'Race', 'year': '2021', 'country': 'olympic', 'ongoing': 'y', 'apart': 'y'}
    data['user_keys'] = str(self.carol.key.id())
    self.client.post('/admin/summits/new/', data=data)
    race = model.Summit.get_by_id('race-2021')
    self.assertTrue(race.apart)
    # Each time it was held.
    where = '/admin/summits/race-2021/'
    wrong = self.client.post(where, data=dict(data, days='yesterday Rome'))
    self.assertIn('Not a date and a name: yesterday Rome', wrong.get_data(as_text=True))
    self.client.post(where, data=dict(data, days='2022-05-01 pt Porto\r\n\r\n2021-10-17 it Rome'))
    self.assertIn('2022-05-01 pt Porto', self.client.get(where).get_data(as_text=True))
    held = self.client.get('/summits/race-2021/').get_data(as_text=True)
    self.assertLess(held.index('17 Οκτωβρίου'), held.index('1 Μαΐου'))
    self.assertNotIn('#day-', held)
    model.SummitPhoto(summit='race-2021', taken=datetime(2022, 4, 30, 18, 0)).put()
    held = self.client.get('/summits/race-2021/').get_data(as_text=True)
    self.assertIn('id="day-2022-05-01"', held)
    self.assertIn('href="#day-2022-05-01"', held)
    self.assertIn('data-card="Porto 2022"', held)
    # One of no such day says its own.
    self.assertNotIn('Άλλες στιγμές', held)
    model.SummitPhoto(summit='race-2021', taken=datetime(2023, 8, 1, 12, 0)).put()
    held = self.client.get('/summits/race-2021/').get_data(as_text=True)
    self.assertIn('<h3 class="summit-day">Άλλες στιγμές</h3>', held)
    self.assertIn('data-summit-photo="Τρίτη 1 Αυγούστου 2023', held)
    room_for = sys.modules['control.summit'].room_for
    self.assertEqual(room_for(model.Summit.get_by_id('race-2021')), 2 * 60 - 2)
    photo_db = model.SummitPhoto(summit='race-2021')
    photo_db.put()
    model.SummitImage(id='%d-thumb' % photo_db.key.id(), data=b'jpeg').put()
    picture = '/summits/race-2021/photos/%d/thumb.jpg' % photo_db.key.id()
    page = '/summits/race-2021/'

    def status(path):
      return self.client.get(path).status_code

    def in_menu(path):
      return 'href="%s"' % page in self.client.get(path).get_data(as_text=True)

    # The admins open it, and find it in the admin.
    self.assertEqual((status(page), status(picture)), (200, 200))
    listed, out = self.client.get('/admin/summits/').get_data(as_text=True).split('Not in any')
    self.assertIn('only for who was there', listed)
    self.assertIn('Carol', out)
    # Bob sees every summit, but nothing of this one.
    self.login(self.bob)
    self.assertEqual((status('/summits/porto/'), status(page), status(picture)), (200, 404, 404))
    for path in ('/summits/', '/history/', '/summits/porto/', '/'):
      self.assertFalse(in_menu(path), path)
    for tail in ('people/', 'people/undo/'):
      self.assertEqual(self.client.post(page + tail).status_code, 404, tail)
    google = GooglePhotos(self)
    for where in ('summit/race-2021', 'cover/race-2021'):
      self.assertEqual(google.ask(where).status_code, 404, where)
    drop = page + 'photos/%d/delete/' % photo_db.key.id()
    self.assertEqual(self.client.post(drop).status_code, 404)
    # Carol was there: this one, from her menu, and none of the summits.
    self.login(self.carol)
    self.assertEqual((status(page), status(picture)), (200, 200))
    self.assertTrue(in_menu('/'))
    self.assertNotIn('ummits', self.client.get('/').get_data(as_text=True).replace(page, ''))
    self.assertNotIn('summit.', self.client.get(page).get_data(as_text=True))
    self.assertEqual((status('/summits/'), status('/summits/porto/')), (404, 404))
    self.assertEqual(self.client.post(drop).status_code, 204)

  def test_summits_are_written_in_the_admin(self):
    model = self.model
    self.add_summits()
    data = {
      'name': 'Λισαβόνα',
      'country': 'pt',
      'year': '2027',
      'period': '5',
      'lat': '38.72',
      'lon': '-9.14',
      'user_keys': [str(self.bob.key.id()), str(self.carol.key.id()), '123456789'],
      'tagline': 'One two',
    }
    # Only the admins: not a founder, not whoever was there.
    self.alice.founder = True
    self.alice.put()
    porto = model.Summit.get_by_id('porto')
    porto.user_keys = [self.bob.key]
    porto.put()
    for user_db in (self.alice, self.bob):
      self.login(user_db)
      self.assertEqual(self.client.get('/admin/summits/').status_code, 403)
      for path in ('new/', 'porto/', 'porto/delete/'):
        self.assertEqual(self.client.post('/admin/summits/' + path, data=data).status_code, 403)
      path = '/summits/porto/photos/1/cover/'
      self.assertEqual(self.client.post(path, data={'cover': '1'}).status_code, 403)
      for path in ('/summits/new/', '/summits/porto/edit/'):
        self.assertEqual(self.client.get(path).status_code, 404)
    self.assertEqual(model.Summit.query().count(), 8)

    self.login(self.admin)
    self.assertIn('/admin/summits/', self.client.get('/admin/').get_data(as_text=True))
    # Who is in none is listed apart, founders too; admins see them anyway.
    page = self.client.get('/admin/summits/').get_data(as_text=True)
    listed, out = page.split('Not in any summit')
    self.assertIn('Porto', listed)
    self.assertIn('Carol', out)
    self.assertIn('Alice', out)
    self.assertNotIn('Bob', out)
    self.assertEqual(self.client.get('/admin/summits/new/').status_code, 200)
    self.assertEqual(self.client.post('/admin/summits/new/', data=data).status_code, 302)
    # Somebody who doesn't exist is left out.
    summit_db = model.Summit.get_by_id('lisabona-2027')
    self.assertEqual(summit_db.user_keys, [self.bob.key, self.carol.key])
    self.assertFalse(summit_db.founding)
    page = self.client.get('/admin/summits/').get_data(as_text=True)
    self.assertNotIn('Carol', page.split('Not in any summit')[1])
    # The same again gets an address of its own.
    self.client.post('/admin/summits/new/', data=data)
    self.assertIsNotNone(model.Summit.get_by_id('lisabona-2027-2'))
    # The founding summit stays that through an edit.
    page = self.client.get('/admin/summits/davos/').get_data(as_text=True)
    self.assertIn('value="46.803"', page)
    self.client.post('/admin/summits/davos/', data=dict(data, name='Νταβός', user_keys=[]))
    davos = model.Summit.get_by_id('davos')
    self.assertEqual((davos.name, davos.founding, davos.user_keys), ('Νταβός', True, []))
    # Half a spot on the map, or an end before the start, is asked again.
    for wrong in ({'lon': ''}, {'lat': ''}, {'year_end': '2020'}, {'name': ' '}, {'lat': '99'}):
      response = self.client.post('/admin/summits/porto/', data=dict(data, **wrong))
      self.assertEqual(response.status_code, 200, wrong)
    self.assertEqual(model.Summit.get_by_id('porto').name, 'Porto')
    self.assertEqual(self.client.post('/admin/summits/porto/delete/').status_code, 302)
    self.assertIsNone(model.Summit.get_by_id('porto'))
    self.assertEqual(self.client.get('/admin/summits/porto/').status_code, 404)

  def test_whoever_sees_a_summit_says_they_were_there(self):
    self.add_summits()
    model = self.model
    vienna = model.Summit.get_by_id('vienna')
    vienna.user_keys = [self.bob.key]
    vienna.put()

    def tap(tail='', *user_dbs):
      return self.client.post(
        '/summits/porto/people/' + tail, data={'user_id': [str(db.key.id()) for db in user_dbs]}
      ).status_code

    def there():
      return set(model.Summit.get_by_id('porto').user_keys)

    # Who has been to none can't let themselves in.
    self.login(self.alice)
    self.assertEqual((tap('', self.alice), tap('undo/', self.alice)), (404, 404))
    self.assertEqual(there(), set())
    # Bob sees them, so he adds himself, once, and only himself.
    self.login(self.bob)
    page = self.client.get('/summits/porto/').get_data(as_text=True)
    self.assertIn('Ήμουν κι εγώ εκεί', page)
    self.assertNotIn('summit-add', page)
    self.assertNotIn('Alice', page)
    self.assertNotIn('Ήμουν κι εγώ εκεί', self.client.get('/summits/').get_data(as_text=True))
    self.assertEqual((tap('', self.alice), tap('', self.alice, self.bob)), (403, 403))
    self.assertEqual((tap('', self.bob), tap('', self.bob)), (302, 302))
    self.assertEqual(model.Summit.get_by_id('porto').user_keys, [self.bob.key])
    page = self.client.get('/summits/porto/').get_data(as_text=True)
    self.assertNotIn('Ήμουν κι εγώ εκεί', page)
    self.assertIn('/summits/porto/people/undo/?user_id=%d"' % self.bob.key.id(), page)
    self.assertEqual(tap('undo/', self.alice), 403)
    self.assertEqual(tap('undo/', self.bob), 302)
    self.assertEqual(there(), set())

    # An admin adds anyone, a few at a time, and the Undo is for those alone.
    tap('', self.bob)
    self.login(self.admin)
    page = self.client.get('/summits/porto/').get_data(as_text=True)
    self.assertIn('Ήμουν κι εγώ εκεί', page)
    picker = page.split('summit-add')[1].split('</details>')[0]
    self.assertIn('Alice', picker)
    self.assertNotIn('Bob', picker)
    self.assertEqual(tap(''), 302)
    self.assertEqual(there(), {self.bob.key})
    self.assertEqual(tap('', self.alice, self.bob, self.carol), 302)
    self.assertEqual(there(), {self.alice.key, self.bob.key, self.carol.key})
    page = self.client.get('/summits/porto/').get_data(as_text=True)
    undo = page.split('class="alert-undo"')[0].rsplit('action="', 1)[1].split('"')[0]
    self.assertEqual(self.client.post(undo.replace('&amp;', '&')).status_code, 302)
    self.assertEqual(there(), {self.bob.key})
    # Whoever was added sees them from then on.
    tap('', self.alice)
    self.login(self.alice)
    self.assertEqual(self.client.get('/summits/').status_code, 200)

  def test_summit_photos_are_added_by_whoever_has_been_to_any(self):
    self.add_summits()
    model = self.model
    for ref, user_db in (('vienna', self.bob), ('porto', self.carol)):
      summit_db = model.Summit.get_by_id(ref)
      summit_db.user_keys = [user_db.key]
      summit_db.put()

    google = GooglePhotos(self)
    # Carol was at another one, and that is enough.
    for user_db, status in ((self.alice, 404), (self.bob, 302), (self.carol, 302)):
      self.login(user_db)
      self.assertEqual(google.ask('summit/vienna').status_code, status, user_db.username)
      page = self.client.get('/summits/vienna/').get_data(as_text=True)
      self.assertEqual('value="summit/vienna"' in page, status == 302)
      self.assertNotIn('value="cover/vienna"', page)
      if status == 302:
        google.pick('summit/vienna', {user_db.username: self.jpeg()})
    self.assertEqual(model.SummitPhoto.query().count(), 2)
    path = '/summits/vienna/photos/%d/' % model.SummitPhoto.query().get().key.id()
    self.assertEqual(self.client.get(path + 'full.jpg').status_code, 200)
    # Taking them out too; the cover is the admins' to pick. Both are once in
    # the page, with the big photo.
    page = self.client.get('/summits/vienna/').get_data(as_text=True)
    self.assertNotIn('data-viewer="cover"', page)
    self.assertEqual(page.count('data-viewer="delete"'), 1)
    self.assertEqual(self.client.post(path + 'cover/', data={'cover': '1'}).status_code, 403)
    self.assertEqual(self.client.post(path + 'delete/').status_code, 204)
    self.assertEqual(model.SummitPhoto.query().count(), 1)
    # The script goes on when somebody else was faster.
    self.assertEqual(self.client.post(path + 'delete/').status_code, 404)

  def test_summit_photos_and_covers_are_for_whoever_has_been_to_one(self):
    import io
    from unittest import mock
    from PIL import Image

    self.add_summits()
    model = self.model
    google = GooglePhotos(self)
    self.login(self.admin)
    exif = Image.Exif()
    exif[0x010F] = 'SecretCamera'
    raw = self.jpeg(exif=exif, comment=b'SecretPlace')
    google.pick('summit/madrid', {'a': raw, 'b': b'nope', 'c': raw})
    first, second = sorted(model.SummitPhoto.query().fetch(), key=lambda db: db.created)
    self.assertEqual((first.summit, first.width, first.height), ('madrid', 1800, 1200))
    path = '/summits/madrid/photos/%d/' % first.key.id()
    for size, wide in (('full', 1800), ('thumb', 720)):
      response = self.client.get(path + size + '.jpg')
      self.assertEqual(Image.open(io.BytesIO(response.data)).width, wide)
      self.assertNotIn(b'Secret', response.data)
      self.assertIn('private', response.headers['Cache-Control'])
    # Another summit's address doesn't open it.
    self.assertEqual(
      self.client.get(path.replace('madrid', 'vienna') + 'full.jpg').status_code, 404
    )

    def sign_out():
      with self.client.session_transaction() as session:
        session.clear()

    def starred():
      """Which photos have the star of the cover, only for the admins."""
      page = self.client.get('/summits/madrid/').get_data(as_text=True)
      self.assertEqual(page.count('data-viewer="cover"'), 1)
      self.assertEqual(page.count('bi-star-fill'), page.count('is-cover'))
      return re.findall(r'is-cover" href="(.*?)full.jpg"', page)

    self.assertEqual(starred(), [])
    self.assertEqual(self.client.post(path + 'cover/', data={'cover': '1'}).status_code, 204)
    self.assertEqual(starred(), [path])
    self.assertIn(path + 'thumb.jpg', self.client.get('/summits/').get_data(as_text=True))
    # Not even the cover is for anyone else.
    sign_out()
    self.assertEqual(self.client.get(path + 'full.jpg').status_code, 404)
    self.login(self.alice)
    for size in ('full', 'thumb'):
      self.assertEqual(self.client.get(path + size + '.jpg').status_code, 404)
    # Taken back, there is none; deleting takes the images too.
    self.login(self.admin)
    self.client.post(path + 'cover/')
    self.assertIsNone(model.Summit.get_by_id('madrid').cover)
    self.login(self.admin)
    self.client.post(path + 'cover/', data={'cover': '1'})
    self.client.post(path + 'delete/')
    self.assertIsNone(model.Summit.get_by_id('madrid').cover)
    self.assertEqual(model.SummitImage.query().count(), 2)
    # From the big photo: in and on it at once, even with no room for more.
    with mock.patch.object(sys.modules['control.summit'], 'MOST_PHOTOS', 0):
      self.assertNotIn(
        'value="summit/madrid"', self.client.get('/summits/madrid/').get_data(as_text=True)
      )
      google.allow(google.ask('summit/madrid'))
      self.assertEqual(google.add('summit/madrid').get_json(), {'gone': True})
      google.pick('cover/madrid', {'d': raw})
    cover = model.Summit.get_by_id('madrid').cover
    self.assertEqual(model.SummitPhoto.get_by_id(cover).summit, 'madrid')
    # Only for an admin: whoever was there adds photos, and has no such button.
    self.assertIn('summit-hero-tools', self.client.get('/summits/madrid/').get_data(as_text=True))
    summit_db = model.Summit.get_by_id('madrid')
    summit_db.user_keys = [self.bob.key]
    summit_db.put()
    self.login(self.bob)
    page = self.client.get('/summits/madrid/').get_data(as_text=True)
    self.assertNotIn('summit-hero-tools', page)
    self.assertEqual(google.ask('cover/madrid').status_code, 404)
    self.login(self.admin)
    self.client.post(path.replace(str(first.key.id()), str(cover)) + 'delete/')
    self.client.post('/admin/summits/madrid/delete/')
    self.assertIsNone(model.Summit.get_by_id('madrid'))
    self.assertEqual(model.SummitImage.query().count(), 0)
    self.assertEqual(model.SummitPhoto.query().count(), 0)

  def test_summit_photos_from_a_page_open_for_hours(self):
    import time
    from unittest import mock

    self.add_summits()
    self.login(self.admin)
    google = GooglePhotos(self)
    google.pick('summit/vienna', {'a': self.jpeg()})
    path = '/summits/vienna/photos/%d/' % self.model.SummitPhoto.query().get().key.id()
    self.app.config['WTF_CSRF_ENABLED'] = True
    self.addCleanup(self.app.config.update, WTF_CSRF_ENABLED=False)
    page = self.client.get('/summits/vienna/').get_data(as_text=True)
    token = lambda after: re.search(
      r'name="csrf_token"[^>]*value="([^"]+)"', page.split(after)[1]
    ).group(1)
    button, token = token('class="google-photos"'), token('class="summit-viewer-tools"')
    later = time.time() + 10 * 3600
    with mock.patch('itsdangerous.timed.time.time', return_value=later):
      for data, status in (({}, 400), ({'csrf_token': button}, 302)):
        response = self.client.post('/google-photos/', data={'where': 'summit/vienna', **data})
        self.assertEqual(response.status_code, status)
      for what in ('cover', 'delete'):
        response = self.client.post(path + what + '/', data={'csrf_token': token, 'cover': '1'})
        self.assertEqual(response.status_code, 204)

  def test_a_summit_is_told_day_by_day(self):
    from PIL import Image

    self.add_summits()
    self.login(self.admin)

    def dated(day):
      exif = Image.Exif()
      exif.get_ifd(0x8769)[0x9003] = '2014:07:%s 21:40:00' % day
      return self.jpeg(exif=exif)

    google = GooglePhotos(self)
    google.created = ''

    def add(name, raw):
      google.pick('summit/camp-2014', {name: raw})

    def page():
      return self.client.get('/summits/camp-2014/').get_data(as_text=True)

    def named():
      """What the film says before each photo: big, and small under it."""
      links = [link.split('>')[0] for link in page().split('data-summit-photo="')[1:]]
      return [re.findall(r' data-card(?:-small)?="(.*?)"', link) for link in links]

    # What doesn't say when it was taken looks as it always did, and one photo
    # is no film.
    add('a.jpg', self.jpeg())
    self.assertNotIn('summit-day', page())
    self.assertNotIn('data-summit-play', page())
    add('b.jpg', dated('14'))
    add('c.jpg', dated('13'))
    parts = page().split('class="summit-day">')[1:]
    self.assertEqual(
      [part.split('<')[0] for part in parts],
      ['Μέρα 1 · Κυριακή 13 Ιουλίου', 'Μέρα 2 · Δευτέρα 14 Ιουλίου', 'Χωρίς ημερομηνία'],
    )
    self.assertIn('data-summit-photo="Μέρα 1 · Κυριακή 13 Ιουλίου, 21:40"', parts[0])
    self.assertIn('data-summit-play', page())
    self.assertEqual(
      named(), [['Μέρα 1', 'Κυριακή 13 Ιουλίου'], ['Μέρα 2', 'Δευτέρα 14 Ιουλίου'], []]
    )
    # One that goes on over the years says which.
    summit_db = self.model.Summit.get_by_id('camp-2014')
    summit_db.ongoing = True
    summit_db.put()
    self.assertIn('class="summit-day">Μέρα 1 · Κυριακή 13 Ιουλίου 2014<', page())
    # A photo from another time makes them all one stream, and each says its own.
    exif = Image.Exif()
    exif.get_ifd(0x8769)[0x9003] = '2019:08:03 10:00:00'
    add('d.jpg', self.jpeg(exif=exif))
    self.assertNotIn('summit-day', page())
    self.assertEqual(page().count('class="summit-photos"'), 1)
    self.assertEqual(
      [part.split('"')[0] for part in page().split('data-summit-photo="')[1:]],
      [
        'Κυριακή 13 Ιουλίου 2014, 21:40',
        'Δευτέρα 14 Ιουλίου 2014, 21:40',
        'Σάββατο 3 Αυγούστου 2019, 10:00',
        '',
      ],
    )
    self.assertEqual(named(), [['2014'], ['2014'], ['2019'], []])
    # The film ends with whoever was there, and just ends when nobody is known.
    self.assertNotIn('summit-credits', page())
    summit_db = self.model.Summit.get_by_id('camp-2014')
    summit_db.user_keys = [self.bob.key, self.alice.key]
    summit_db.put()
    credits = page().split('class="summit-credits"')[1].split('class="summit-title"')[0]
    self.assertIn('--phone: 2; --wide: 2', credits)
    self.assertEqual(re.findall('<figcaption>(.*?)<', credits), ['Bob', 'Alice'])

  def test_photos_from_google_photos(self):
    from PIL import Image

    self.add_summits()
    model = self.model
    self.login(self.admin)
    camp, cover = 'summit/camp-2014', 'cover/camp-2014'
    page = '/summits/camp-2014/'

    def html():
      return self.client.get(page).get_data(as_text=True)

    def picking():
      """The places with a button that opens Google's page."""
      return re.findall(r'id=google-photos>.*?name="where" value="(.*?)"', html(), re.DOTALL)

    self.assertNotIn('google-photos/', html())  # no Google client, no button
    self.assertEqual(self.client.post('/google-photos/', data={'where': camp}).status_code, 404)
    google = GooglePhotos(self)
    for where in (camp, cover):
      self.assertIn('value="%s"' % where, html())
    self.assertIn('Πρόσθεσε από το Google Photos', html())
    self.assertEqual(google.add(camp).get_json(), {'gone': True})

    exif = Image.Exif()
    exif.get_ifd(0x8769)[0x9003] = '2014:07:12 21:40:00'
    dated = self.jpeg(exif=exif)
    google.photos = {
      'dated': dated,
      'film': VIDEO,
      'plain': self.jpeg(),
      'bad': 'https://evil.test/bad',
    }
    google.done = False
    back = google.allow(google.ask(camp, page + '#google-photos'))
    self.assertTrue(back.location.endswith(page + '#google-photos'))
    self.assertEqual(google.calls[-1][2], {'pickingConfig': {'maxItemCount': '60'}})
    self.assertIn('https://photos.google.com/picker/s1/autoclose', html())
    self.assertEqual(picking(), [camp])
    self.assertEqual(google.add(camp).get_json(), {'waiting': True})
    google.done = True
    self.assertEqual(google.add(camp).get_json(), {'total': 3})
    self.assertEqual(model.SummitPhoto.query().count(), 0)
    self.assertEqual([google.add(camp, n).get_json() for n in range(3)], [{}] * 3)
    self.assertEqual(google.calls[-1][:2], ('DELETE', 'sessions/s1'))
    self.assertIn('Κάποιες δεν ανέβηκαν', html())  # the one that isn't Google's
    self.assertEqual(google.add(camp).get_json(), {'gone': True})
    self.assertEqual(picking(), [])
    # For more of them the button is after the last one.
    self.assertRegex(
      html().split('data-summit-photo=')[-1],
      '(?s)value="%s".*Πρόσθεσε κι άλλες φωτογραφίες' % camp,
    )
    photo_dbs = {db.google_id: db for db in model.SummitPhoto.query()}
    self.assertEqual(set(photo_dbs), {'dated', 'plain'})
    self.assertEqual(photo_dbs['dated'].taken, datetime(2014, 7, 12, 21, 40))
    self.assertTrue(photo_dbs['dated'].taken_hour)
    self.assertFalse(photo_dbs['plain'].taken_hour)
    self.assertEqual(photo_dbs['plain'].taken, datetime(2014, 7, 13, 23, 50))
    # Picked again they aren't doubled.
    google.pick(camp, {'dated': dated, 'plain': self.jpeg()})
    self.assertEqual(model.SummitPhoto.query().count(), 2)
    self.assertIsNone(model.Summit.get_by_id('camp-2014').cover)
    # For the big photo only one, and one that is here already goes on it.
    google.allow(google.ask(cover))
    self.assertEqual(google.calls[-1][2], {'pickingConfig': {'maxItemCount': '1'}})
    self.assertEqual(picking(), [cover])
    google.pick(cover, {'plain': self.jpeg()})
    self.assertEqual(model.Summit.get_by_id('camp-2014').cover, photo_dbs['plain'].key.id())
    self.assertEqual(model.SummitPhoto.query().count(), 2)
    # A film is not a photo.
    self.assertEqual(google.pick(camp, {'film': VIDEO}), [])
    self.assertIn('Μόνο φωτογραφίες, όχι βίντεο.', html())
    self.assertEqual(picking(), [])

    # Somebody else in the same browser starts from the beginning.
    summit_db = model.Summit.get_by_id('porto')
    summit_db.user_keys = [self.bob.key]
    summit_db.put()
    google.photos = {'one': self.jpeg(), 'two': self.jpeg()}
    google.allow(google.ask(camp))
    self.assertEqual(picking(), [camp])
    self.login(self.bob)
    self.assertEqual(picking(), [])
    self.assertEqual(google.add(camp).get_json(), {'gone': True})
    # An hour later so does the same one, and hears of those that didn't make it.
    google.allow(google.ask(camp))
    self.assertEqual(google.add(camp, 0).get_json(), {})
    with self.client.session_transaction() as session:
      session['google_photos'] = {**session['google_photos'], 'until': 1}
    self.assertEqual(google.add(camp, 1).get_json(), {'gone': True})
    self.assertIn('Κάποιες δεν ανέβηκαν', html())
    self.assertEqual(picking(), [])
    with self.client.session_transaction() as session:
      self.assertNotIn('google_photos', session)
    # Whoever says no to Google is back where they were, and only from Google.
    asked = google.ask(camp, page)
    self.assertTrue(google.allow(asked, error='access_denied').location.endswith(page))
    self.assertIn('Το Google Photos δεν άνοιξε. Δοκίμασε ξανά.', html())
    self.assertEqual(self.client.get('/google-photos/back/').status_code, 404)
    # Google sends nobody to another site.
    away = google.allow(google.ask(camp, 'https://evil.test/')).location
    self.assertNotIn('evil', away)

  def test_nobody_adds_a_photo_where_they_may_not(self):
    self.add_summits()
    google = GooglePhotos(self)
    places = sys.modules['control.google_photos'].PLACES
    self.assertEqual(set(places), {'summit', 'cover', 'family', 'photo', 'gus', 'duo', 'dinner'})
    bet_db = self.bet_on(self.bob, self.carol)
    self.submit(self.bob, self.bob, self.carol, 3, 0)
    self.client.get('/signout/')
    names = [
      'summit/vienna',
      'cover/vienna',
      'family',
      'photo/%d' % self.bob.key.id(),
      'gus',
      'duo',
      'dinner/%d' % bet_db.key.id(),
    ]
    for where in names:
      self.assertEqual(google.ask(where).status_code, 302)
      self.assertIn('/signin/', google.add(where).location)
    self.login(self.alice)
    odd = ['', 'nothing', 'summit', 'summit/', 'summit/nowhere', 'photo', 'photo/x', 'photo/98765']
    odd += ['dinner', 'dinner/x', 'dinner/0', 'dinner/' + '9' * 30, 'dinner/first']
    odd += ['dinner/0%d' % bet_db.key.id()]
    for where in names + odd:
      self.assertEqual(google.ask(where).status_code, 404, where)
      self.assertEqual(google.add(where).status_code, 404, where)
    self.login(self.admin)
    for where in odd:
      self.assertEqual(google.ask(where).status_code, 404, where)
    # Nothing takes a file any more.
    for path in ('/summits/vienna/photos/', '/family/photos/', '/gus/'):
      self.assertIn(self.client.post(path).status_code, (404, 405), path)

  def test_a_profile_photo_from_google_photos(self):
    google = GooglePhotos(self)
    mine = 'photo/%d' % self.alice.key.id()
    raw = self.jpeg((300, 200))
    self.login(self.alice)
    page = self.client.get('/profile/').get_data(as_text=True)
    form = page.split('class="photo-actions"')[1].split('<template')[0]
    # On a phone its camera, and no files to choose from anywhere.
    self.assertEqual(
      re.findall(r'<input type="file"[^>]*', page),
      re.findall(r'<input type="file"[^>]*capture="user"[^>]*', form),
    )
    self.assertIn('value="%s"' % mine, page)
    # It goes to the page, where they choose a square of it: nothing is kept yet.
    (answer,) = google.pick(mine, {'me': raw})
    self.assertEqual(base64_decode(answer['photo'].translate(str.maketrans('+/', '-_'))), raw)
    self.assertEqual(self.model.UserPhoto.query().count(), 0)
    self.assertEqual(google.add(mine).get_json(), {'gone': True})
    # An admin does it for somebody else.
    self.login(self.admin)
    page = self.client.get('/admin/user/%d/update/' % self.alice.key.id()).get_data(as_text=True)
    self.assertIn('value="%s"' % mine, page)
    self.assertEqual(len(google.pick(mine, {'them': raw})), 1)

  def test_when_a_google_photo_was_taken(self):
    from unittest import mock
    from PIL import Image
    import google_photos

    exif = Image.Exif()
    exif.get_ifd(0x8769)[0x9003] = '2014:07:12 21:40:00'

    def taken(created, raw=b'', name='', **more):
      item = {'id': 'x', 'createTime': created, 'mediaFile': {'baseUrl': 'x', 'filename': name}}
      with mock.patch.object(google_photos, '_bytes', return_value=raw):
        return google_photos.Photo('tok', item).taken(**more)

    camera = self.jpeg(exif=exif)
    # The camera's clock knows the hour. Google's is in UTC.
    self.assertEqual(taken('2014-07-12T19:40:00Z', camera), (datetime(2014, 7, 12, 21, 40), True))
    self.assertEqual(taken('', camera), (datetime(2014, 7, 12, 21, 40), True))
    self.assertEqual(taken('2014-07-12T22:30:00Z'), (datetime(2014, 7, 13, 0, 30), False))
    self.assertEqual(
      taken('2014-07-12T22:30:00Z', lon=-122), (datetime(2014, 7, 12, 14, 30), False)
    )
    # They corrected it there: the camera was wrong.
    self.assertEqual(taken('1984-05-01T12:00:00Z', camera), (datetime(1984, 5, 1, 14), False))
    # A name with only the day is of an app that knew better than Google.
    name = 'IMG-20190713-WA0004.jpg'
    self.assertEqual(taken('2023-01-05T12:00:00Z', name=name), (datetime(2019, 7, 13), False))
    self.assertEqual(taken(''), (None, False))

  ###############################################################################
  # The family
  ###############################################################################
  def google(self, email, sub=None, verified=True, next_url='/'):
    """Google's answer to a sign-in, all the way through the callback."""
    from unittest import mock

    google = importlib.import_module('auth.google')
    claims = {
      'sub': sub or email.split('@')[0],
      'email': email,
      'email_verified': verified,
      'name': 'Somebody Else',
      'picture': 'https://lh3.googleusercontent.com/a/face=s96-c',
    }
    with self.client.session_transaction() as session:
      session['auth-params'] = {'next': next_url, 'remember': True}
    client = mock.Mock()
    client.authorize_access_token.return_value = {'userinfo': claims}
    with mock.patch.object(google, 'google', client):
      return self.client.get('/api/auth/callback/google/')

  def sign_out(self):
    with self.client.session_transaction() as session:
      session.clear()

  def start_family(self):
    """Its keeper, signed in, with one person already in it."""
    import family

    keeper = self.member_of(family.OWNER, 'tennis', admin=True)
    self.login(keeper)
    data = {'nickname': 'Θεία Ρένα', 'relation': 'aunt'}
    self.assertEqual(self.client.post('/family/', data=data).location, '/family/')
    # The keeper knows her Google account, so she needs no invitation.
    data['email'] = 'Rena@example.com'
    address = '/family/%d/' % self.rena().key.id()
    self.assertEqual(self.client.post(address, data=data).location, '/family/')
    return keeper

  def rena(self):
    return self.model.FamilyPerson.get_by('username', 'theia.rena')

  def invitation(self, username):
    """Where the invitation of somebody in the family opens."""
    import family

    person_db = self.model.FamilyPerson.get_by('username', username)
    return '/family/invitation/%s/' % family.invitation(person_db)

  def come_in(self, username):
    """Somebody signs in from their invitation."""
    return self.google(username + '@example.com', next_url=self.invitation(username))

  def test_nobody_else_knows_about_the_family(self):
    self.start_family()
    address = '/family/%d/' % self.rena().key.id()
    addresses = (
      '/family/',
      address,
      '/family/123/',
      '/family/@theia.rena/',
      '/family/@nobody/',
      '/family/tour/',
      '/family/@theia.rena/tour/',
    )
    posts = ('/family/', '/family/link/', address, address + 'remove/', '/family/tour/seen/')
    self.sign_out()
    for path in addresses:
      self.assertEqual(self.client.get(path).location, '/signin/?next=/family/', path)
    for path in posts:
      self.assertIn('/signin/', self.client.post(path).location, path)
    # Not even the other admins, anywhere.
    self.alice.founder = True
    self.alice.put()
    for user_db in (self.admin, self.alice):
      self.login(user_db)
      for path in addresses:
        self.assertEqual(self.client.get(path).status_code, 404, path)
      for path in posts:
        self.assertEqual(self.client.post(path).status_code, 404, path)
      pages = [
        '/',
        '/whats-new/',
        '/clubs/',
        '/history/',
        '/birthdays/',
        '/sitemap.xml',
        '/robots.txt',
      ]
      if user_db.admin:
        pages += [
          '/admin/',
          '/admin/user/',
          '/admin/hidden/',
          '/admin/notify/',
          '/api/v1/admin/user/',
        ]
      for path in pages:
        text = self.client.get(path).get_data(as_text=True).lower()
        for secret in ('ρένα', 'rena', '/family/', 'οικογένεια'):
          self.assertNotIn(secret, text, (path, secret))
    self.assertEqual(self.client.get('/theia.rena/').status_code, 404)
    # Taking over the username opens nothing: it goes by the account now.
    import family

    keeper = self.model.User.get_by('username', family.OWNER)
    keeper.username = 'somebody'
    keeper.put()
    self.admin.username = family.OWNER
    self.admin.put()
    self.login(self.admin)
    self.assertEqual(self.client.get('/family/').status_code, 404)
    self.login(keeper)
    self.assertEqual(self.client.get('/family/').status_code, 200)

  def test_the_family_comes_in_with_google_and_joins_no_club(self):
    self.start_family()
    members = self.model.User.query().count()
    self.sign_out()
    self.heard.clear()
    # The first time there is a tour of the house (control/family.py).
    self.assertEqual(self.google('rena@example.com').location, '/family/tour/')
    self.assertEqual(self.model.User.query().count(), members)
    self.run_tasks()
    self.assertEqual(self.heard, [])
    page = self.client.get('/family/').get_data(as_text=True)
    self.assertIn('Θεία Ρένα', page)
    self.assertNotIn('Somebody Else', page)
    # Only the family: no menu, and nothing to change in it.
    self.assertNotIn('class="tabbar"', page)
    self.assertNotIn('<form method="POST"', page)
    self.assertNotIn('rena@example.com', page)
    self.assertEqual(self.client.get('/').location, '/family/')
    address = '/family/%d/' % self.rena().key.id()
    self.assertEqual(self.client.get(address).status_code, 404)
    self.assertEqual(self.client.post(address + 'remove/').status_code, 404)
    for path in ('/profile/', '/birthdays/', '/panta-rhei/', '/admin/'):
      self.assertIn('/signin/', self.client.get(path).location, path)
    # It is their Google account from now on, whatever its email says.
    self.client.get('/signout/')
    self.assertIn('/signin/', self.client.get('/family/').location)
    self.assertEqual(self.google('new@example.com', sub='rena').location, '/family/')
    # A member who signs in on the same phone takes their place.
    self.google('bob@example.com', sub='bob')
    self.assertEqual(self.client.get('/family/').status_code, 404)

  def test_the_wrong_google_account_makes_no_member_out_of_the_family(self):
    self.start_family()
    self.sign_out()
    members = self.model.User.query().count()
    # Not hers, or one with her email that Google didn't check.
    for email, verified in (('other@example.com', True), ('rena@example.com', False)):
      response = self.google(email, sub='x', verified=verified, next_url='/family/')
      self.assertEqual(response.location, '/signin/?next=/family/')
    self.assertEqual(self.model.User.query().count(), members)
    # From anywhere else it is a new member of the club, as always.
    self.google('other@example.com', sub='x')
    self.assertEqual(self.model.User.query().count(), members + 1)
    self.assertEqual(self.client.get('/family/').status_code, 404)

  def test_a_member_of_the_club_is_in_the_family_too(self):
    keeper = self.start_family()
    self.bob.birthday = date(1990, 5, 20)
    self.bob.put()
    data = {'user_id': self.bob.key.id(), 'relation': 'brother'}
    self.assertEqual(self.client.post('/family/link/', data=data).location, '/family/')
    page = self.client.get('/family/').get_data(as_text=True)
    self.assertIn('20 Μαΐου', page)
    self.assertIn('>1990</b>', page)
    # Once is enough.
    self.assertEqual(self.client.post('/family/link/', data=data).status_code, 200)
    self.assertEqual(self.model.FamilyPerson.query().count(), 3)
    before = self.bob.key.get()
    self.login(self.bob)
    self.assertEqual(self.client.get('/family/').status_code, 200)
    self.assertIn('href="/family/"', self.client.get('/').get_data(as_text=True))
    self.assertEqual(self.bob.key.get().clubs, before.clubs)
    # One whose email is known keeps their account and is linked as they sign in, on
    # their way to the clubs.
    self.login(keeper)
    caz = {'nickname': 'Caz', 'relation': 'sister'}
    self.client.post('/family/', data=caz)
    address = '/family/%d/' % self.model.FamilyPerson.get_by('username', 'caz').key.id()
    self.client.post(address, data={**caz, 'email': 'carol@example.com'})
    self.sign_out()
    self.assertNotIn('/family/', self.google('carol@example.com', sub='carol').location)
    self.assertEqual(self.client.get('/family/').status_code, 200)

  def test_the_picture_of_the_family(self):
    from unittest import mock

    import og_cards

    keeper = self.start_family()
    rena = self.rena()
    rena.google_photo = 'https://lh3.googleusercontent.com/a/rena=s96-c'
    rena.put()
    face = self.jpeg((192, 192))
    self.fetch.return_value = face
    draw = mock.patch.object(
      og_cards, 'family_card', autospec=True, side_effect=og_cards.family_card
    )
    with draw as card:
      for _ in range(2):  # drawn and fetched once
        response = self.client.get('/family/link.jpg')
        self.assertEqual(response.mimetype, 'image/jpeg')
        self.assertEqual(response.headers['Cache-Control'], 'private, no-store')
    self.assertEqual(card.call_count, 1)
    self.assertEqual(self.fetch.call_count, 2)  # theirs and the keeper's
    floors = card.call_args.args[2]
    self.assertEqual(
      floors, [('flaps', [(face, 'Θεία Ρένα')]), ('radio', [(face, keeper.nickname)])]
    )
    page = self.client.get('/family/').get_data(as_text=True)
    self.assertIn('og:image" content="http://localhost/family/link.jpg"', page)
    # What a chat gets says nothing, and neither does its address.
    self.sign_out()
    self.assertEqual(self.client.get('/family/link.jpg').location, '/signin/?next=/family/')
    page = self.client.get('/family/', follow_redirects=True).get_data(as_text=True)
    self.assertIn('og:image" content="http://localhost/og/page/default.png', page)
    self.assertNotIn('/family/link.jpg', page)
    self.login(self.admin)
    self.assertEqual(self.client.get('/family/link.jpg').status_code, 404)

  def test_the_keeper_changes_and_takes_out(self):
    keeper = self.start_family()
    # One nickname for each, and one email.
    for nickname in ('ΘΕΙΑ ΡΕΝΑ', '!!'):
      response = self.client.post('/family/', data={'nickname': nickname, 'relation': 'aunt'})
      self.assertEqual(response.status_code, 200, nickname)
    self.assertEqual(self.model.FamilyPerson.query().count(), 2)
    mam = {'nickname': 'Mam', 'relation': 'mother'}
    self.client.post('/family/', data=mam)
    address = '/family/%d/' % self.model.FamilyPerson.get_by('username', 'mam').key.id()
    response = self.client.post(address, data={**mam, 'email': 'rena@example.com'})
    self.assertIn('Υπάρχει ήδη στην οικογένεια.', response.get_data(as_text=True))
    address = '/family/%d/' % self.rena().key.id()
    self.assertIn('Θεία Ρένα', self.client.get(address).get_data(as_text=True))
    self.sign_out()
    self.google('rena@example.com')
    guest = self.app.test_client()
    with self.client.session_transaction() as session:
      kept = dict(session)
    with guest.session_transaction() as session:
      session.update(kept)
    self.assertEqual(guest.get('/family/').status_code, 200)
    self.sign_out()
    self.login(keeper)
    self.client.post(address + 'remove/')
    self.assertIn('/signin/', guest.get('/family/').location)
    self.assertEqual(guest.get('/').status_code, 200)
    self.client.post(address + 'undo/')
    self.assertEqual(guest.get('/family/').status_code, 200)
    # Another email is another account: the old one is no longer theirs.
    data = {'nickname': 'Rena', 'relation': 'aunt', 'email': 'rena2@example.com'}
    self.assertEqual(self.client.post(address, data=data).location, '/family/')
    person_db = self.model.FamilyPerson.get_by('username', 'rena')
    self.assertEqual((person_db.auth_id, person_db.came), ('', None))
    self.assertIn('/signin/', guest.get('/family/').location)

  def test_everyone_sees_the_family_from_their_own_side(self):
    self.start_family()
    add = lambda **data: self.client.post('/family/', data=data)
    add(nickname='Mam', relation='mother')
    add(nickname='Sis', relation='sister')
    sis = self.model.FamilyPerson.get_by('username', 'sis').key.id()
    add(nickname='Kid', relation='niece', nibling_of=sis)
    self.assertEqual(self.model.FamilyPerson.get_by('username', 'kid').parent, sis)
    # A parent is only for a child, and only somebody who can be one.
    add(nickname='Bro', relation='brother', nibling_of=sis)
    self.assertIsNone(self.model.FamilyPerson.get_by('username', 'bro').parent)
    self.assertEqual(
      add(nickname='Kid2', relation='niece', nibling_of=self.rena().key.id()).status_code, 200
    )
    page = lambda: self.client.get('/family/').get_data(as_text=True)
    add(nickname='Bro2', relation='brother')
    add(nickname='Hus', relation='sister-husband')
    # Nobody asks whose he is while there is only one sister, however many the
    # brothers. Adding another leaves no doubt, and from then on it asks.
    self.assertNotIn('is-sister-husband', page())
    self.assertIn('is-brother-wife', page())
    add(nickname='Sis2', relation='sister')
    people = {db.username: db for db in self.model.FamilyPerson.query()}
    self.assertEqual(people['hus'].spouse, sis)
    self.assertIn('is-sister-husband', page())
    # The edit page has what is known, and a couple is there once.
    kid_page = self.client.get('/family/%d/' % people['kid'].key.id()).get_data(as_text=True)
    self.assertIn('<option selected value="%d">Sis</option>' % sis, kid_page)
    self.assertNotIn('>Hus</option>', kid_page)
    sis2 = people['sis2'].key.id()
    self.client.post(
      '/family/%d/' % people['hus'].key.id(),
      data={'nickname': 'Hus', 'relation': 'sister-husband', 'sister_husband_of': sis2},
    )
    self.assertEqual(self.model.FamilyPerson.get_by('username', 'hus').spouse, sis2)
    # Of his side only his parents.
    add(nickname='Hma', relation='sister-mother-in-law')
    page = self.client.get('/family/').get_data(as_text=True)
    self.assertIn('Ανιψιά</span>', page)
    self.assertIn('Πεθερά αδερφής</span>', page)
    self.sign_out()
    self.come_in('mam')
    page = self.client.get('/family/').get_data(as_text=True)
    for text in ('Εσύ', 'Γιος', 'Κόρη', 'Εγγονή', 'Συμπεθέρα', 'Lipis: Θεία'):
      self.assertIn('>%s</span>' % text, page)

  def test_everyone_is_at_the_year_they_were_born(self):
    import slam_store

    self.start_family()
    today = slam_store.today()
    for nickname, relation, birthday in (
      ('Bro', 'brother', date(1990, 5, 5)),
      ('Baby', 'niece', today - timedelta(days=40)),
      ('Kid', 'nephew', today.replace(year=today.year - 7, day=1)),
      ('Sis', 'sister', date(1984, 5, 5)),
      ('Mam', 'mother', date(1955, 5, 5)),
      ('Pap', 'father', date(1950, 5, 5)),
    ):
      data = {'nickname': nickname, 'relation': relation, 'birthday': birthday.isoformat()}
      self.assertEqual(self.client.post('/family/', data=data).location, '/family/')
    page = self.client.get('/family/').get_data(as_text=True)
    house = page[page.index('data-lift="%d"' % today.year) : page.index('id="ahead"')]
    # On every floor the eldest first, and last whoever nobody knows the birthday of.
    names = re.findall(r'data-name="([^"]+)"', house)
    self.assertEqual(names, ['pap', 'mam', 'theia.rena', 'sis', 'bro', 'lipis', 'kid', 'baby'])
    years = [int(year) for year in re.findall(r'class="family-born">(\d+)<', house)]
    self.assertEqual(len(years), 6)
    self.assertEqual(years, sorted(years))
    # A look for each generation, and one for each age of the small ones.
    looks = re.findall(r'data-look="(\w+)"', house)
    self.assertEqual(looks, ['flaps', 'radio', 'phone', 'rocket', 'moon'])
    self.assertEqual(house.count('class="family-road"'), 2)
    # The small ones are on top of the page too, over the whole house.
    top = re.findall(r'class="family-kid" data-look="(\w+)" href="([^"]+)"', page)
    self.assertEqual(top, [('rocket', '/family/@kid/'), ('moon', '/family/@baby/')])
    self.assertLess(page.index('class="family-kids"'), page.index('data-lift='))
    self.assertEqual(house.count('role="timer"') + house.count('is-now'), 4)
    self.assertNotIn('href="/family/@theia.rena/"', page)
    self.assertIn('href="/family/@baby/"', page[page.index('id="ahead"') :])
    # An invitation to send to everyone, the small ones too. The keeper is in.
    self.assertEqual(house.count('class="family-send"'), 7)

  def test_a_life_in_the_family(self):
    keeper = self.start_family()
    life = lambda name: self.client.get('/family/@%s/' % name)
    # Without a birthday there is nothing to count.
    self.assertEqual(life('theia.rena').status_code, 404)
    self.assertEqual(life('nobody').status_code, 404)
    address = '/family/%d/' % self.rena().key.id()
    data = {
      'nickname': 'Θεία Ρένα',
      'relation': 'aunt',
      'email': 'rena@example.com',
      'birthday': '1960-03-02',
    }
    self.client.post(address, data=data)
    page = life('theia.rena').get_data(as_text=True)
    self.assertIn('data-look="flaps"', page)
    start = datetime(1960, 3, 2, 10) - datetime(1970, 1, 1)
    self.assertIn('data-flow="%d"' % (start.total_seconds() * 1000), page)
    self.assertEqual(page.count('data-flow-unit'), 7)
    self.assertIn('Μετράμε από το μεσημέρι.', page)
    self.assertIn(address + '#birth_time', page)
    # The keeper can write the hour, and take it back.
    self.client.post(address, data={**data, 'birth_time': '07:45'})
    self.assertEqual(self.rena().birth_time, time(7, 45))
    self.assertIn('Μετράμε από τις 07:45.', life('theia.rena').get_data(as_text=True))
    self.assertIn('value="07:45"', self.client.get(address).get_data(as_text=True))
    self.client.post(address, data={**data, 'birth_time': ''})
    self.assertIsNone(self.rena().birth_time)
    # That of a member is on their Panta Rhei, and only for those who can go there.
    self.bob.birthday, self.bob.birth_time = date(1990, 5, 20), time(14, 35)
    self.bob.put()
    self.client.post('/family/link/', data={'user_id': self.bob.key.id(), 'relation': 'brother'})
    self.assertIn('Μετράμε από τις 14:35.', life('bob').get_data(as_text=True))
    self.sign_out()
    self.google('rena@example.com')
    page = life('bob').get_data(as_text=True)
    self.assertIn('Μετράμε από το μεσημέρι.', page)
    self.assertIn('data-look="radio"', page)
    page = life('theia.rena')
    self.assertIn('no-store', page.headers['Cache-Control'])
    self.assertNotIn('family-edit', page.get_data(as_text=True))
    self.assertNotIn('#birth_time', page.get_data(as_text=True))
    self.sign_out()
    self.login(self.bob)
    self.assertIn('Μετράμε από τις 14:35.', life('bob').get_data(as_text=True))
    self.sign_out()
    self.login(keeper)
    self.client.post(address + 'remove/')
    self.assertEqual(life('theia.rena').status_code, 404)

  def test_the_small_ones_call_their_uncles(self):
    import slam_store

    keeper = self.start_family()
    today = slam_store.today()
    add = lambda **data: self.client.post('/family/', data=data)
    page = lambda path='/family/': self.client.get(path).get_data(as_text=True)
    person = lambda username: self.model.FamilyPerson.get_by('username', username)
    calls = lambda text: re.findall(r'href="https://wa\.me/call/(\d+)" data-chat="([^"]+)"', text)
    add(nickname='Sis', relation='sister', birthday='1984-05-05')
    kid = {
      'nickname': 'Kid',
      'relation': 'niece',
      'nibling_of': person('sis').key.id(),
      'birthday': today.replace(year=today.year - 5, day=1).isoformat(),
    }
    add(**kid)
    add(nickname='Bro', relation='brother')
    self.client.post('/family/link/', data={'user_id': self.bob.key.id(), 'relation': 'brother'})
    # Nobody has a number yet. Only the keeper sees it, and where each is written.
    life = page('/family/@kid/')
    self.assertEqual(calls(life), [])
    address = '/family/%d/' % person('bro').key.id()
    member = '/admin/user/%d/update/' % self.bob.key.id()
    self.assertEqual(life.count('is-missing'), 3)
    for to in ('/profile/', member, address):
      self.assertIn('href="%s#phone"' % to, life)
    for to in ('/profile/', member, address):
      self.assertIn('id="phone"', page(to), to)
    # That of a member is the one of the club, that of the rest is written here.
    self.bob.phone, keeper.phone = '+306900000001', '+306900000002'
    self.bob.put()
    keeper.put()
    bro = {'nickname': 'Bro', 'relation': 'brother'}
    wrong = self.client.post(address, data={**bro, 'phone': '12'})
    self.assertIn('Αυτό δεν μοιάζει με τηλέφωνο.', wrong.get_data(as_text=True))
    self.client.post(address, data={**bro, 'phone': '690 000 0003'})
    self.assertEqual(person('bro').phone, '+306900000003')
    both = {(number, 'https://wa.me/' + number) for number in ('306900000001', '306900000003')}
    self.assertEqual(set(calls(page('/family/@kid/'))), both)  # and nobody calls themselves
    self.assertEqual(set(calls(page())), both)
    self.assertNotIn('is-missing', page())
    # Nobody has a button for the rest, so nobody asks for their number.
    self.assertNotIn('id="phone"', page('/family/%d/' % person('sis').key.id()))
    self.assertNotIn('family-uncles', page('/family/@sis/'))

    # The kid has them on top of the page, and the aunt has no number to see.
    self.sign_out()
    self.come_in('kid')
    text = page()
    mine = text[text.index('class="family-mine"') : text.index('class="family-kids"')]
    numbers = {'30690000000%d' % n for n in (1, 2, 3)}
    self.assertEqual({number for number, _chat in calls(mine)}, numbers)
    self.assertEqual({number for number, _chat in calls(page('/family/@kid/'))}, numbers)
    self.assertNotIn('is-missing', text)

    # Without a number there is no button.
    self.sign_out()
    self.login(keeper)
    self.client.post(address, data={**bro, 'phone': ''})
    self.assertEqual(person('bro').phone, '')
    for user_db in (self.bob, keeper):
      user_db.phone = ''
      user_db.put()
    self.sign_out()
    self.google('kid@example.com')
    for path in ('/family/', '/family/@kid/'):
      for gone in ('family-mine', 'family-uncles', 'wa.me'):
        self.assertNotIn(gone, page(path), path)

  def test_until_they_are_16_the_keeper_does_everything(self):
    import slam_store

    keeper = self.start_family()
    today = slam_store.today()
    self.bob.clubs = ['tennis']
    self.bob.put()
    self.client.post('/family/link/', data={'user_id': self.bob.key.id(), 'relation': 'nephew'})
    page = lambda path='/': self.client.get(path).get_data(as_text=True)
    phone = lambda: self.client.post('/profile/phone/', data={'phone': '6900000001'})
    tomorrow = today + timedelta(days=1)

    def born(day):
      self.bob.birthday = day
      self.bob.put()

    self.login(self.bob)
    # Not 16 yet, or one of the small ones nobody has written a birthday for.
    tomorrow = date(tomorrow.year - 16, tomorrow.month, tomorrow.day)
    for birthday in (None, date(today.year - 5, 1, 1), tomorrow):
      born(birthday)
      self.assertIn('data-looked-after', page())
      # What is there to change something leads to the family, and says who does it.
      for path in ('/profile/', '/submit/', '/poker/new/'):
        self.assertEqual(self.client.get(path).location, '/family/', path)
      self.assertIn('Αυτό το κάνει για σένα ο %s.' % keeper.nickname, page('/family/'))
      self.assertEqual(phone().status_code, 403)
      self.assertEqual(self.client.post('/profile/auto/', data={'name': 'clubs'}).status_code, 403)
      self.assertEqual(self.client.post('/submit/').status_code, 403)
      self.assertEqual(self.bob.key.get().phone, '')
      # They can look around, and what they have seen is written down.
      self.assertEqual(self.client.get('/clubs/').status_code, 200)
      self.assertEqual(self.client.post('/tour/seen/').status_code, 200)
    # Of the grown-ups nobody has to know.
    self.login(keeper)
    person_id = self.model.FamilyPerson.get_by('user_key', self.bob.key).key.id()
    self.client.post('/family/%d/' % person_id, data={'relation': 'brother'})
    self.login(self.bob)
    for birthday in (None, date(today.year - 16, today.month, today.day)):
      born(birthday)
      self.assertNotIn('data-looked-after', page())
      self.assertEqual(self.client.get('/profile/').status_code, 200)
      self.assertEqual(phone().status_code, 302)
    self.assertEqual(self.bob.key.get().phone, '+306900000001')
    # Whoever is only in the family has nothing to change at any age.
    self.sign_out()
    self.google('rena@example.com')
    self.assertNotIn('method="POST"', page('/family/'))
    self.assertEqual(self.client.post('/family/', data={'nickname': 'X'}).status_code, 404)
    self.assertEqual(self.client.get('/profile/').status_code, 302)

  def test_the_first_day_of_school_in_the_family(self):
    import family_clock
    import slam_store

    self.start_family()
    today = slam_store.today()
    # One starts the next time the schools open, the other three years after it.
    year = family_clock.next_bell(today).year
    for nickname, born in (('Soon', year - 6), ('Later', year - 9)):
      data = {'nickname': nickname, 'relation': 'niece', 'birthday': '%d-03-05' % born}
      self.client.post('/family/', data=data)
    page = lambda path: self.client.get(path).get_data(as_text=True)
    title = {'soon': 'Πρώτη μέρα στο σχολείο', 'later': 'Πρώτη μέρα στο γυμνάσιο'}
    for name in ('soon', 'later'):
      self.assertIn(title[name], page('/family/@%s/' % name))
    house = page('/family/')
    self.assertIn(title['soon'], house)
    self.assertNotIn(title['later'], house)

  def test_an_invitation_lets_in_whoever_comes_first(self):
    keeper = self.start_family()
    mam = {'nickname': 'Μαρίκα', 'relation': 'mother'}
    self.client.post('/family/', data=mam)
    person = lambda: self.model.FamilyPerson.get_by('username', 'marika')
    page = lambda path: self.client.get(path).get_data(as_text=True)
    path, members = self.invitation('marika'), self.model.User.query().count()
    # Her card leads the keeper to her letter, and that is where it goes from.
    desk = '/family/%d/letter/' % person().key.id()
    self.assertIn('class="family-send" href="%s"' % desk, page('/family/'))
    self.assertIn('href="%s"' % desk, page('/family/%d/' % person().key.id()))
    self.assertIn(path, page(desk))
    # An envelope with her name. Before the sign-in there is nothing about the rest.
    self.sign_out()
    response = self.client.get(path)
    self.assertIn('no-store', response.headers['Cache-Control'])
    text = response.get_data(as_text=True)
    for told in ('Μαρίκα', keeper.nickname, 'noindex', path + 'card.jpg', 'auth-google'):
      self.assertIn(told, text)
    for secret in ('Ρένα', 'theia.rena', 'wa.me', '@example.com'):
      self.assertNotIn(secret, text)
    card = self.client.get(path + 'card.jpg')
    self.assertEqual((card.status_code, card.mimetype), (200, 'image/jpeg'))
    self.assertEqual((person().auth_id, person().came), ('', None))
    wrong = '/family/invitation/0123456789abcdef0123/'
    self.assertEqual(self.client.get(wrong).location, '/family/')
    self.assertEqual(self.client.get(wrong + 'card.jpg').status_code, 404)

    # Whoever comes in with it first is her from now on, and no member of the club.
    self.assertEqual(self.come_in('marika').location, '/family/tour/')
    self.assertEqual(person().email, 'marika@example.com')
    self.assertIn('Μαρίκα', page('/family/'))
    self.assertEqual(self.client.get(path).location, '/family/')
    # Nobody after her, and it still finds her on another phone.
    self.sign_out()
    response = self.google('other@example.com', next_url=path)
    self.assertEqual(response.location, '/signin/?next=/family/')
    self.assertIn('Αυτή η πρόσκληση άνοιξε ήδη', page(response.location))
    self.google('marika@example.com', next_url=path)
    self.assertIn('Μαρίκα', page('/family/'))
    self.assertEqual(self.model.User.query().count(), members)

    # Another account needs another invitation, and the first one opens no more.
    self.sign_out()
    self.login(keeper)
    self.assertNotIn(desk, page('/family/'))
    self.assertEqual(self.client.get(desk).location, '/family/')
    self.client.post('/family/%d/' % person().key.id(), data={**mam, 'email': ''})
    self.assertIn(self.invitation('marika'), page(desk))
    self.assertEqual((person().auth_id, person().came), ('', None))
    self.assertNotEqual(self.invitation('marika'), path)
    self.sign_out()
    self.assertEqual(self.client.get(path).location, '/family/')
    self.assertIn('/signin/', self.google('marika@example.com', next_url=path).location)
    self.assertEqual(self.client.get(self.invitation('marika')).status_code, 200)

  def test_a_parent_opens_the_invitation_of_a_child(self):
    import slam_store

    keeper = self.start_family()
    add = lambda **data: self.client.post('/family/', data=data)
    person = lambda username: self.model.FamilyPerson.get_by('username', username)
    page = lambda path: self.client.get(path).get_data(as_text=True)
    add(nickname='Sis', relation='sister')
    born = slam_store.today() - timedelta(days=4 * 366)
    add(
      nickname='Kid', relation='niece', nibling_of=person('sis').key.id(), birthday=born.isoformat()
    )
    kid, sis = self.invitation('kid'), self.invitation('sis')
    self.sign_out()
    for path, helped in ((kid, True), (sis, False)):
      self.assertEqual('Φώναξε έναν μεγάλο' in page(path), helped)
      self.assertEqual('class="road-toy"' in page(path), helped)
    # On their own phone, with their own account: they are the child now, until they
    # open theirs. Then the one of the child is good again.
    self.assertEqual(self.google('sis@example.com', next_url=kid).location, '/family/tour/')
    self.assertEqual(person('kid').email, 'sis@example.com')
    self.assertIn('auth-google', page(sis))
    self.assertEqual(self.google('sis@example.com', next_url=sis).location, '/family/tour/')
    kid_db = person('kid')
    self.assertEqual((kid_db.auth_id, kid_db.email, kid_db.came), ('', '', None))
    self.assertEqual(person('sis').email, 'sis@example.com')
    self.assertEqual(self.invitation('kid'), kid)
    # From then on they open it together, on any phone.
    self.assertIn('href="/family/@kid/tour/"', page(kid))
    self.assertIn('Γεια σου, Kid!', page('/family/@kid/tour/'))
    self.sign_out()
    self.assertEqual(self.google('sis@example.com', next_url=kid).location, kid)
    self.assertEqual(person('kid').auth_id, '')
    # That of a grown-up is only theirs.
    rena = self.invitation('theia.rena')
    self.assertEqual(self.client.get(rena).location, '/family/')
    self.assertEqual(self.client.get('/family/@theia.rena/tour/').status_code, 404)

    # Whoever is old enough to have an account is nobody else, whatever they open.
    self.sign_out()
    self.login(keeper)
    born = slam_store.today() - timedelta(days=14 * 366)
    add(nickname='Teen', relation='nephew', birthday=born.isoformat())
    self.sign_out()
    self.assertNotIn('Φώναξε έναν μεγάλο', page(self.invitation('teen')))
    self.assertEqual(self.come_in('teen').location, '/family/tour/')
    self.assertEqual(self.client.post('/family/tour/seen/').status_code, 204)
    self.assertIn('auth-google', page(rena))
    self.assertEqual(self.google('teen@example.com', next_url=rena).location, '/family/')
    self.assertEqual(self.rena().auth_id, '')

  def test_a_member_of_the_club_opens_an_invitation(self):
    keeper = self.start_family()
    self.bob.clubs = ['tennis']
    self.bob.put()
    bro = {'nickname': 'Bro', 'relation': 'brother', 'birthday': '1991-05-05'}
    self.client.post('/family/', data=bro)
    self.client.post('/family/link/', data={'user_id': self.carol.key.id(), 'relation': 'sister'})
    person = lambda user_db: self.model.FamilyPerson.get_by('user_key', user_db.key)
    page = lambda path: self.client.get(path).get_data(as_text=True)
    path, members = self.invitation('bro'), self.model.User.query().count()
    # They are linked as they come in, and stay the member they were.
    self.sign_out()
    response = self.google('bob@example.com', sub='bob', next_url=path)
    self.assertTrue(response.location.endswith('/family/tour/'))
    self.assertTrue(person(self.bob).came)
    self.assertEqual(self.model.User.query().count(), members)
    self.assertEqual(self.bob.key.get().clubs, ['tennis'])
    self.assertEqual(self.client.get(path).location, '/family/')
    # Their profile has no birthday, so it is still the one the keeper knows.
    self.assertIn('>1991</b>', page('/family/'))
    # Whoever is in a club knows what else there is on the site.
    self.assertNotIn('data-tour-slide="else"', page('/family/tour/'))
    self.login(self.alice)
    self.assertEqual(self.client.get(path).status_code, 404)
    # One the keeper linked is signed in already: the tour is how they come in.
    self.login(self.carol)
    path = self.invitation(self.carol.username)
    self.assertIn('href="/family/tour/"', page(path))
    self.assertIn('data-tour-seen="/family/tour/seen/"', page('/family/tour/'))
    self.assertIsNone(person(self.carol).came)
    self.assertEqual(self.client.post('/family/tour/seen/').status_code, 204)
    self.assertTrue(person(self.carol).came)
    self.assertEqual(self.client.get(path).location, '/family/')
    self.login(keeper)
    self.assertNotIn('/family/%d/letter/' % person(self.carol).key.id(), page('/family/'))

  def test_the_keeper_writes_a_line_and_sends_each_letter(self):
    import html
    from urllib.parse import parse_qs
    from urllib.parse import urlsplit

    import slam_store

    keeper = self.start_family()
    add = lambda **data: self.client.post('/family/', data=data)
    person = lambda username: self.model.FamilyPerson.get_by('username', username)
    page = lambda path: self.client.get(path).get_data(as_text=True)
    desk = lambda username: '/family/%d/letter/' % person(username).key.id()
    write = lambda username, line, **more: self.client.post(
      desk(username), data={'line': line, **more}
    )
    # In a language that isn't the one they get it in.
    self.client.set_cookie('lang', 'en')
    add(nickname='Sis', relation='sister', email='Sis@example.com')
    sis = person('sis').key.id()
    add(nickname='Hus', relation='sister-husband', email='hus@example.com', birthday='1980-05-05')
    born = slam_store.today() - timedelta(days=5 * 366)
    add(nickname='Kid', relation='niece', nibling_of=sis, birthday=born.isoformat())
    add(nickname='Μαρίκα', relation='mother', birthday='1955-05-05')

    def ways(username):
      """Where the two buttons lead: (who gets the mail, its title, what is in it), and
      the chat."""
      text = html.unescape(page(desk(username)))
      mail, chat = re.findall(r'href="([^"]+)"[^>]* data-letter-send', text)
      mail = urlsplit(mail)
      self.assertEqual(mail.scheme, 'mailto')
      asked = parse_qs(mail.query)
      return (mail.path, asked['subject'][0], asked['body'][0]), chat

    # The mail of the keeper opens with everything in it, and so does the chat.
    link = 'http://localhost' + self.invitation('sis')
    mail, chat = ways('sis')
    text = 'Είναι μόνο για σένα. Πάτα για να την ανοίξεις. ' + link
    self.assertEqual(mail, ('sis@example.com', 'Sis, έχεις πρόσκληση 💌', text))
    self.assertEqual(parse_qs(urlsplit(chat).query)['text'], ['Sis 💌 ' + link])
    # Without an address it asks. For a small one it goes to both the parents.
    self.assertEqual(ways('marika')[0][:2], ('', 'Μαρίκα, έχεις πρόσκληση 💌'))
    mail, _chat = ways('kid')
    self.assertEqual(sorted(mail[0].split(',')), ['hus@example.com', 'sis@example.com'])
    self.assertIn(self.invitation('kid'), mail[2])
    # On a computer Gmail opens, for whoever has it.
    self.assertIn('data-gmail=""', page(desk('sis')))
    keeper.email = 'keeper@gmail.com'
    keeper.put()
    gmail = re.search(r'data-gmail="([^"]+)"', page(desk('sis')))[1]
    self.assertIn('/mail/u/keeper@gmail.com/?', gmail)
    self.assertEqual(parse_qs(urlsplit(html.unescape(gmail)).query)['to'], ['sis@example.com'])

    # The line is in their letter and nowhere else, however it was written.
    self.assertEqual(write('sis', ' Κάτσε\n<b>δίπλα</b>  μου ').status_code, 204)
    self.assertEqual((person('sis').line, person('sis').sent), ('Κάτσε <b>δίπλα</b> μου', None))
    self.assertIn('>Κάτσε &lt;b&gt;δίπλα&lt;/b&gt; μου</textarea>', page(desk('sis')))
    letter = page(self.invitation('sis'))
    written = re.findall(r'<span style="--n: (\d+)">([^<]*)</span>', letter)
    self.assertEqual(written, [('0', 'Κάτσε'), ('1', '&lt;b&gt;δίπλα&lt;/b&gt;'), ('2', 'μου')])
    self.assertNotIn('class="post-line"', page(self.invitation('kid')))
    self.assertNotIn('δίπλα', page('/family/'))
    self.assertEqual(write('sis', 'x' * 141).status_code, 400)
    self.assertEqual(person('sis').line, 'Κάτσε <b>δίπλα</b> μου')

    # Whoever hasn't come in, from the oldest on, and after all of them the small ones.
    order = re.findall(r'href="([^"]+)" title="[^"]+" aria-label', page(desk('sis')))
    order = [url for url in order if url.endswith('/letter/')]
    self.assertEqual(order, [desk(name) for name in ('marika', 'theia.rena', 'hus', 'sis', 'kid')])
    follows = lambda username: re.search(
      r'class="desk-next[^"]*" href="([^"]+)"', page(desk(username))
    )[1]
    # From the last of the grown-ups again to the top, until only the small are left.
    for username, then in (('sis', 'marika'), ('marika', 'theia.rena'), ('theia.rena', 'hus')):
      self.assertNotIn('desk-mark', page(desk(username)))
      self.assertEqual(write(username, 'Έλα!', sent='1').status_code, 204)
      self.assertIn('desk-mark', page(desk(username)))
      self.assertEqual(follows(username), desk(then))
    self.assertEqual(page('/family/').count('class="family-send is-sent"'), 3)
    write('hus', '', sent='1')
    self.assertEqual(follows('hus'), desk('kid'))
    write('kid', '', sent='1')
    self.assertEqual(follows('kid'), '/family/')
    # Writing after it has gone doesn't take the mark away.
    sent = person('sis').sent
    write('sis', 'Κι άλλη')
    self.assertEqual((person('sis').line, person('sis').sent), ('Κι άλλη', sent))

    # Nobody else writes any, or sees who was sent one.
    paths = [desk('sis'), desk('kid')]
    self.login(self.admin)
    for path in paths:
      self.assertEqual(self.client.get(path).status_code, 404)
      self.assertEqual(self.client.post(path, data={'line': 'Boo'}).status_code, 404)
    self.sign_out()
    self.assertIn('/signin/', self.client.get(paths[0]).location)
    self.come_in('sis')
    for path in paths:
      self.assertEqual(self.client.get(path).status_code, 404)
      self.assertEqual(self.client.post(path, data={'line': 'Boo'}).status_code, 404)
    self.assertNotIn('family-send', page('/family/'))
    self.assertEqual(person('sis').line, 'Κι άλλη')

    # Another account gets another letter, not sent to it yet.
    self.sign_out()
    self.login(keeper)
    data = {'nickname': 'Sis', 'relation': 'sister', 'email': 'new@example.com'}
    self.client.post('/family/%d/' % sis, data=data)
    self.assertIsNone(person('sis').sent)
    self.assertEqual(ways('sis')[0][0], 'new@example.com')

  def test_a_letter_goes_out_in_the_language_of_whoever_gets_it(self):
    import html
    from urllib.parse import unquote

    self.start_family()
    self.carol.pick_lang('en')
    self.carol.put()
    self.client.post('/family/link/', data={'user_id': self.carol.key.id(), 'relation': 'sister'})
    person_db = self.model.FamilyPerson.get_by('user_key', self.carol.key)
    page = self.client.get('/family/%d/letter/' % person_db.key.id()).get_data(as_text=True)
    mail = unquote(html.unescape(re.search(r'href="(mailto:[^"]+)"', page)[1]))
    # At the address of her account, that the keeper hasn't written anywhere.
    self.assertIn('mailto:carol@example.com?', mail)
    self.assertIn('you’re invited', mail)
    # The rest of the page is still in that of the keeper.
    self.assertIn('το σπίτι μας είναι έτοιμο', page)

  def test_everyone_in_the_family_gets_their_own_tour(self):
    import family
    import slam_store

    keeper = self.member_of(family.OWNER, 'tennis', admin=True)
    self.login(keeper)
    page = lambda path='/family/tour/': self.client.get(path).get_data(as_text=True)
    slides = lambda path: re.findall(r'data-tour-slide="(\w+)"', page(path))
    self.assertEqual(slides('/family/tour/'), ['hello', 'end'])  # nobody is in it yet
    self.start_family()
    add = lambda **data: self.client.post('/family/', data=data)
    person = lambda username: self.model.FamilyPerson.get_by('username', username)
    add(nickname='Sis', relation='sister', birthday='1984-05-05')
    born = slam_store.today() - timedelta(days=5 * 366)
    sis = person('sis').key.id()
    add(nickname='Kid', relation='niece', nibling_of=sis, birthday=born.isoformat())
    bro = {'nickname': 'Πέτρος', 'relation': 'brother', 'birthday': '1990-05-05'}
    add(**bro)
    # The keeper sees what each of them gets: nothing with nothing in it.
    tour = {
      'theia.rena': ['hello', 'house', 'next', 'toys', 'else', 'end'],
      'petros': ['hello', 'house', 'roles', 'clock', 'next', 'toys', 'else', 'end'],
      'kid': ['hello', 'house', 'roles', 'clock', 'next', 'else', 'end'],
    }
    for username, arts in tour.items():
      self.assertEqual(slides('/family/@%s/tour/' % username), arts, username)
    self.assertEqual(slides('/family/@nobody/tour/'), [])
    # With a number the kid can call him: both hear about it, and he needs no toys.
    address = '/family/%d/' % person('petros').key.id()
    self.client.post(address, data={**bro, 'phone': '6900000003'})
    self.assertEqual(
      slides('/family/@petros/tour/'), [art.replace('toys', 'called') for art in tour['petros']]
    )
    self.assertIn('called', slides('/family/@kid/tour/'))
    # Each is called by their name, and nothing is marked as seen by the keeper.
    text = page('/family/@petros/tour/')
    self.assertIn('Καλώς ήρθες σπίτι, Πέτρο<', text)
    self.assertNotIn('data-tour-seen', text)
    self.assertIn('Γεια σου, Kid!', page('/family/@kid/tour/'))
    self.assertIsNone(person('petros').came)

    self.sign_out()
    self.come_in('petros')
    text = page()
    self.assertIn('data-tour-seen="/family/tour/seen/"', text)
    self.assertNotIn('6900000003', text)
    self.assertNotIn('method="POST"', text)
    self.assertIn('no-store', self.client.get('/family/tour/').headers['Cache-Control'])
    # It is always there to see again, and nobody who isn't in it hears about it.
    self.assertIn('href="/family/tour/"', page('/family/'))
    self.login(self.bob)
    self.assertNotIn('/family/', page('/tour/'))

  def test_the_family_photos_are_one_stream_by_year(self):
    keeper = self.start_family()
    model = self.model

    google = GooglePhotos(self)
    # An old print, scanned just now.
    google.created = datetime.now().isoformat() + 'Z'
    names = ('IMG-20190713-WA0004.jpg', '20240501_120000.jpg', 'scan.jpg')
    for again in (False, True):  # the second time they are here already
      google.pick('family', {name: self.jpeg() for name in names})
      self.assertEqual(model.FamilyPhoto.query().count(), 3, again)
    page = self.client.get('/family/').get_data(as_text=True)
    places = [page.index('<h3>%s</h3>' % year) for year in (2024, 2019, 'Ποια χρονιά;')]
    places.append(page.index('value="family"'))  # and then the button for more
    self.assertEqual(places, sorted(places))
    self.assertIn('13 Ιουλίου 2019', page)
    # The keeper writes the year of the old print; what can't be is left alone.
    scan = next(db for db in model.FamilyPhoto.query() if not db.taken)
    other = model.FamilyPhoto.query(model.FamilyPhoto.taken > datetime(2020, 1, 1)).get()
    field = 'year-%d'
    self.client.post(
      '/family/photos/years/',
      data={field % scan.key.id(): '1984', field % other.key.id(): '3024'},
    )
    self.assertEqual(scan.key.get().taken, datetime(1984, 1, 1))
    self.assertEqual(other.key.get().taken.year, 2024)
    page = self.client.get('/family/').get_data(as_text=True)
    self.assertIn('data-summit-photo="1984"', page)
    self.assertNotIn('Ποια χρονιά;', page)

    # The family looks and changes nothing.
    base = '/family/photos/%d/' % scan.key.id()
    posts = ('/family/photos/years/', base + 'delete/')
    self.sign_out()
    self.google('rena@example.com')
    page = self.client.get('/family/').get_data(as_text=True)
    self.assertIn(base + 'full.jpg', page)
    self.assertNotIn('value="family"', page)
    self.assertNotIn('data-viewer="delete"', page)
    for size in ('full', 'thumb'):
      response = self.client.get(base + size + '.jpg')
      self.assertEqual(response.status_code, 200)
      self.assertIn('private', response.headers['Cache-Control'])
    for path in posts:
      self.assertEqual(self.client.post(path).status_code, 404, path)
    # Nobody else gets to a photo, whatever they know.
    for user_db in (None, self.admin, self.bob):
      self.sign_out()
      if user_db:
        self.login(user_db)
      self.assertEqual(self.client.get(base + 'full.jpg').status_code, 404)
      for path in posts:
        self.assertIn(self.client.post(path).status_code, (302, 404), path)
    self.assertEqual(model.FamilyPhoto.query().count(), 3)

    self.sign_out()
    self.login(keeper)
    self.assertEqual(self.client.post(base + 'delete/').status_code, 204)
    self.assertEqual(self.client.get(base + 'full.jpg').status_code, 404)
    self.assertEqual(model.FamilyPhoto.query().count(), 2)
    self.assertEqual(model.FamilyImage.query().count(), 4)

  def test_whoever_the_keeper_lets_adds_family_photos_too(self):
    import slam_store

    keeper, model = self.start_family(), self.model
    google, photos = GooglePhotos(self), model.FamilyPhoto
    google.pick('family', {'20190713_120000.jpg': self.jpeg()})
    hers = '/family/%d/' % self.rena().key.id()
    page = lambda path='/family/': self.client.get(path).get_data(as_text=True)

    def let(on=True, **data):
      self.sign_out()
      self.login(keeper)
      data = {'nickname': 'Θεία Ρένα', 'relation': 'aunt', 'email': 'rena@example.com', **data}
      self.client.post(hers, data={**data, **({'adds_photos': 'y'} if on else {})})
      self.sign_out()
      self.google('rena@example.com')

    # Nobody is asked while they are being added.
    self.assertNotIn('name="adds_photos"', page())
    self.assertIn('name="adds_photos"', page(hers))
    let()
    self.assertIn('value="family"', page())
    # An old print of hers, and one more with its day.
    google.created = datetime.now().isoformat() + 'Z'
    google.pick('family', {'scan.jpg': self.jpeg(), '20240501_120000.jpg': self.jpeg()})
    old = photos.query(photos.google_id == '20190713_120000.jpg').get()
    scan = photos.query(photos.google_id == 'scan.jpg').get()
    self.assertEqual((photos.query().count(), old.by, scan.by), (3, None, self.rena().key.id()))
    # She says the year of hers and takes them out, and leaves the rest alone.
    field, base = 'year-%d', '/family/photos/%d/'
    self.assertEqual(page().count('name="year-'), 2)
    self.assertNotIn('name="%s"' % field % old.key.id(), page())
    self.assertEqual(page().count('is-others'), 1)
    years = {field % scan.key.id(): '1984', field % old.key.id(): '1999'}
    self.client.post('/family/photos/years/', data=years)
    self.assertEqual((scan.key.get().taken.year, old.key.get().taken.year), (1984, 2019))
    delete = lambda db: self.client.post(base % db.key.id() + 'delete/').status_code
    self.assertEqual((delete(old), delete(scan)), (404, 204))
    # That is all she may.
    for path, where in ((hers, ''), ('/family/', ''), ('/google-photos/', 'gus')):
      self.assertEqual(self.client.post(path, data={'where': where}).status_code, 404, path)

    # The keeper takes it back, or she turns out to be too young.
    for more in ({'on': False}, {'birthday': '%d-01-01' % (slam_store.today().year - 9)}):
      let(**more)
      self.assertNotIn('value="family"', page())
      self.assertNotIn('name="year-', page())
      self.assertIn(google.ask('family').status_code, (403, 404))
      self.assertIn(google.add('family', 0).status_code, (403, 404))
      self.assertIn(
        delete(photos.query(photos.google_id == '20240501_120000.jpg').get()), (403, 404)
      )
    self.login(keeper)
    self.assertNotIn('name="adds_photos"', page(hers))
    self.assertEqual(page().count('name="year-'), 2)

    # A member of the club has the same switch, next to what they are.
    self.client.post('/family/link/', data={'user_id': self.bob.key.id(), 'relation': 'cousin-m'})
    his = '/family/%d/' % model.FamilyPerson.get_by('user_key', self.bob.key).key.id()
    self.client.post(his, data={'relation': 'cousin-m', 'adds_photos': 'y'})
    self.login(self.bob)
    google.pick('family', {'20210501_120000.jpg': self.jpeg()})
    self.assertEqual(photos.query().count(), 3)

  def test_a_family_photo_that_two_of_them_have_comes_in_once(self):
    import io
    from PIL import Image

    self.start_family()
    google, photos = GooglePhotos(self), self.model.FamilyPhoto

    def drawn(name, width=2400, **more):
      """Rings around somewhere else for every name, as from another phone."""
      image = Image.radial_gradient('L')
      spot = sum(map(ord, name)) % 5 * 40
      image = image.crop((spot, spot // 2, spot + 96, spot // 2 + 64)).resize(
        (width, width * 2 // 3)
      )
      out = io.BytesIO()
      image.convert('RGB').save(out, 'JPEG', **more)
      return out.getvalue()

    google.pick(
      'family', {'20190713_120000.jpg': drawn('cake'), '20190713_120001.jpg': drawn('cake')}
    )
    self.assertEqual(photos.query().count(), 2)  # two in a row are two photos
    # WhatsApp makes it smaller and forgets the hour. Its own is of the same day too.
    small = {'width': 1600, 'quality': 60}
    google.pick(
      'family',
      {
        'IMG-20190713-WA0001.jpg': drawn('cake', **small),
        'IMG-20190713-WA0002.jpg': drawn('dance', **small),
        'IMG-20200713-WA0001.jpg': drawn('cake', **small),
      },
    )
    self.assertEqual(
      sorted(db.google_id for db in photos.query())[2:],
      ['IMG-20190713-WA0002.jpg', 'IMG-20200713-WA0001.jpg'],
    )
    # Those that came in before their look was kept are known too.
    for photo_db in photos.query():
      photo_db.look = None
      photo_db.put()
    google.pick('family', {'IMG-20190713-WA0003.jpg': drawn('cake', **small)})
    self.assertEqual(photos.query().count(), 4)


def slam_store_ids(slam_db):
  """Ids of the matches that count for a Slam."""
  return set(match_id for match_ids in (slam_db.links or {}).values() for match_id in match_ids)


def io_bytes(data):
  import io

  return io.BytesIO(data)


if __name__ == '__main__':
  unittest.main()
