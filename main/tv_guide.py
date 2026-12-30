"""The channels of Poures TV and what each of them has at every hour (Lipis, 2026-12-30: "what's
on TV, different channels", "normal times for different events", "the TV is gonna be like
running all the time").

1. A channel is a day cut in zones. A zone is a few shows that go round and round, with some
   ads after each one, until the next zone begins. Nobody picks a show: they skip the ads, ask
   for more of them or turn to another channel, and that is all there is.
2. The hours are those of whoever watches. The page of the programme is turned by the browser
   (site/tv-programme.ts), so breakfast is at breakfast in Thessaloniki and in New York.
3. After midnight there are only ads and the week that was. Tennis has the afternoons and the
   evenings, and before that there is something for the kids, the cats and whoever is hungry.
4. Whatever comes back, comes back at the same time (Lipis, the same day: "have shows like
   specific times"): at seven, every evening, what the next match can end, at eight the news,
   and on Sunday the week from its beginning. A show for one day of the week says so under
   the set, so that somebody can wait for it.
5. Whoever has had enough tennis turns to New York with one tap, and that is where their TV
   opens the next time. It is their own browser that remembers it. Poker is for us alone
   (Lipis, the same day: "nothing public. Underground, think underground"), so to anybody else
   that channel isn't there, and the same tap takes them to the other clubs. It is the last
   one, and nobody misses a number.
6. The kids have a channel of their own, without an ad on it (Lipis, 2026-12-30: "let's
   introduce the kids channel"). It goes to bed before nine, except on the last night of the
   year.

What is in a show is in control/tv_shows.py and control/tv_kids.py. One with nothing to tell isn't on, and nobody
notices: the programme closes the gap by itself. So a show that is only for some weeks of the
year, or that somebody else fills in now and then, is just one more name in here.

Plain module: no App Engine imports. Tests in tests/tv_guide_test.py."""

from collections import namedtuple

# start: the hour that it begins. shows: names of tv_shows.SHOWS, in the order they go round.
# ads: how many after each. days: only on these, as Python counts them (Monday is 0), and
# every day without any. date: only on this one, (month, day), and then nothing but the zones
# of that date is on.
Zone = namedtuple('Zone', 'start title shows ads days date', defaults=(3, None, None))

# key: what the browser knows it by, and its colours (tv-shows.css). address: what comes after
# /tv/, nothing for the first one. is_closed: only for us (User.in_crew).
Channel = namedtuple('Channel', 'key name address zones is_closed', defaults=(False,))

FRIDAY, SATURDAY, SUNDAY = 4, 5, 6
WEEKEND = (FRIDAY, SATURDAY)

TENNIS, CLUBS, KIDS = 'tennis', 'clubs', 'kids'
CINEMA, SHOP, NEW_YORK = 'cinema', 'shop', 'new-york'
NEW_YEARS_EVE = (12, 31)

