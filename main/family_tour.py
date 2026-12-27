"""The family's own tour, /family/tour/: what is in the house, for whoever has
just come in from their invitation (family.py). It is about the family and nothing
else, but for one slide: whoever is in none of the clubs hears there what else is
on the site.

Everyone gets their own. The people in it are the real ones, as seen from their
side (kin.py), the clock is theirs, and whoever has nieces and nephews learns what
the button with their face does. The small ones have other words, and their toy to
play with, and hear that they have a room (family_room.py). Their parents hear what is
theirs to do. They can see the tour of a child together with them, and the keeper
that of everybody, to know what they get.

It moves like the tour of the clubs (site/tour.ts), only slower: a grandmother
reads it too. The clubs' tour never says a word about the family.

Plain module: the words are here and the pictures in templates/family_tour.html,
where a slide's `art` names the block that draws it. Greek source text with
English in i18n.EN. Tests in tests/family_tour_test.py.
"""

from collections import namedtuple

# art: which picture goes with it. look: the wall behind it (family-clock.css), ''
# for their own. The day goes by as they walk around: it ends at night.
Slide = namedtuple('Slide', 'art look title text')

FOR_ALL = (
  Slide(
    'hello',
    'phone',
    'Καλώς ήρθες σπίτι, {name}',
    'Εδώ είναι όλη η οικογένεια και δεν μας βλέπει κανένας άλλος. Πάμε μια βόλτα;',
  ),
  Slide(
    'house',
    'phone',
    'Κάθε γενιά στον όροφό της',
    'Το ασανσέρ πάει από χρονιά σε χρονιά, ως τους πιο μικρούς.',
  ),
  Slide(
    'roles',
    'pendulum',
    'Για τον καθένα είσαι κάτι άλλο',
    'Ο καθένας βλέπει την οικογένεια από τη δική του μεριά, κι εσύ από τη δική σου.',
  ),
  Slide(
    'clock',
    '',
    'Το δικό σου ρολόι',
    'Κάθε γενιά έχει το ρολόι της εποχής της. Μετράει μέχρι τα γενέθλιά σου και τα στρογγυλά νούμερα της ζωής σου.',
  ),
  Slide(
    'next',
    'flaps',
    'Κανείς δεν ξεχνάει κανέναν',
    'Γενέθλια, πρώτες μέρες στο σχολείο και μεγάλα νούμερα, με τη σειρά που έρχονται.',
  ),
  Slide(
    'called',
    'duck',
    'Σε παίρνουν με ένα πάτημα',
    'Τα ανίψια σου έχουν το πρόσωπό σου σε ένα κουμπί. Το πατάνε και χτυπάει το WhatsApp σου.',
  ),
  Slide(
    'toys',
    'dino',
    'Τα παιδιά έχουν παιχνίδια',
    'Το παιχνίδι αλλάζει όσο μεγαλώνουν και κάθε πάτημα παίζει μια νότα. Δοκίμασέ το.',
  ),
  Slide(
    'room',
    'flaps',
    'Το ψυγείο μας',
    'Ό,τι ζωγραφίζουν τα παιδιά κρέμεται εδώ, να το βλέπουμε όλοι.',
  ),
  Slide(
    'photos',
    'radio',
    'Τα χρόνια μας',
    'Οι φωτογραφίες μας, η μία χρονιά κάτω από την άλλη. Με ένα πάτημα γίνονται ταινία.',
  ),
  Slide(
    'else',
    'neon',
    'Και τι άλλο έχει εδώ;',
    'Δίπλα μένουν οι Πουρέδες: ο {keeper} και η παρέα του, που παίζουν μαζί από το {founded}. Θέλεις να μπεις σε κάποιο club; Πες του το.',
  ),
  Slide(
    'end',
    'moon',
    'Το σπίτι είναι ανοιχτό',
    'Μπαίνεις όποτε θέλεις, με το Google σου.',
  ),
)
# {art: (title, text)}: where the small ones hear something else.
FOR_SMALL = {
  'hello': ('Γεια σου, {name}!', 'Αυτό είναι το σπίτι μας. Πάμε να το δούμε;'),
  'house': (
    'Εδώ είμαστε όλοι',
    'Πάνω οι πιο μεγάλοι, κάτω οι πιο μικροί. Βρες πού είσαι εσύ!',
  ),
  'clock': (
    'Αυτό το παιχνίδι είναι δικό σου',
    'Πάτα το πολλές φορές: παίζει ένα τραγούδι μέχρι να φτάσει εκεί που πάει.',
  ),
  'roles': (
    'Ο καθένας σε λέει αλλιώς',
    'Όλοι έχουν μια δική τους λέξη για σένα. Τις ξέρεις όλες;',
  ),
  'next': (
    'Πόσες μέρες μένουν;',
    'Εδώ βλέπεις ποιος έχει γενέθλια και πόσες μέρες θέλει ακόμα.',
  ),
  'called': ('Κάλεσε όποιον θέλεις', 'Πατάς ένα πρόσωπο και χτυπάει το τηλέφωνό του. Έτσι απλά.'),
  'room': (
    'Έχεις δικό σου δωμάτιο!',
    'Διάλεξε χρώμα και ζώο, και ζωγράφισε κάτι. Θα κρεμαστεί στο ψυγείο, να το δούμε όλοι.',
  ),
  'else': (
    'Κι οι μεγάλοι παίζουν!',
    'Δίπλα μένουν οι Πουρέδες: ο {keeper} και η παρέα του. Αυτά είναι τα παιχνίδια τους.',
  ),
  'end': ('Αυτό ήταν!', 'Το σπίτι είναι πάντα ανοιχτό για σένα.'),
}


# The parents of a small one, who has a room (family.runs): theirs to write as well.
FOR_PARENTS = (
  'Για τα παιδιά σου αποφασίζεις εσύ',
  'Με το μολύβι στην κάρτα τους αλλάζεις ό,τι θέλεις. Στο δωμάτιό τους διαλέγετε χρώμα και ζώο, και ό,τι ζωγραφίζουν κρέμεται στο ψυγείο μας.',
)
# Whoever adds photos too (family.adds_photos) hears it here.
FOR_ADDING = 'Οι φωτογραφίες μας, η μία χρονιά κάτω από την άλλη. Βάζεις κι εσύ τις δικές σου, από το Google Photos.'


def slides(there, small, adds=False, parent=False):
  """Those of somebody's tour, in order. there: the arts there is something to show
  in. Nobody needs the toys who has one, or whom the children call."""
  found = []
  for slide in FOR_ALL:
    if slide.art not in there:
      continue
    if slide.art == 'toys' and (small or 'called' in there):
      continue
    if small and slide.art in FOR_SMALL:
      title, text = FOR_SMALL[slide.art]
      slide = slide._replace(title=title, text=text)
    if parent and slide.art == 'room':
      title, text = FOR_PARENTS
      slide = slide._replace(title=title, text=text)
    if adds and slide.art == 'photos':
      slide = slide._replace(text=FOR_ADDING)
    found.append(slide)
  return found
