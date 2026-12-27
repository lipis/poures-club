"""A rally on the tennis pages, for the members of that club and nobody else.

What it is about is left out on purpose. The code is public and finding out is the whole
point, so nothing says it: not the site, not the docs, not a pull request. Ask Lipis before
you change what it does.

It has three stops, and each one waits for the one before it. The day a member gets to one
is kept with whatever else they have found (User.eggs, see eggs.note). The rest comes out
of the matches every time, so there is nothing to set up. How far everybody is shows only
in Admin > Easter eggs.

Plain Python, no App Engine. The pages' side of it is control/rally.py.
"""

import collections

KIND = 'tennis:'  # how its stops start in User.eggs
STOPS = (1, 2, 3)
LONG_AGO = 365  # days

# A match with somebody, and how many days it had been since the one before with them (None
# for the first).
Meeting = collections.namedtuple('Meeting', 'match_db rival gap')
# What a page shows (macro/rally.html): its look, the surface under it, what is written on
# it, and the stop to note when it's tapped (None once they have been there).
Mark = collections.namedtuple('Mark', 'look surface text stop')


def meetings(me, match_dbs):
  """The matches of a member as meetings, in the order they came (oldest first)."""
  last, met = {}, []
  for match_db in match_dbs:
    rival = match_db.player2_key if match_db.player1_key == me else match_db.player1_key
    before = last.get(rival)
    met.append(Meeting(match_db, rival, (match_db.date - before).days if before else None))
    last[rival] = match_db.date
  return met


class Rally:
  """How far a member is.

  match_dbs: all of their matches, oldest first; club: the keys of the members they can
  play; days: {stop: the day they got to it}."""

  def __init__(self, me, match_dbs, club, days, today):
    self.days = days
    self.today = today
    # From the day it began nothing that happens later moves where it started.
    since = days.get(1, today)
    met = meetings(me, match_dbs)
    last = {one.rival: one for one in met if one.match_db.date < since and one.rival in club}
    self.start = min((one.match_db.date for one in last.values()), default=None)
    self.starts = [one for one in last.values() if one.match_db.date == self.start]
    rivals = {one.rival for one in self.starts}
    self.end = next(
      (
        one
        for one in met
        if one.match_db.date >= since
        and (one.rival in rivals or one.gap is None or one.gap >= LONG_AGO)
      ),
      None,
    )

  def waits(self, stop):
    """Whether a stop is there for them to get to."""
    if stop not in STOPS or not self.starts:
      return False
    return stop == 1 or (stop - 1 in self.days and (stop == 2 or self.end is not None))

  @property
  def is_over(self):
    return 3 in self.days and self.end is not None

  @property
  def took(self):
    """The days between the first stop and the match of the last one."""
    return (self.end.match_db.date - self.days[1]).days if self.is_over else None

  def _mark(self, look, match_db, text='', stop=None):
    return Mark(look, match_db.surface, text, None if stop in self.days else stop)

  def on_ranking(self):
    if self.is_over:
      return self._mark('can', self.end.match_db, self._gap())
    if not self.starts:
      return None
    return self._mark('old', self.starts[0].match_db, str((self.today - self.start).days), stop=1)

  def on_match(self, match_db):
    """On the page of a match, or its line in a head-to-head."""
    if self.waits(2) and not self.is_over:
      if any(one.match_db.key == match_db.key for one in self.starts):
        return self._mark('worn', match_db, stop=2)
    return self.on_card(match_db)

  def on_card(self, match_db):
    """On its card in a list of everybody's matches."""
    if self.waits(3) and not self.is_over and self.end.match_db.key == match_db.key:
      return self._mark('new', match_db, self._gap(), stop=3)
    return None

  def _gap(self):
    return '' if self.end.gap is None else str(self.end.gap)
