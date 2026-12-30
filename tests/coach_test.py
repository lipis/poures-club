"""What a coach makes of the records of somebody (main/coach.py). The pages are in app_test.py."""

from datetime import date
from datetime import timedelta
import itertools
import os
import sys
import unittest

# config reads this once, when it is first imported: see tests/app_test.py.
os.environ['POURES_TESTING'] = '1'
MAIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'main')
sys.path.insert(0, MAIN)

import coach  # noqa: E402
from coach import CLIMB  # noqa: E402
from coach import FAR_RIDE  # noqa: E402
from coach import FAR_RUN  # noqa: E402
from coach import FIVE_K  # noqa: E402
from coach import FORTY_K  # noqa: E402
from coach import HALF  # noqa: E402
from coach import MARATHON  # noqa: E402
from coach import TEN_K  # noqa: E402
import garmin_club  # noqa: E402
import i18n  # noqa: E402

TODAY = date(2026, 12, 30)
OLD = 5000  # days, and nothing about today


def clock(text):
  """'1:31:35' in seconds."""
  seconds = 0
  for part in text.split(':'):
    seconds = seconds * 60 + int(part)
  return seconds


def athlete(km=None, log=None, day=400, **values):
  """Somebody with these records, by the names above: a time as it is written, or metres. day:
  how many days ago, for each on its own with (value, day) or (value, day, True) for a race."""
  records = {}
  for name, value in values.items():
    value, when, race = (
      (*value, day, False)[:3] if isinstance(value, tuple) else (value, day, False)
    )
    if isinstance(value, str):
      value = clock(value)
    records[getattr(coach, name)] = coach.Record(value, TODAY - timedelta(when), race)
  return coach.Athlete(records, km, log)


def keys(who):
  return [kind.key for kind in coach.kinds(who)]


# One of each sort.
NOBODY = athlete()
STARTS = athlete(FIVE_K='30:10', FAR_RUN=9200)
HALFWAY = athlete(FIVE_K='25:12', TEN_K='53:10', HALF='1:58:24', FAR_RUN=21400)
MARATHONER = athlete(
  FIVE_K='20:06', TEN_K='42:04', HALF='1:31:07', MARATHON='2:58:56', FAR_RUN=42700
)
FURTHER = athlete(
  FIVE_K='21:09', HALF='1:37:28', MARATHON='3:28:48', FAR_RUN=(64200, 400, True), FAR_RIDE=162000
)
RIDER = athlete(FORTY_K='1:30:05', FAR_RIDE=88400, CLIMB=1120, km=8310)
CLIMBER = athlete(FORTY_K='1:00:05', FAR_RIDE=236400, CLIMB=3907, FAR_RUN=12500, km=65848)
LONG_AGO = athlete(FIVE_K='18:25', TEN_K='38:50', MARATHON='3:15:10', FAR_RUN=50300, day=OLD)
HILLS = coach.Log(120, 40, 31.4, {TEN_K: coach.Record(clock('45:00'), TODAY - timedelta(50))})
TRAIL = athlete(FIVE_K='18:25', FAR_RUN=50300, FAR_RIDE=231000, CLIMB=3105, day=OLD, log=HILLS)
EVERYBODY = [STARTS, HALFWAY, MARATHONER, FURTHER, RIDER, CLIMBER, LONG_AGO, TRAIL]


