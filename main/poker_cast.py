"""The characters of the Poker club (Lipis, 2026-12-30): "in public only our personas, as if we
were Gus Hansen, Daniel Negreanu, Phil Hellmuth". Whoever plays poker with us is one of
these for the rest of the world: a flag, a name with its nickname, a face and the hand they
like the most.

They come from the countries of the players that everybody knows (COUNTRIES), and nobody
here is a real one. The names say something about poker in the language of each: Tapis is
all in, Farol a bluff, Orimasu "I fold". So do the hands: what everybody calls them has to
do with whoever plays them.

A name is the same in every language of the site, so nothing here goes through i18n. key is
the address of their page, and what is saved for whoever has it (poker_persona.py), so it
never changes. look is how they are drawn (macro/persona.html): each part of it is its kind
and its colours (COLORS), and '' for none.

Plain module: no App Engine imports."""

from collections import namedtuple
import re
import unicodedata

import flags
import poker_hands

# The country of a persona, by its flag (flags.WORLD), and who made it known.
COUNTRIES = {
  'dk': 'Gus Hansen',
  'ca': 'Daniel Negreanu',
  'us': 'Phil Hellmuth',
  'fi': 'Patrik Antonius',
  'se': 'Viktor Blom',
  'no': 'Annette Obrestad',
  'gb': 'Dave “Devilfish” Ulliott',
  'ie': 'Andy Black',
  'nl': 'Marcel Lüske',
  'de': 'Fedor Holz',
  'fr': 'Bertrand “ElkY” Grospellier',
  'it': 'Max Pescatori',
  'es': 'Adrián Mateos',
  'pt': 'João Vieira',
  'br': 'André Akkari',
  'cr': 'Humberto Brenes',
  'au': 'Joe Hachem',
  'lt': 'Tony G',
  'jp': 'Naoya Kihara',
}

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
SKINS = {
  'fair': ('#ffe8cc', '#ffc078'),
  'warm': ('#ffd8a8', '#ffa94d'),
  'tan': ('#ffc078', '#f76707'),
}

Look = namedtuple('Look', 'skin hair hat eyes beard wear mouth', defaults=('flat',))
Part = namedtuple('Part', 'kind fill shade second')


class Persona(namedtuple('Persona', 'flag first nick last hand called look')):
  """hand: two cards as poker_hands writes them, and called: what everybody calls them."""

  __slots__ = ()

  @property
  def key(self):
    name = unicodedata.normalize('NFD', '%s %s' % (self.first, self.last)).lower()
    return re.sub('[^a-z]+', '-', ''.join(filter(str.isascii, name.replace('ø', 'o'))))

  @property
  def name(self):
    return '%s “%s” %s' % (self.first, self.nick, self.last)

  @property
  def short(self):
    return '%s %s' % (self.first, self.last)

  @property
  def legend(self):
    return COUNTRIES[self.flag]

  @property
  def country(self):
    """What it calls itself (flags.py): teams.ts says it in the language of the page."""
    return flags.name_of(self.flag)

  @property
  def cards(self):
    return [poker_hands.face(card) for card in self.hand.split()]

  @property
  def skin(self):
    return SKINS[self.look.skin]

  def part(self, name):
    """How a part of them is drawn, None when they have none."""
    kind, *colors = getattr(self.look, name).split() or ['']
    if not kind:
      return None
    fill, shade = COLORS[colors[0] if colors else 'black']
    return Part(kind, fill, shade, COLORS[colors[1]] if len(colors) > 1 else None)


