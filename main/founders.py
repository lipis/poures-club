"""The badge of a founder on their own page: a potato and two short lines. It used to be a big
card, the same one for all of them (Lipis, 2026-12-30: "let's get every founder a special" one,
"depending on what they are, where their current position. So let them know that they are
founders and also in charge or active ... And make it smaller").

1. The first line is of 2002: a founder, with the race that they played at Dec. The last one is
   of this year: what they run, or else the clubs that they are in. Between the two goes a
   marathon under three hours, for whoever has one, with its year ("founder and sub-3").
2. Nobody types any of it. What they run is in Admin > Departments (branches.py), and when that
   changes, so does the badge.
3. The potato says the same two things. Its skin is that of their race, and it wears what they
   run, or else a club of theirs that none of the others has on, or else what their race does.
   No two of them are the same while there is something left to wear.
4. It says only what everybody may know. A branch that isn't in WHERE is never said, and what
   somebody does in a closed club (clubs.CLOSED) is for whoever is in it.
5. It is a quiet thing. From OFF_FROM on each of them can turn off their own, and nobody else
   can ("give them the option to turn it off"). The Founder tag (bit/user_tags.html) always
   stays: they do things in the clubs of others too, and sign them as founders (push.signed),
   so that nobody is surprised.

The page has it in bit/founder_badge.html, and the switch is in control/founder.py."""

import collections
from datetime import date

import branches
import clubs
import config
import i18n
from i18n import gettext as _

OFF_FROM = date(2027, 2, 1)

# What may be said of whoever runs something, and where that is: nothing more for a title that
# says it already.
WHERE = {
  clubs.TENNIS: 'στο Τένις',
  clubs.POKER: 'στο Πόκερ',
  clubs.CHESS: '',
  clubs.AGENTS: 'στους Agents',
  clubs.MARATHON: 'στον Μαραθώνιο',
  clubs.CYCLING: 'στο Ποδήλατο',
  clubs.TRAILS: '',
  clubs.SNOW: 'στο Χιόνι',
  clubs.BULLDOGS: 'στους Bulldogs',
  clubs.STUDIO: 'στο Studio',
  clubs.WARCRAFT: 'στο Warcraft III',
  'padel': 'στο Padel',
  'beach-volley': 'στο Beach volley',
  '3on3': 'στο 3 on 3',
  'chess-tour': '',
  'academy': 'στην Poures Academy',
  'academy-tennis': 'στην Poures Academy',
}
# What there is to wear for a branch (macro/potato.html).
WEARS = {**{key: key for key in clubs.KEYS}, 'academy': 'academy', 'academy-tennis': 'academy'}
MOST = 4  # clubs by name. For whoever is in more, it says how many.

# lines: [(year, text)], what they are now last. off: they have turned it off, so only they see it.
Badge = collections.namedtuple('Badge', 'wears race lines off')


def runs(user_db, closed=()):
  """The branches of theirs that whoever doesn't know of the closed clubs may hear of."""
  return [
    one
    for key, one in branches.BRANCHES.items()
    if key in WHERE
    and key not in closed
    and one.has(user_db)
    and not user_db.in_training(key)
    and one.url()
  ]


def is_in(user_db, closed=()):
  """Their clubs, by key. The first line has said Warcraft III already, if it has their race."""
  said = {*closed, clubs.WARCRAFT} if user_db.wc3_race else closed
  return [key for key in user_db.club_tags_keys() if key not in said]


def wardrobe(founder_dbs, closed=()):
  """{the id of a founder: what their potato wears}. For whoever isn't in it nothing is left."""
  worn = {}
  for wants in (
    lambda db: [WEARS[one.key] for one in runs(db, closed) if one.key in WEARS],
    lambda db: is_in(db, closed),
    lambda db: [db.wc3_race[0]] if db.wc3_race else [],
  ):
    for db in founder_dbs:
      free = [one for one in wants(db) if one not in worn.values()]
      if free and db.key.id() not in worn:
        worn[db.key.id()] = free[0]
  return worn


def then(user_db):
  """Who they were when it all began."""
  race = user_db.wc3_race
  return _('Ιδρυτής, {race} στο Dec', race=race[2]) if race else _('Ιδρυτής, στο Dec')


def now(user_db, closed=()):
  """What they are today."""
  jobs = {}
  for one in runs(user_db, closed):
    jobs.setdefault(_(one.title), []).append(_(WHERE[one.key]))
  texts = []
  for title, where in jobs.items():
    text = f'{title} {i18n.listed(where)}'.strip()
    texts.append(text[0].lower() + text[1:] if texts else text)
  if texts:
    return ', '.join(texts)

  keys = is_in(user_db, closed)
  if len(keys) > MOST:
    return _('Ακόμα εδώ, σε {n} club', n=len(keys))
  if keys:
    names = [_(name) for key, _icon, name in clubs.CLUBS if key in keys]
    return _('Ακόμα εδώ: {clubs}', clubs=i18n.listed(names))
  race = user_db.wc3_race
  return _('Ακόμα {race}', race=race[2]) if race else _('Ακόμα εδώ')


def badge(user_db, founder_dbs, today, closed=(), sub_3=None):
  """founder_dbs: all of them, for what each potato wears. sub_3: their row in the ranking of
  the marathon, if it is under three hours (garmin_club.sub_3())."""
  lines = [(config.FOUNDED_YEAR, then(user_db)), (today.year, now(user_db, closed))]
  if sub_3 and sub_3['date']:
    lines.insert(1, (sub_3['date'].year, _('Sub-3 στον μαραθώνιο, {time}', time=sub_3['shown'])))
  return Badge(
    wears=wardrobe(founder_dbs, closed).get(user_db.key.id(), ''),
    race=user_db.wc3_race[0] if user_db.wc3_race else '',
    lines=lines,
    off=user_db.founder_badge_off,
  )


def can_turn_off(user_db, today):
  """Whether they have the switch, on their own page."""
  return bool(user_db and user_db.active and user_db.founder and today >= OFF_FROM)
