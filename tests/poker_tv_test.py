"""Tests for a poker night on Poures TV: what is on when (main/poker_tv.py), the papers and
the programme (poker_press.py), the hidden game (poker_cookies.py), the announcer before
the table (announcer.py) and the demo (poker_tv_demo.py). Who sees it is in
tests/app_test.py."""

from collections import Counter
from datetime import datetime
from datetime import timedelta
import os
import re
import sys
import unittest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path.insert(0, os.path.join(ROOT, 'main'))

import announcer  # noqa: E402
import poker  # noqa: E402
import poker_cast  # noqa: E402
import poker_cookies  # noqa: E402
import poker_press as press  # noqa: E402
import poker_tv  # noqa: E402
import poker_tv_demo as demo  # noqa: E402

MIDNIGHT = datetime(2026, 12, 31, 22)  # UTC
STARTS = MIDNIGHT + timedelta(hours=1)
TIMES = poker_tv.Times(MIDNIGHT, STARTS)
EVE = MIDNIGHT - poker_tv.EVE
IN, MORE, OUT = poker.BUY_IN, poker.TOP_UP, poker.OUT


def minutes(count):
  return timedelta(minutes=count)


def taps(*list_of):
  """The taps of a table: (minutes into the game, what, who, cents)."""
  return [
    dict(n=n, at=poker.stamp(STARTS + minutes(at)), kind=kind, player=who, cents=cents)
    for n, (at, kind, who, cents) in enumerate(list_of, start=1)
  ]


def table(*names):
  return [{'id': name, 'user': None} for name in names]


class ActsTest(unittest.TestCase):
  def test_the_clock_moves_it_on(self):
    act = lambda at, status='open', closed=None: poker_tv.act_at(at, TIMES, status, closed)  # noqa: E731
    second = timedelta(seconds=1)
    self.assertIsNone(act(EVE - second))
    self.assertEqual(act(EVE), poker_tv.SQUARE)
    self.assertEqual(act(MIDNIGHT - second), poker_tv.SQUARE)
    self.assertEqual(act(MIDNIGHT), poker_tv.CHANGE)
    self.assertEqual(act(MIDNIGHT + poker_tv.MINUTE - second), poker_tv.CHANGE)
    self.assertEqual(act(MIDNIGHT + poker_tv.MINUTE), poker_tv.SPOTS)
    # The hour of the start changes nothing: the first chips do.
    self.assertEqual(act(STARTS), poker_tv.SPOTS)
    self.assertEqual(act(STARTS + minutes(40)), poker_tv.SPOTS)
    self.assertEqual(act(STARTS + minutes(40), 'live'), poker_tv.ROOM)
    # Nobody waits for a table that never sits down.
    self.assertIsNone(act(STARTS + poker_tv.LATE))
    # The last one has left: the end, until everybody is awake.
    closed = STARTS + minutes(400)
    self.assertEqual(act(closed, 'closed', closed), poker_tv.OVER)
    self.assertIsNone(act(closed + poker_tv.AFTER, 'closed', closed))
    self.assertIsNone(act(closed, 'closed'))

  def test_the_year_changes_for_whoever_plays_already_too(self):
    early = poker_tv.Times(MIDNIGHT, MIDNIGHT - minutes(60))
    act = lambda at: poker_tv.act_at(at, early, 'live')  # noqa: E731
    self.assertEqual(act(MIDNIGHT - minutes(1)), poker_tv.ROOM)
    self.assertEqual(act(MIDNIGHT), poker_tv.CHANGE)
    self.assertEqual(act(MIDNIGHT + poker_tv.MINUTE), poker_tv.ROOM)

  def test_the_button_of_the_host_is_a_countdown_whatever_the_hour(self):
    zero, second = MIDNIGHT + minutes(90), timedelta(seconds=1)
    called = poker_tv.Times(MIDNIGHT, zero)
    act = lambda at, status='open': poker_tv.act_at(at, called, status, is_called=True)  # noqa: E731
    # It stays until the first chips, also for an announcer who comes on late.
    for at in (zero - minutes(10), zero - second, zero, zero + minutes(1)):
      self.assertEqual(act(at), poker_tv.COUNT)
    self.assertEqual(act(zero + minutes(1), 'live'), poker_tv.ROOM)
    # Only the last minutes of the old year come before it.
    self.assertEqual(act(MIDNIGHT - poker_tv.CLUBS - second), poker_tv.COUNT)
    self.assertEqual(act(MIDNIGHT - poker_tv.CLUBS), poker_tv.SQUARE)
    self.assertEqual(act(MIDNIGHT), poker_tv.CHANGE)
    self.assertEqual(act(MIDNIGHT + poker_tv.MINUTE), poker_tv.COUNT)

  def test_the_announcer_never_talks_over_the_change_of_the_year(self):
    ten, show = minutes(10), timedelta(seconds=40)
    zero = lambda now: poker_tv.showtime(now, MIDNIGHT, ten, show)  # noqa: E731
    for before in (60, 13, 8, -20):
      now = MIDNIGHT - minutes(before)
      self.assertEqual(zero(now), now + ten)
    for before in (12, 11, 10, 9):
      self.assertEqual(zero(MIDNIGHT - minutes(before)), MIDNIGHT + poker_tv.MINUTE)

  def test_a_game_long_after_midnight_has_a_programme_before_it(self):
    later = poker_tv.Times(MIDNIGHT, MIDNIGHT + timedelta(hours=20))
    act = lambda at: poker_tv.act_at(at, later, 'open')  # noqa: E731
    self.assertIsNone(act(MIDNIGHT + timedelta(hours=10)))
    self.assertEqual(act(later.starts - poker_tv.LEAD), poker_tv.SPOTS)
    # One that only begins late in the same night leaves no hole behind the fireworks.
    late = poker_tv.Times(MIDNIGHT, MIDNIGHT + timedelta(hours=3))
    self.assertEqual(poker_tv.act_at(MIDNIGHT + minutes(5), late, 'open'), poker_tv.SPOTS)