CAST = [
  Persona(*one[:-1], Look(*one[-1]))
  for one in (
    # Denmark
    ('dk', 'Mads', 'The Mad Dane', 'Allinsen', '5c 2c', 'Pickup',
     ('fair', 'spiky blond', '', 'aviator', 'stubble honey', 'leather black white', 'smirk')),
    ('dk', 'Lars', 'Never Folds', 'Foldsen', '8h 2c', 'Tadpole',
     ('fair', 'short ginger', 'beanie red white', 'wayfarer', 'full ginger', 'turtleneck white')),
    ('dk', 'Freja', 'Smørrebluff', 'Riverdal', '3h 3d', 'Crabs',
     ('fair', 'braids blond', '', 'cat red', '', 'hoodie red white', 'lips')),
    # Canada
    ('ca', 'Wayne', 'The Zamboni', 'Checkman', '9s 9c', 'Wayne Gretzky',
     ('fair', 'mullet honey', '', 'wrap sky', 'stubble honey', 'jersey red white', 'gap')),
    ('ca', 'Jean-Guy', 'Timber', 'Allain', 'Jd 3d', 'Lumberjack',
     ('fair', 'short black', 'beanie black red', 'wayfarer', 'full black', 'plaid red black')),
    ('ca', 'Sadie', 'Sorry', 'Raisemore', '10c 7c', 'Negreanu',
     ('fair', 'ponytail honey', 'cap red white', 'wayfarer', '', 'hoodie silver red', 'smirk')),
    # United States
    ('us', 'Tex', 'All Hat', 'Holden', '10s 2s', 'Texas Dolly',
     ('warm', 'short gray', 'cowboy white red', 'aviator', 'handlebar gray', 'shirt blue white')),
    ('us', 'Hank', 'The Tank', 'Tilton', '6s 6h', 'Route 66',
     ('fair', 'short black', 'bandana black white', 'aviator', 'full black', 'leather black silver')),
    ('us', 'Mae', 'Riverboat', 'Callaway', 'Qc Jc', 'Maverick',
     ('fair', 'wavy ginger', 'cowboy black red', 'cat', '', 'shawl red black', 'lips')),
    # Finland
    ('fi', 'Jussi', 'The Sauna', 'Pottinen', 'Ks 10d', 'Woodcutter',
     ('warm', 'short blond', 'towel white blue', 'wayfarer', 'chin blond', 'bare white')),
    ('fi', 'Aki', 'The Iceman', 'Flopponen', 'Qc Qd', 'Snowshoes',
     ('fair', 'short white', 'beanie sky white', 'goggles sky', 'stubble silver', 'fur white')),
    ('fi', 'Aino', 'No Comment', 'Riverinen', '10h 4h', 'Over and Out',
     ('fair', 'fringe black', 'phones white', 'wayfarer', '', 'turtleneck sky')),
    # Sweden
    ('se', 'Erik', 'The Viking', 'Flopström', 'As 2s', 'Hunting Season',
     ('fair', 'long blond', 'viking gray yellow', 'wayfarer', 'braided blond', 'fur gray')),
    ('se', 'Björn', 'Flat Pack', 'Bluffqvist', '7c 3d', 'Swedish Busboy',
     ('fair', 'short honey', 'cap yellow blue', 'wayfarer', 'stubble honey', 'hoodie blue yellow')),
    ('se', 'Astrid', 'Takes It All', 'Riverlund', '5h 4h', 'Moneymaker',
     ('fair', 'long blond', '', 'cat sky', '', 'shirt white yellow', 'lips')),
    # Norway
    ('no', 'Thor', 'The Hammer', 'Blindheim', '7s 2h', 'The Hammer',
     ('fair', 'long ginger', 'headband black', 'wayfarer', 'full ginger', 'leather black silver')),
    ('no', 'Odd', 'Even Money', 'Fjordsen', '7h 5h', 'Heinz',
     ('fair', '', '', 'wayfarer', 'handlebar honey', 'nordic navy white')),
    ('no', 'Ingrid', 'Blindfold', 'Nordpott', '8d 8s', 'Snowmen',
     ('fair', 'bun blond', '', 'blindfold black', '', 'nordic red white', 'smirk')),
    # United Kingdom
    ('gb', 'Nigel', 'Fish & Chips', 'Smallblind', '10h 10c', 'Pocket Potatoes',
     ('fair', 'short gray', 'flatcap gray', 'wayfarer', 'moustache gray', 'suit gray red')),
    ('gb', 'Archibald', 'Old Boy', 'Foldsworth', 'Ac Kc', 'King Arthur',
     ('fair', 'short silver', 'tophat black red', 'monocle', 'handlebar silver', 'suit black red')),
    ('gb', 'Penny', 'The Quid', 'Potts', '4d 2d', 'The Answer',
     ('fair', 'mohawk pink', '', 'cat', '', 'leather black pink', 'lips')),
    # Ireland
    ('ie', 'Paddy', 'Lucky', 'McRaise', '7c 7h', 'Walking Sticks',
     ('fair', 'short ginger', 'tophat green yellow', 'wayfarer', 'chin ginger', 'suit green yellow', 'grin')),
    ('ie', 'Seán', 'The Bard', 'O’Fold', 'Ah 10h', 'Bookends',
     ('fair', 'curly black', '', 'glasses', 'stubble', 'scarf forest orange')),
    ('ie', 'Maeve', 'Four Leaf', 'O’Caller', '3c 3s', 'Lucky Dragon',
     ('fair', 'wavy ginger', 'clover green', 'cat green', '', 'hoodie green white', 'lips')),
    # Netherlands
    ('nl', 'Ruud', 'The Windmill', 'van der Pot', '7d 3h', 'Dutch Waiter',
     ('fair', 'short blond', 'cap orange blue', 'aviator', 'stubble honey', 'jersey orange white', 'grin')),
    ('nl', 'Joost', 'Upside Down', 'van Blinden', '7c 4c', 'Double Down',
     ('fair', '', '', 'upside', 'goatee gray', 'suit navy orange', 'smirk')),
    ('nl', 'Anouk', 'Tulip', 'de Raiser', 'Qs 10h', 'Cutie',
     ('fair', 'fringe blond', 'tulip orange', 'cat orange', '', 'hoodie blue white', 'lips')),
    # Germany
    ('de', 'Otto', 'No Limit', 'Bahn', '5s 5d', 'Speed Limit',
     ('fair', '', 'racer honey', 'goggles yellow', 'moustache honey', 'leather black red')),
    ('de', 'Klaus', 'The Professor', 'von Bluff', 'Qd 7h', 'Computer Hand',
     ('fair', 'einstein white', '', 'glasses', 'moustache white', 'suit gray yellow')),
    ('de', 'Nina', 'Luftballon', 'Stackhaus', '9h 9d', 'Red Balloons',
     ('fair', 'big black', 'headband red', 'cat red', '', 'leather black yellow', 'lips')),
    # France
    ('fr', 'Pierre', 'Le Bluff', 'Delarivière', 'Ad 8d', 'Asterix and Obelix',
     ('fair', 'short black', 'beret black', 'wayfarer', 'pencil', 'stripes white blue')),
    ('fr', 'Jean-Paul', 'Baguette', 'Tapis', 'As Ah', 'Sticks',
     ('fair', 'spiky white', '', 'wayfarer', '', 'turtleneck black', 'smirk')),
    ('fr', 'Colette', 'Oh Là Là', 'Relance', 'Qd Qh', 'Ladies',
     ('fair', 'fringe black', 'beret red', 'cat', '', 'stripes white red', 'lips')),
    # Italy
    ('it', 'Marco', 'Al Dente', 'Rilancio', 'Ah Qd', 'Antony and Cleopatra',
     ('warm', 'slick black', '', 'aviator', 'stubble', 'shirt white yellow', 'smirk')),
    ('it', 'Gino', 'Mamma Mia', 'Puntatutto', 'Kd Kc', 'Cowboys',
     ('warm', 'short black', 'chef white', 'wayfarer', 'moustache', 'scarf white red')),
    ('it', 'Chiara', 'Espresso', 'Scalareale', 'Ks Qs', 'Royal Couple',
     ('warm', 'long honey', '', 'cat green', '', 'shawl black green', 'lips')),
    # Spain
    ('es', 'Juan Carlos', 'El Toro', 'Farol', 'Kd Qd', 'Ferdinand and Isabella',
     ('warm', 'short black', 'montera black', 'wayfarer', 'goatee', 'traje red yellow')),
    ('es', 'Paco', 'Siesta', 'Ciegas', '6d 3c', 'Spanish Inquisition',
     ('warm', 'short black', 'straw straw red', 'closed', 'stubble', 'shirt orange white', 'toothpick')),
    ('es', 'Carmen', 'Olé', 'Escalera', 'Ad 3d', 'Ashtray',
     ('warm', 'bun black', 'flower red', 'cat', '', 'shawl red black', 'lips')),
    # Portugal
    ('pt', 'Vasco', 'The Navigator', 'da Gamble', '4s 4c', 'Sailboats',
     ('warm', 'short black', 'captain white navy', 'aviator', 'full black', 'suit navy yellow')),
    ('pt', 'Zé', 'Bacalhau', 'Apostado', 'Js Jd', 'Fishhooks',
     ('warm', 'short gray', 'nightcap green red', 'wayfarer', 'moustache gray', 'plaid white black')),
    ('pt', 'Inês', 'Bad Beat', 'Fado', 'As 8c', 'Dead Man’s Hand',
     ('warm', 'wavy black', '', 'cat', '', 'shawl black red', 'lips')),
    # Brazil
    ('br', 'Thiago', 'Samba', 'Blefe', '7h 6h', 'Trombones',
     ('tan', 'afro black', '', 'wrap yellow', 'goatee', 'jersey yellow green', 'grin')),
    ('br', 'Zeca', 'Caipirinha', 'Apostador', 'Jc 7d', 'Jack Daniels',
     ('tan', 'short black', 'straw straw black', 'aviator', 'moustache', 'hawaii green yellow')),
    ('br', 'Bruna', 'Carnaval', 'Trinca', '4h 3h', 'Waltz',
     ('tan', 'long black', 'feathers yellow green', 'cat yellow', '', 'shawl blue yellow', 'lips')),
    # Costa Rica
    ('cr', 'Rodrigo', 'Pura Vida', 'Tiburón', 'Ah 5d', 'High Five',
     ('tan', 'short black', 'shark gray', 'wayfarer', 'stubble', 'hawaii blue white', 'grin')),
    ('cr', 'Memo', 'Slowroll', 'Perezoso', '6h 5c', 'Bus Pass',
     ('tan', 'short black', 'hood forest', 'closed', '', 'hoodie forest white')),
    ('cr', 'Xiomara', 'Volcano', 'Arenal', '10s 10d', 'TNT',
     ('tan', 'afro black', 'headband red', 'cat red', '', 'shirt white red', 'lips')),
    # Australia
    ('au', 'Bruce', 'The Croc', 'Riverton', '7d 3c', 'Joe Hachem',
     ('tan', 'short honey', 'cowboy honey silver', 'wayfarer', 'stubble honey', 'leather honey silver', 'smirk')),
    ('au', 'Kylie', 'Boomerang', 'Backraise', 'Kh Ks', 'Kangaroos',
     ('warm', 'wavy blond', 'visor teal', 'wrap pink', '', 'jersey teal yellow', 'zinc')),
    ('au', 'Bazza', 'The Barbie', 'Stackson', '9c 8c', 'Oldsmobile',
     ('warm', 'mullet blond', 'cap navy white', 'aviator', 'handlebar blond', 'jersey white navy')),
    # Lithuania
    ('lt', 'Jonas', 'On Your Bike', 'Blefas', 'Jh 4h', 'Flat Tire',
     ('fair', '', 'helmet yellow green', 'wrap red', '', 'jersey green yellow', 'smirk')),
    ('lt', 'Vytas', 'The Hoop', 'Triukas', '3d 2d', 'Michael Jordan',
     ('fair', 'flat blond', 'headband white', 'wrap green', 'goatee honey', 'jersey green white')),
    ('lt', 'Rasa', 'Amber', 'Statyma', '10c 5c', 'Five and Dime',
     ('fair', 'braids blond', 'wreath green', 'cat orange', '', 'nordic white red', 'lips')),
    # Japan
    ('jp', 'Kenji', 'Karaoke', 'Orimasu', 'Jd 5d', 'Jackson Five',
     ('fair', 'quiff black', 'phones red', 'wayfarer', '', 'hoodie white red', 'smirk')),
    ('jp', 'Hiro', 'The Ninja', 'Orimasen', '8s 6s', 'Maxwell Smart',
     ('fair', '', 'ninja black red', 'wayfarer', '', 'gi black red')),
    ('jp', 'Yuki', 'Level 99', 'Zenbu', '6s 4s', 'Nintendo',
     ('fair', 'fringe pink', 'catphones white pink', 'wrap sky', '', 'hoodie grape pink', 'lips')),
  )
]  # fmt: skip
BY_KEY = {persona.key: persona for persona in CAST}


def of(flag):
  return [persona for persona in CAST if persona.flag == flag]