class ShapeTest(unittest.TestCase):
  def test_what_a_time_is_worth(self):
    # The row of 50 in the tables of Jack Daniels.
    for type_id, time in (
      (FIVE_K, '19:57'),
      (TEN_K, '41:21'),
      (HALF, '1:31:35'),
      (MARATHON, '3:10:49'),
    ):
      metres = coach.LENGTHS[type_id]
      self.assertAlmostEqual(coach.level(metres, clock(time)), 50, delta=0.1)
      self.assertAlmostEqual(coach.seconds_for(50, metres), clock(time), delta=clock(time) * 0.002)
    for part, time in ((coach.STEADY, '4:15'), (coach.FAST, '3:55'), (coach.QUICK, '3:38')):
      self.assertAlmostEqual(coach.pace(50, part), clock(time), delta=4)
    self.assertGreater(coach.level(5000, 1000), coach.level(5000, 1100))
    fast, slow = (coach.pace(50, part) for part in coach.EASY)
    self.assertLess(coach.pace(50, coach.STEADY), fast)
    self.assertLess(fast, slow)

  def test_only_what_is_new_says_how_they_are_today(self):
    self.assertIsNone(coach.shape(LONG_AGO, TODAY))
    self.assertIsNone(coach.shape(RIDER, TODAY))
    self.assertEqual(coach.shape(MARATHONER, TODAY).by, MARATHON)
    # Out of the best inside the last two years, for whoever has a log.
    self.assertEqual(coach.shape(TRAIL, TODAY).by, TEN_K)
    self.assertAlmostEqual(coach.shape(TRAIL, TODAY).worth, coach.level(10000, 2700))
    # A marathon takes longer than a shorter run promises.
    form = coach.Shape(50, FIVE_K)
    self.assertAlmostEqual(coach.time_today(form, MARATHON), clock('3:10:49') * 1.05, delta=30)
    self.assertAlmostEqual(
      coach.time_today(form._replace(by=MARATHON), MARATHON), clock('3:10:49'), delta=30
    )

  def test_the_log_is_of_the_last_two_years(self):
    def row(days, metres, **more):
      at = (TODAY - timedelta(days)).isoformat() + 'T08:00:00'
      return {'at': at, 'm': metres, 'best': {}, **more}

    runs = [
      row(10, 10000, up=300, best={'5000': 1500}),
      row(20, 10000, up=100, best={'5000': 1400, '10000': 3000}),
    ]
    old = row(800, 42195, up=9000, best={'5000': 900})
    log = coach.log_of([*runs, old], [row(5, 60000)], TODAY)
    self.assertEqual((log.runs, log.rides, log.climb), (2, 1, 20))
    self.assertEqual(
      {key: best.value for key, best in log.bests.items()}, {FIVE_K: 1400, TEN_K: 3000}
    )
    self.assertEqual(log.bests[FIVE_K].date, TODAY - timedelta(20))
    self.assertEqual(coach.log_of([], [row(5, 60000)], TODAY).climb, 0)
    self.assertIsNone(coach.log_of([old], [], TODAY))

  def test_a_record_as_garmin_has_it(self):
    record = coach.record_of(
      {'value': 1206.4, 'date': '2026-10-11', 'race': True, 'name': 'Secret'}
    )
    self.assertEqual(record, coach.Record(1206.4, date(2026, 10, 11), True))
    self.assertEqual(coach.record_of({'value': 5}), coach.Record(5, None, False))


class KindsTest(unittest.TestCase):
  def test_who_is_what(self):
    for who, expected in (
      (NOBODY, []),
      (STARTS, ['runner']),
      (HALFWAY, ['half']),
      (MARATHONER, ['marathon']),
      (RIDER, ['rider']),
      (CLIMBER, ['climber', 'runner']),
      (FURTHER, ['ultra', 'rider']),
      (LONG_AGO, ['ultra']),
      (TRAIL, ['trail', 'climber']),
    ):
      self.assertEqual(keys(who), expected)
      self.assertEqual(coach.is_rider(who), expected[:1] in (['rider'], ['climber']))
    # A marathon worth more than the rest of it, and more than fifty at once.
    self.assertEqual(
      keys(athlete(TEN_K='45:00', MARATHON='3:00:00', FAR_RUN=84400)), ['marathon', 'ultra']
    )
    # A ride to the shops is nothing.
    self.assertEqual(keys(athlete(FAR_RIDE=12000)), [])
    self.assertEqual(keys(athlete(FAR_RIDE=12000, FIVE_K='30:00')), ['runner'])
    # Without the furthest one, the longest of the others says how far they go.
    self.assertEqual(keys(athlete(HALF='2:00:00')), ['half'])

  def test_a_log_says_what_they_do_more(self):
    more_rides = TRAIL._replace(log=HILLS._replace(rides=400))
    self.assertEqual(keys(more_rides), ['climber', 'trail'])
    flat = TRAIL._replace(log=HILLS._replace(climb=8))
    self.assertNotIn('trail', keys(flat))

  def test_why(self):
    self.assertIsNone(coach.why(NOBODY))
    for who, expected in (
      (MARATHONER, 'Μαραθώνιος σε 2:58:56, το 2025.'),
      (CLIMBER, '3907 μ. ανάβαση σε μία βόλτα, το 2025.'),
      (FURTHER, '64.2 χλμ. σε μία έξοδο, το 2025.'),
      (STARTS, 'Ως 9.2 χλμ. τη φορά.'),
      (TRAIL, '31 μ. ανάβαση σε κάθε χιλιόμετρο, τα δύο τελευταία χρόνια.'),
      (athlete(FORTY_K='1:20:00'), 'Ποδήλατο, από 40 χλμ. και πάνω.'),
      # Further than a half marathon, and never a record over exactly that.
      (athlete(FAR_RUN=24000), 'Ως 24.0 χλμ. τη φορά.'),
    ):
      text, values = coach.why(who)
      self.assertEqual(text.format(**values), expected)
    undated = coach.Athlete({MARATHON: coach.Record(14000), FAR_RUN: coach.Record(42195)})
    self.assertEqual(coach.why(undated)[1]['year'], '–')


