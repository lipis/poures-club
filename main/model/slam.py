# coding: utf-8

from __future__ import absolute_import

from google.appengine.ext import ndb

import model
import slams


class Slam(model.Base):
  """A real tournament of the Tennis club (slams.py has the rules,
  slam_store.py reads and writes these).

  Its matches are normal Match entities: the Slam only keeps which match
  counts for which place of the bracket (links), so nothing about matches,
  Elo or records changes. A demo Slam (admin only) uses the real players and
  ranking but keeps pretend results in itself and tells nobody."""
  name = ndb.StringProperty(required=True)
  user_key = ndb.KeyProperty(kind=model.User)  # who created it
  demo = ndb.BooleanProperty(default=False)
  token = ndb.StringProperty(default='')  # the hard-to-guess link of a demo
  fee = ndb.IntegerProperty(default=0, choices=slams.FEES)
  prize = ndb.StringProperty(default='winner', choices=slams.PRIZES)
  format = ndb.StringProperty(default='knockout', choices=['knockout'])
  draw_at = ndb.DateTimeProperty(required=True)  # UTC
  # open (sign-ups) -> draw (the show is on) -> playing -> finished
  status = ndb.StringProperty(default='open', choices=['open', 'draw', 'playing', 'finished'])

  # Sign-ups: user ids. `signed` signed up or confirmed their default place;
  # `declined` said no to a default place, which passes it down the ranking;
  # `invited` were told about their default place already.
  signed = ndb.IntegerProperty(repeated=True)
  declined = ndb.IntegerProperty(repeated=True)
  invited = ndb.IntegerProperty(repeated=True)
  # Draw night notifications that went out (each goes once).
  reminded = ndb.DateTimeProperty()
  called = ndb.DateTimeProperty()

  # The draw: slams.make_draw() plus 'entrants' (ids in seed order), made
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
  # {slot: [[player1, player2, sets1, sets2], ...]}; dropouts: {user id:
  # {reason, at, by}}; snapshot: slams.snapshot() as of the last change.
  links = ndb.JsonProperty()
  results = ndb.JsonProperty()
  dropouts = ndb.JsonProperty()
  snapshot = ndb.JsonProperty()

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
  def entrants(self):
    """Ids in seed order, once drawn."""
    return list((self.draw or {}).get('entrants') or [])

  @property
  def steps(self):
    return (self.draw or {}).get('steps') or []

  @property
  def dropped(self):
    return [int(user_id) for user_id in (self.dropouts or {})]

  def _post_put_hook(self, future):
    import slam_store
    slam_store.forget()

  @classmethod
  def _post_delete_hook(cls, key, future):
    import slam_store
    slam_store.forget()
