"""The same night as in tv_reunion.py, all over New York (Lipis, 2026-12-31: "go nuts", "New York
style, and for the first time in many years, it's happening again officially with a brand new
club"): somebody big on the Empire State, the lady of the harbour with a hand, the tree with
chips on it, a ribbon on Avenue P, five towers that left their lights on, and all of Times
Square at once.

What tv_reunion.py promises holds here too: only for us, no name of anybody, no money, and gone
when the night itself is on. The club is the pub of poker_club.py. The city speaks English, so
only why it is on and what the ticker says are in the language of the page."""

import clubs
from i18n import gettext as _
from poker_club import PUB

from .tv_reunion import about
from .tv_reunion import tonight
from .tv_spots import spot


@spot('plaza', clubs.POKER, 'TIMES SQUARE', 'Όλη η πλατεία', seconds=15)
def plaza(viewer):
  night = tonight(viewer)
  return night and about(
    night,
    _('Το βλέπεις γιατί απόψε νοικιάσαμε όλη την πλατεία. Χρωστάμε τα φώτα.'),
    _('Η πόκα επίσημα ξανά, μετά από χρόνια, σε ολοκαίνουργιο club: {pub}', pub=PUB),
    pub=PUB,
  )


@spot('nuts', clubs.POKER, 'THE NUTS', 'Κάποιος στο Empire State', seconds=13)
def nuts(viewer):
  night = tonight(viewer)
  return night and about(
    night,
    _('Το βλέπεις γιατί κάποιος σκαρφάλωσε στο Empire State. Έχει δύο άσους και δεν κατεβαίνει.'),
    _('Μια πατάτα στην κορυφή του Empire State. Λέει ότι περιμένει την πρώτη μοιρασιά.'),
    pub=PUB,
  )


@spot('liberty', clubs.POKER, 'LIBERTY', 'Η κυρία του λιμανιού', seconds=13)
def liberty(viewer):
  night = tonight(viewer)
  return night and about(
    night,
    _('Το βλέπεις γιατί το άγαλμα κοίταξε τα φύλλα του και δεν κουνήθηκε. Ποτέ δεν κουνιέται.'),
    _('Το Άγαλμα της Ελευθερίας δεν δουλεύει απόψε. Έχει χαρτί.'),
    pub=PUB,
  )


@spot('rink', clubs.POKER, 'CHRISTMAS POKER NIGHT', 'Το δέντρο με τις μάρκες', seconds=13)
def rink(viewer):
  night = tonight(viewer)
  return night and about(
    night,
    _('Το βλέπεις γιατί είναι Χριστούγεννα και κάποιος στόλισε το δέντρο με μάρκες.'),
    _('Η χριστουγεννιάτικη πόκα γύρισε. Πρώτη φορά μετά από χρόνια, και επίσημα.'),
    pub=PUB,
  )


@spot('opening', clubs.POKER, 'GRAND OPENING', 'Εγκαίνια', seconds=13)
def opening(viewer):
  night = tonight(viewer)
  return night and about(
    night,
    _('Το βλέπεις γιατί απόψε κόβουμε κορδέλα. Για υπόγειο δεν ξέρει κανείς τίποτα.'),
    _('Εγκαίνια απόψε, {hour}: {pub}. Ολοκαίνουργιο club, παλιά μούτρα.', hour=night.hour, pub=PUB),
    pub=PUB,
  )


@spot('years', clubs.POKER, 'OFFICIAL', 'Χρόνια χωρίς πόκα')
def years_without(viewer):
  night = tonight(viewer)
  return night and about(
    night,
    _('Το βλέπεις γιατί μετρούσαμε χρόνια, και απόψε ο μετρητής γυρίζει στο μηδέν.'),
    _('Χρόνια χωρίς επίσημη πόκα: από απόψε, μηδέν'),
    pub=PUB,
  )


@spot('subway', clubs.POKER, 'NEXT STOP', 'Επόμενη στάση', seconds=13)
def subway(viewer):
  night = tonight(viewer)
  return night and about(
    night,
    _('Το βλέπεις γιατί απόψε όλες οι γραμμές πάνε εκεί. Για τον γυρισμό, βλέπουμε.'),
    _('Μετρό: απόψε όλα τα τρένα πάνε στην Avenue P'),
    pub=PUB,
  )


@spot('towers', clubs.POKER, 'NEW YORK', 'Η πόλη δεν κοιμάται')
def towers(viewer):
  night = tonight(viewer)
  return night and about(
    night,
    _('Το βλέπεις γιατί πέντε ουρανοξύστες ξέχασαν τα φώτα αναμμένα. Στη σωστή σειρά.'),
    _('Απόψε, {hour}: η πόλη που δεν κοιμάται ποτέ έχει και λόγο', hour=night.hour),
    pub=PUB,
  )


# All of them, for the programme, like the ones of tv_reunion.py.
NAMES = ('plaza', 'nuts', 'liberty', 'rink', 'opening', 'years', 'subway', 'towers')