class GoalTest(unittest.TestCase):
  def goal(self, who):
    return coach.goal(who, TODAY)

  def test_one_goal_for_each(self):
    self.assertIsNone(self.goal(NOBODY))
    for who, why, type_id, target in (
      (STARTS, 'near', FIVE_K, clock('30:00')),
      (HALFWAY, 'near', FIVE_K, clock('25:00')),
      (MARATHONER, 'near', TEN_K, clock('42:00')),
      (RIDER, 'near', FORTY_K, clock('1:30:00')),
      (CLIMBER, 'near', FORTY_K, clock('1:00:00')),
      (LONG_AGO, 'test', FIVE_K, None),
      (athlete(FIVE_K='28:30', FAR_RUN=9200), 'first', HALF, None),
      (athlete(FIVE_K='24:40', HALF='1:57:30', FAR_RUN=21400), 'first', MARATHON, None),
      (athlete(FAR_RIDE=231000, CLIMB=2600), 'next', CLIMB, 3000),
      # What they ran lately promises more than their old marathon.
      (
        athlete(FIVE_K='19:20', MARATHON=('3:40:00', OLD), FAR_RUN=42500),
        'today',
        MARATHON,
        clock('3:15:00'),
      ),
    ):
      goal = self.goal(who)
      self.assertEqual((goal.why, goal.type_id, goal.target), (why, type_id, target))

  def test_an_old_record_is_never_near(self):
    # Five seconds from a round number, ten years ago.
    old = athlete(FIVE_K=('18:05', OLD), HALF='1:50:00', FAR_RUN=42500)
    self.assertEqual(self.goal(old), coach.Goal('next', FAR_RUN, 50000, 42500))
    # How far they go is another story.
    self.assertEqual(self.goal(TRAIL), coach.Goal('next', FAR_RUN, 60000, 50300))
    fast_once = athlete(FIVE_K='18:25', MARATHON='3:00:00', day=OLD, log=HILLS)
    self.assertEqual(self.goal(fast_once).why, 'test')
    # A rider with nothing newer goes for the next one all the same.
    self.assertEqual(self.goal(athlete(FAR_RIDE=(95000, OLD))).target, 100000)

  def test_the_words(self):
    for who, title, now in (
      (HALFWAY, '5 χλμ. κάτω από 25:00', 'Έχει 25:12. Λείπουν 13 δευτερόλεπτα.'),
      (athlete(FIVE_K='25:00'), '5 χλμ. κάτω από 25:00', 'Έχει 25:00. Λείπει 1 δευτερόλεπτο.'),
      (athlete(FAR_RIDE=95000), '100.0 χλμ. σε μία βόλτα', 'Έχει 95.0 χλμ. Λείπουν 5.0.'),
      (
        athlete(FAR_RIDE=231000, CLIMB=2600),
        '3000 μ. ανάβαση σε μία βόλτα',
        'Έχει 2600 μ. Λείπουν 400.',
      ),
      (LONG_AGO, 'Τεστ στα 5 χλμ.', 'Τα ρεκόρ είναι παλιά, και δεν λένε πού βρίσκεται σήμερα.'),
      (athlete(FAR_RUN=9200), 'Ο πρώτος ημιμαραθώνιος', 'Το πιο μακρινό ως τώρα: 9.2 χλμ.'),
    ):
      words = [text.format(**values) for text, values in coach.goal_words(self.goal(who))]
      if who == athlete(FIVE_K='25:00'):
        words = [
          text.format(**values)
          for text, values in coach.goal_words(coach.Goal('near', FIVE_K, 1500, 1500))
        ]
      self.assertEqual(words, [title, now])
    today = coach.goal_words(
      coach.Goal('today', MARATHON, clock('3:15:00'), clock('3:40:00'), clock('3:10:12'))
    )
    self.assertEqual(
      today[1][0].format(**today[1][1]), 'Έχει 3:40:00. Σήμερα βγαίνει γύρω στα 3:10:12.'
    )

  def test_how_far_they_are(self):
    for who in EVERYBODY:
      self.assertIn(coach.way(self.goal(who)), range(101))
    self.assertEqual(coach.way(coach.Goal('test', FIVE_K)), 0)
    self.assertEqual(coach.way(coach.Goal('today', FIVE_K, 1200, 1300, 1190)), 100)
    self.assertEqual(coach.way(coach.Goal('first', HALF, now=coach.LENGTHS[HALF] / 2)), 50)
    self.assertEqual(coach.way(coach.Goal('next', FAR_RIDE, 200000, 150000)), 0)
    self.assertEqual(coach.way(coach.Goal('next', FAR_RIDE, 200000, 175000)), 50)
    self.assertEqual(coach.way(coach.Goal('next', TEN_K, 2400, 2430)), 50)
    # Slower than every round number there is.
    self.assertIn(coach.way(coach.Goal('next', TEN_K, 4800, 6000)), range(101))

  def test_whoever_has_them_all_needs_no_more(self):
    self.assertIsNone(coach.next_round(FIVE_K, 700))
    self.assertIsNone(coach.next_round(CLIMB, 9000))
    self.assertIsNone(self.goal(athlete(FAR_RIDE=1200000, CLIMB=9000)))
    self.assertEqual(coach.next_round(CLIMB, 8000), 8849)


