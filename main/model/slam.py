from google.appengine.ext import ndb

import model
import slams


class Slam(model.Base):
  """A real tournament of the Tennis club (slams.py has the rules,
  slam_store.py reads and writes these).

  Its matches are normal Match entities: the Slam only keeps which match
  counts for which place of the bracket (links), so nothing about matches,
  Elo or records changes. A demo Slam (admin only) uses the real players and
  ranking but keeps pretend results in itself and tells nobody.

  The Poures Finals are a Slam too (finals_year): nobody signs up, the best
  of that year's Race hold its places and confirm them."""

  name = ndb.StringProperty(required=True)
  user_key = ndb.KeyProperty(kind=model.User)  # who created it
  demo = ndb.BooleanProperty(default=False)
  token = ndb.StringProperty(default='')  # the hard-to-guess link of a demo
  fee = ndb.IntegerProperty(default=0, choices=slams.FEES)
  prize = ndb.StringProperty(default='winner', choices=slams.PRIZES)
  # 'auto' leaves it to the site, which picks by how many signed up; what a
  # draw got in the end is in draw['format'].
  format = ndb.StringProperty(default='auto', choices=slams.FORMATS)
  # UTC. None: it is announced later (never the Finals), and whoever is in
  # can set it (slam_store.set_date).
  draw_at = ndb.DateTimeProperty()
  # open (sign-ups) -> draw (the show is on) -> playing -> finished
  status = ndb.StringProperty(default='open', choices=['open', 'draw', 'playing', 'finished'])
  # The Poures Finals of this year's Race (None: a Slam like any other), and
  # how many of the Race play them (slam_race.PLACES).
  finals_year = ndb.IntegerProperty()
  places = ndb.IntegerProperty()
  # The last day its players heard that the Finals are coming (the run-up).
  nudged = ndb.DateProperty()

  # Sign-ups: user ids. `signed` signed up or confirmed their default place;
  # `declined` said no to a default place, which passes it down the ranking
  # (down the Race, for the Finals); `invited` were told about their default
  # place already. `left`: {user id: reason} of whoever withdrew and said why.
  signed = ndb.IntegerProperty(repeated=True)
  declined = ndb.IntegerProperty(repeated=True)
  invited = ndb.IntegerProperty(repeated=True)
  left = ndb.JsonProperty()
  # Draw night notifications that went out (each goes once).
  reminded = ndb.DateTimeProperty()
  called = ndb.DateTimeProperty()

  # The draw: slams.draw_for() plus 'entrants' (ids in seed order), made
  # once when the show starts and never again. `draw_revealed` steps of it
  # have been shown so far.
  draw = ndb.JsonProperty()
  draw_started = ndb.DateTimeProperty()
  draw_by = ndb.KeyProperty(kind=model.User)  # who pressed Draw (None: it started alone)
  draw_revealed = ndb.IntegerProperty(default=0)
  draw_step_at = ndb.DateTimeProperty()
  draw_auto = ndb.BooleanProperty(default=False)  # the site drew the last name itself
  draw_done = ndb.DateTimeProperty()

  # Playing. links: {slot: [match ids]}; results: a demo's pretend matches,
  # {slot: [[player1, player2, sets1, sets2, when], ...]}; dropouts: {user
  # id: {reason, at, by, group}} (group: they left while their group was
  # still being played); snapshot: slams.snapshot() as of the last change.
  links = ndb.JsonProperty()
  results = ndb.JsonProperty()
  dropouts = ndb.JsonProperty()
  snapshot = ndb.JsonProperty()

  # Wildcards and alternates. wildcards: whoever got their place from the
  # people who run the Slam (before the draw they are simply signed up with
  # it; after it they take a free place). alternates: who stands by to take
  # a place over, first come first. changes: what happened to the field
  # after the draw, in order (slams.field): dict(kind='in', player, line or
  # group, at, by) for a late wildcard and dict(kind='swap', out, player,
  # reason, at, by) for an alternate who took the place of `out` over.
  wildcards = ndb.IntegerProperty(repeated=True)
  alternates = ndb.IntegerProperty(repeated=True)
  changes = ndb.JsonProperty()

  # The end. payments: {'payer-receiver': {paid, got}} (who confirmed what).
  finished = ndb.DateTimeProperty()
  champion_key = ndb.KeyProperty(kind=model.User)
  runner_up_key = ndb.KeyProperty(kind=model.User)
  payments = ndb.JsonProperty()

  @property
  def ref(self):
    """What goes in its address: the id, or the secret token of a demo."""
    return 'demo-%s' % self.token if self.demo else str(self.key.id())

  @property
  def field(self):
    """The draw as it stands now (slams.field): what was drawn, with the
    late wildcards and the alternates on their places. None before it."""
    return slams.field(self.draw, self.changes) if self.draw else None

  @property
  def entrants(self):
    """Ids in seed order, once drawn: who holds a place now (and pays for
    it). A late wildcard comes last; an alternate stands where the player
    they took over from stood."""
    return list((self.field or {}).get('entrants') or [])

  @property
  def everyone(self):
    """Ids of whoever had a place in the draw at any time: the entrants,
    and the players alternates took over from."""
    drawn = list((self.draw or {}).get('entrants') or [])
    return list(dict.fromkeys(drawn + self.entrants))

  @property
  def marks(self):
    """{id: 'wc' or 'alt'} of whoever holds a place as a wildcard or as an
    alternate: the small mark next to their name."""
    found = dict((user_id, 'wc') for user_id in self.wildcards or [])
    for change in self.changes or []:
      if change['kind'] == slams.SWAP:
        found[change['player']] = 'alt'
    return found

  @property
  def steps(self):
    return (self.draw or {}).get('steps') or []

  @property
  def game(self):
    """The format it is played in, once drawn."""
    return slams.format_of(self.draw)

  @property
  def dropped(self):
    """{id: True if they left while their group was still being played} of
    whoever dropped out (what slams.play() takes)."""
    return dict(
      (int(user_id), bool((entry or {}).get('group')))
      for user_id, entry in (self.dropouts or {}).items()
    )

  def _post_put_hook(self, future):
    import slam_store

    slam_store.forget()

  @classmethod
  def _post_delete_hook(cls, key, future):
    import slam_store

    slam_store.forget()
