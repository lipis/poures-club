"""The guide (guide.py): its pictures are of its drawings, in the colours of Open Color, whatever is
written on them fits in every language, and the numbers in there are those of the code."""

import hashlib
import json
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'main'))

import bets  # noqa: E402
import blackboard  # noqa: E402
import bulldogs  # noqa: E402
import chess_style  # noqa: E402
import chess_tour  # noqa: E402
import chips  # noqa: E402
import config  # noqa: E402
import fans  # noqa: E402
import guide  # noqa: E402
import i18n  # noqa: E402
import invites  # noqa: E402
import live_score  # noqa: E402
import rating  # noqa: E402
import slam_race  # noqa: E402
import slams  # noqa: E402
import teams  # noqa: E402
import tv_guide  # noqa: E402

PICTURES = os.path.join(ROOT, 'main', 'static', 'img', 'guide')
FILE = '.excalidraw'
NAMES = sorted(
  file.removesuffix(FILE) for file in os.listdir(guide.DRAWINGS) if file.endswith(FILE)
)
CHAPTERS = [chapter for _name, chapters in guide.PARTS for chapter in chapters]
GREEK = re.compile('[Ͱ-Ͽἀ-῿]')
# A label may be so much of its place: how wide a letter is on paper is never exact.
FULL = 1.01


def read(*path):
  with open(os.path.join(ROOT, *path), encoding='utf-8') as file:
    return file.read()


def elements_of(name):
  return json.loads(read('main', 'drawings', name + FILE))['elements']


def said_in(name):
  """Every text of a drawing, in Greek."""
  return [row.said for words in guide.art(name).words for row in words.rows]


def everything_said():
  parts = [name for name, _chapters in guide.PARTS]
  texts = [text for chapter in CHAPTERS for text in (chapter.title, chapter.text)]
  return parts + texts + [text for name in NAMES for text in said_in(name)]


def translated(text, lang):
  """A text without Greek in it is the same everywhere."""
  return text if lang == i18n.LANGUAGES[0] else i18n.WORDS[lang].get(text, text)


