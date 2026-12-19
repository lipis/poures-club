# coding: utf-8

from datetime import date
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'main'))

import announce


class Member(object):
  def __init__(self, permissions=(), founder=False, clubs=()):
    self.permissions = list(permissions)
    self.founder = founder
    self._clubs = list(clubs)

  def club_tags_keys(self):
    return self._clubs


class AnnounceTest(unittest.TestCase):
  def test_render_escapes_html_and_keeps_links_and_bold(self):
    html = str(announce.render('Τουρνουά **Σάββατο**! <script>x</script>\n[Κανόνες](/rules/) [site](https://lipis.dev)'))
    self.assertIn('<strong>Σάββατο</strong>', html)
    self.assertIn('&lt;script&gt;', html)
    self.assertNotIn('<script>', html)
    self.assertIn('<br>', html)
    self.assertIn('<a href="/rules/">Κανόνες</a>', html)
    self.assertIn('<a href="https://lipis.dev" target="_blank" rel="noopener">site</a>', html)

  def test_render_refuses_javascript_links(self):
    html = str(announce.render('[x](javascript:alert(1))'))
    self.assertNotIn('<a', html)

  def test_plain(self):
    self.assertEqual(announce.plain('**Hi** see [rules](/rules/)\nnow'), 'Hi see rules now')

  def test_status(self):
    today = date(2026, 12, 19)
    self.assertEqual(announce.status(False, None, None, today), 'off')
    self.assertEqual(announce.status(True, None, None, today), 'live')
    self.assertEqual(announce.status(True, date(2026, 12, 20), None, today), 'scheduled')
    self.assertEqual(announce.status(True, date(2026, 12, 1), date(2026, 12, 19), today), 'live')
    self.assertEqual(announce.status(True, None, date(2026, 12, 18), today), 'ended')

  def test_audience(self):
    player = Member(permissions=['player'], clubs=['tennis'])
    founder = Member(founder=True, clubs=['chess'])
    self.assertTrue(announce.for_user('all', None))
    self.assertTrue(announce.for_user('visitors', None))
    self.assertFalse(announce.for_user('visitors', player))
    self.assertFalse(announce.for_user('members', None))
    self.assertTrue(announce.for_user('members', founder))
    self.assertTrue(announce.for_user('players', player))
    self.assertFalse(announce.for_user('players', founder))
    self.assertTrue(announce.for_user('founders', founder))
    self.assertFalse(announce.for_user('founders', player))
    self.assertTrue(announce.for_user('club:chess', founder))
    self.assertFalse(announce.for_user('club:chess', player))
    self.assertFalse(announce.for_user('club:chess', None))

  def test_place(self):
    self.assertTrue(announce.for_place('all', False))
    self.assertTrue(announce.for_place('home', True))
    self.assertFalse(announce.for_place('home', False))

  def test_from_html(self):
    text = announce.from_html('<b>New</b> courts &amp; more: <a href="/courts/" class="x">see <i>them</i></a><br/>bye')
    self.assertEqual(text, '**New** courts & more: [see them](/courts/)\nbye')
    self.assertEqual(announce.style_from_type('warning'), 'heads-up')
    self.assertEqual(announce.style_from_type('info'), 'news')


if __name__ == '__main__':
  unittest.main()
