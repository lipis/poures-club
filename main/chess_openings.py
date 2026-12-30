"""The openings that we play, by the name that they have in Greek. chess.com names the opening
of every game in its address (ECOUrl), with every branch of it after the name: here it's only
the opening, so that the games of the same one count together. One that isn't here keeps
chess.com's words.

All of it is pure."""

import re

# (how chess.com's names of it start, what we call it), the longer start before the shorter.
OURS = (
  ('Queens-Gambit', 'Γκαμπί της Βασίλισσας'),
  ('Kings-Gambit', 'Γκαμπί του Βασιλιά'),
  ('Kings-Indian-Attack', 'Ινδική Επίθεση του Βασιλιά'),
  ('Kings-Indian-Defense', 'Ινδική Άμυνα του Βασιλιά'),
  ('Kings-Fianchetto', 'Φιανκέτο του Βασιλιά'),
  ('Kings-Pawn', 'Άνοιγμα με το πιόνι του Βασιλιά'),
  ('Queens-Pawn', 'Άνοιγμα με το πιόνι της Βασίλισσας'),
  ('Queens-Indian', 'Ινδική Άμυνα της Βασίλισσας'),
  ('Nimzo-Indian', 'Άμυνα Νίμτσο-Ινδική'),
  ('Indian-Game', 'Ινδική Άμυνα'),
  ('Sicilian', 'Σικελική Άμυνα'),
  ('Closed-Sicilian', 'Σικελική Άμυνα'),
  ('Alapin-Sicilian', 'Σικελική Άμυνα'),
  ('Scandinavian', 'Σκανδιναβική Άμυνα'),
  ('Caro-Kann', 'Άμυνα Κάρο-Καν'),
  ('French', 'Γαλλική Άμυνα'),
  ('Slav', 'Σλαβική Άμυνα'),
  ('Semi-Slav', 'Σλαβική Άμυνα'),
  ('Petrovs', 'Άμυνα Πετρόφ'),
  ('Philidor', 'Άμυνα Φιλιντόρ'),
  ('Grunfeld', 'Άμυνα Γκρίνφελντ'),
  ('Alekhines', 'Άμυνα Αλιέχιν'),
  ('Nimzowitsch', 'Άμυνα Νίμτσοβιτς'),
  ('Owens', 'Άμυνα Όουεν'),
  ('Pirc', 'Άμυνα Πιρτς'),
  ('Modern', 'Μοντέρνα Άμυνα'),
  ('Italian', 'Ιταλική Παρτίδα'),
  ('Giuoco', 'Ιταλική Παρτίδα'),
  ('Ruy-Lopez', 'Ισπανική Παρτίδα'),
  ('Vienna', 'Βιεννέζικη Παρτίδα'),
  ('Scotch', 'Σκωτσέζικη Παρτίδα'),
  ('Four-Knights', 'Παρτίδα των Τεσσάρων Ίππων'),
  ('Three-Knights', 'Παρτίδα των Τριών Ίππων'),
  ('Center-Game', 'Κεντρική Παρτίδα'),
  ('Bishops', 'Άνοιγμα του Αξιωματικού'),
  ('Reti', 'Άνοιγμα Ρέτι'),
  ('Catalan', 'Καταλανικό Άνοιγμα'),
  ('English-Opening', 'Αγγλική Παρτίδα'),
  ('Torre', 'Επίθεση Τόρε'),
  ('Colle', 'Σύστημα Κόλε'),
  ('London', 'Σύστημα του Λονδίνου'),
)
# Where the name ends and the moves start, such as -2.e5 or ...Bc5.
MOVES = re.compile(r'[-.]+\d+\..*$|\.\.\..*$')


def find(key):
  """(what it's called, whether that is one of OURS and has translations) out of the end of
  chess.com's address, such as Queens-Gambit-Declined-3.Nc3. ('', False) for no opening."""
  if not key or key == 'Undefined':
    return '', False
  for start, name in OURS:
    if key.startswith(start):
      return name, True
  return MOVES.sub('', key).replace('-', ' '), False
