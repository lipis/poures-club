"""The shows of the kids' channel of Poures TV (tv_guide.KIDS). How a show is made is in
tv_shows.py, and the first two of these are on the first channel too, in the morning.

It is for small children. So there is nobody of ours in it, only the potato, and no ads, no
bets, no scores and no poker. Nobody has to know how to read, nothing asks them for
anything, and what they touch only does something funny. At night the potato sleeps, and so
does the channel.

On the last day of the year it waits for midnight, and it doesn't have to wait long: on the
hour it is midnight somewhere, in Australia after lunch and in India before bedtime. So
whoever goes to bed early has had a new year too, and whoever doesn't gets their own at
twelve (midnights(), site/tv-programme.ts). The countdown is macro/kids_countdown.html."""

from datetime import date
from datetime import datetime
from datetime import UTC
from zoneinfo import ZoneInfo

from i18n import gettext as _

from .tv_shows import dice_of
from .tv_shows import scene
from .tv_shows import show

# Why things are the way they are, for whoever still asks: (what the picture is, its words).
# One a day.
LESSONS = (
  (
    'Γιατί 15, 30, 40;',
    ('clock-fill', 'Λένε ότι μετρούσαν με τον δείκτη ενός ρολογιού: 15, 30, 45.'),
    ('scissors', 'Το 45 ήταν μεγάλη λέξη για να τη φωνάζεις λαχανιασμένος. Έμεινε το 40.'),
    ('arrow-repeat', 'Και αν είναι 40–40; Τότε κανείς δεν πάει σπίτι του.'),
  ),
  (
    'Γιατί έχει χνούδι η μπάλα;',
    ('wind', 'Για να μη βιάζεται. Το χνούδι πιάνει τον αέρα και την κρατάει λίγο πίσω.'),
    ('arrow-clockwise', 'Πιάνεται και στις χορδές, κι έτσι παίρνει φάλτσα.'),
    ('emoji-smile-fill', 'Η πατάτα δεν έχει χνούδι. Γι’ αυτό δεν παίζουμε με πατάτες.'),
  ),
  (
    'Πώς πάει το άλογο;',
    ('arrow-90deg-right', 'Δύο τετράγωνα μπροστά και ένα στο πλάι. Σαν να ξέχασε κάτι.'),
    ('arrows-move', 'Είναι το μόνο που πηδάει πάνω από τους άλλους.'),
    ('question-lg', 'Κανείς δεν ξέρει γιατί το λέμε άλογο και είναι μόνο το κεφάλι.'),
  ),
  (
    'Γιατί 42 χιλιόμετρα και 195 μέτρα;',
    ('geo-alt-fill', 'Στο Λονδίνο, το 1908, η εκκίνηση ήταν μπροστά σε ένα κάστρο.'),
    ('gem', 'Και ο τερματισμός μπροστά στη θέση της βασίλισσας. Τόσο βγήκε.'),
    ('emoji-dizzy-fill', 'Από τότε, αυτά τα 195 μέτρα τα πληρώνουν όλοι.'),
  ),
)


@show('kids', 'Η πατάτα εξηγεί', 'KIDS', 'balloon-fill')
def kids(viewer):
  why, *because = LESSONS[viewer.today.toordinal() % len(LESSONS)]
  yield scene('kids', 6, line=_(why), head=_(why), text='', icon='')
  for icon, text in because:
    yield scene('kids', 9, line=_(text), head='', text=_(text), icon=icon)


@show('cats', 'Η ώρα της γάτας', 'PETS', 'heart-fill')
def cats(viewer):
  """A ball that goes from left to right. Turn the screen to the cat."""
  yield scene(
    'cat',
    16,
    line=_('Πρόγραμμα για γάτες. Οι υπόλοιποι κάντε λίγη υπομονή.'),
    what='ball',
    text=_('Πρόγραμμα για γάτες'),
  )
  yield scene(
    'cat',
    9,
    line=_('Και για σκύλους: την πέταξε κάποιος. Πιάσ’ την!'),
    what='throw',
    text=_('Και για σκύλους'),
  )


