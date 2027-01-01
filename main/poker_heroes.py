"""The superheroes of the Poker club. Everybody in the cast (poker_cast.py) leads a double life,
and this is the one that the rest of the world knows them by, on every page and in every ad.
Only on the night itself (poker_tv.py) half of them sit at a table of their own without it: the
villains, who are the old gang as they have always been.

All of it is our own: a name, what they can do, and a costume over the face that they have
already, so whoever knows the one finds the other. None of them is a hero of anybody else's
comics, in name or in dress. The city speaks English, so nothing here goes through i18n.

mask, suit, cape and emblem are how they are drawn (macro/persona.html): the first two are a kind
and its colours (COLORS), and '' is no cape. Plain module: no App Engine imports."""

from collections import namedtuple
import re
import unicodedata

# Open Color, by a name: what it is, and its shade.
COLORS = {
  'black': ('#343a40', '#212529'),
  'gray': ('#868e96', '#495057'),
  'silver': ('#dee2e6', '#adb5bd'),
  'white': ('#f8f9fa', '#ced4da'),
  'blond': ('#ffe066', '#fab005'),
  'honey': ('#e67700', '#d9480f'),
  'ginger': ('#fd7e14', '#d9480f'),
  'straw': ('#ffec99', '#fab005'),
  'yellow': ('#ffd43b', '#f59f00'),
  'orange': ('#ff922b', '#e8590c'),
  'red': ('#f03e3e', '#c92a2a'),
  'pink': ('#f783ac', '#d6336c'),
  'grape': ('#be4bdb', '#862e9c'),
  'sky': ('#74c0fc', '#339af0'),
  'blue': ('#228be6', '#1864ab'),
  'navy': ('#364fc7', '#212529'),
  'teal': ('#20c997', '#087f5b'),
  'green': ('#40c057', '#2b8a3e'),
  'forest': ('#2b8a3e', '#212529'),
  'lime': ('#a9e34b', '#66a80f'),
}
MASKS = ('domino', 'cowl', 'crest', 'split', 'helmet', 'full', 'hood', 'tiara', 'bandit')
SUITS = ('plain', 'panel', 'vee', 'sash')

Part = namedtuple('Part', 'kind one two')


class Hero(namedtuple('Hero', 'name power mask suit cape emblem')):
  """power: one line for their file. emblem: one of EMBLEMS, or up to two letters."""

  __slots__ = ()

  def part(self, name):
    """How their mask or their suit is drawn: its kind, and its two colours."""
    kind, one, two = getattr(self, name).split()
    return Part(kind, COLORS[one], COLORS[two])

  @property
  def handle(self):
    """What they call themselves where people post things."""
    name = unicodedata.normalize('NFD', self.name).lower()
    return '@' + re.sub('[^a-z0-9]', '', name)

  @property
  def cloak(self):
    return COLORS[self.cape] if self.cape else None

  @property
  def sign(self):
    """Their emblem as a path, '' when it is letters."""
    return EMBLEMS.get(self.emblem, '')


