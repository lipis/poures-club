import os
import re
import sys
import unittest
from datetime import date

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(ROOT, 'main'))

import chess
import chess_club
import chess_community
import chess_gods
import chess_openings
import chess_profile
import chess_reading
import chess_style
import i18n
import i18n_da
import i18n_es
import legends

# The Opera Game of 1858 and a draw that never got going, with what Stockfish says about every
# position of them (chess_reading.py).
OPERA = (
  '1. e4 e5 2. Nf3 d6 3. d4 Bg4 4. dxe5 Bxf3 5. Qxf3 dxe5 6. Bc4 Nf6 7. Qb3 Qe7 8. Nc3 c6 9. Bg5'
  ' b5 10. Nxb5 cxb5 11. Bxb5+ Nbd7 12. O-O-O Rd8 13. Rxd7 Rxd7 14. Rd1 Qe6 15. Bxd7+ Nxd7'
  ' 16. Qb8+ Nxb8 17. Rd8# 1-0'
)
OPERA_EVALS = [
  *(4, 2, 3, 3, 6, 6, 11, 9, 14, 14, 15, 14, 24, 22, 24, 20, 21, 19, 36, 34, 54, 55, 56, 54, 57),
  *(57, 61, 58, 74, 68, '#2', '#1', '#1', '#'),
]
EVEN = '1. d4 d5 2. c4 e6 3. Nc3 Nf6 4. Bg5 Be7 5. e3 O-O 6. Nf3 h6 7. Bh4 b6 1/2-1/2'
# White takes the bait: a piece for a pawn, and Black wins.
BAIT = '1. e4 e5 2. Nf3 Nc6 3. Bc4 Nd4 4. Nxe5 Qg5 5. Nxf7 Qxg2 6. Rf1 Qxe4+ 7. Be2 Nf3# 0-1'
BAIT_EVALS = [3, 3, 4, 4, 4, 2, 12, -5, -3, -52, -56, -71, -68, '#-1', '#']
DAILY, LIVE = '1/259200', '600'


def played(white, black, moves, evals=None, day='2026.01.05', control=DAILY, **more):
  """A game as chess_club.parse() has it, and its line of evals.json."""
  text = dict(more, _moves=moves, White=white, Black=black, EndDate=day, TimeControl=control)
  text['Result'] = moves.split()[-1]
  start, line = chess_club.moves_of(text)
  values = evals or [0] * (len(line) + 1)
  return text, chess_reading.read(start, line, values, text['Result'])


def book_of(*games):
  """chess_style.book() out of played() games."""
  found = {}
  for game in games:
    for seat in chess_style.seats(*game):
      found.setdefault(seat.me, []).append(seat)
  return found


def with_clocks(moves, clocks):
  """The moves of a game with a chess.com clock after each one."""
  clocks, words = iter(clocks), []
  for word in moves.split():
    words.append(word)
    if not word[0].isdigit():
      words.append('{[%%clk %s]}' % next(clocks))
  return ' '.join(words)


class ChessReadingTest(unittest.TestCase):
  def test_a_position_goes_in_the_file_and_comes_back(self):
    for entry, value in (
      ({'cp': 140}, 14),
      ({'cp': -4}, 0),
      ({'mate': 3}, '#3'),
      ({'mate': 0}, '#'),
    ):
      self.assertEqual(chess_reading.value(entry), value)
    self.assertEqual(chess_reading.entry('#-2'), {'mate': -2})
    self.assertEqual(chess_reading.entry(-14), {'cp': -140})
    self.assertEqual(chess_reading.chance('#', '0-1'), 0)
    self.assertEqual(chess_reading.chance(0), 50)

  def test_what_the_board_says_about_a_game(self):
    _game, line = played('neo', 'tank', OPERA, OPERA_EVALS)
    self.assertEqual(line['evals'], OPERA_EVALS)
    # The rook for a knight on d7. The queen that follows comes when it is won already, and a
    # knight that brings two pawns back is no sacrifice.
    self.assertEqual(line['gems'], [25])
    self.assertEqual(line['queens'], 0)  # Black still has one at the end
    self.assertGreater(line['attack'][0], line['attack'][1])
    _game, line = played('neo', 'tank', '1. d4 d5 2. c4 dxc4 3. e4 e5 4. dxe5 Qxd1+ 5. Kxd1 1-0')
    self.assertEqual((line['queens'], line['gems']), (9, []))

  def test_what_only_loses_a_piece_is_no_sacrifice(self):
    moves = '1. e4 e5 2. Qh5 Nc6 3. Qxf7+ Kxf7 4. Nf3 d6 5. Nc3 Nf6 0-1'
    for worth, gems in (([20, 20], [5]), ([0, 0], []), ([20, -90], []), (['#5', '#4'], [])):
      before, after = worth
      evals = [2, 2, 0, 0, before] + [after] * 6
      self.assertEqual(played('neo', 'tank', moves, evals)[1]['gems'], gems, worth)