# The colours of the potato: its skin, the light on it and its eyes, as macro/potato.html
# has them, and what is behind it.
COLOURS = (
  ('Κόκκινο', ('#fa5252', '#ff8787', '#a61e4d'), 'red'),
  ('Μπλε', ('#339af0', '#74c0fc', '#1864ab'), 'blue'),
  ('Πράσινο', ('#51cf66', '#8ce99a', '#2b8a3e'), 'green'),
  ('Κίτρινο', ('#fcc419', '#ffe066', '#e67700'), 'yellow'),
  ('Ροζ', ('#f783ac', '#faa2c1', '#a61e4d'), 'pink'),
  ('Μωβ', ('#9775fa', '#b197fc', '#5f3dc4'), 'violet'),
  ('Πορτοκαλί', ('#ff922b', '#ffc078', '#d9480f'), 'orange'),
)

# (an icon of Bootstrap Icons, what it is, its colour): in the dark first, and then not.
THINGS = (
  ('rocket-takeoff-fill', 'Πύραυλος', 'red'),
  ('bicycle', 'Ποδηλατάκι', 'blue'),
  ('airplane-fill', 'Αεροπλάνο', 'cyan'),
  ('umbrella-fill', 'Ομπρέλα', 'pink'),
  ('tree-fill', 'Δέντρο', 'green'),
  ('cake2-fill', 'Τούρτα', 'pink'),
  ('car-front-fill', 'Αυτοκίνητο', 'red'),
  ('train-front-fill', 'Τρένο', 'indigo'),
  ('bug-fill', 'Ζουζούνι', 'lime'),
  ('balloon-fill', 'Μπαλόνι', 'violet'),
  ('house-fill', 'Σπίτι', 'orange'),
  ('sun-fill', 'Ήλιος', 'yellow'),
  ('snow2', 'Χιόνι', 'blue'),
  ('trophy-fill', 'Κύπελλο', 'yellow'),
  ('flower1', 'Λουλούδι', 'grape'),
  ('cup-hot-fill', 'Κακάο', 'orange'),
)
TO_COUNT = ('star-fill', 'balloon-fill', 'heart-fill', 'gift-fill', 'flower1', 'bell-fill')
# What it puts on to dance (macro/potato.html).
DRESSES = ('tennis', 'marathon', 'cycling', 'chess', 'tv', 'academy', 'champ', 'year')

# The last day of the year: what comes first, from the one end of the world to the other.
# (a time zone, a flag). One place for each hour, and India because it is so many people.
MIDNIGHTS = (
  ('Pacific/Kiritimati', 'ki'),
  ('Pacific/Auckland', 'nz'),
  ('Pacific/Fiji', 'fj'),
  ('Australia/Sydney', 'au'),
  ('Pacific/Port_Moresby', 'pg'),
  ('Asia/Tokyo', 'jp'),
  ('Asia/Shanghai', 'cn'),
  ('Asia/Bangkok', 'th'),
  ('Asia/Dhaka', 'bd'),
  ('Asia/Kolkata', 'in'),
  ('Asia/Karachi', 'pk'),
  ('Asia/Dubai', 'ae'),
  ('Africa/Nairobi', 'ke'),
  ('Europe/Athens', 'gr'),
  ('Europe/Copenhagen', 'dk'),
  ('Europe/Lisbon', 'pt'),
  ('Atlantic/Cape_Verde', 'cv'),
  ('America/Nuuk', 'gl'),
  ('America/Sao_Paulo', 'br'),
  ('America/Santo_Domingo', 'do'),
  ('America/New_York', 'us'),
  ('America/Mexico_City', 'mx'),
  ('America/Whitehorse', 'ca'),
)


def next_year(today):
  """The year that comes, or the one that has just come."""
  return today.year + (today.month == 12)


