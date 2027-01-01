import datetime
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import member_views  # noqa: E402


class U:
  def __init__(self, nickname, **kw):
    self.nickname = self.key = nickname
    self.name = nickname
    self.email = kw.get('email', nickname + '@x.com')
    self.active = kw.get('active', True)
    self.admin = kw.get('admin', False)
    self.founder = kw.get('founder', False)
    self.in_lobby = kw.get('in_lobby', False)
    self.outsider = kw.get('outsider', False)
    self.auth_ids = kw.get('auth_ids', ['google_1'])
    self.lost_sign_in = kw.get('lost_sign_in', False)
    self.birthday = kw.get('birthday', datetime.date(1990, 5, 20))
    self.phone = kw.get('phone', '6900000000')
    self.is_player = kw.get('player', False)
    self.elo = kw.get('elo', 0)
    self.rank = kw.get('rank', 1000)
    self.created = kw.get('created', datetime.datetime(2025, 1, 1))
    self.signed_up = kw.get('signed_up', self.created)
    self.modified = kw.get('modified', datetime.datetime(2025, 1, 1))


class MemberViewsTest(unittest.TestCase):
  def setUp(self):
    self.users = [
      U('Bob', player=True, elo=1500, founder=True, modified=datetime.datetime(2026, 1, 3)),
      U('alice', player=True, elo=1600, admin=True, modified=datetime.datetime(2026, 1, 1)),
      U('Carol', modified=datetime.datetime(2026, 1, 2)),
      U('Dan', email=''),
    ]

  def counts(self, chips):
    return dict((c['key'], c['count']) for c in chips)

  def test_chips_hide_empty_rare_views(self):
    main, attention = member_views.chips(self.users)
    self.assertEqual(self.counts(main), {'all': 4, 'tennis': 2, 'founders': 1, 'admins': 1})
    self.assertEqual(self.counts(attention), {})

  def test_missing_birthday_and_phone_views(self):
    users = self.users + [
      U('Eve', birthday=None),
      U('Fay', phone=''),
      U('Gus', phone='', active=False),
    ]
    main, attention = member_views.chips(users)
    self.assertEqual(self.counts(attention)['no-birthday'], 1)
    self.assertEqual(self.counts(attention)['no-phone'], 1)  # Gus is inactive
    self.assertEqual([u.nickname for u in member_views.apply(users, 'no-phone', 'name')], ['Fay'])

  def test_the_lobby_shows_once_somebody_is_in_it(self):
    users = [*self.users, U('Eve', in_lobby=True), U('Gus', in_lobby=True, active=False)]
    self.assertEqual(self.counts(member_views.chips(users)[0])['lobby'], 1)
    self.assertEqual([u.nickname for u in member_views.apply(users, 'lobby', 'name')], ['Eve'])

  def test_whoever_sits_in_a_box_is_under_the_academy(self):
    users = [*self.users, U('Kenji', outsider=True)]

    def view(staff):
      chip = member_views.chips(users, staff)[0][-1]
      listed = member_views.apply(users, 'teams', 'smart', staff)
      label = member_views.labels('teams', staff)
      self.assertEqual((chip['key'], chip['count']), ('teams', len(listed)))
      return chip['label'], [(u.nickname, label(u)) for u in listed]

    # While it is closed nobody from here is in there.
    self.assertEqual(view(None), ('Teams', [('Kenji', 'Teams')]))
    self.assertEqual(view(set()), ('Academy', [('Kenji', 'Academy')]))
    both = [('Carol', 'Academy'), ('Kenji', 'Academy')]
    self.assertEqual(view({'Carol', 'Kenji'}), ('Academy', both))
    # The rest of the views are as they were.
    self.assertEqual(self.counts(member_views.chips(users, {'Carol'})[0])['all'], 4)
    self.assertEqual(member_views.labels('all', {'Carol'})(users[2]), 'Members')

  def test_never_signed_in_view(self):
    users = self.users + [U('Eve', auth_ids=[]), U('Gus', auth_ids=[], active=False)]
    self.assertEqual(self.counts(member_views.chips(users)[1]), {'waiting': 1, 'inactive': 1})
    self.assertEqual([u.nickname for u in member_views.apply(users, 'waiting', 'name')], ['Eve'])

  def test_founders_and_admins_stay_even_when_empty(self):
    main, attention = member_views.chips([U('Solo')])
    self.assertEqual([c['key'] for c in main], ['all', 'tennis', 'founders', 'admins'])
    self.assertEqual(attention, [])

  def test_pick_view_reads_old_links(self):
    self.assertEqual(member_views.pick_view({'view': 'founders'}), 'founders')
    self.assertEqual(member_views.pick_view({'clubs': 'tennis', 'limit': '-1'}), 'tennis')
    self.assertEqual(member_views.pick_view({'active': 'False'}), 'inactive')
    self.assertEqual(member_views.pick_view({'view': 'nope'}), 'all')

  def test_sorts(self):
    names = lambda us: [u.nickname for u in us]
    self.assertEqual(
      names(member_views.apply(self.users, 'all', 'name')), ['alice', 'Bob', 'Carol', 'Dan']
    )
    self.assertEqual(
      names(member_views.apply(self.users, 'all', '-modified')), ['Bob', 'Carol', 'alice', 'Dan']
    )
    # Elo: players first by rating, then everyone else by name.
    self.assertEqual(
      names(member_views.apply(self.users, 'all', '-elo')), ['alice', 'Bob', 'Carol', 'Dan']
    )
    self.assertEqual(names(member_views.apply(self.users, 'tennis', 'bogus')), ['Bob', 'alice'])

  def test_smart_is_the_default_and_groups(self):
    names = lambda us: [u.nickname for u in us]
    users = [
      U('Zed', player=True, elo=1400, rank=3),
      U('Eve', in_lobby=True),
      U('Bob', player=True, founder=True, elo=1500, rank=2),
      U('Old', player=True, active=False, elo=1700, rank=1000),
      U('amy'),
      U('alice', player=True, admin=True, elo=1600, rank=1, modified=datetime.datetime(2026, 6, 1)),
      U('Abe', founder=True),
      U('Kim', player=True, elo=1300, rank=4),
    ]
    self.assertEqual(member_views.pick_sort(None), 'smart')
    ordered = member_views.apply(users, 'all', None)
    # Founders (players by rank first), ranked players, members, the lobby, inactive.
    self.assertEqual(names(ordered), ['Bob', 'Abe', 'alice', 'Zed', 'Kim', 'amy', 'Eve', 'Old'])
    self.assertEqual(
      [member_views.group_label(u) for u in ordered],
      [*['Founders'] * 2, *['Players'] * 3, 'Members', 'In the lobby', 'Inactive'],
    )
    # Editing someone does not move them.
    users[1].modified = datetime.datetime(2027, 1, 1)
    self.assertEqual(names(member_views.apply(users, 'all', 'smart')), names(ordered))

  def test_player_views_are_titled_and_add_from_members(self):
    self.assertEqual(member_views.player_view('tennis')['title'], 'Tennis players')
    self.assertIsNone(member_views.player_view('all'))
    self.users.append(U('Eve', active=False))
    names = [u.nickname for u in member_views.addable(self.users, 'tennis')]
    self.assertEqual(names, ['Carol', 'Dan'])
    self.assertEqual(member_views.addable(self.users, 'all'), [])


if __name__ == '__main__':
  unittest.main()