class ChessOpeningsTest(unittest.TestCase):
  def test_every_branch_of_an_opening_is_the_same_one(self):
    find = chess_openings.find
    self.assertEqual(find('Queens-Gambit-Declined-3.Nc3-Nf6'), ('Γκαμπί της Βασίλισσας', True))
    self.assertEqual(find('Sicilian-Defense-Open...5.Nc3'), find('Closed-Sicilian-Defense'))
    self.assertNotEqual(find('Kings-Indian-Attack'), find('Kings-Indian-Defense-3.Nc3'))
    self.assertEqual(find('Elephant-Gambit-3.exd5'), ('Elephant Gambit', False))
    for nothing in ('', None, 'Undefined'):
      self.assertEqual(find(nothing), ('', False))


class ChessStyleTest(unittest.TestCase):
  def test_the_two_of_a_game(self):
    clocks = ['0:06:00', '2:24:00'] * 17
    game, line = played('Neo', 'tank', with_clocks(OPERA, clocks), OPERA_EVALS)
    neo, tank = chess_style.seats(game, line)
    self.assertEqual((neo.me, neo.other, neo.white, neo.result), ('neo', 'tank', True, 1))
    self.assertEqual((tank.me, tank.white, tank.result), ('tank', False, 0))
    self.assertEqual((neo.moves, tank.moves, neo.plies), (17, 16, 33))
    self.assertEqual((neo.checks, tank.checks), (4, 0))
    self.assertTrue(neo.castled and neo.mate and not tank.castled)
    self.assertEqual((neo.gems, tank.gems), ([25], []))
    # In a daily game the clock is a tenth of how long the move took.
    self.assertEqual((neo.spent[0], tank.spent[0]), (3600, 24 * 3600))
    self.assertEqual(chess_style.seats(dict(game, TimeControl=LIVE), line)[0].spent, [])
    # What one of them has, the other one hasn't.
    for mine, theirs in zip(neo.chances, tank.chances):
      self.assertAlmostEqual(mine + theirs, 100)
    self.assertEqual(neo.chances[-1], 100)
    self.assertGreater(sum(neo.accuracy) / 17, sum(tank.accuracy) / 16)
    self.assertEqual((neo.blunders, tank.blunders), (0, 0))  # no move of it threw it all away

  def test_every_number_of_a_page_can_be_counted_again(self):
    book = book_of(
      played('neo', 'tank', OPERA, OPERA_EVALS),
      played('tank', 'neo', EVEN),
      played('neo', 'tank', BAIT, BAIT_EVALS),
    )
    count = lambda key, name: chess_style.total(chess_style.TRAITS[key], book[name])
    self.assertEqual(count('draws', 'neo'), (1, 3))
    self.assertEqual(count('mates', 'neo'), (1, 1))
    self.assertEqual(count('mated', 'neo'), (1, 1))
    self.assertEqual(count('black', 'neo'), (0.5, 1))
    self.assertEqual(count('castles', 'neo'), (2, 3))
    self.assertEqual(count('king', 'neo'), (1, 3))
    self.assertEqual(count('gems', 'neo'), (1, 3))
    self.assertEqual(count('clean', 'neo'), (2, 3))  # the bait was a big mistake
    self.assertEqual(count('closes', 'neo'), (1, 1))
    self.assertEqual(count('storm', 'neo'), (0, 17 + 7 + 7))
    self.assertIsNone(chess_style.ratio(chess_style.TRAITS['endings'], book['neo']))

  def test_a_few_games_say_little(self):
    few = [played('neo', 'tank', OPERA, OPERA_EVALS)] * 5
    many = [played('trinity', 'tank', OPERA, OPERA_EVALS)] * 40
    scores = chess_style.scores(book_of(*few, *many), [chess_style.TRAITS['mates']])
    self.assertEqual(set(scores), {'neo', 'trinity', 'tank'})
    # The same share of wins, and whoever has played more is further from the middle.
    wins = chess_style.Trait('wins', 1, 'share', '', chess_style.games(chess_style.is_won))
    scores = chess_style.scores(book_of(*few, *many), [wins])
    self.assertGreater(scores['trinity']['wins'], scores['neo']['wins'])
    self.assertLess(scores['tank']['wins'], 0)
    # Under five games nobody is compared with anybody.
    self.assertEqual(chess_style.scores(book_of(*few[:4]), [wins]), {})