class RoomTest(unittest.TestCase):
  def test_what_the_taps_look_like_from_outside(self):
    actions = taps(
      (0, IN, 'ann', 2000),
      (1, IN, 'ben', 2000),
      (20, MORE, 'ann', 2000),
      (30, OUT, 'ben', 0),
      (35, IN, 'ben', 5000),
      (40, IN, 'cat', 2000),
      (90, OUT, 'cat', 1500),
    )
    actions[5]['undone'] = True  # a wrong tap, and the one that needs it
    actions[6]['undone'] = True
    events = poker_tv.events(actions)
    self.assertEqual(
      [(event.what, event.who) for event in events],
      [('sits', 'ann'), ('sits', 'ben'), ('more', 'ann'), ('busted', 'ben'), ('again', 'ben')],
    )
    # Nothing says how much, to anybody who watches.
    self.assertNotIn('2000', str(events) + str(poker_tv.seats([], actions)))
    self.assertEqual(
      [
        (seat.who, seat.state, seat.bullets)
        for seat in poker_tv.seats(table('ann', 'ben', 'dan'), actions)
      ],
      [('ann', 'in', 2), ('ben', 'in', 2), ('dan', 'due', 0)],
    )

  def test_the_stars_go_up_with_the_game(self):
    lit = lambda *more: poker_tv.heat(  # noqa: E731
      taps(*[(0, IN, who, 2000) for who in 'abcd'], *[(9, MORE, 'a', 2000)] * len(more))
    )
    self.assertEqual(poker_tv.heat([]), 0)
    self.assertEqual([lit(*range(more)) for more in (0, 1, 2, 4, 6, 8, 40)], [1, 1, 2, 3, 4, 5, 5])

  def test_who_goes_home_with_everything(self):
    people = table('ann', 'ben')
    actions = taps((0, IN, 'ann', 2000), (0, IN, 'ben', 2000), (60, OUT, 'ann', 0))
    self.assertIsNone(poker_tv.champion(people, actions))  # one is still there
    self.assertEqual(poker_tv.champion(people, actions + taps((70, OUT, 'ben', 4000))), 'ben')
    even = taps(
      (0, IN, 'ann', 2000), (0, IN, 'ben', 2000), (9, OUT, 'ann', 2000), (9, OUT, 'ben', 2000)
    )
    self.assertIsNone(poker_tv.champion(people, even))

  def test_heroes_at_one_table_and_villains_at_the_other(self):
    # Too few for two tables: all of them are heroes.
    self.assertEqual(poker_tv.sides(None), {})
    self.assertEqual(set(poker_tv.sides(table(*'abc')).values()), {poker_tv.HEROES})
    # As many at the one as at the other, and nobody changes sides when somebody else comes.
    for count in range(4, 21):
      people = table(*'abcdefghijklmnopqrst'[:count])
      sides = poker_tv.sides(people)
      heroes = list(sides.values()).count(poker_tv.HEROES)
      self.assertEqual(heroes, (count + 1) // 2)
      if count > 4:
        self.assertLessEqual(poker_tv.sides(people[:-1]).items(), sides.items())
    # With two real tables they sit here as they sit there.
    people = table(*'abcdefghijkl')
    poker.deal_seats(people)
    people.append({'id': 'late', 'user': None})
    sides = poker_tv.sides(people)
    for player in people[:-1]:
      is_first = poker.table_of(player['seat']) == 1
      self.assertEqual(sides[player['id']], poker_tv.HEROES if is_first else poker_tv.VILLAINS)
    self.assertIn(sides['late'], (poker_tv.HEROES, poker_tv.VILLAINS))

  def test_a_stack_says_who_has_more_and_not_how_much(self):
    self.assertEqual(poker_tv.stacks([]), {})
    game = lambda unit: taps(  # noqa: E731
      (0, IN, 'ann', 20 * unit), (0, IN, 'ben', 20 * unit), (0, IN, 'cat', 20 * unit),
      (0, IN, 'dan', 5 * unit), (20, MORE, 'ann', 10 * unit), (30, MORE, 'ben', 900 * unit),
      (40, OUT, 'cat', 70 * unit),
    )  # fmt: skip
    stacks = poker_tv.stacks(game(100))
    self.assertEqual(stacks, {'ann': 15, 'ben': poker_tv.TALLEST, 'dan': 2})
    # The same game for a hundred times as much looks the same.
    self.assertEqual(poker_tv.stacks(game(10_000)), stacks)
    # Whoever comes back has what they came back with, and a wrong tap isn't there.
    back = [*game(100), *taps((50, IN, 'cat', 2000))]
    self.assertEqual(poker_tv.stacks(back)['cat'], poker_tv.USUAL)
    back[4]['undone'] = True
    self.assertEqual(poker_tv.stacks(back)['ann'], poker_tv.USUAL)

  def test_the_line(self):
    seats = lambda *bullets: [  # noqa: E731
      poker_tv.Seat(who, 'in' if many else 'out', many or 1, None)
      for who, many in zip('abcd', bullets)
    ]
    even = poker_tv.line(seats(1, 1, 1, 1), {}, STARTS)
    self.assertEqual(even, dict.fromkeys('abcd', '3/1'))
    # A higher Elo pays less, somebody who keeps taking chips pays more, and nobody pays
    # for one who has left.
    line = poker_tv.line(seats(1, 5, 1, 0), {'a': 1700, 'b': 1500, 'c': 1500}, STARTS)
    order = [text for _least, text in poker_tv.FRACTIONS]
    self.assertEqual(sorted(line, key=lambda who: order.index(line[who])), ['a', 'c', 'b'])
    self.assertEqual(poker_tv.line(seats(1, 0), {}, STARTS), {'a': '1/2'})

  def test_luck_is_the_same_for_everybody(self):
    self.assertEqual(poker_tv.luck('a', 1), poker_tv.luck('a', 1))
    self.assertNotEqual(poker_tv.luck('a', 1), poker_tv.luck('a', 2))
    self.assertTrue(all(0 <= poker_tv.luck(n) < 1 for n in range(200)))


class PressTest(unittest.TestCase):
  def programme(self, tonight=(), night='2027', ends=None, order=None):
    ends = ends or STARTS + minutes(20)
    return press.programme(night, EVE, MIDNIGHT, STARTS, ends, tonight, order)

  def test_every_character_is_in_the_papers(self):
    self.assertEqual(set(press.GANG), set(poker_cast.BY_KEY))
    for at in (0, 1):
      said = Counter(one[at] for one in press.GANG.values())
      self.assertEqual([text for text, times in said.items() if times > 1], [])
    # Nobody else is, and the game has no price.
    lines = [press.zipper(False), press.zipper(True)]
    papers = str([press.GANG, press.TIMES, press.SEEN, press.BACK, press.VOICES, lines])
    for name in poker_cast.COUNTRIES.values():
      self.assertNotRegex(papers, r'(?i)\b%s\b' % name.split()[-1])
    self.assertNotRegex(papers, r'[€$£]|\bbucks?\b')

  def test_what_was_to_come_at_midnight_is_old_news_after_it(self):
    before, after = press.zipper(False), press.zipper(True)
    self.assertTrue([line for line in before if 'MIDNIGHT' in line])
    self.assertFalse([line for line in after if 'MIDNIGHT' in line])
    self.assertEqual(len(set(before) | set(after)), len(before) + 2)

  def test_every_second_has_something_on(self):
    slots = self.programme()
    self.assertEqual(slots, self.programme())
    self.assertNotEqual(slots, self.programme(night='2028'))
    self.assertEqual(slots[0].at, EVE)
    for slot, after in zip(slots, slots[1:]):
      ends = slot.at + timedelta(seconds=slot.seconds)
      if after.at != ends:
        # The only gap: it goes round the clubs, the potato comes down, and the year changes.
        self.assertEqual(after.at, MIDNIGHT + poker_tv.MINUTE)
        self.assertLess(slot.at, MIDNIGHT - poker_tv.CLUBS)
        self.assertGreaterEqual(ends, MIDNIGHT - poker_tv.CLUBS)
        self.assertLess(ends, MIDNIGHT - poker_tv.CLOSE)
        self.assertEqual(slot.kind, press.SQUARE)
    # It goes on for as long as they are late.
    self.assertGreaterEqual(slots[-1].at + minutes(1), STARTS + minutes(20))

  def test_everything_that_is_on_is_there_to_be_shown(self):
    keys = {
      press.SQUARE: {''}, press.SPLIT: {''}, press.AD: set(press.ADS), press.CLUB: set(press.CLUBS),
      press.STAR: set(press.STARS), press.TALLY: set(press.TALLIES), press.JOKE: set(press.JOKES),
      press.PAGE: set(press.GANG), press.POST: set(press.GANG),
      press.PAPER: {one[2] for one in press.TIMES + press.SEEN + press.BACK},
      press.VOICE: {who for who, _said in press.VOICES},
    }  # fmt: skip
    self.assertEqual(set(keys), set(press.KINDS))
    everything = self.programme() + self.programme(order=press.TABLE) + demo.programme(TIMES)
    for slot in everything:
      self.assertIn(slot.key, keys[slot.kind])
    self.assertEqual({slot.kind for slot in everything}, set(press.KINDS))
    with open(os.path.join(ROOT, 'main/templates/tv/night/ads.html'), encoding='utf-8') as page:
      drawn = set(re.findall(r"key == '(\w+)'", page.read()))
    self.assertLessEqual(set(press.ADS) | set(press.CLUBS), drawn)
    for name in press.STARS + press.TALLIES + press.JOKES:
      path = os.path.join(ROOT, 'main/templates/tv/spot/%s.html' % name)
      self.assertTrue(os.path.exists(path), name)

  def test_the_ads_of_number_one_come_again_and_again(self):
    slots = self.programme()
    stars = [slot for slot in slots if slot.kind == press.STAR]
    # One every few minutes, before the year changes and after it, and all of them in turn.
    for since, until in ((slots[0].at, MIDNIGHT - poker_tv.CLUBS), (MIDNIGHT, STARTS)):
      times = [since, *(slot.at for slot in stars if since < slot.at < until), until]
      self.assertGreater(len(times), len(press.STARS) + 2)
      self.assertLess(max(b - a for a, b in zip(times, times[1:], strict=False)), minutes(5))
    names = [slot.key for slot in stars]
    self.assertEqual(names[: len(press.STARS)], list(press.STARS))
    self.assertEqual({slot.seconds for slot in stars}, {press.SECONDS[press.STAR]})

  def test_the_numbers_of_the_night_come_between_the_papers(self):
    slots = self.programme()
    told = [slot for slot in slots if slot.kind == press.TALLY]
    self.assertEqual([slot.key for slot in told[: len(press.TALLIES)]], list(press.TALLIES))
    # All of them before the year changes, and all of them again until somebody deals.
    for since, until in ((EVE, MIDNIGHT), (MIDNIGHT, STARTS)):
      heard = Counter(slot.key for slot in told if since <= slot.at < until)
      self.assertEqual(set(heard), set(press.TALLIES))
      self.assertGreater(min(heard.values()), 1)
    # They never stand next to each other.
    kinds = [slot.kind for slot in slots]
    self.assertNotIn((press.TALLY, press.TALLY), list(zip(kinds, kinds[1:])))

  def test_whoever_the_papers_write_about_answers(self):
    slots = [slot for slot in self.programme() if slot.kind in (press.PAGE, press.POST)]
    self.assertGreater(len(slots), 50)
    for page, post in zip(slots[::2], slots[1::2]):
      self.assertEqual((page.kind, post.kind), (press.PAGE, press.POST))
      self.assertEqual(page.key, post.key)
    # Whoever is expected tonight is the news of the last half.
    tonight = ['mads-allinsen', 'freja-riverdal', 'tex-holden']
    late = [
      slot.key for slot in self.programme(tonight)
      if slot.kind == press.PAGE and slot.at > MIDNIGHT + (STARTS - MIDNIGHT) * 0.5
    ]  # fmt: skip
    self.assertLessEqual(set(tonight), set(late[: 2 * len(tonight)]))

  def test_first_the_times_and_at_the_end_the_gang(self):
    papers = [slot for slot in self.programme() if slot.kind == press.PAPER]
    self.assertEqual(papers[0].key, 'TV IS THE NEW MOVIES')
    self.assertIn(papers[-1].key, [one[2] for one in press.BACK])
    for one in press.TIMES + press.SEEN + press.BACK:
      self.assertEqual(press.paper(one[2]), one)

  def test_where_the_cards_are_they_laugh_in_the_breaks(self):
    """Nobody there needs a club, or four pictures of what is on."""
    slots = self.programme(order=press.TABLE)
    self.assertFalse({press.CLUB, press.SPLIT} & {slot.kind for slot in slots})
    jokes = [slot.key for slot in slots if slot.kind == press.JOKE]
    self.assertEqual(Counter(jokes[:8]), Counter(press.JOKES * 2))
    # At home it is the other way round.
    self.assertNotIn(press.JOKE, {slot.kind for slot in self.programme()})

  def test_the_clubs_that_they_hear_about(self):
    """Tennis first, and chess too. Of Warcraft there isn't much (Lipis, 2026-12-30)."""
    clubs = Counter(slot.key for slot in self.programme() if slot.kind == press.CLUB)
    tennis = clubs['tennis'] + clubs['open'] + clubs['live']
    self.assertGreater(tennis, clubs['chess'] + clubs['park'])
    self.assertGreater(clubs['chess'] + clubs['park'], clubs['warcraft'])


class CookiesTest(unittest.TestCase):
  def rounds(self, now, began=STARTS, night='2027'):
    return poker_cookies.rounds(night, TIMES, began, now)

  def test_he_comes_and_goes_the_same_for_everybody(self):
    self.assertEqual(self.rounds(MIDNIGHT + minutes(5), None), [])
    late = STARTS + timedelta(hours=5)
    found = self.rounds(late)
    self.assertEqual(found, self.rounds(late))
    self.assertEqual([one.n for one in found], list(range(len(found))))
    # Once before the game, and then about four times an hour... at most.
    self.assertEqual(found[0].asks, poker_cookies.START)
    self.assertIn(found[0].place, poker_cookies.OUTSIDE)
    self.assertTrue(10 <= len(found) - 1 <= 20, len(found))
    for one, after in zip(found[1:], found[2:]):
      self.assertIn(one.place, poker_cookies.INSIDE)
      self.assertEqual(one.shuts - one.opens, poker_cookies.SEEN)
      # One at a time, and the table has answered before the next one.
      self.assertGreater(after.opens, one.ends)
    # What has been asked doesn't change as the night goes on.
    self.assertEqual(
      self.rounds(late - timedelta(hours=2)), found[: len(self.rounds(late - timedelta(hours=2)))]
    )

  def test_the_table_answers_without_knowing(self):
    one = poker_cookies.Round(
      1, poker_cookies.MORE, 'tree', STARTS + minutes(6), STARTS + minutes(7), STARTS + minutes(17)
    )
    events = lambda *of: poker_tv.events(taps((0, IN, 'a', 1), (0, IN, 'b', 1), *of))  # noqa: E731
    answer = lambda one, events, at: poker_cookies.answer(one, events, STARTS, STARTS + minutes(at))  # noqa: E731
    self.assertIsNone(answer(one, events(), 12))
    self.assertEqual(answer(one, events(), 18), poker_cookies.NYET)
    self.assertEqual(answer(one, events((9, MORE, 'a', 1)), 10), poker_cookies.DA)
    # Too early, too late, or something else.
    for at, kind in ((6.5, MORE), (17.5, MORE), (9, OUT)):
      self.assertEqual(answer(one, events((at, kind, 'a', 0)), 18), poker_cookies.NYET, (at, kind))
    gone = one._replace(asks=poker_cookies.GONE)
    self.assertEqual(answer(gone, events((9, OUT, 'a', 0)), 10), poker_cookies.DA)
    self.assertEqual(answer(gone, events((9, MORE, 'a', 1)), 18), poker_cookies.NYET)
    # On time, which for people who play poker is a few minutes later.
    start = self.rounds(MIDNIGHT + minutes(20), None)[0]
    for began, true in ((STARTS + minutes(4), 'da'), (STARTS + minutes(9), 'nyet')):
      self.assertEqual(poker_cookies.answer(start, [], began, began), true)
    self.assertIsNone(poker_cookies.answer(start, [], None, STARTS))

  def test_whose_cookie_it_is(self):
    late = STARTS + timedelta(hours=1)
    found = self.rounds(late)[1:4]
    events = poker_tv.events(
      taps((0, IN, 'a', 1), ((found[0].shuts - STARTS).total_seconds() / 60 + 1, MORE, 'a', 1))
    )
    picks = {
      str(found[0].n): {'x': 'da', 'y': 'da', 'z': 'nyet'},  # most of them saw it coming
      str(found[1].n): {'x': 'da', 'y': 'nyet'},  # half isn't most
    }
    self.assertEqual(poker_cookies.score(found, picks, events, STARTS, late), (1, 1))
    self.assertEqual(poker_cookies.score(found, {}, events, STARTS, late), (0, 0))


class AnnouncerTest(unittest.TestCase):
  def test_his_words_are_on_the_sign_in_time(self):
    self.assertIsInstance(announcer.FROM, int)  # the player begins at nothing else
    starts = [second for second, _words in announcer.SAYS]
    self.assertEqual(starts, sorted(set(starts)))
    self.assertTrue(announcer.FROM < starts[0] and starts[-1] < announcer.ROAR < announcer.UNTIL)
    # The night begins with the last of them.
    self.assertEqual(announcer.SAYS[-1], (announcer.DEAL, 'AND DEAL!'))
    # Ours are on it only where it says nothing of his.
    first, last = announcer.TABLE
    spans = zip(announcer.SAYS, starts[1:], strict=False)
    self.assertEqual(
      [words for (since, words), until in spans if since < last and first < until], ['']
    )
    # A word or two at a time, that fit on a phone.
    self.assertLessEqual(max(len(words) for _second, words in announcer.SAYS), 18)


class DemoTest(unittest.TestCase):
  def test_the_whole_night_in_a_few_minutes(self):
    start = datetime(2026, 12, 30, 9)
    long = demo.ends(start) - start
    self.assertTrue(minutes(6) < long < minutes(8.5), long)
    seen, at = [], start
    while at < demo.ends(start):
      night = demo.at(start, at)
      act = poker_tv.act_at(at, night.times, night.status, night.closed)
      self.assertIsNotNone(act, at - start)
      if act not in seen:
        # A jump to it starts there.
        self.assertEqual(demo.start_of(act, at), start)
        seen.append(act)
      at += timedelta(seconds=1)
    self.assertEqual(seen, list(poker_tv.ACTS))

  def test_the_table_waits_for_the_announcer(self):
    long = announcer.UNTIL - announcer.FROM
    self.assertTrue(long < demo.FINAL < long + 10)
    # They have all sat down by then, and nothing happens until he is done.
    self.assertEqual(
      {kind for second, kind, _who in demo.SCRIPT if second < demo.FINAL}, {poker.BUY_IN}
    )
    self.assertLess(max(second for second, *_ in demo.SCRIPT if second < demo.FINAL), 10)
    self.assertLess(max(second for second, *_ in demo.SCRIPT), demo.ROOM)

  def test_its_game_has_everything(self):
    start = datetime(2026, 12, 30, 9)
    end = demo.at(start, demo.ends(start) - timedelta(seconds=1))
    self.assertEqual(
      {event.what for event in poker_tv.events(end.actions)},
      {poker_tv.SITS, poker_tv.MORE, poker_tv.BUSTED, poker_tv.LEAVES},
    )
    self.assertTrue(poker_tv.champion(end.players, end.actions))
    self.assertTrue(all(seat.state == 'out' for seat in poker_tv.seats(end.players, end.actions)))
    self.assertLessEqual({key for key, _elo in demo.TABLE}, set(poker_cast.BY_KEY))
    # Every act of it has its cookie, or nobody would find the one of the night.
    found = poker_cookies.rounds('demo', end.times, end.times.starts, end.closed, demo.PACE)
    self.assertGreater(len(found), 3)
    # The clock on the wall only goes forward.
    walls = [second for second, _wall in demo.CHAPTERS]
    self.assertEqual(walls, sorted(walls))
    self.assertEqual(
      [wall for _s, wall in demo.CHAPTERS], sorted(wall for _s, wall in demo.CHAPTERS)
    )


if __name__ == '__main__':
  unittest.main()