# In a box of 20 by 20, with its middle at 0.
EMBLEMS = {
  'spade': 'M0 -8Q9 -1 8 4 5 8 1.500 4L3 8H-3L-1.500 4Q-5 8 -8 4 -9 -1 0 -8z',
  'heart': 'M0 8Q-10 0 -8 -5 -4 -9 0 -4 4 -9 8 -5 10 0 0 8z',
  'bolt': 'M2 -9L-7 2H-1L-3 9 7 -2H1z',
  'star': 'M0 -9L2.500 -3 9 -2.500 4 2 5.500 8.500 0 5 -5.500 8.500 -4 2 -9 -2.500 -2.500 -3z',
  'drop': 'M0 -9Q8 1 6 5 3 9 0 9 -3 9 -6 5 -8 1 0 -9z',
  'flame': 'M1 -9Q8 -2 7 4 4 9 0 9 -5 9 -7 4 -7 0 -3 -3 -2 0 0 0 2 -4 1 -9z',
  'flake': 'M-1.500 -9H1.500V-3.500L6 -6 7.500 -3.500 3 -1 7.500 2 6 4.500 1.500 2V9H-1.500V2L-6 4.500 -7.500 2 -3 -1 -7.500 -3.500 -6 -6 -1.500 -3.500z',
  'leaf': 'M0 9V3Q-8 5 -8 0 -8 -3 -4 -3 -5 -9 0 -9 5 -9 4 -3 8 -3 8 0 8 5 0 3z',
  'axe': 'M-2 9V-7H1V-8Q8 -8 8 0 4 -2 1 -1V9z',
  'cup': 'M-7 -5H4V-3H8V3H4V4Q3 7 -1 7 -6 7 -7 3zM4 -1V1H6V-1z',
  'fin': 'M-8 7Q-4 -7 7 -9 2 0 8 7z',
  'note': 'M-2 -8L7 -9V5Q5 8 2 6 2 3 5 3V-4L0 -3V7Q-2 10 -5 8 -5 5 -2 5z',
  'wave': 'M-9 5Q-7 -6 1 -7 8 -6 6 0 4 -3 1 -1 0 4 9 5V8H-9z',
  'wheel': 'M-2 -9H2V-5L5 -7 7 -4 4 -2H9V2H4L7 5 5 7 2 5V9H-2V5L-5 7 -7 4 -4 2H-9V-2H-4L-7 -5 -5 -7 -2 -5z',
  'moon': 'M3 -9Q-7 -8 -7 0 -7 8 3 9 -2 5 -2 0 -2 -5 3 -9z',
  'key': 'M-4 -9H5V-5H0V9H-4z',
  'tulip': 'M-7 -7L-3 -3 0 -9 3 -3 7 -7Q9 4 1.500 5V9H-1.500V5Q-9 4 -7 -7z',
  'horns': 'M-9 -7Q-8 -1 -4 -2H4Q8 -1 9 -7 11 4 3 4L0 9 -3 4Q-11 4 -9 -7z',
  'compass': 'M0 -9L3 -3 9 0 3 3 0 9 -3 3 -9 0 -3 -3z',
  'feather': 'M6 -9Q9 2 -1 5L-5 9 -6 8 -3 3Q-5 -5 6 -9z',
}  # fmt: skip