class ChessGodsTest(unittest.TestCase):
  def test_no_two_of_us_are_the_same_god(self):
    gods = [god.key for god in chess_gods.OTHERS]
    names = ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j']
    likes = {name: {god: 0 for god in gods} for name in names}
    likes['a']['karpov'] = 9  # the first one is Magnus, whatever they play like
    likes['b']['anand'], likes['c']['anand'], likes['c']['gukesh'] = 2, 3, 2.5
    found = chess_gods.cast(names, likes)
    self.assertEqual(found['a'], 'magnus')
    # Not the best one for each: the best for all together.
    self.assertEqual((found['b'], found['c']), ('anand', 'gukesh'))
    self.assertEqual(len({found[name] for name in names[:8]}), 8)
    self.assertTrue({found[name] for name in names[8:]} <= set(gods))
    self.assertEqual(chess_gods.cast([], {}), {})

  def test_why_them(self):
    """Whoever attacks gets an attacker, and the page says it with numbers of theirs."""
    games = []
    for _ in range(6):
      games.append(played('neo', 'tank', EVEN))
      games.append(played('trinity', 'tank', OPERA, OPERA_EVALS))
      games.append(played('neo', 'mouse', OPERA, OPERA_EVALS))
    games += [played('switch', 'tank', EVEN)] * 2
    book = book_of(*games)
    schools = chess_gods.schools(book, ('neo', 'trinity', 'mouse', 'tank', 'switch'))
    self.assertEqual(schools['neo'].god.key, 'magnus')
    self.assertEqual(
      len({schools[name].god.key for name in ('neo', 'trinity', 'mouse', 'tank')}), 4
    )
    everybody = [seat for seats in book.values() for seat in seats]
    for name, school in schools.items():
      if not school.god:
        continue
      self.assertLessEqual(len(school.why), 3)
      for why in school.why:
        trait = chess_style.TRAITS.get(why.key) or chess_gods.shelf(why.opening)
        self.assertEqual(why.value, chess_style.ratio(trait, book[name]))
        self.assertEqual(why.everybody, chess_style.ratio(trait, everybody))
        self.assertGreater(trait.sign * (why.value - why.everybody), 0, (name, why))
      if school.misses:
        trait = chess_style.TRAITS[school.misses.key]
        self.assertLess(trait.sign * (school.misses.value - school.misses.everybody), 0)
      self.assertFalse(school.sure)  # it takes thirty games
    # Two games say nothing, and the page says how many more it takes.
    self.assertEqual(schools['switch'], chess_gods.School(None, [], None, 3, False))

  def test_every_god_was_a_champion_and_has_a_photo(self):
    static = os.path.join(ROOT, 'main', 'static', 'img', 'chess')
    photos = [('gods', god.photo) for god in chess_gods.ALL.values()]
    photos += [('stars', star.photo) for star in chess_community.STARS]
    self.assertEqual(len(chess_gods.ALL), 8)
    with open(os.path.join(static, 'README.md'), encoding='utf-8') as credits:
      credits = credits.read()
    for folder, photo in photos:
      path = os.path.join(static, folder, photo.file)
      credit = '%s/%s: %s, %s,' % (folder, photo.file, photo.author, photo.licence)
      self.assertIn(credit, credits)
      self.assertIn('File:%s\n' % photo.page.replace(' ', '_'), credits)
      self.assertLess(os.path.getsize(path), 150 * 1024, path)
      self.assertIn(photo.licence, legends.LICENCES)
      self.assertTrue(photo.author and photo.page)
    for god in chess_gods.ALL.values():
      self.assertTrue(os.path.exists(os.path.join(ROOT, 'main', 'og', 'gods', god.photo.file)))
      since, until = god.years
      self.assertTrue(1886 <= since and (until is None or since < until))
      self.assertTrue(set(god.traits) <= {*chess_style.TRAITS, chess_gods.BOOKS})
      self.assertEqual(any(god.books), chess_gods.BOOKS in god.traits)
    self.assertEqual([god.key for god in chess_gods.ALL.values() if not god.years[1]], ['sindarov'])