class GuideTest(unittest.TestCase):
  def test_every_drawing_has_two_shapes_and_the_cover_one(self):
    pairs = {name.partition('.')[0] for name in NAMES if name != guide.COVER}
    expected = [
      guide.COVER,
      *('%s.%s' % (name, layout) for name in pairs for layout in guide.LAYOUTS),
    ]
    self.assertEqual(NAMES, sorted(expected))
    # A chapter has the drawing with its name, whatever others it has too.
    self.assertEqual({chapter.key for chapter in CHAPTERS} - pairs, set())
    self.assertEqual(guide.CREW - {chapter.key for chapter in CHAPTERS}, set())

  def test_the_pictures_are_of_the_drawings_as_they_are_now(self):
    """If this fails, somebody changed a drawing: run bin/guide_drawings.mjs."""
    self.assertEqual(sorted(os.listdir(PICTURES)), [name + '.svg' for name in NAMES])
    for name in NAMES:
      with open(guide.path_of(name), 'rb') as file:
        mark = hashlib.sha256(file.read()).hexdigest()[:12]
      picture = read('main', 'static', 'img', 'guide', name + '.svg')
      self.assertTrue(picture.startswith('<svg data-of="%s"' % mark), name)
      self.assertNotIn('<text', picture, name)  # the page writes the words

  def test_the_colours_are_of_open_color(self):
    palette = set(
      re.findall('#[0-9a-f]{6}', read('main', 'static', 'src', 'style', 'open-color.css'))
    )
    self.assertGreater(len(palette), 100)
    for name in NAMES:
      for one in elements_of(name):
        for key in ('strokeColor', 'backgroundColor'):
          colour = one.get(key, 'transparent')
          self.assertIn(colour, {*palette, '#ffffff', 'transparent'}, (name, one['id']))

  def test_every_word_is_in_every_language(self):
    missing = [
      (lang, text)
      for text in everything_said()
      for lang in i18n.LANGUAGES[1:]
      if GREEK.search(text) and text not in i18n.WORDS[lang]
    ]
    self.assertEqual(missing, [])

  def test_how_wide_every_letter_is(self):
    letters = guide.letters()
    unknown = {
      letter
      for text in everything_said()
      for lang in i18n.LANGUAGES
      for letter in translated(text, lang)
      if letter not in letters
    }
    self.assertEqual(unknown, set())

  def test_every_label_fits_in_its_place_in_every_language(self):
    out, outside = [], []
    for name in NAMES:
      art = guide.art(name)
      for words in art.words:
        wide, high = words.width * art.width / 100, words.height * art.height / 100
        for lang in i18n.LANGUAGES:
          tall, widest = 0, 0
          for i, row in enumerate(words.rows):
            size, gap = row.size * art.width / 100, row.gap * art.width / 100
            lines = guide.lines(translated(row.said, lang), size, wide)
            tall += len(lines) * size * guide.LINE + (gap if i else 0)
            widest = max(widest, *(guide.wide(line, size) for line in lines))
          first = (name, lang, translated(words.rows[0].said, lang))
          if tall > high * FULL or widest > wide * FULL:
            out.append(first)
          # Nor does it go off the paper, wherever its lines are in their place.
          free = {'left': 0, 'center': (wide - widest) / 2, 'right': wide - widest}[words.align]
          left = words.left * art.width / 100 + free
          if not words.turn and not 0 <= left <= left + widest <= art.width:
            outside.append(first)
    self.assertEqual((out, outside), ([], []))

  def test_what_a_tap_on_a_drawing_opens(self):
    keys = [chapter.key for chapter in CHAPTERS]
    self.assertEqual(len(set(keys)), len(keys))
    for name in NAMES:
      art = guide.art(name)
      leads = [way.key for way in art.ways]
      leads += [row.link.removeprefix('#') for words in art.words for row in words.rows if row.link]
      self.assertEqual(set(leads) - set(keys), set(), name)
      # Whoever isn't one of us has neither of these chapters, so nothing may lead there.
      if name.startswith('map.'):
        self.assertEqual(set(leads) & guide.CREW, set(), name)
        self.assertGreater(len(leads), 8)

  def test_somebody_can_stand_on_every_step(self):
    for layout in guide.LAYOUTS:
      steps = guide.art('who.' + layout).spots
      self.assertEqual(
        set(steps),
        {'visitor', 'fan', 'new', 'member', 'player', 'captain', 'founder', 'admin'},
      )

  # The numbers -------------------------------------------------------------------
  def assert_says(self, name, *numbers):
    """That these are in a drawing, in both of its shapes."""
    for layout in guide.LAYOUTS:
      text = ' '.join(said_in('%s.%s' % (name, layout)))
      for number in numbers:
        self.assertRegex(text, r'(?<![\d,.])%s(?!\d)' % re.escape(str(number)), (name, layout))

  def test_the_numbers_of_tennis(self):
    high, low = 1600, 1400
    favourite, outsider = (
      round(rating.set_diff(mine, theirs, 1, config.K_FACTOR)[0])
      for mine, theirs in ((high, low), (low, high))
    )
    self.assertEqual((favourite, outsider), (8, 24))
    self.assert_says('tennis', high, low, config.START_ELO, '+%d' % favourite, '+%d' % outsider)
    self.assert_says('tennis', 'χάνει %d' % outsider)
    self.assert_says('tennis', '%d μέρες χωρίς' % config.ACTIVE_DAYS, '%d μέρες' % config.EDIT_DAYS)

  def test_the_numbers_of_the_year(self):
    bonus = slam_race.BONUS
    self.assert_says('year', *('+%d' % bonus[key] for key in bonus))
    self.assert_says('year', 'Οι %d ή οι %d' % slam_race.PLACES)
    self.assertEqual((slam_race.START, slam_race.END), ((1, 1), (11, 30)))
    self.assert_says('year', '1 Ιανουαρίου', '30 Νοεμβρίου')

  def test_the_numbers_of_a_slam(self):
    self.assert_says('slam', '%d/%d' % (100 - slams.RUNNER_UP_SHARE, slams.RUNNER_UP_SHARE))
    self.assertEqual(slams.DRAW_WINDOW, 10 * 60)
    self.assert_says('slam', 'δέκα λεπτά')
    self.assertEqual(slams.DEFAULT_PLACES, 2)
    self.assert_says('slam', 'Τους δύο πρώτους')

  def test_the_numbers_of_a_live_match(self):
    self.assertEqual(live_score.WARM_UP, 5 * 60)
    self.assert_says('live', 'Πέντε λεπτά ζέσταμα')

  def test_the_numbers_of_the_bets(self):
    for name in ('bets', 'bets-chips', 'bets-dinner', 'bets-euros'):
      self.assert_says(name, 'Παίρνεις %d' % chips.GUEST)
    for name in ('bets', 'bets-dinner'):
      self.assert_says(name, 'Ως 100 €')
    self.assertIn('100 €', read('main', 'bets.py') + read('docs', 'decisions.md'))
    self.assertTrue(bets.MOST_SETS)

  def test_the_numbers_of_chess(self):
    self.assert_says('chess', '%d πόντοι η νίκη, %d η ισοπαλία' % (chess_tour.WIN, chess_tour.DRAW))
    self.assertEqual((chess_tour.PLACES, chess_style.FEW), (4, 5))
    self.assert_says('chess', 'Οι τέσσερις πρώτοι', 'πέντε παρτίδες')
    self.assertEqual((chess_tour.START, chess_tour.END), ((12, 1), (11, 30)))
    self.assert_says('chess', 'Από Δεκέμβριο ως Νοέμβριο')

  def test_the_other_numbers(self):
    self.assert_says('fans', *('Θύρα %s' % section.gate for section in fans.SECTIONS))
    self.assertEqual(invites.KEPT.days, 7)
    self.assert_says('join', 'σε μια εβδομάδα')
    self.assertEqual(bulldogs.WEEK, 7)
    self.assert_says('rooms', 'Επτά ποτήρια')
    self.assertEqual(teams.LOSSES, 3)
    self.assert_says('teams', 'τρεις ήττες στη σειρά')
    self.assertEqual(blackboard.LASTS.days, 14)
    self.assert_says('academy', 'σε δύο εβδομάδες')

  def test_the_channels(self):
    """With their numbers. What is only for the crew isn't on the drawing of the others."""
    names = lambda name: [text for text in said_in(name) if re.match(r'\d\. ', text)]
    numbered = lambda channels: [
      '%d. %s' % (number, channel.name) for number, channel in enumerate(channels, 1)
    ]
    for layout in guide.LAYOUTS:
      for name, in_crew in (('tv', False), ('tv-crew', True)):
        self.assertEqual(
          names('%s.%s' % (name, layout)), numbered(tv_guide.channels_for(in_crew=in_crew))
        )
    stay = re.search(
      r'const STAY = (\d) \* 60_000',
      read('main', 'static', 'src', 'script', 'site', 'tv-zapping.ts'),
    )
    self.assertEqual(stay[1], '4')
    self.assert_says('tv', 'Κάθε τέσσερα λεπτά')

  # What Excalidraw gets ----------------------------------------------------------
  def test_lines_break_as_in_a_browser(self):
    size = 20
    self.assertEqual(guide.lines('', size, 100), [''])
    self.assertEqual(guide.lines('one', size, 1), ['one'])  # nowhere to break it
    text = 'one two three four five'
    most = guide.wide('one two three', size)
    self.assertEqual(guide.lines(text, size, most), ['one two three', 'four five'])
    self.assertEqual(guide.lines(text, size, most - 1), ['one two', 'three four', 'five'])
    self.assertEqual(' '.join(guide.lines(text, size, 60)), text)

  def test_a_drawing_with_its_words_in_another_language(self):
    say = lambda text: translated(text, 'es')
    drawing = guide.written('map.wide', say, 'https://example.com/guide/')
    self.assertEqual(drawing['type'], 'excalidraw')
    texts = [one for one in drawing['elements'] if one['type'] == 'text']
    self.assertEqual(
      [one['originalText'] for one in texts],
      [say(one['originalText']) for one in elements_of('map.wide') if one['type'] == 'text'],
    )
    for one in texts:
      self.assertNotRegex(one['text'], GREEK)
      self.assertEqual(one['text'].replace('\n', ' '), one['originalText'])
      self.assertEqual(one['height'], (one['text'].count('\n') + 1) * one['fontSize'] * guide.LINE)
    links = [one['link'] for one in drawing['elements'] if one.get('link')]
    self.assertTrue(links)
    for link in links:
      self.assertRegex(link, r'^https://example\.com/guide/#\w+$')
    # The ones after each other don't go over each other, and all of them stay in their place.
    stacks = {}
    for one in texts:
      stacks.setdefault(one['customData'].get('stack', one['id']), []).append(one)
    for name, block in stacks.items():
      for before, after in zip(block, block[1:], strict=False):
        self.assertGreaterEqual(after['y'] + 0.1, before['y'] + before['height'], name)


if __name__ == '__main__':
  unittest.main()