class NotesTest(unittest.TestCase):
  def told(self, who):
    return {note.advice: note for note in coach.notes(who, TODAY)}

  def test_what_the_numbers_say(self):
    self.assertEqual(coach.notes(NOBODY, TODAY), [])
    fresh = self.told(athlete(FIVE_K=('21:09', 9), HALF='1:50:00'))
    self.assertIn('Είναι σε φόρμα. Μην πειράξεις τίποτα.', fresh)
    note = fresh['Είναι σε φόρμα. Μην πειράξεις τίποτα.']
    self.assertEqual(note.values['shown'], coach.Measure(FIVE_K, clock('21:09')))
    self.assertEqual((note.type_id, note.values['date']), (FIVE_K, TODAY - timedelta(9)))
    # The short ones are worth more than the long ones, and the other way around.
    self.assertIn('Λείπουν τα μακρινά. Κυριακή πρωί, χωρίς κινητό.', fresh)
    diesel = athlete(FIVE_K='22:30', MARATHON='3:10:00')
    self.assertIn('Ντίζελ. Μια φορά τη βδομάδα ταχύτητες, να μη σκουριάσει.', self.told(diesel))
    # As good at the one as at the other, more or less, and there is nothing to say.
    even = self.told(athlete(FIVE_K='20:20', TEN_K='41:50', HALF='1:33:00', MARATHON='3:15:00'))
    for advice in (
      'Λείπουν τα μακρινά. Κυριακή πρωί, χωρίς κινητό.',
      'Ντίζελ. Μια φορά τη βδομάδα ταχύτητες, να μη σκουριάσει.',
    ):
      self.assertNotIn(advice, even)
    # With one of them from another decade it says nothing about today.
    other_life = athlete(FIVE_K=('18:00', OLD), MARATHON='4:10:00')
    self.assertNotIn('Λείπουν τα μακρινά. Κυριακή πρωί, χωρίς κινητό.', self.told(other_life))

  def test_what_is_missing(self):
    for who, advice in (
      (RIDER, 'Παπούτσια έχει; Δέκα λεπτά και βλέπουμε.'),
      (STARTS, 'Δώδεκα βδομάδες και το ξανασυζητάμε.'),
      (HALFWAY, 'Ακόμα.'),
      (MARATHONER, 'Μία Κυριακή στις δύο ρόδες. Τα γόνατα θα πουν ευχαριστώ.'),
    ):
      self.assertIn(advice, self.told(who))

  def test_the_jokes(self):
    self.assertIn('Του ζητάμε συγγνώμη.', self.told(CLIMBER))
    self.assertIn('Με τέτοιο κεφάλι δεν μαλώνεις.', self.told(FURTHER))
    self.assertIn('Τον γύρο της Γης τον έκανε. Τώρα τον ξανακάνει.', self.told(CLIMBER))
    self.assertEqual(self.told(RIDER)['Σιγά σιγά.'].values['left'], garmin_club.EARTH - 8310)
    school, grown = (self.told(athlete(FIVE_K='20:00', day=365 * years)) for years in (9, 19))
    self.assertIn('Το ρεκόρ πάει ήδη σχολείο. Καιρός για καινούργιο.', school)
    self.assertIn('Το ρεκόρ ενηλικιώθηκε. Ώρα να φύγει από το σπίτι.', grown)
    everything = athlete(
      FIVE_K=('16:00', 9),
      TEN_K=('50:00', OLD),
      MARATHON=('5:00:00', 20, True),
      FAR_RUN=90000,
      CLIMB=5000,
      km=50000,
    )
    self.assertEqual(len(coach.notes(everything, TODAY)), coach.MOST_NOTES)


