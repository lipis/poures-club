"""The personal pages with a secret address: two funny words, like /sleepy-potato/,
so that whoever has one can't guess the next (Lipis, 2026-12-27).

The words a page starts with are worked out from its key and the secret key of the
site, so they are the same every time and nowhere to be read. An admin can give it
others (Admin > Hidden pages), and those are only in the datastore. In the code a page
lives under /@<key>/ with everything of it (its pictures too), and
control/secret_page.py swaps that for its words, both ways. Asked for as it is in the
code, there is no such page.

An address always has a dash in it, and that of a member never does (User.link_of), so
it can't be the page of one.

Every page starts private: only the one it is about and the one who made it see it, the
other admins neither. Whoever it is about has one switch on top of it that makes it
public, and private again (Lipis, 2026-12-27; `open` in model/secret_page.py). A public one
is there for everybody, search engines too (Lipis, 2026-12-28), and the profile of its
member leads to it (own_pages.py), and Poures TV (Lipis, 2026-12-30).

Whoever it is about is in PAGES. One that can't say it there goes to the member with the
name in its file (give()), and the one who made it can pick somebody else in Admin > Hidden
pages (Lipis, 2026-12-27; `user_key` there). Until then it is on nobody's profile.

Somebody who says yes in person doesn't have to find the switch: the next deploy makes
their page public, once (migrate.SAID_YES), and from then on the switch is theirs as ever.

An admin who sees a private one can also send it to somebody (Lipis, 2026-12-27). That
link has a seal behind the words, like /sleepy-potato-k3v9qm2x/, and opens the page for
whoever has it, while it stays private for the rest. The seal is worked out from the
words, so another address takes back every link that was sent.

A new page needs its line in PAGES, its routes under /@<key>/, a line in own_pages.py,
its name in control/hidden_page.py, secret.bar() on top of its template (macro/secret.html)
and a QR code of its own at the end of it (macro/qr_card.html). Never write its words in the
repository."""

import hashlib
import hmac
import secrets

from google.appengine.ext import ndb
from unidecode import unidecode

import champ
import duo
import foodie
import model
import my_runs
import rafters
import road

# key: whoever it is about (User.known_as), or None: then member_of() knows
PAGES = {
  'road': road.RIDER,
  'duo': duo.RIDER,
  'rafters': rafters.RIDER,
  'band': None,
  'champ': champ.CHAMP,
  'foodie': foodie.FOODIE,
  'dj': None,
  'radio': None,
}

FIRST = """
  absent ancient angry awkward baked bashful bendy blurry bossy bouncy brave breezy
  bubbly bumpy buttery careless cheeky cheesy chubby clumsy cosmic cranky crispy
  crooked crunchy curly dancing dizzy dramatic dreamy dusty electric elegant fancy
  fearless fizzy floppy fluffy foggy forgetful fried frosty frozen funky fuzzy gentle
  giggly golden greasy grumpy hairy happy hungry invisible itchy jazzy jolly jumpy
  lazy lonely loud lucky magic mashed melted mighty misty moody mysterious nervous
  noisy nosy odd peppery picky polite proud puzzled quiet restless roasted royal rusty
  salty sassy secret shaky shiny shy silent silly sleepy slippery smoky sneaky snoring
  soggy sparkly spicy spooky sticky stubborn sweaty tangled ticklish tiny toasted
  tricky twisted velvet wandering wiggly wild wobbly wonky zesty
""".split()
SECOND = """
  accordion acorn anchovy avocado bagel banana banjo beetroot biscuit blender broccoli
  bucket burrito cactus candle carrot castle cauliflower cheese chimney coconut comet
  cookie crab croissant cucumber cupcake donkey doorbell doughnut dumpling eggplant
  falafel flamingo flipflop fridge garlic ghost giraffe goat hammock hamster hedgehog
  helmet hippo jellyfish kebab kettle kiwi ladder lantern lasagna lemon llama lobster
  mango marmalade meatball melon mitten moose moustache muffin mushroom noodle octopus
  olive omelette onion otter pancake panda papaya parrot peanut pebble pelican penguin
  pickle pigeon pineapple pistachio pizza platypus popcorn potato pretzel pudding
  pumpkin puffin radish raccoon ravioli robot rocket sandal sandwich sardine scooter
  seagull snail sock sombrero spaghetti spoon squid submarine suitcase taco teapot
  toaster tomato tortoise trombone trumpet turnip ukulele umbrella waffle walnut
  walrus watermelon yoghurt zucchini
""".split()