CHANNELS = (
  Channel(
    TENNIS,
    'Poures TV',
    '',
    (
      Zone(0, 'Μετά τα μεσάνυχτα', ('week',), 7),
      Zone(6, 'Πρωινό με πατάτα', ('morning', 'news', 'archive'), 2),
      Zone(9, 'Άγρια ζωή', ('wild', 'cats', 'archive'), 2),
      Zone(11, 'Πριν από το φαγητό', ('highlights', 'wild', 'paparazzi')),
      Zone(13, 'Στο τραπέζι', ('dinner', 'news', 'rivals')),
      Zone(15, 'Απόγευμα με παπαράτσι', ('paparazzi', 'camps', 'press', 'off-season', 'beach')),
      Zone(17, 'Η ώρα του σπορ', ('finals', 'ski', 'highlights', 'event', 'rivals', 'archive')),
      Zone(19, 'Match point', ('decider', 'highlights', 'rivals', 'event')),
      Zone(20, 'Το δελτίο των οκτώ', ('news', 'decider', 'press', 'dinner', 'champion')),
      Zone(
        21,
        'Prime time',
        ('finals', 'highlights', 'camps', 'event', 'paparazzi', 'champion', 'never', 'sequel'),
      ),
      Zone(
        21,
        'Πατατική Κυριακή',
        ('week', 'decider', 'highlights', 'press', 'finals', 'event'),
        3,
        (SUNDAY,),
      ),
      Zone(23, 'Singles & Mingles', ('mingles', 'music', 'press', 'music'), 4),
      Zone(23, 'Πάρτι', ('music', 'mingles', 'music', 'cats'), 3, WEEKEND),
    ),
  ),
  Channel(
    CLUBS,
    'Poures TV 2',
    '2',
    (
      Zone(0, 'Ποιος κοιμάται;', ('vhs', 'chess'), 5),
      Zone(7, 'Τρέξε πρώτα', ('running', 'riding', 'ski')),
      Zone(7, 'Κυριακάτικη βόλτα', ('riding', 'running', 'ski'), 3, (SUNDAY,)),
      Zone(12, 'Χωρίς ιδρώτα', ('chess', 'champion', 'riding')),
      Zone(17, 'Όλα τα club', ('running', 'chess', 'riding', 'champion', 'vhs')),
      Zone(21, 'Βραδιά σκάκι', ('champion', 'chess', 'vhs')),
    ),
  ),
  Channel(
    KIDS,
    'Πουρεδάκια',
    'kids',
    (
      Zone(0, 'Καληνύχτα', ('bed',), 0),
      Zone(7, 'Ξύπνα, ξύπνα!', ('dance', 'colours', 'count'), 0),
      Zone(10, 'Τι είναι αυτό;', ('hide', 'kids', 'cats'), 0),
      Zone(13, 'Παιχνίδι', ('count', 'dance', 'hide'), 0),
      Zone(15, 'Ώρες κοινής ησυχίας', ('bed', 'sheep'), 0),
      Zone(17, 'Παιχνίδι ξανά', ('dance', 'colours', 'kids', 'count', 'hide', 'cats'), 0),
      Zone(20, 'Ώρα για ύπνο', ('sleeps', 'sheep', 'kids'), 0),
      Zone(21, 'Καληνύχτα', ('bed',), 0),
      Zone(0, 'Καληνύχτα', ('bed',), 0, date=NEW_YEARS_EVE),
      Zone(7, 'Πού είναι μεσάνυχτα;', ('midnight', 'dance', 'colours'), 0, date=NEW_YEARS_EVE),
      Zone(12, 'Πού είναι μεσάνυχτα;', ('midnight', 'count', 'hide'), 0, date=NEW_YEARS_EVE),
      Zone(17, 'Ώσπου να αλλάξει ο χρόνος', ('midnight', 'dance'), 0, date=NEW_YEARS_EVE),
      Zone(22, 'Λίγο ακόμα!', ('midnight',), 0, date=NEW_YEARS_EVE),
    ),
  ),
  Channel(
    CINEMA,
    'Σινεμά',
    'cinema',
    (
      Zone(0, 'Μεταμεσονύκτια προβολή', ('bagel', 'gang', 'never', 'chips'), 2),
      Zone(10, 'Απογευματινή παράσταση', ('event', 'off-season', 'comeback', 'sequel', 'never'), 2),
      Zone(
        20,
        'Βραδινή προβολή',
        ('never', 'event', 'sequel', 'chips', 'gang', 'comeback', 'bagel'),
        2,
      ),
      Zone(
        20,
        'Σαββατιάτικη πρεμιέρα',
        ('event', 'chips', 'sequel', 'never', 'gang', 'bagel'),
        1,
        (SATURDAY,),
      ),
    ),
  ),
  # The one for whoever wants more ads.
  Channel(SHOP, 'Τηλεαγορά', 'shop', (Zone(0, 'Ανοιχτά όλο το 24ωρο', ()),)),
  Channel(
    NEW_YORK,
    'New York',
    'new-york',
    (
      Zone(0, 'Κάτω από τον δρόμο', ('table', 'faces', 'street')),
      Zone(7, 'Η πόλη ξυπνάει', ('street', 'faces', 'chips')),
      Zone(19, 'Νύχτα στη Νέα Υόρκη', ('faces', 'table', 'chips', 'street', 'gang')),
    ),
    is_closed=True,
  ),
)
BY_KEY = {channel.key: channel for channel in CHANNELS}
BY_ADDRESS = {channel.address: channel for channel in CHANNELS}


def channels_for(in_crew):
  """What there is to turn to. in_crew: whether whoever watches is one of us."""
  return [channel for channel in CHANNELS if in_crew or not channel.is_closed]


def away_from_tennis(in_crew):
  """Where the tap for whoever has had enough of it goes."""
  return BY_KEY[NEW_YORK if in_crew else CLUBS]


def number_of(channel):
  """What they press for it, as on every TV."""
  return CHANNELS.index(channel) + 1


def zones_of(channel, day, date=None):
  """The zones of a day, in their order. day: as in WEEKEND. date: (month, day). Of two that
  begin together the one that is only for some days wins on them."""
  found = {zone.start: zone for zone in channel.zones if zone.date and zone.date == date}
  for zone in channel.zones if not found else ():
    if zone.date:
      continue
    if zone.days is None:
      found.setdefault(zone.start, zone)
    elif day in zone.days:
      found[zone.start] = zone
  return [found[start] for start in sorted(found)]


def zone_at(channel, day, hour, date=None):
  return [zone for zone in zones_of(channel, day, date) if zone.start <= hour][-1]


def for_page(channels, on, say, address_of):
  """The channels as the browser takes them, with the shows that are on(name) today. say:
  what puts a text in the language of the page."""
  return [
    {
      'key': channel.key,
      'number': number_of(channel),
      'name': say(channel.name),
      'href': address_of(channel),
      'zones': [
        {
          'start': zone.start,
          'title': say(zone.title),
          'shows': [name for name in zone.shows if on(name)],
          'ads': zone.ads,
          # The browser's Sunday is 0.
          'days': [(day + 1) % 7 for day in zone.days] if zone.days else None,
          'date': '%d-%d' % zone.date if zone.date else None,
        }
        for zone in channel.zones
      ],
    }
    for channel in channels
  ]
