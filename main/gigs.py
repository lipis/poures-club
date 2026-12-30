"""A band on Poures TV: its concerts, a line in chalk, and a show at half-time. Tennis has no
half-time, so the channel has made one: the first break between two sets of a live match.

The band is the one of band.py, whose file has its name and its songs. The music director runs
all of this from a room of their own (control/backstage.py): nothing is on the channel before
they put it there, and one tap takes it down again.

A concert has one of three STAGES. One with a day is real: it says when, may have a link for
the tickets, and comes down by itself once the day is over. One without a day plays in
another universe and says that too, so that nobody goes to look for it: its poster is a
plan, white lines on blue.

A real one that is over is history. It never comes back on the channel, but it stays on the
page of the tour (control/band_tour.py), and so do those from before that the band writes down
itself. There whoever is coming says so, with one tap, and once the night is over that tap
means that they were there: it is on the back of their T-shirt (tour_shirt.py).

On the channel each is a spot like all the others (control/gigs.py). Here are the rules, with
plain values in and out. model.Backstage keeps them."""

import collections
import datetime
import re
import uuid

# key: also the name of its drawing (templates/macro/gigs.html). The rest is in Greek, for
# gettext(): what it is called in the room, how a poster calls it, what a poster says under
# it, and an example of a place.
Stage = collections.namedtuple('Stage', 'key name kind note example')
STAGES = {
  one.key: one
  for one in (
    Stage(
      'pub',
      'Σε pub, a cappella',
      'A cappella',
      'Χωρίς ενισχυτές. Με μπίρες.',
      'Η pub της γειτονιάς',
    ),
    Stage(
      'festival',
      'Σε φεστιβάλ',
      'Φεστιβάλ',
      'Πάρε καπέλο, κουβέρτα και παρέα.',
      'Στην παραλία, δίπλα στο κύμα',
    ),
    Stage(
      'stadium',
      'Σε στάδιο',
      'Στο στάδιο',
      'Έλα νωρίς, να είσαι μπροστά.',
      'Το μεγάλο στάδιο',
    ),
  )
}
LATELY = 8  # nights that are over, on the T-shirt of the band's own page
# When one of another universe is, for the back of that one.
NEVER = '30.02', '31.04', '31.06', '31.09', '31.11', '32.12'
MOST = 12  # concerts on the wall at once
MOST_PAST = 60  # and of those that are over
FIRST = datetime.date(1954, 7, 5)  # that somebody played rock: "That's All Right", in Memphis
WHERE = 40  # letters of a place
LINE = 90  # letters in chalk
CHALK = datetime.timedelta(hours=24)  # and it is wiped
TURN = 4  # minutes that a poster is up when there are more of them
BACK = datetime.timedelta(hours=1)  # for as long whoever took one down can put it back

# For whoever has the chalk in their hand and nothing to write: a scientist, a philosopher and a
# rock star would say it like this.
IDEAS = (
  'Σκέφτομαι, άρα παίζω.',
  'Ένα ξέρω, ότι δεν ξέρω τους στίχους.',
  'Δεν μπαίνεις δύο φορές στην ίδια συναυλία.',
  'Όλα είναι σχετικά, εκτός από το σολ.',
  'E = mc², και λίγο reverb.',
  'Το πείραμα πέτυχε. Ο ντράμερ ζει.',
)


class Wrong(ValueError):
  """What they typed can't go on a poster. It says why, in Greek for gettext()."""


def one_line(text, most):
  return ' '.join((text or '').split())[:most].strip()


def day_of(gig):
  return datetime.date.fromisoformat(gig['day']) if gig['day'] else None


def link(url):
  """Where the tickets are, '' for nowhere, or Wrong."""
  url = (url or '').strip()
  if not url:
    return ''
  if '://' not in url:
    url = 'https://' + url
  if not re.fullmatch(r'https://[\w-]+(\.[\w-]+)+([/?#]\S*)?', url) or len(url) > 300:
    raise Wrong('Το link δεν είναι σωστό. Αρχίζει από https://')
  return url


def clean(values, today):
  """A new concert from what was typed: {id, stage, where, day, url}, or Wrong. One that is over
  already is as good as one that is coming."""
  where, day, url = one_line(values.get('where'), WHERE), values.get('day'), values.get('url')
  if values.get('stage') not in STAGES or not where:
    raise Wrong('Γράψε και πού παίζετε.')
  try:
    day = datetime.date.fromisoformat(day) if day else None
  except ValueError:
    raise Wrong('Αυτή η μέρα δεν υπάρχει.') from None
  if day and day < FIRST:
    raise Wrong('Τότε δεν είχε βγει ακόμα το rock.')
  return {
    'id': uuid.uuid4().hex[:8],
    'stage': values['stage'],
    'where': where,
    'day': day.isoformat() if day else '',
    # There are no tickets for another universe, nor for the past.
    'url': link(url) if day and day >= today else '',
  }


