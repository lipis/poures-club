"""What each club calls its captain (Lipis, 2026-12-23).

One title per club, the same everywhere the captain is mentioned: the tags,
the club pages, the manage page, the handover and its notification, and the
messages they send to the club.
A club that isn't here has a plain captain. Only the words change: who the
captain is stays in User.owns, and the admin pages say Owner.
"""

import clubs
import i18n

# {club key: (title, the new one, whom)}, Greek source text. The title has its
# English in i18n.EN; the other two are for the Greek sentences only, which
# need the gender and the case.
DEFAULT = ('Αρχηγός', 'ο νέος αρχηγός', 'αρχηγό')
TITLES = {
  clubs.POKER: ('Ιδιοκτήτης', 'ο νέος ιδιοκτήτης', 'ιδιοκτήτη'),
  clubs.CHESS: ('Πρώτη σκακιέρα', 'η νέα πρώτη σκακιέρα', 'πρώτη σκακιέρα'),
  clubs.AGENTS: ('Root', 'ο νέος root', 'root'),
  clubs.MARATHON: ('Προπονητής', 'ο νέος προπονητής', 'προπονητή'),
  clubs.CYCLING: ('Αρχηγός του δρόμου', 'ο νέος αρχηγός του δρόμου', 'αρχηγό του δρόμου'),
  clubs.TRAILS: ('Οδηγός βουνού', 'ο νέος οδηγός βουνού', 'οδηγό βουνού'),
  # Somebody has seen them up there, a little blurred.
  clubs.SNOW: ('Yeti', 'ο νέος Yeti', 'Yeti'),
  # Of a pub, and what a dog calls its owner.
  clubs.BULLDOGS: ('Αφεντικό', 'το νέο αφεντικό', 'αφεντικό'),
  clubs.STUDIO: ('Παραγωγός', 'ο νέος παραγωγός', 'παραγωγό'),
  clubs.WARCRAFT: ('Πολέμαρχος', 'ο νέος πολέμαρχος', 'πολέμαρχο'),
}


def title(club_key):
  """The captain's title in this club, in the current language."""
  return i18n.gettext(TITLES.get(club_key, DEFAULT)[0])


def words(club_key):
  """The title in the forms the sentences about a captain take, to pass on to
  gettext: Greek uses new, New, whom, the and The, English uses title."""
  _title, new, whom = TITLES.get(club_key, DEFAULT)
  the = new.split()[0]  # ο, η or το
  return {
    'title': title(club_key).lower(),
    'new': new,
    'New': new[0].upper() + new[1:],
    'whom': whom,
    'the': the,
    'The': the.capitalize(),
  }