class WeekTest(unittest.TestCase):
  def week(self, who):
    return coach.week(who, TODAY)

  def test_four_days_for_everybody(self):
    self.assertEqual(self.week(NOBODY), [])
    for who in EVERYBODY:
      week = self.week(who)
      self.assertEqual([one.day for one in week], [1, 3, 5, 6])
      for one in week:
        text = one.text.format(**{key: round(value) for key, value in one.values.items()})
        self.assertNotIn('{', text)

  def test_the_work_is_what_they_can_do(self):
    tuesday, thursday, saturday, sunday = self.week(MARATHONER)
    form = coach.shape(MARATHONER, TODAY)
    self.assertEqual(tuesday.values['pace'], coach.pace(form.worth, coach.FAST))
    self.assertEqual(thursday.values['pace'], coach.pace(form.worth, coach.STEADY))
    self.assertLess(saturday.values['from'], saturday.values['to'])
    self.assertLess(thursday.values['pace'], saturday.values['from'])
    # Seven tenths of the furthest, and never more than two and a half hours or thirty.
    self.assertEqual(sunday.values['km'], 30)
    slow = athlete(FIVE_K='32:00', MARATHON='5:30:00')
    self.assertLess(self.week(slow)[3].values['km'], 22)
    self.assertEqual(self.week(athlete(FAR_RUN=2000))[3].values['km'], 3)

  def test_whoever_has_only_old_records_starts_again(self):
    week = self.week(LONG_AGO)
    self.assertEqual(week[2].name, 'Τεστ')
    self.assertEqual(week[3].values, {'km': coach.START_AGAIN})
    self.assertFalse(any('pace' in one.values or 'from' in one.values for one in week))

  def test_the_easy_day_is_for_the_other_sport(self):
    self.assertIn('ποδήλατο', self.week(FURTHER)[2].text)
    self.assertIn('τρέξιμο', self.week(CLIMBER)[2].text)
    self.assertEqual(self.week(FURTHER)[2].values, {'km': 50})
    self.assertEqual(self.week(RIDER)[2].values, {})
    self.assertIn('ανηφόρα', self.week(CLIMBER)[0].text)
    self.assertEqual(self.week(TRAIL)[3].name, 'Βουνό')
    # Whole tens on a bike.
    self.assertEqual(self.week(RIDER)[3].values['km'], 50)
    self.assertEqual(self.week(CLIMBER)[3].values['km'], 140)


