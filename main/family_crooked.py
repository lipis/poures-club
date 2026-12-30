"""The crooked house: how the house of a family can look (family_homes.LOOKS).

It is always night there, the moon is out, and everything is a little upside down: fog is good
weather and a dark room is the best one. Nothing in it is there to scare anybody, and nothing
is about anything sad: whoever is small has to laugh with it.

On top of the page is the house itself (macro/family_crooked.html), with whoever lives in it at
its windows and the time on its tower. The secrets around it (spots, in there) wake up when
they are tapped (site/family-crooked.ts), and whoever finds them all has the whole house up.
Under it is what the house says today (says()), or, while Santa is on his way
(family_space.santa), how many times his bats still have to flap: here he comes with them.

All of the drawings are ours, and what is heard is made on the spot.

No App Engine imports here; tests in tests/family_crooked_test.py.
"""

FLAPS = 8  # a second, of each bat

# One for each day, round and round.
SAYINGS = (
  'Τι τρομερά ωραία νύχτα. Καλημέρα!',
  'Ο καιρός σήμερα: ομίχλη. Υπέροχα!',
  'Σήμερα δεν σκουπίζουμε. Κοιμούνται οι αράχνες.',
  'Το τρίτο σκαλοπάτι τρίζει. Σας λέει καλημέρα.',
  'Ποιος άφησε το φως ανοιχτό; Είχαμε τόσο ωραίο σκοτάδι.',
  'Η πανοπλία βγήκε βόλτα. Θα γυρίσει για το βραδινό.',
  'Το φυτό πεινάει. Μην του δώσετε το χέρι σας.',
  'Βρέθηκε μία κάλτσα. Περπατούσε μόνη της.',
  'Το ρολόι τρέχει. Βιάζεται να νυχτώσει.',
  'Στραβό είναι το σπίτι. Έτσι βλέπει καλύτερα το φεγγάρι.',
  'Οι νυχτερίδες ξύπνησαν ανάποδα. Όλα καλά.',
)


def says(today):
  """What the house has to say that day."""
  return SAYINGS[today.toordinal() % len(SAYINGS)]


def flaps(left):
  """How many each bat still has to do, from how long Santa is still on his way for."""
  return int(left.total_seconds() * FLAPS)
