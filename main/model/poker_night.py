from google.appengine.ext import ndb

import model
import poker


class PokerNight(model.Base):
  """A poker night of the Poker club (poker.py has the rules, poker_store.py
  reads and writes these). Step 1 of the plan: cash games only.

  Who sat down and what they did live in two JSON lists (players, actions):
  the pot, who is up and who is down are worked out from them. Every change
  goes through poker_store.change(), in a transaction, and bumps `step`, so
  the phones at the table know when to look again.

  A demo night (admins only) tells nobody, has no address but its secret
  link, and never counts for anything."""

  kind = ndb.StringProperty(default='cash', choices=poker.KINDS)
  user_key = ndb.KeyProperty(kind=model.User)  # the host
  starts_at = ndb.DateTimeProperty(required=True)  # UTC
  place = ndb.StringProperty(default='')
  blinds = ndb.StringProperty(default=poker.BLINDS[0], choices=poker.BLINDS)
  max_buy_in = ndb.IntegerProperty(default=poker.MAX_BUY_IN)  # euros, per buy-in or top-up
  # open (who is in) -> live (money on the table) -> closed (pot 0, all out)
  status = ndb.StringProperty(default='open', choices=['open', 'live', 'closed'])
  closed = ndb.DateTimeProperty()
  demo = ndb.BooleanProperty(default=False)
  # The table's link (/poker/<id>/?k=<token>, the QR code): whoever has it
  # sees the night and can sit down without being in the club. A demo's
  # address is its token.
  token = ndb.StringProperty(default='')
  players = ndb.JsonProperty(default=[])
  actions = ndb.JsonProperty(default=[])
  step = ndb.IntegerProperty(default=0)

  @property
  def ref(self):
    """What goes in its address: the id, or the secret token of a demo."""
    return 'demo-%s' % self.token if self.demo else str(self.key.id())

  @property
  def pot(self):
    return poker.pot(self.actions)
