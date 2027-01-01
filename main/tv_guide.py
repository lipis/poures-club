"""The channels of Poures TV and what each of them has at every hour (Lipis, 2026-12-30: "what's
on TV, different channels", "normal times for different events", "the TV is gonna be like
running all the time").

1. A channel is a day cut in zones. A zone is a few shows that go round and round, with some
   ads after each one, until the next zone begins. Nobody picks a show: they skip the ads, ask
   for more of them or turn to another channel, and that is all there is.
2. The hours are those of whoever watches. The page of the programme is turned by the browser
   (site/tv-programme.ts), so breakfast is at breakfast in Thessaloniki and in New York.
3. Four of them have a programme, and no more (Lipis, 2026-12-31: "keep having 4 channels"): one
   with whatever is live, and with tennis before anything else for the rest of the time, one with
   everything else in one place, the one of the kids and the one that is only for us. Nobody has to
   know where something is: a TV that nobody touches goes from one to the other by itself
   (site/tv-zapping.ts). So a zone has enough shows for whoever has it on for hours. Tennis has the
   afternoons and the evenings, and before that there is something for the kids, the cats and
   whoever is hungry. After midnight there is the week that was, and more ads than at any other
   hour. The fifth one is Poures MTV, and that has no
   programme at all (Lipis, the same day: "Poures mtv that plays random segments", "non stop"):
   music all day and all night, one part of a song after the other (control/tv_mtv.py). No TV
   turns to it by itself, and none leaves it: whoever has put music on wants the music.
4. Whatever comes back, comes back at the same time (Lipis, the same day: "have shows like
   specific times"): at four a match from its first point to its last, at seven what the next
   one can end, at eight the news, at ten the final of a Slam, and on Sunday the week from its
   beginning. A show for one day of the week says so under the set, so that somebody can wait
   for it. Until there is a match with all of its points (replays.py), two
   potatoes play one on a court that isn't ready yet (control/tv_virtual.py).
5. Whoever has had enough tennis turns to New York with one tap, and that is where their TV
   opens the next time. It is their own browser that remembers it. Poker is for us alone
   (Lipis, the same day: "nothing public. Underground, think underground"), so to anybody else
   that channel isn't there, and the same tap takes them to the other clubs. It is the last
   one, and nobody misses a number.
6. The kids have a channel of their own, without an ad on it (Lipis, 2026-12-30: "let's
   introduce the kids channel"). It goes to bed before nine, except on the last night of the
   year.
7. A show with an hour of its own has a bell, for whoever wants to hear when it begins
   (Lipis, 2026-12-30: "depending on the schedule, maybe some people can get notifications,
   subscribe to a channel"). The channel has one as well, for the best of it, and that is one
   tap. What is always on has none, and so neither has the music, nor the channel of the kids nor
   New York. How they ring is in tv_follows.py.
8. When nobody plays there is somebody to look up to (Lipis, 2026-12-30: "when nothing is
   running": "the crazy ones!" and "especially the poures public figures"). They have no hour
   of their own: they are in between, from the morning to the night.
9. And now and then there is a work of art (Lipis, 2026-12-30, before the holiday table: "don't
   forget to put in a bit of Picasso, some work of art, irrelevant"). Every second break ends
   with one, wherever there are breaks (site/tv-programme.ts), and nothing says so before. A few
   together are a show, at the hours when people sit around a table.
10. The shop has the things of the club, and says of each what can be done about it (Lipis, the
   same day: "put the chips and the new set and everything as a buy now, coming soon and stuff
   like that in the TV"). It is between the shows, and at three in the night there is little
   else, as on every TV.
11. The breaks that don't end with a work of art end with something else that comes by chance
   (Lipis, 2026-12-31: "more random segments for ads programs", "past games etc"): who won a match
   of long ago, a question for a lot of potatoes, a page of teletext, a slot machine with two of us
   in it. A few together are shows, from the stars of the morning to the teletext of the night, and
   while a Slam is on its way it has one of its own (the same day: "special segments for the
   upcoming slams!"). A screen that has had one gets another of its kind, so none of these shows is
   the same twice in a night (site/tv-hat.ts).
12. What is live is always on the first channel, and its name says so. Poures Ads has nothing but
   trailers and ads, the same at every hour: it is for the screen next to the live one, or for
   whoever has had enough of that. No TV turns to it by itself and none leaves it, whatever begins
   on the first one.
13. On the last night of 2026 the news are those of another year (Lipis, the same day: "all the news
   and everything is about that"): a paper of 1862 is on after every second show, and the news at
   eight aren't (PAPER, control/tv_old_city.py). It is over in the morning, by itself.
14. On the day after a big night of the Poker club it is the same with that one: who was there is on
   after every second show, in the place of the news, until midnight (2027-01-01: "all day").
   Only the club hears of it, and whoever was invited (control/tv_day_after.py).

What is in a show is in control/tv_shows.py and control/tv_kids.py. One with nothing to tell
isn't on, and nobody notices: the programme closes the gap by itself. So a show that is only
for some weeks of the year, or that somebody else fills in now and then, is just one more name
in here.

Plain module: no App Engine imports. Tests in tests/tv_guide_test.py."""

