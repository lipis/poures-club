"""The share of each founder. They sign nothing (statutes.py), so this is the only paper that they
have, and it hangs in a frame on their wall (control/organization.py, founders.html). It is the
same for all of them, and number 1, but for two things.

1. The potato on it is the one of their badge (founders.py), so no two of them look the same.
2. At the bottom are its coupons, as on a real one: one a year, from this year on. Each of them is
   good for something, and in no year for the same as that of another founder.

It is a game between friends, like the contracts (hiring.py): there is no money in it."""

# What a coupon is good for, in Greek. i18n.py has the rest.
COUPONS = (
  'Μία ρεβάνς',
  'Ένα «τα έλεγα εγώ»',
  'Μία δικαιολογία για ήττα',
  'Η καλή καρέκλα, για ένα βράδυ',
  'Τα μπαλάκια τα φέρνει άλλος',
  'Μία ιστορία από το {year}, χωρίς διακοπή',
  'Πέντε λεπτά ζέσταμα ακόμα',
  'Ένα «άλλη μία και φεύγω»',
  'Διαλέγει πλευρά, χωρίς κλήρο',
  'Μία απουσία, χωρίς ερωτήσεις',
  'Η θέση μπροστά στο αυτοκίνητο',
  'Το τελευταίο κομμάτι πίτσα',
)
STEP = 5  # from one founder to the next: it has nothing in common with how many there are
SHOWN = 4  # years


def coupons(place, year):
  """[(year, what it is good for)] on the share of the founder at this place among them."""
  return [(one, COUPONS[(one + place * STEP) % len(COUPONS)]) for one in range(year, year + SHOWN)]