class TogetherTest(unittest.TestCase):
  def test_the_closest_two(self):
    def boards(club, **values):
      """The rows of each record of a club, the best first."""
      return [
        {'rows': [{'member': who, 'value': value} for who, value in values.get(key, ())]}
        for _id, key, _name, _kind in garmin_club.RECORDS[club]
      ]

    run, ride = garmin_club.RECORDS
    self.assertIsNone(coach.derby({run: boards(run), ride: boards(ride)}))
    found = coach.derby(
      {
        run: boards(
          run,
          marathon=[('ana', 12000), ('ben', 12600)],
          half=[('ben', 6000), ('ana', 6012), ('cid', 7000)],
        ),
        ride: boards(ride, climb=[('ana', 3000), ('ben', 2999)]),  # not a start line
      }
    )
    self.assertEqual(
      (found.type_id, found.one['member'], found.two['member']), (HALF, 'ben', 'ana')
    )
    # Too far apart to see each other after the start.
    far = {run: boards(run, half=[('ben', 6000), ('ana', 6600)]), ride: boards(ride)}
    self.assertIsNone(coach.derby(far))

  def test_there_is_a_line_for_every_day(self):
    self.assertEqual(
      [line.split('.')[0] for line in coach.OF_THE_DAY],
      [day.capitalize() for day in i18n.WEEKDAYS['el']],
    )


class WordsTest(unittest.TestCase):
  def test_every_text_is_in_every_language(self):
    texts = {kind.name for kind in coach.KINDS.values()} | {
      *coach.OF_THE_DAY,
      *coach.GOAL_ADVICE.values(),
    }
    crowd = [
      athlete(
        day=day,
        km=km,
        log=log,
        **{key: value for key, value in zip(names, values, strict=True) if value},
      )
      for day, km, log in (
        (9, 900, None),
        (400, 50000, HILLS),
        (OLD, None, HILLS),
        (9 * 366, 9000, None),
      )
      for names, values in (
        (('FIVE_K', 'MARATHON', 'FAR_RUN'), row)
        for row in itertools.product(
          (None, '16:00', '24:50', '31:00'),
          (None, '2:40:00', '4:58:00'),
          (None, 9000, 22000, 80000),
        )
      )
    ]
    crowd += [
      athlete(FORTY_K=forty, FAR_RIDE=far, CLIMB=climb, FAR_RUN=run, day=day)
      for forty, far, climb, run in itertools.product(
        ('1:20:20', '1:31:00'), (45000, 180000), (900, 5200), (6000, 43000)
      )
      for day in (30, OLD)
    ]
    for who in crowd + EVERYBODY:
      goal = coach.goal(who, TODAY)
      said = [coach.why(who), *(coach.goal_words(goal) if goal else [])]
      said += [(note.text, note.values) for note in coach.notes(who, TODAY)]
      said += [(one.text, one.values) for one in coach.week(who, TODAY)]
      texts |= {note.advice for note in coach.notes(who, TODAY)}
      texts |= {one.name for one in coach.week(who, TODAY)}
      for text, values in filter(None, said):
        texts.add(text)
        for words in i18n.WORDS.values():
          i18n.filled(words[text], values)
    for words in i18n.WORDS.values():
      self.assertEqual(texts - words.keys(), set())

  def test_every_icon_is_there(self):
    icons = os.path.join(MAIN, '..', 'node_modules', 'bootstrap-icons', 'icons')
    if not os.path.isdir(icons):
      self.skipTest('no node_modules')
    names = {kind.icon for kind in coach.KINDS.values()}
    names |= {
      one.icon for who in EVERYBODY for one in (*coach.notes(who, TODAY), *coach.week(who, TODAY))
    }
    self.assertEqual(
      [name for name in names if not os.path.exists(os.path.join(icons, name + '.svg'))], []
    )


if __name__ == '__main__':
  unittest.main()
