"""The links of the contracts, and what is there before whoever opens one has signed in.

There is a contract for whoever runs a part of the club (hiring.py), for a seat in a box, for the
list and for the team of the Academy (teams.py), for its diploma (diplomas.py), with another club
(academy_friends.py) and for the roster of Stoixismash (chips.py). All of them go around on WhatsApp,
and in a chat there may be more people than the one who signs.

1. For a chat they are all the same: a closed folder, with the name on it blacked out. It says that
   there is a contract, and not which one, who sends it or whose it is.
2. Whoever isn't signed in finds the same folder at the address of the contract itself, and the
   button that opens it (auth.contract_page). It is no sign-in page like all the others: they came to
   read something. It looks the same for a contract that doesn't exist.
3. What is behind it is up to the page of each. One that opens without an account, for whoever has
   the link, shows the folder in a chat too: it has graph() in its template.

A new kind of contract is an address in PAGE."""

import re

import flask

import i18n
from i18n import gettext as _

CARD = 1  # goes up when the picture of the folder changes, so that chats fetch the new one

PAGE = re.compile(
  r'/((contract|teams/contract|branches|academy/agreement|academy/diploma)/[^/]+'
  r'|stoixismash/contract|pact)/'
)


def is_one(path):
  """Whether this is the page of a contract, and not something that is tapped on it."""
  return bool(PAGE.fullmatch(path))


def graph():
  """What a chat shows of any of them (bit/graph.html), in the language of the page."""
  return {
    'share_title': _('Έχεις ένα συμβόλαιο'),
    'description': _('Είναι μόνο για σένα. Πάτα για να το διαβάσεις.'),
    'og_image': flask.url_for('og_contract', l=i18n.get_lang(), v=CARD),
  }