HEROES = {
  key: Hero(*one)
  for key, one in {
    # Denmark
    'mads-allinsen': ('Captain Any-Two', 'Plays any two cards. Wins with the other three.',
      'domino navy red', 'panel navy yellow', 'red', 'bolt'),
    'lars-foldsen': ('The Unfoldable', 'Cannot fold. Not even a deckchair.',
      'cowl red white', 'plain red white', 'white', 'spade'),
    'freja-riverdal': ('Open Face', 'Reads your mind, and shows you hers. One of them is a lie.',
      'domino teal white', 'vee teal white', 'pink', 'heart'),
    # Canada
    'wayne-checkman': ('The Resurfacer', 'Leaves every table smooth and empty.',
      'helmet sky blue', 'sash blue white', 'sky', 'flake'),
    'jean-guy-allain': ('Timberfall', 'Splits pots. With an axe.',
      'domino forest red', 'panel forest red', 'red', 'axe'),
    'sadie-raisemore': ('The Apology', 'Says sorry. Nobody has ever recovered from it.',
      'domino red white', 'vee silver red', 'red', 'leaf'),
    # United States
    'tex-holden': ('Ten Gallons', 'There is always one more thing under the hat.',
      'bandit blue red', 'sash honey blue', 'blue', '10'),
    'hank-tilton': ('Full Tank', 'Thinks for forty minutes. Time itself gives up.',
      'helmet forest gray', 'panel forest gray', '', 'star'),
    'mae-callaway': ('Queen of Rivers', 'There is one more card, and it is always hers.',
      'tiara yellow grape', 'vee grape yellow', 'grape', 'wave'),
    # Finland
    'jussi-pottinen': ('The Steamer', 'Steams all night. Never tilts.',
      'bandit white orange', 'plain orange white', 'white', 'drop'),
    'aki-flopponen': ('Cold Deck', 'Freezes a table with one look. He has only one look.',
      'crest sky white', 'panel sky white', 'white', 'flake'),
    'aino-riverinen': ('The Silence', '…',
      'hood black sky', 'plain black sky', '', 'moon'),
    # Sweden
    'erik-flopstrom': ('The Longboat', 'Arrives by sea. Also in Queens.',
      'helmet honey blue', 'sash blue yellow', 'blue', 'wave'),
    'bjorn-bluffqvist': ('The Allen Key', 'Turns into a full house. Some assembly required.',
      'cowl blue yellow', 'panel blue yellow', 'yellow', 'key'),
    'astrid-riverlund': ('Clean Sweep', 'The winner takes it all. That would be her.',
      'tiara yellow blue', 'plain white yellow', 'blue', 'star'),
    # Norway
    'thor-blindheim': ('Seven-Deuce', 'The worst hand in the world. Undefeated.',
      'split orange black', 'panel black orange', '', '72'),
    'odd-fjordsen': ('The Coin Flip', 'Right exactly half of the time.',
      'split silver navy', 'sash navy silver', 'navy', '½'),
    'ingrid-nordpott': ('Dark Raise', 'Looks at nothing. Sees everything. Parks anywhere.',
      'domino black red', 'vee red white', 'black', 'moon'),
    # United Kingdom
    'nigel-smallblind': ('Captain Vinegar', 'Sends it back. All of it.',
      'cowl honey white', 'sash honey white', 'navy', 'V'),
    'archibald-foldsworth': ('Old Money', 'Older than the game. Taught it manners.',
      'domino black yellow', 'vee black white', 'grape', '£'),
    'penny-potts': ('Penny Drop', 'When she drops, you understand. Too late.',
      'domino pink black', 'panel black pink', 'pink', '1p'),
    # Ireland
    'paddy-mcraise': ('Pot O’Gold', 'Luck. That is the whole power.',
      'domino green yellow', 'panel green yellow', 'yellow', 'leaf'),
    'sean-ofold': ('Bad Verse', 'Ends every fight with a rhyme. People leave.',
      'domino orange forest', 'sash forest orange', 'orange', 'feather'),
    'maeve-ocaller': ('Calling Station', 'Always calls. Evil hangs up first.',
      'tiara green white', 'vee green white', 'forest', 'heart'),
    # Netherlands
    'ruud-van-der-pot': ('Gale Force', 'Talks with both arms. Stand back.',
      'crest orange blue', 'plain orange blue', 'blue', 'wheel'),
    'joost-van-blinden': ('The Flip Side', 'Up is down, and a loss is a win. Ask him.',
      'split orange navy', 'vee navy orange', 'orange', '69'),
    'anouk-de-raiser': ('Tulip Mania', 'Doubles in value every hour. Until Tuesday.',
      'domino orange white', 'panel blue orange', 'orange', 'tulip'),
    # Germany
    'otto-bahn': ('Overdrive', 'Nothing slows him down, but for the Brooklyn Bridge.',
      'crest red yellow', 'sash red black', 'black', 'bolt'),
    'klaus-von-bluff': ('Doctor Outs', 'Counts your outs. You have none.',
      'domino yellow black', 'plain gray yellow', 'yellow', '%'),
    'nina-stackhaus': ('Ninety-Nine', 'There are ninety-nine of her. One is real.',
      'domino red yellow', 'vee red black', 'red', '99'),
    # France
    'pierre-delariviere': ('Grand Bluff', 'Can look like anybody. Mostly like Pierre.',
      'domino black blue', 'sash blue red', 'black', 'spade'),
    'jean-paul-tapis': ('Upper Crust', 'Hard outside. Nobody has asked about the inside.',
      'domino honey white', 'panel honey white', 'honey', 'moon'),
    'colette-relance': ('Lady Là Là', 'One raise. One eyebrow. Over.',
      'domino red black', 'plain black red', 'red', 'heart'),
    # Italy
    'marco-rilancio': ('Maestro Dente', 'Knows to the second when it is done. So are you.',
      'domino green red', 'vee green red', 'white', 'M'),
    'gino-puntatutto': ('Mamma’s Boy', 'One call, and his mother is here.',
      'cowl green white', 'panel red white', 'green', 'heart'),
    'chiara-scalareale': ('Double Shot', 'Has not slept since 1998. Moves between the seconds.',
      'domino honey black', 'sash black honey', 'honey', 'cup'),
    # Spain
    'juan-carlos-farol': ('The Red Cape', 'Evil charges. He steps aside.',
      'domino red yellow', 'panel yellow red', 'red', 'horns'),
    'paco-ciegas': ('The Long Nap', 'Fights in his sleep. Wins in his sleep. Sleeps.',
      'hood navy yellow', 'plain navy yellow', 'navy', 'zz'),
    'carmen-escalera': ('Castanet', 'Two clicks, and you are out.',
      'tiara red black', 'sash red black', 'black', 'flame'),
    # Portugal
    'vasco-da-gamble': ('True North', 'Never lost. It was the city that moved.',
      'domino navy white', 'vee navy white', 'sky', 'compass'),
    'ze-apostado': ('The Codfather', 'Makes you an offer. It is cod.',
      'cowl gray red', 'vee gray white', 'black', 'fin'),
    'ines-fado': ('Last Fado', 'One song, and the whole table folds.',
      'tiara grape black', 'plain grape black', 'black', 'note'),
    # Brazil
    'thiago-blefe': ('Captain Samba', 'Nobody can hit what never stops dancing.',
      'domino green yellow', 'sash yellow green', 'green', 'star'),
    'zeca-apostador': ('Limelight', 'Squeezes. Everybody.',
      'cowl lime green', 'panel green lime', 'lime', 'drop'),
    'bruna-trinca': ('Full Plumage', 'Nobody has ever heard her arrive quietly.',
      'tiara yellow green', 'panel blue yellow', 'green', 'feather'),
    # Costa Rica
    'rodrigo-tiburon': ('Card Shark', 'Smells a weak hand from Staten Island.',
      'crest gray white', 'plain gray sky', 'sky', 'fin'),
    'memo-perezoso': ('Slow Motion', 'Will save you. Any… minute… now.',
      'hood honey lime', 'plain honey lime', 'forest', 'leaf'),
    'xiomara-arenal': ('The Eruption', 'She is calm. THIS IS HER CALM.',
      'domino orange red', 'panel red orange', 'orange', 'flame'),
    # Australia
    'bruce-riverton': ('Snap Call', 'Bites first. Looks at the cards later.',
      'cowl forest lime', 'sash forest lime', 'lime', 'S'),
    'kylie-backraise': ('The Comeback', 'Whatever she throws comes back, with interest.',
      'domino pink teal', 'vee teal pink', 'yellow', 'C'),
    'bazza-stackson': ('Hot Plate', 'Commands fire, smoke and onions.',
      'bandit red black', 'panel black red', '', 'flame'),
    # Lithuania
    'jonas-blefas': ('Freewheel', 'Has ten gears. Evil has five.',
      'helmet yellow green', 'plain green yellow', '', 'wheel'),
    'vytas-triukas': ('From Downtown', 'Never misses from there. Uptown he does not know.',
      'domino white green', 'sash green white', 'white', '3'),
    'rasa-statyma': ('Amber Wave', 'Has waited forty million years. She can wait for you.',
      'tiara orange yellow', 'plain orange yellow', 'honey', 'drop'),
    # Japan
    'kenji-orimasu': ('Power Ballad', 'One high note, and no more windows.',
      'domino grape yellow', 'vee grape yellow', 'yellow', 'note'),
    'hiro-orimasen': ('Seat Six', 'Nobody has seen him. This is what an artist thinks.',
      'full black sky', 'plain black sky', '', '6'),
    'yuki-zenbu': ('Extra Life', 'Loses. Continue? Ten, nine, eight…',
      'domino sky pink', 'panel pink sky', 'sky', '+1'),
  }.items()
}  # fmt: skip