def midnights(today):
  """[(the moment in UTC, the flag of the place)] around New Year, the first one first, and
  nothing in the rest of the year."""
  if (today.month, today.day) not in ((12, 30), (12, 31), (1, 1)):
    return []
  first = date(next_year(today), 1, 1)
  found = []
  for zone, flag in MIDNIGHTS:
    at = datetime(first.year, 1, 1, tzinfo=ZoneInfo(zone)).astimezone(UTC)
    found.append((at.strftime('%Y-%m-%dT%H:%M:%SZ'), flag))
  return sorted(found)


@show('dance', 'Η πατάτα χορεύει', 'DANCE', 'music-note-beamed')
def dance(viewer):
  """Five potatoes in a row, each dressed for something else."""
  chosen = dice_of(viewer, 'dance').sample(DRESSES, 5)
  yield scene('dance', 14, line=_('Χορεύουμε!'), dresses=chosen)


@show('colours', 'Τα χρώματα', 'COLOURS', 'palette-fill')
def colours(viewer):
  for name, skin, back in dice_of(viewer, 'colours').sample(COLOURS, 4):
    yield scene('colour', 7, line=_(name), head=_(name), skin=skin, back=back)


@show('hide', 'Τι είναι αυτό;', 'GUESS WHAT', 'question-diamond-fill')
def hide(viewer):
  """In the dark for some seconds, for whoever wants to shout it first."""
  for icon, name, color in dice_of(viewer, 'hide').sample(THINGS, 4):
    yield scene('hide', 9, line=_('Τι είναι αυτό;'), icon=icon, head=_(name), color=color)


@show('count', 'Μετράμε', 'COUNT', '123')
def count(viewer):
  """Slowly, one by one, up to ten."""
  dice = dice_of(viewer, 'count')
  start = dice.choice((1, 4, 7))
  for number in range(start, start + 4):
    icon = TO_COUNT[(number + viewer.today.toordinal()) % len(TO_COUNT)]
    yield scene('count', 5 + number // 2, line=_('Μέτρα μαζί μας'), number=number, icon=icon)


@show('sheep', 'Τα πρόβατα', 'GOOD NIGHT', 'cloud-moon-fill')
def sheep(viewer):
  """They jump over the net one after the other. Nobody has seen the last one."""
  yield scene('sheep', 40, line=_('Μέτρα τα πρόβατα'), count=9)


# The days that they ask about, every year on the same date: (month, day, what it is, its
# icon).
DAYS = (
  (1, 1, 'Πρωτοχρονιά', 'gift-fill'),
  (6, 21, 'Καλοκαίρι', 'sun-fill'),
  (12, 25, 'Χριστούγεννα', 'tree-fill'),
)
SLEEPS = 21  # as many moons fit on the screen


def next_day(today):
  """(how many sleeps are left, what it is, its icon) of the first one that comes."""
  days = [
    (date(year, month, day), name, icon)
    for year in (today.year, today.year + 1)
    for month, day, name, icon in DAYS
  ]
  day, name, icon = min(one for one in days if one[0] > today)
  return (day - today).days, name, icon


@show('sleeps', 'Πόσοι ύπνοι ακόμα;', 'SOON', 'moon-stars-fill')
def sleeps(viewer):
  """How far something nice is, in the one thing that they can count."""
  left, name, icon = next_day(viewer.today)
  yield scene(
    'sleeps',
    13,
    line=_('Πόσοι ύπνοι ακόμα;'),
    left=left,
    moons=left if left <= SLEEPS else 0,
    head=_(name),
    icon=icon,
  )


@show('bed', 'Η πατάτα κοιμάται', 'GOOD NIGHT', 'moon-stars-fill')
def bed(viewer):
  """All night long."""
  is_winter = viewer.today.month in (12, 1, 2)
  yield scene('bed', 60, line=_('Σσσς. Κοιμάται.'), is_green=not is_winter)


@show('midnight', 'Μεσάνυχτα', 'LIVE', 'stars')
def midnight(viewer):
  """The countdown. Which midnight it is for is up to the browser."""
  if midnights(viewer.today):
    yield scene(
      'midnight', 45, line=_('Πόσο μένει για τον νέο χρόνο;'), year=next_year(viewer.today)
    )
