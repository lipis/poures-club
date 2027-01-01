"""A member's own year in review (/2026/mine/): story slides with their
numbers in tennis, like the tour of the clubs, and a picture to share at the
end (year_story.py).

It opens on Christmas Day and the homepage offers it until January 7. After
that it stays in the archive with their other years (/years/). The year isn't
over at Christmas: the numbers follow every match until December 31.

Plain module: no App Engine imports. The numbers come from review.py, the
words are here (Greek source text with English in i18n.EN) and the pictures
in templates/my_year.html: a slide's `art` names the block that draws it.
"""

import collections

import seasons

READY = (12, 25)  # month, day
LAST_DAY = seasons.HOLIDAYS_END  # of the next January: the last day in the spotlight
TREES = (12, 1)  # the admins have their links from here on, to try it first

# text and title are templates for the words that control/my_year.py fills in.
Slide = collections.namedtuple('Slide', 'art title text')

# key in review's awards: (emoji, name, whose it is, the line under it).
AWARDS = [
  ('champion', '👑', 'Πρωταθλητής της χρονιάς', 'player', 'Elo {n}'),
  ('climber', '🚀', 'Ο πύραυλος', 'player', '+{n} Elo μέσα στη χρονιά'),
  ('iron', '🦾', 'Σιδερένιος', 'player', '{n} αγώνες'),
  ('streak', '🔥', 'Ασταμάτητος', 'player', '{n} νίκες στη σειρά'),
  ('upset', '🗡️', 'Φονιάς γιγάντων', 'winner', '{n} Elo κάτω'),
  ('best_day', '📈', 'Η μέρα της χρονιάς', 'player', '+{n} Elo σε μία μέρα'),
  ('longest', '⏱️', 'Μαραθώνιος', 'winner', '{n} σετ σε έναν αγώνα'),
  ('social', '🤝', 'Κοινωνικός', 'player', '{n} διαφορετικοί αντίπαλοι'),
]


###############################################################################
# When
###############################################################################
def is_ready_day(today):
  return (today.month, today.day) == READY


def is_ready(year, today):
  """The year is over, or in its last week."""
  return year < today.year or (year == today.year and (today.month, today.day) >= READY)


def featured(today):
  """The year in the spotlight today, with the homepage card. None for most
  of the year."""
  if (today.month, today.day) >= READY:
    return today.year
  if (today.month, today.day) <= LAST_DAY:
    return today.year - 1
  return None


def tree_year(today):
  """The year of the trees in Admin > Members: December to January 7, and from January 1 on with
  an eye in the place of each tree."""
  return today.year if (today.month, today.day) >= TREES else featured(today)


def can_open(user_db, year, today):
  """Everyone from Christmas Day; admins look at it any time before. user_db:
  who is looking, None for a visitor."""
  return is_ready(year, today) or bool(user_db and user_db.admin and year <= today.year)


###############################################################################
# What
###############################################################################
def awards(story, player):
  """[(emoji, name, line, value)] of the club's awards that are theirs."""
  found = []
  for key, emoji, name, whose, line in AWARDS:
    award = story['awards'].get(key)
    if award and award[whose] == player:
      found.append((emoji, name, line, award['value']))
  return found


def slides(stats, won=(), festive=False, live=False):
  """The slides for a player's year in review.year_review(). won: their
  awards. festive: it is in the spotlight. live: the year isn't over yet."""
  found = [
    Slide(
      'start',
      'Το {year} σου με τους Πουρέδες',
      'Η πρώτη σου χρονιά στο τένις μας, {name}. Πάμε να τη δούμε, θέλει ένα λεπτό.'
      if stats['debut']
      else '{name}, πάμε να δούμε τι έγινε στο γήπεδο. Θέλει ένα λεπτό.',
    ),
    Slide('matches', '{matches}', '{sets} σε {days}. Ο πιο γεμάτος μήνας: {month}.'),
  ]
  if stats['wins']:
    found.append(
      Slide(
        'wins', '{wins}', 'Το {rate}% των αγώνων σου. Σε σετ: {sets_won} υπέρ, {sets_lost} κατά.'
      )
    )
  else:
    found.append(
      Slide(
        'wins',
        'Οι νίκες έρχονται',
        'Το {year} δεν βγήκε καμία, αλλά ήσουν στο γήπεδο. Αυτό μετράει.',
      )
    )
  if stats['peak_elo'] > stats['start_elo']:
    found.append(
      Slide(
        'elo',
        'Έφτασες στο {peak}',
        'Το πιο ψηλό Elo σου, στις {peak_date}. Η χρονιά άρχισε στο {start} και τώρα είσαι στο {end}.'
        if live
        else 'Το πιο ψηλό Elo σου, στις {peak_date}. Η χρονιά άρχισε στο {start} και σε άφησε στο {end}.',
      )
    )
  else:
    found.append(
      Slide(
        'elo',
        'Elo {end}',
        'Η χρονιά άρχισε στο {start}. Το {next_year} είναι για να ανέβεις.',
      )
    )
  if stats['best_streak'] > 1:
    one_day = stats['best_run'][0][0] == stats['best_run'][-1][0]
    found.append(
      Slide(
        'streak',
        '{streak} νίκες στη σειρά',
        'Το μεγαλύτερο σερί σου, όλο σε μία μέρα: {run_from}.'
        if one_day
        else 'Το μεγαλύτερο σερί σου: {run_from} – {run_to}.',
      )
    )
  found.append(
    Slide('rival', 'Εσύ και {rival}', 'Με κανέναν δεν έπαιξες πιο πολύ: {rival_matches}.')
  )
  if stats['best_win']:
    found.append(
      Slide(
        'best-win',
        'Η νίκη της χρονιάς',
        'Το πιο ψηλό Elo που κέρδισες: {beaten} με {beaten_elo}, στις {win_date}.',
      )
    )
  if won:
    found.append(
      Slide(
        'awards',
        'Πήρες και βραβείο' if len(won) == 1 else 'Πήρες και βραβεία',
        'Από τα βραβεία της παρέας για το {year}, μέχρι τώρα.'
        if live
        else 'Από τα βραβεία της παρέας για το {year}.',
      )
    )
  found.append(
    Slide(
      'end',
      'Καλή χρονιά, {name}' if festive else 'Αυτό ήταν το {year} σου',
      'Όλα σε μία εικόνα, για όπου θέλεις να τη δείξεις. Αν παίξεις κι άλλο φέτος, αλλάζει κι αυτή.'
      if live
      else 'Όλα σε μία εικόνα, για όπου θέλεις να τη δείξεις.',
    )
  )
  return found


def chart(path, width=320, height=110, margin=8):
  """(x, y) of the points of an Elo line in a box, and the index of the
  highest one."""
  low, high = min(path), max(path)
  spread = (high - low) or 1
  step = width / max(1, len(path) - 1)
  points = [
    (round(i * step, 1), round(margin + (high - elo) / spread * (height - 2 * margin), 1))
    for i, elo in enumerate(path)
  ]
  return points, path.index(high)