from collections import namedtuple

# start: the hour that it begins. shows: names of tv_shows.SHOWS, in the order they go round.
# ads: how many after each. days: only on these, as Python counts them (Monday is 0), and
# every day without any. date: only on this one, (month, day), and then nothing but the zones
# of that date is on. needs: the show that it is there for. Without it the one before goes on.
# bell: it has one, by the name of the show whose news it brings (control/tv_bells.py).
Zone = namedtuple(
  'Zone', 'start title shows ads days date needs bell', defaults=(3, None, None, None, None)
)

# key: what the browser knows it by, and its colours (tv-shows.css). address: what comes after
# /tv/, nothing for the first one. is_closed: only for us (User.in_crew). best: the bells that
# the one of the channel turns on.
Channel = namedtuple('Channel', 'key name address zones is_closed best', defaults=(False, ()))

FRIDAY, SATURDAY, SUNDAY = 4, 5, 6
WEEKEND = (FRIDAY, SATURDAY)

TENNIS, CLUBS, KIDS, MTV, NEW_YORK = 'tennis', 'clubs', 'kids', 'mtv', 'new-york'
TRAILERS = 'trailers'  # with the ads, which nothing in the browser is called (docs/code.md)
NEW_YEARS_EVE = (12, 31)
LIVE = 'live'  # the bell for every match that is played: it comes before any show