# What a seal is made of: no letters that look like others.
SEAL = 'abcdefghjkmnpqrstuvwxyz23456789'
SEAL_LETTERS = 8


def _number(secret, text):
  """A big number that only whoever has the secret key can work out."""
  return int.from_bytes(hmac.new(secret, text.encode(), hashlib.sha256).digest())


def all_words(secret):
  """{key: the two words it starts with}, never the same for two pages."""
  found = {}
  for key in PAGES:
    turn = 0
    while key not in found:
      number = _number(secret, 'secret-page:%s:%d' % (key, turn))
      number, second = divmod(number, len(SECOND))
      words = '%s-%s' % (FIRST[number % len(FIRST)], SECOND[second])
      if words not in found.values():
        found[key] = words
      turn += 1
  return found


def some_words(count):
  """Random ones, for whoever wants another address."""
  return ['%s-%s' % (secrets.choice(FIRST), secrets.choice(SECOND)) for _ in range(count)]


def seal(secret, text, letters=SEAL_LETTERS):
  """Some letters that stand for a text, and that nobody can make up without the secret key."""
  number, found = _number(secret, 'seal:%s' % text), ''
  for _ in range(letters):
    number, letter = divmod(number, len(SEAL))
    found += SEAL[letter]
  return found


def sealed(secret, part, words):
  """The words of an address and a seal, for a link that opens a private page. part: how
  the addresses that it opens start in the code, like /@road/."""
  return '%s-%s' % (words, seal(secret, '%s:%s' % (part, words)))


def member_of(key):
  """Whoever the page is about (User.known_as), or None: they may have no account."""
  if PAGES[key]:
    return PAGES[key]
  page_db = model.SecretPage.get_by_id(key)
  user_db = page_db.user_key.get() if page_db and page_db.user_key else None
  return user_db.known_as if user_db and user_db.active else None


def person_of(key):
  """The member that the page is about, or None."""
  return model.User.known(member_of(key))


def members():
  """{key: whoever each page is about (User.known_as), or None}."""
  return {key: member_of(key) for key in PAGES}


def names_in(text):
  """First names and surnames letter by letter in Latin, the way they are written abroad:
  Ευριπίδης is euripides. greek.sounds() has it as evripidis."""
  return set(unidecode(text.lower()).replace('ph', 'f').split())


def namesake(name, user_dbs):
  """The one of user_dbs who has the most of a name in theirs, or None when nobody has any
  of it, or more than one have as much."""
  scores = [len(names_in(name) & names_in('%s %s' % (db.name, db.nickname))) for db in user_dbs]
  most = max(scores, default=0)
  return user_dbs[scores.index(most)] if most and scores.count(most) == 1 else None


def give(key, name):
  """The page goes to the member who has the whole name that its file says, unless it is
  somebody's already."""
  page_db = model.SecretPage.get_by_id(key) or model.SecretPage(id=key)
  names, user_db = names_in(name), namesake(name, model.User.members())
  if not page_db.user_key and user_db and len(names) > 1 and names <= names_in(user_db.name):
    page_db.user_key = user_db.key
    page_db.put()


def move(user_key, old_keys):
  """These accounts were all one person's: their page goes to the one that stays."""
  for page_db in ndb.get_multi([ndb.Key(model.SecretPage, key) for key in PAGES]):
    if page_db and page_db.user_key in old_keys:
      page_db.user_key = user_key
      page_db.put()


def is_about(key, user_db):
  if not user_db or not user_db.active:
    return False
  name = member_of(key)
  return bool(name) and user_db.known_as == name


def always_sees(key, user_db):
  """Whether they see the page also while it is private."""
  return is_about(key, user_db) or my_runs.is_owner(user_db)


def picks_member(key, user_db):
  """Who says whose page it is, when the code doesn't: whoever made it."""
  return not PAGES[key] and my_runs.is_owner(user_db)


def has_switch(key, user_db):
  """Who makes the page public, and private again: whoever it is about. They may have no
  account, so one that isn't in the code has the switch for whoever made it too."""
  return is_about(key, user_db) or picks_member(key, user_db)
