"""Which buttons of an iPhone /app/ shows, from what its browser says about itself."""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main'))

import iphone  # noqa: E402

PHONE = (
  'Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) '
)
SAFARI = PHONE + 'Version/%s Mobile/15E148 Safari/604.1'
CHROME = PHONE + 'CriOS/143.0.7499.38 Mobile/15E148 Safari/604.1'
FIREFOX = PHONE + 'FxiOS/146.0 Mobile/15E148 Safari/605.1.15'
EDGE = PHONE + 'Version/26.0 EdgiOS/143.0.3650.75 Mobile/15E148 Safari/604.1'
GOOGLE = PHONE + 'GSA/397.0.8 Mobile/15E148 Safari/604.1'
PLAIN = PHONE + 'Mobile/15E148'
INSTAGRAM = PLAIN + ' Instagram 410.0.0.29.70 (iPhone18,3; iOS 26_2; el_GR)'
MAC = (
  'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko)'
  ' Version/27.0 Safari/605.1.15'
)
ANDROID = (
  'Mozilla/5.0 (Linux; Android 16; K) AppleWebKit/537.36 (KHTML, like Gecko)'
  ' Chrome/143.0.0.0 Mobile Safari/537.36'
)


class IphoneTest(unittest.TestCase):
  def test_browsers(self):
    for agent, browser in (
      (SAFARI % '27.2', 'safari'),
      (CHROME, 'chrome'),
      (FIREFOX, 'other'),
      (EDGE, 'other'),
      (GOOGLE, 'inside'),
      (PLAIN, 'inside'),
      (INSTAGRAM, 'inside'),
      (MAC, ''),
      (ANDROID, ''),
      ('', ''),
    ):
      self.assertEqual(iphone.browser_of(agent), browser, agent)

  def test_where_share_is_in_each_safari(self):
    for version, menu, place, folded in (
      ('17.6', '', 'middle', False),
      ('18.5', '', 'middle', False),
      ('26.5', 'dots', 'right', True),
      ('27.2', 'lines', 'left', True),
      ('28.0', 'lines', 'left', True),
    ):
      guide = iphone.guide(SAFARI % version, ['el-GR'])
      self.assertEqual((guide.menu, guide.place, guide.folded), (menu, place, folded), version)
    # The potato only points where the button is certain to be.
    self.assertEqual([iphone.guide(agent, []).place for agent in (CHROME, FIREFOX, MAC)], [''] * 3)

  def test_the_buttons_have_the_names_of_the_phone(self):
    for languages, add in (
      (['el-GR', 'en'], 'Προσθήκη'),
      (['el'], 'Προσθήκη'),
      (['en-GB', 'el'], 'Add'),
      (['EN_us'], 'Add'),
      (['ja-JP', 'el-GR'], 'Add'),
      ([], 'Add'),
    ):
      self.assertEqual(iphone.names_for(languages).add, add, languages)
    for names in iphone.NAMES.values():
      self.assertTrue(all(names), names)

  def test_the_app_itself(self):
    # It says that it is Safari (tried on iOS 26.5), and on an iPad that it is one of a Mac.
    self.assertTrue(all(map(iphone.maybe_app, (SAFARI % '26.5', PLAIN, MAC))))
    chrome = MAC.replace('Version/27.0 Safari/605.1.15', 'Chrome/143.0.0.0 Safari/537.36')
    firefox = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:146.0) Gecko/20100101 Firefox/146.0'
    self.assertFalse(any(map(iphone.maybe_app, (chrome, firefox, ANDROID, ''))))


if __name__ == '__main__':
  unittest.main()