class ChessProfileTest(unittest.TestCase):
  def test_the_numbers(self):
    clocks = ['0:06:00', '2:24:00'] * 17
    book = book_of(
      played('neo', 'tank', with_clocks(OPERA, clocks), OPERA_EVALS, day='2026.01.05'),
      played('trinity', 'neo', EVEN, day='2026.02.05'),
      played('neo', 'tank', BAIT, BAIT_EVALS, day='2026.03.05'),
    )
    tally = chess_profile.tally(book['neo'])
    self.assertEqual((tuple(tally), tally.played, tally.share), ((1, 1, 1), 3, 50))
    self.assertEqual(chess_profile.tally([]).share, 0)
    pace = chess_profile.pace(book['neo'])
    self.assertEqual((pace.usual, round(pace.days, 2)), (3600, round(17 / 24, 2)))
    self.assertEqual(chess_profile.pace(book['trinity']), chess_profile.Pace(None, None))
    rivals = chess_profile.rivals(book['neo'])
    self.assertEqual([one.username for one in rivals], ['tank', 'trinity'])
    self.assertEqual((tuple(rivals[0].tally), rivals[0].last), ((1, 0, 1), date(2026, 3, 5)))

  def test_time_in_words_and_on_a_clock(self):
    span = chess_profile.span
    self.assertEqual(
      [span(10), span(45 * 60), span(3600)], [(1, 'minutes'), (45, 'minutes'), (1, 'hours')]
    )
    self.assertEqual([span(24 * 3600), span(40 * 3600)], [(24, 'hours'), (2, 'days')])
    self.assertEqual(chess_profile.as_clock(2 * 86400 + 4 * 3600 + 5), (2, '04:00:05'))
    self.assertEqual(chess_profile.numbered(('e4', 'e5', 'Nf3')), '1. e4 e5 2. Nf3')

  def test_the_openings_that_they_play(self):
    ruy, slav = (
      'https://www.chess.com/openings/Ruy-Lopez-3...a6',
      'https://www.chess.com/openings/Slav',
    )
    seats = book_of(
      played('neo', 'tank', EVEN, ECOUrl=slav),
      played('neo', 'tank', EVEN, ECOUrl=ruy),
      played('neo', 'tank', OPERA, OPERA_EVALS, ECOUrl=ruy),
      played('neo', 'tank', EVEN),
    )['neo']
    rows = chess_profile.openings(seats, white=True)
    self.assertEqual([one.name[0] for one in rows], ['Ισπανική Παρτίδα', 'Σλαβική Άμυνα'])
    self.assertEqual(tuple(rows[0].tally), (1, 1, 0))
    self.assertEqual(chess_profile.openings(seats, white=False), [])

  def test_the_nicest_win_is_not_the_one_on_time(self):
    late = '1. d4 d5 2. c4 e6 3. Nc3 Nf6 4. Bg5 Be7 5. e3 O-O 6. Nf3 h6 7. Bh4 b6 8. Be2 Bb7 1-0'
    seats = book_of(
      played('neo', 'tank', late, Termination='neo won on time'),
      played('neo', 'tank', OPERA, OPERA_EVALS),
      played('neo', 'tank', BAIT, BAIT_EVALS),
    )['neo']
    self.assertIs(chess_profile.immortal(seats, {}), seats[1])
    self.assertIsNone(chess_profile.immortal(seats[2:], {}))
    self.assertIsNone(chess_profile.immortal([], {}))

  def replay(self, *game):
    from unittest import mock

    text, line = game
    text['Link'] = 'https://www.chess.com/game/daily/1'
    seat = chess_style.seats(text, line)[0 if text['Result'] == '1-0' else 1]
    with mock.patch.object(chess_club, 'readings', return_value={text['Link']: line}):
      return seat, chess_profile.replay(seat)

  def test_a_game_to_play_again(self):
    clocks = ['0:06:00', '2:24:00'] * 6 + ['9:36:00'] + ['0:06:00'] * 20
    seat, positions = self.replay(*played('neo', 'tank', with_clocks(OPERA, clocks), OPERA_EVALS))
    self.assertEqual(len(positions), 34)
    self.assertEqual(positions[0]['board'][:8], 'rnbqkbnr')  # seen from White's side
    self.assertEqual((positions[0]['move'], positions[0]['by']), ('', None))
    self.assertEqual((positions[1]['move'], positions[1]['by']), ('1. e4', 'w'))
    self.assertEqual((positions[2]['move'], positions[2]['by']), ('1... e5', 'b'))
    self.assertEqual(positions[0]['clocks'], [None, None])
    self.assertEqual(positions[2]['clocks'], [3600, 24 * 3600])
    # A word for the sacrifice, for the longest think and for the end.
    self.assertEqual((positions[25]['say'], positions[25]['good']), ('gem-R', True))
    self.assertEqual(positions[13]['say'], 4 * 24 * 3600)
    self.assertEqual(positions[33]['say'], 'mate')
    self.assertEqual(positions[33]['fell'], positions[33]['check'])
    self.assertEqual(positions[33]['board'][positions[33]['fell']], 'k')
    self.assertEqual(positions[33]['white'], 100)
    self.assertEqual(chess_profile.opens_at(seat), 24)  # right before the sacrifice
    # Everything that it says has words.
    for one in positions:
      self.assertTrue(one['say'] is None or one['say'] in chess_profile.LINES or one['say'] > 0)

  def test_a_game_that_black_won_is_seen_from_there(self):
    game = played('tank', 'neo', with_clocks(BAIT, ['0:09:00'] * 14), BAIT_EVALS, control=LIVE)
    _seat, positions = self.replay(*game)
    self.assertEqual(positions[0]['board'][:8], 'RNBKQBNR')
    self.assertEqual(positions[1]['clocks'], [540, None])  # what they had left, in a live game
    self.assertEqual(positions[-1]['board'][positions[-1]['fell']], 'K')
    self.assertIn('blunder', [one['say'] for one in positions])

  def test_the_trap_that_they_fell_in_twice(self):
    start = '1. e4 e5 2. Nf3 Nc6 3. Bc4 Nd4 4. Nxe5 Qg5 5. Nxf7'
    again = played('neo', 'tank', start + ' Qxg2 6. d3 Qxh1+ 7. Kd2 0-1', BAIT_EVALS[:14])
    other = played('neo', 'trinity', start + ' d5 6. Bxd5 Qxd5 0-1', BAIT_EVALS[:13])
    bait = played('neo', 'tank', BAIT, BAIT_EVALS)
    seats = book_of(bait, again, played('neo', 'tank', EVEN))['neo']
    trap = chess_profile.trap(seats)
    self.assertEqual(chess_profile.numbered(trap.sans), start + ' Qxg2')
    self.assertEqual((trap.times, trap.white), (2, True))
    self.assertEqual(chess.Board(trap.fen).piece_at(chess.G2), chess.Piece.from_symbol('q'))
    self.assertEqual(trap.last, ((3, 6), (6, 6)))  # the queen, from g5 to g2
    # Three of them part after White's own move: the page ends with the answer that won most.
    trap = chess_profile.trap(book_of(other, bait, again)['neo'])
    self.assertEqual((chess_profile.numbered(trap.sans), trap.times), (start + ' Qxg2', 3))
    self.assertIsNone(chess_profile.trap(seats[:1]))  # once is bad luck
    self.assertIsNone(chess_profile.trap(book_of(bait, again)['tank']))  # they won those

  def test_how_to_beat_them(self):
    caro = 'https://www.chess.com/openings/Caro-Kann-Defense'
    late = dict(Termination='tank won on time')
    seats = book_of(
      *[played('neo', 'tank', OPERA, OPERA_EVALS)] * 12,
      *[played('neo', 'tank', BAIT, BAIT_EVALS, ECOUrl=caro)] * 6,
      *[played('neo', 'tank', BAIT, BAIT_EVALS, **late)] * 5,
    )['neo']
    tips = {tip.key: tip for tip in chess_profile.tips(seats)}
    self.assertEqual((tips['clock'].n, tips['clock'].out_of), (5, 11))
    self.assertEqual((tips['opening'].n, tips['opening'].out_of), (0, 6))
    self.assertEqual((tips['opening'].opening[0], tips['opening'].white), ('Άμυνα Κάρο-Καν', True))
    self.assertNotIn('closes', tips)  # what they win stays won
    self.assertEqual(chess_profile.tips([]), [])


class ChessWordsTest(unittest.TestCase):
  def test_every_text_is_in_every_language(self):
    """gettext() shows what it doesn't find in Greek, so nothing else would say it."""
    texts = [trait.text for trait in chess_style.TRAITS.values()]
    texts += [name for _key, name in chess_openings.OURS] + list(chess_profile.LINES.values())
    texts += [name for _key, name in chess_profile.STYLE]
    texts += ['Ο {god} των Πουρέδων', 'Ο {god} μας']
    for god in chess_gods.ALL.values():
      texts += [god.school, god.fact, god.photo.alt]
    for star in chess_community.STARS:
      texts += [star.line, star.photo.alt]
    for text in texts:
      for words in (i18n.EN, i18n_es.ES, i18n_da.DA):
        self.assertIn(text, words)
        self.assertFalse(re.search('[Α-Ωα-ω]', words[text]), words[text])


if __name__ == '__main__':
  unittest.main()
