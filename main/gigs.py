"""A band on Poures TV: its concerts, a line in chalk, and a show at half-time. Tennis has no
half-time, so the channel has made one: the first break between two sets of a live match.

The band is the one of band.py, whose file has its name and its songs. The music director runs
all of this from a room of their own (control/backstage.py): nothing is on the channel before
they put it there, and one tap takes it down again.

A concert has one of three STAGES. One with a day is real: it says when, may have a link for
the tickets, and comes down by itself once the day is over. One without a day plays in
another universe and says that too, so that nobody goes to look for it: its poster is a
plan, white lines on blue.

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
# When one of another universe is, for the back of a T-shirt.
NEVER = '30.02', '31.04', '31.06', '31.09', '31.11', '32.12'
MOST = 12  # concerts at once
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
  """A new concert from what was typed: {id, stage, where, day, url}, or Wrong."""
  where, day, url = one_line(values.get('where'), WHERE), values.get('day'), values.get('url')
  if values.get('stage') not in STAGES or not where:
    raise Wrong('Γράψε και πού παίζετε.')
  try:
    day = datetime.date.fromisoformat(day) if day else None
  except ValueError:
    raise Wrong('Αυτή η μέρα δεν υπάρχει.') from None
  if day and day < today:
    raise Wrong('Αυτή η μέρα πέρασε. Για συναυλία στο παρελθόν θέλει άλλη μηχανή.')
  url = link(url)
  return {
    'id': uuid.uuid4().hex[:8],
    'stage': values['stage'],
    'where': where,
    'day': day.isoformat() if day else '',
    'url': url if day else '',  # there are no tickets for another universe
  }


def added(gigs, gig):
  """All of them with one more, or Wrong when the wall is full."""
  if len([one for one in gigs if not one.get('gone')]) >= MOST:
    raise Wrong('Ο τοίχος γέμισε. Κατέβασε πρώτα μια αφίσα.')
  return [*gigs, gig]


def taken_down(gigs, id, now):
  return [one | {'gone': now.isoformat()} if one['id'] == id else one for one in gigs]


def put_back(gigs, id):
  return [
    {key: value for key, value in one.items() if key != 'gone'} if one['id'] == id else one
    for one in gigs
  ]


def swept(gigs, today, now):
  """Without the ones that are over, and those that nobody can put back any more."""
  since = (now - BACK).isoformat()
  there = [one for one in gigs if one.get('gone', since) >= since]
  return [one for one in there if not one['day'] or day_of(one) >= today]


def coming(gigs, today):
  """The ones on the wall: the real ones by their day, and after them those of the other
  universe, the newest first."""
  there = [one for one in gigs if not one.get('gone')]
  real = [one for one in there if one['day'] and day_of(one) >= today]
  dreams = [one for one in reversed(there) if not one['day']]
  return sorted(real, key=lambda one: one['day']) + dreams


def tour(gigs, today):
  """All of them as they are on the back of a T-shirt: [(when, the concert)]."""
  found, never = [], 0
  for one in coming(gigs, today):
    if one['day']:
      found.append((day_of(one).strftime('%d.%m.%y'), one))
    else:
      found.append((NEVER[never % len(NEVER)], one))
      never += 1
  return found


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
  """Every song of the band's file that the show may have."""
  return [song for record in file['records'] for song in record['songs']]


def song_of(file, halftime):
  """The one that was picked for the show, or the first."""
  found = songs(file)
  return next((song for song in found if song['video'] == halftime.get('song')), found[0])


def is_half_time(score):
  """The first break between two sets of a match (live_score.Score)."""
  return bool(score.pause) and score.pause['kind'] == 'set' and len(score.sets) == 1