def added(gigs, gig, today):
  """All of them with one more, or Wrong when there is no room for it. The same one twice is one.
  Whoever was coming to one that has just been taken down is coming to the one that goes up
  for the same day: somebody has only written it better."""
  same = lambda one: all(one[key] == gig[key] for key in ('stage', 'where', 'day'))
  if any(same(one) for one in gigs if not one.get('gone')):
    return gigs
  if is_over(gig, today):
    if len(past(gigs, today)) >= MOST_PAST:
      raise Wrong('Η ιστορία γέμισε. Βγάλε πρώτα μια βραδιά.')
  elif len(coming(gigs, today)) >= MOST:
    raise Wrong('Ο τοίχος γέμισε. Κατέβασε πρώτα μια αφίσα.')
  before = [one for one in gigs if one.get('gone') and one['day'] == gig['day'] != '']
  return [*gigs, gig | {'fans': before[-1].get('fans', [])} if before else gig]


def taken_down(gigs, id, now):
  return [one | {'gone': now.isoformat()} if one['id'] == id else one for one in gigs]


def put_back(gigs, id):
  return [
    {key: value for key, value in one.items() if key != 'gone'} if one['id'] == id else one
    for one in gigs
  ]


def swept(gigs, now):
  """Without those that nobody can put back any more."""
  since = (now - BACK).isoformat()
  return [one for one in gigs if one.get('gone', since) >= since]


def is_over(gig, today):
  return bool(gig['day']) and day_of(gig) < today


def coming(gigs, today):
  """The ones on the wall: the real ones by their day, and after them those of the other
  universe, the newest first."""
  there = [one for one in gigs if not one.get('gone') and not is_over(one, today)]
  real = [one for one in there if one['day']]
  dreams = [one for one in reversed(there) if not one['day']]
  return sorted(real, key=lambda one: one['day']) + dreams


def past(gigs, today):
  """The real ones that are over, the last one first."""
  there = [one for one in gigs if not one.get('gone') and is_over(one, today)]
  return sorted(there, key=lambda one: one['day'], reverse=True)


def known(file, gigs):
  """The ones of the past that the file of the band has and nobody has written down yet, for one
  tap each, the last one first."""
  days = {one['day'] for one in gigs if not one.get('gone')}
  found = [one for one in file.get('gigs', ()) if one['day'] not in days]
  return sorted(found, key=lambda one: one['day'], reverse=True)


def tour(gigs, today):
  """All of them as they are on the back of a T-shirt, the last few nights before those that
  are coming: [(when, the concert)]."""
  found, never = [], 0
  for one in past(gigs, today)[:LATELY][::-1] + coming(gigs, today):
    if one['day']:
      found.append((day_of(one).strftime('%d.%m.%y'), one))
    else:
      found.append((NEVER[never % len(NEVER)], one))
      never += 1
  return found


###############################################################################
# Whoever goes to them, by the id of their account
###############################################################################
def told(gigs, id, who, there):
  """The same with somebody at a concert, or without them."""

  def fans(one):
    rest = [fan for fan in one.get('fans', ()) if fan != who]
    return [*rest, who] if there else rest

  return [one | {'fans': fans(one)} if one['id'] == id and one['day'] else one for one in gigs]


def nights(gigs, who, today):
  """The ones that somebody was at, for the back of their T-shirt: [(day, where)]."""
  return [(day_of(one), one['where']) for one in past(gigs, today) if who in one.get('fans', ())]


def without(gigs, gone, kept=None):
  """The same without the accounts that are `gone`. When they were all of one person, the one
  that they have `kept` was where any of them was."""

  def fans(one):
    there = [kept if fan in gone else fan for fan in one.get('fans', ())]
    return [fan for fan in dict.fromkeys(there) if fan]

  return [one | {'fans': fans(one)} if one.get('fans') else one for one in gigs]


###############################################################################
# On the channel
###############################################################################
def on_the_wall(gigs, today, now):
  """Whose poster is up at this minute, or None. They take turns, and one that is tonight
  has every other turn."""
  found = coming(gigs, today)
  if not found:
    return None
  turn = int(now.timestamp()) // 60 // TURN
  if found[0]['day'] != today.isoformat() or len(found) == 1:
    return found[turn % len(found)]
  return found[turn // 2 % len(found)] if turn % 2 else found[0]


def chalk(line, now):
  """What is on the blackboard: {text, at, own}, or None once it is wiped. own: it is by
  whoever the page of the band is about."""
  if not line or line.get('gone') or hours_left(line, now) <= 0:
    return None
  return line


def hours_left(line, now):
  """Until the blackboard wipes itself."""
  return (datetime.datetime.fromisoformat(line['at']) + CHALK - now) / datetime.timedelta(hours=1)


def songs(file):
  """Every song of the band's file."""
  return [song for record in file['records'] for song in record['songs']]


def is_half_time(score):
  """The first break between two sets of a match (live_score.Score)."""
  return bool(score.pause) and score.pause['kind'] == 'set' and len(score.sets) == 1