CHANNELS = (
  Channel(
    TENNIS,
    'Poures Live',
    '',
    (
      Zone(
        0,
        'Μετά τα μεσάνυχτα',
        (
          'week',
          'gallery',
          'finals',
          'teletext',
          'wild',
          'rivals',
          'random',
          'crazy',
          'archive',
        ),
        5,
      ),
      Zone(6, 'Πρωινό με πατάτα', ('morning', 'news', 'stars', 'archive'), 2),
      Zone(9, 'Άγρια ζωή', ('wild', 'crazy', 'random', 'cats', 'archive'), 2),
      Zone(
        11,
        'Πριν από το φαγητό',
        ('courts', 'figures', 'slams', 'wild', 'quiz', 'paparazzi'),
      ),
      Zone(
        13,
        'Στο τραπέζι',
        ('dinner', 'gallery', 'big-bets', 'quiz', 'crazy', 'news', 'rivals'),
      ),
      Zone(
        15,
        'Απόγευμα με παπαράτσι',
        (
          'paparazzi',
          'reunion',
          'figures',
          'camps',
          'random',
          'press',
          'slams',
          'off-season',
          'beach',
        ),
      ),
      Zone(
        16,
        'Ξανά, από την αρχή',
        ('replay', 'reunion', 'rivals', 'random', 'press', 'camps'),
        needs='replay',
        bell='replay',
      ),
      # Until there is one of ours (control/tv_virtual.py): of two that begin together it is the
      # first one.
      Zone(
        16,
        'Υπό κατασκευή',
        ('virtual', 'reunion', 'rivals', 'random', 'press', 'camps'),
        needs='virtual',
      ),
      Zone(
        17,
        'Η ώρα του σπορ',
        (
          'finals',
          'reunion',
          'crazy',
          'slams',
          'ski',
          'highlights',
          'random',
          'courts',
          'event',
          'quiz',
          'rivals',
          'archive',
        ),
      ),
      Zone(
        19,
        'Match point',
        ('decider', 'reunion', 'big-bets', 'courts', 'slams', 'rivals', 'random', 'event'),
        bell='decider',
      ),
      Zone(
        20,
        'Το δελτίο των οκτώ',
        ('news', 'reunion', 'decider', 'big-bets', 'slams', 'press', 'quiz', 'dinner', 'champion'),
        bell='news',
      ),
      Zone(
        21,
        'Prime time',
        (
          'finals',
          'reunion',
          'big-bets',
          'crazy',
          'quiz',
          'highlights',
          'slams',
          'figures',
          'camps',
          'gallery',
          'random',
          'courts',
          'event',
          'paparazzi',
          'champion',
          'never',
          'sequel',
        ),
      ),
      Zone(
        21,
        'Πατατική Κυριακή',
        ('week', 'reunion', 'decider', 'quiz', 'highlights', 'press', 'slams', 'finals', 'event'),
        3,
        (SUNDAY,),
        bell='week',
      ),
      Zone(
        22,
        'Μεγάλοι τελικοί',
        ('classics', 'reunion', 'finals', 'slams', 'event', 'quiz', 'champion'),
        needs='classics',
        bell='classics',
      ),
      Zone(
        23,
        'Singles & Mingles',
        (
          'mingles',
          'gallery',
          'music',
          'random',
          'press',
          'figures',
          'music',
          'crazy',
          'paparazzi',
        ),
        4,
      ),
      Zone(
        23,
        'Πάρτι',
        (
          'music',
          'mingles',
          'quiz',
          'crazy',
          'music',
          'random',
          'cats',
          'figures',
          'wild',
          'paparazzi',
        ),
        3,
        WEEKEND,
        bell='music',
      ),
    ),
    best=(LIVE, 'week'),
  ),
  # Everything else: the other clubs, the films that nobody has made, the shop.
  Channel(
    CLUBS,
    'Poures TV 2',
    '2',
    (
      Zone(
        0,
        'Μεταμεσονύκτια προβολή',
        ('bagel', 'vhs', 'teletext', 'never', 'comeback', 'random', 'chess', 'sequel', 'sale'),
      ),
      Zone(3, 'Τηλεαγορά', ('sale', 'teletext', 'vhs', 'bagel', 'random', 'never', 'comeback'), 5),
      Zone(7, 'Τρέξε πρώτα', ('running', 'stars', 'crazy', 'comeback', 'riding', 'sale', 'ski')),
      Zone(
        7,
        'Κυριακάτικη βόλτα',
        ('riding', 'stars', 'crazy', 'comeback', 'running', 'sale', 'ski'),
        3,
        (SUNDAY,),
        bell='riding',
      ),
      Zone(
        12,
        'Χωρίς ιδρώτα',
        (
          'reunion',
          'chess',
          'sale',
          'quiz',
          'gallery',
          'sequel',
          'champion',
          'random',
          'off-season',
          'riding',
          'never',
        ),
      ),
      Zone(
        17,
        'Λίγο απ’ όλα',
        (
          'reunion',
          'running',
          'event',
          'random',
          'chess',
          'sale',
          'crazy',
          'quiz',
          'bagel',
          'riding',
          'comeback',
          'teletext',
          'champion',
          'vhs',
          'never',
        ),
      ),
      Zone(
        20,
        'Σαββατιάτικη πρεμιέρα',
        (
          'event',
          'reunion',
          'slams',
          'sequel',
          'quiz',
          'vhs',
          'never',
          'random',
          'sale',
          'bagel',
          'comeback',
        ),
        2,
        (SATURDAY,),
        bell='event',
      ),
      Zone(
        21,
        'Βραδιά σκάκι',
        (
          'champion',
          'reunion',
          'chess',
          'quiz',
          'never',
          'sale',
          'vhs',
          'riding',
          'random',
          'event',
          'bagel',
          'running',
          'sequel',
          'comeback',
        ),
        bell='chess',
      ),
    ),
    best=('chess', 'event'),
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
  # Only one thing is on, all the time. While there is no music they are tuning their guitars.
  Channel(MTV, 'Poures MTV', 'mtv', (Zone(0, 'Μουσική, μέρα νύχτα', ('mtv', 'tuning'), 0),)),
  # A trailer, a few ads and the next one. Those of the poker club are for us alone, as it is.
  Channel(
    TRAILERS,
    'Poures Ads',
    'trailers',
    (
      Zone(
        0,
        'Μόνο διαφημίσεις και τρέιλερ',
        (
          'reunion',
          'never',
          'event',
          'bagel',
          'gang',
          'comeback',
          'sale',
          'sequel',
          'chips',
          'off-season',
        ),
        5,
      ),
    ),
  ),
  Channel(
    NEW_YORK,
    'New York',
    'new-york',
    (
      Zone(0, 'Κάτω από τον δρόμο', ('table', 'faces', 'street')),
      Zone(7, 'Η πόλη ξυπνάει', ('reunion', 'street', 'faces', 'chips')),
      Zone(19, 'Νύχτα στη Νέα Υόρκη', ('reunion', 'faces', 'table', 'chips', 'street', 'gang')),
    ),
    is_closed=True,
  ),
)
BY_KEY = {channel.key: channel for channel in CHANNELS}
BY_ADDRESS = {channel.address: channel for channel in CHANNELS}
# What goes round in the last hours before a night of the Poker club, on whatever day that is:
# (the title, {channel: its shows}). It takes the place of all that these hours have on any other
# day, but for the show that somebody may have a bell for.
BUILD_UP = (
  'Ως την πρώτη μοιρασιά',
  {
    TENNIS: ('buildup', 'classics', 'reunion', 'buildup', 'finals', 'gallery', 'crazy'),
    CLUBS: ('buildup', 'chess', 'reunion', 'buildup', 'never', 'champion', 'vhs'),
    NEW_YORK: ('buildup', 'faces', 'reunion', 'buildup', 'table', 'gang', 'street'),
  },
)
# The shows of the old city, for as long as they have something to tell, and where they are on. They
# go round between the others, and nobody has to write them in every zone.
# The last one is the day after a night of the Poker club (control/tv_day_after.py).
PAPER = ('gazette', 'gaslight', 'after')
PAPER_ON = (TENNIS, CLUBS, NEW_YORK)
# What says when a zone is on, and what it is called.
HOURS = ('start', 'title', 'days', 'date', 'from', 'until')
# Two of them had an address before they went into another one, and somebody may have kept it.
MOVED = {'cinema': CLUBS, 'shop': CLUBS}


def channels_for(in_crew):
  """What there is to turn to. in_crew: whether whoever watches is one of us."""
  return [channel for channel in CHANNELS if in_crew or not channel.is_closed]


def away_from_tennis(in_crew):
  """Where the tap for whoever has had enough of it goes."""
  return BY_KEY[NEW_YORK if in_crew else CLUBS]


def number_of(channel):
  """What they press for it, as on every TV."""
  return CHANNELS.index(channel) + 1


def bells():
  """{its name: (the channel, the zone that begins when it rings)}, of every show with one."""
  return {zone.bell: (one, zone) for one in CHANNELS for zone in one.zones if zone.bell}


def bells_of(channel):
  """All that can ring on it. Its own bell is lit while one of them does."""
  names = [*channel.best, *(zone.bell for zone in channel.zones if zone.bell)]
  return list(dict.fromkeys(names))


def ringing(at):
  """The names of the bells that ring in this hour. at: by the clock of whoever hears them."""
  return [
    name
    for name, (_channel, zone) in bells().items()
    if zone.start == at.hour and (not zone.days or at.weekday() in zone.days)
  ]


def zones_on(channel, day, on):
  """The zones of a day in their order, with the shows that are on(name), as the browser picks
  them (site/tv-guide.ts). Of two that begin together the one that is only for some days wins
  on them, and on a date of its own nothing else is on."""
  zones = [zone for zone in channel.zones if not zone.needs or on(zone.needs)]
  own = [zone for zone in zones if zone.date == (day.month, day.day)]
  found = {}
  for zone in own or [zone for zone in zones if not zone.date]:
    if not zone.days:
      found.setdefault(zone.start, zone)
    elif day.weekday() in zone.days:
      found[zone.start] = zone
  return [found[start] for start in sorted(found)]


def zone_at(channel, at, on):
  """What a channel has on. at: by the clock of whoever watches."""
  return [zone for zone in zones_on(channel, at, on) if zone.start <= at.hour][-1]


def hours(channel, on, say, eve=None):
  """What a channel is called at every hour, and nothing else about it, for the browser to say
  what is on now (site/tv-guide.ts)."""
  zones = for_page([channel], on, say, lambda _channel: '', eve)[0]['zones']
  return [{name: zone[name] for name in HOURS if name in zone} for zone in zones]


def for_page(channels, on, say, address_of, eve=None):
  """The channels as the browser takes them, with the shows that are on(name) today. say:
  what puts a text in the language of the page. eve: (from when, until when) there is
  something else on because of the night that follows (BUILD_UP), as moments and no hours: it is
  the same one everywhere in the world."""
  return [
    {
      'key': channel.key,
      'number': number_of(channel),
      'name': say(channel.name),
      'href': address_of(channel),
      'best': channel.best,
      'bells': bells_of(channel),
      'zones': [
        {
          'start': zone.start,
          'title': say(zone.title),
          'shows': with_the_paper(channel, zone.shows, on),
          'ads': zone.ads,
          # The browser's Sunday is 0.
          'days': [(day + 1) % 7 for day in zone.days] if zone.days else None,
          'date': '%d-%d' % zone.date if zone.date else None,
          'bell': zone.bell,
        }
        for zone in channel.zones
        if not zone.needs or on(zone.needs)
      ]
      + (before_the_night(channel, eve, on, say) if eve else []),
    }
    for channel in channels
  ]


def with_the_paper(channel, shows, on):
  """The shows of a zone that are on(name). While the paper of the old city is out it is there
  after every second one of them, and before the first, in the place of the news."""
  shows, paper = [name for name in shows if on(name)], [name for name in PAPER if on(name)]
  if not paper or channel.key not in PAPER_ON:
    return shows
  shows, found = [name for name in shows if name != 'news'], []
  for at in range(0, len(shows), 2):
    found += [paper[at // 2 % len(paper)], *shows[at : at + 2]]
  return found


def before_the_night(channel, eve, on, say):
  title, shows = BUILD_UP
  if channel.key not in shows:
    return []
  return [
    {
      'start': 0,  # the browser knows better, from the moment that it begins
      'title': say(title),
      'shows': with_the_paper(channel, shows[channel.key], on),
      'ads': Zone._field_defaults['ads'],
      'days': None,
      'date': None,
      'bell': None,
      'from': eve[0],
      'until': eve[1],
    }
  ]
