from datetime import datetime

from google.appengine.ext import ndb

import model
import poker


class PokerNight(model.Base):
  """A poker night of the Poker club: a cash game (poker.py has its rules)
  or a freezeout or rebuy tournament (poker_tour.py); poker_store.py reads
  and writes these.

  Who sat down and what they did live in two JSON lists (players, actions):
  the pot, who is up and who is down are worked out from them. Every change
  goes through poker_store.change(), in a transaction, and bumps `step`, so
  the phones at the table know when to look again.

  A demo night (for whoever runs the club) tells nobody, has no address but its
  secret link, and never counts for anything."""

  PLACE_MAX = 60  # letters

  kind = ndb.StringProperty(default='cash', choices=poker.KINDS)
  user_key = ndb.KeyProperty(kind=model.User)  # the host
  starts_at = ndb.DateTimeProperty(required=True)  # UTC
  place = ndb.StringProperty(default='')
  # Invitation only: {member id: 'asked' or 'no'}; who said yes is among the
  # players. Nobody else is told, or finds, that the night exists, until it
  # ends (secret).
  private = ndb.BooleanProperty(default=False)
  invited = ndb.JsonProperty(default={})
  # A night of its own that comes back every year (poker_store.SPECIALS). It
  # starts as a rehearsal of itself (Lipis, 2026-12-27): only its host finds it
  # and can click through all of it, and nobody hears a thing, until they
  # switch it to the real night (poker_notify.go_official()).
  special = ndb.StringProperty(default='')
  official = ndb.DateTimeProperty()  # when they did
  # What its list has heard so far, {'people': {member id: 'asked', 'in' or
  # 'no'}, 'facts': {...}, 'before': [ids of who knew before it began again or
  # changed hands]}, and when what they haven't leaves for their phones
  # (poker_notify.py).
  told = ndb.JsonProperty()
  news_at = ndb.DateTimeProperty()
  # What the invited said themselves and its host and the admins haven't heard
  # yet, {member id: 'in' or 'no'}, and when they do.
  answers = ndb.JsonProperty()
  answers_at = ndb.DateTimeProperty()
  # The ids of whoever said yes, in the order they did: the number on the stamp
  # of their invitation (poker_notify.number()).
  accepted = ndb.JsonProperty(default=[])
  blinds = ndb.StringProperty(default=poker.BLINDS[0], choices=poker.BLINDS)
  max_buy_in = ndb.IntegerProperty(default=poker.MAX_BUY_IN)  # euros, per buy-in or top-up
  # The max once LATER hours are played (poker.max_now()); 0: it never moves.
  later_max = ndb.IntegerProperty(default=0)
  # open (who is in) -> live (money on the table) -> closed (pot 0, all out)
  status = ndb.StringProperty(default='open', choices=['open', 'live', 'closed'])
  # A special night: when the announcer comes on (announcer.py), ten minutes after the big
  # button of its host, when he really began on that screen, and when the night itself did, on
  # his last words.
  showtime = ndb.DateTimeProperty()
  curtain = ndb.DateTimeProperty()
  began = ndb.DateTimeProperty()
  closed = ndb.DateTimeProperty()
  # Nobody touched it for poker.FORGOTTEN hours, so it closed by itself
  # (poker_store.close_forgotten()). Only an admin opens it again.
  forgotten = ndb.BooleanProperty(default=False)
  # The last change by a person, and whether its host and the admins heard
  # since then that it is about to close (poker_store.remind()).
  touched = ndb.DateTimeProperty()
  reminded = ndb.BooleanProperty(default=False)
  # How long it was played, saved when it first closes. Reopening it to fix a
  # mistake doesn't touch it. Older nights: poker_stats.seconds() works it out.
  seconds = ndb.IntegerProperty()
  demo = ndb.BooleanProperty(default=False)
  # The table's link (/poker/<id>/?k=<token>, the QR code): whoever has it
  # sees the night and can sit down without being in the club. A demo's
  # address is its token. An invitation only night has a link of its own
  # (/invitation/<token>/), which opens only for who is on its list.
  token = ndb.StringProperty(default='')
  # Tournaments: the set-up (poker_tour.default_setup() + 'kind'), the
  # clock, the host's own payouts (cents a place) and a deal ({player id:
  # cents} of who was still in).
  setup = ndb.JsonProperty()
  clock = ndb.JsonProperty()
  payouts = ndb.JsonProperty()
  deal = ndb.JsonProperty()
  players = ndb.JsonProperty(default=[])
  actions = ndb.JsonProperty(default=[])
  # A cash night: when the seats were last dealt, or whoever runs it said that they stay as
  # they are. With more than one table, new ones are offered poker.RESEAT hours later.
  seated = ndb.DateTimeProperty()
  # Who brings what the place hasn't got for the game (house_rules.SUPPLIES),
  # {'mat': player id}, or has but theirs is better, {'better-deck': player id}.
  brings = ndb.JsonProperty(default={})
  # What each of them has in their bag (bags.py), {player id: ['jameson', 'tablet']}.
  bags = ndb.JsonProperty(default={})
  # And in their glass, for whoever said so with a tap, {player id: 'rum'}.
  glasses = ndb.JsonProperty(default={})
  # What was in their slice of the pie (pie.py): {'u123': False}, and True is the coin.
  slices = ndb.JsonProperty(default={})
  # The one hand against Gus Hansen once it is over, and what everybody shouted
  # (poker_gus.py).
  gus = ndb.JsonProperty()
  # Whether the owner of the place let its story out for everybody (poker_news.py).
  leaked = ndb.BooleanProperty(default=False)
  step = ndb.IntegerProperty(default=0)

  by_site = False  # set while the site itself saves it: that is no touch

  def _pre_put_hook(self):
    if not self.by_site:
      self.touched = datetime.utcnow()
      self.reminded = False

  def _post_put_hook(self, future):
    import poker_store

    night_id, status = self.key.id(), self.status
    ndb.get_context().call_on_commit(lambda: poker_store.saved(night_id, status))

  @classmethod
  def _post_delete_hook(cls, key, future):
    import poker_store

    ndb.get_context().call_on_commit(lambda: poker_store.saved(key.id()))

  @property
  def year(self):
    """A special night counts as the year before the one it starts in, which
    is its id, whatever its date is moved to."""
    return self.key.id() - 1 if self.special else None

  @property
  def begins_at(self):
    """When it begins, as far as anybody knows: the hour that everybody was told, and once
    its host has pressed the big button, the end of its countdown."""
    return self.showtime or self.starts_at

  @property
  def rehearsal(self):
    """A special night its host hasn't switched to the real one yet. What is
    clicked in it never happened, its end neither."""
    return bool(self.special and not self.official)

  @property
  def secret(self):
    """An invitation only night that hasn't ended yet. Once it has, it is a night
    like any other, also when it is opened again to fix a mistake: `seconds`
    stays from the first time it closed."""
    over = self.status == 'closed' or self.seconds is not None
    return bool(self.private and (self.rehearsal or not over))

  @property
  def ref(self):
    """What goes in its address: the id, the year of a special night, or the
    secret token of a demo."""
    return 'demo-%s' % self.token if self.demo else str(self.year or self.key.id())

  @property
  def made(self):
    """When it was set up: tells a demo from the one before it, which had the
    same address (poker_store.replace_demo())."""
    return self.created.strftime('%Y%m%d%H%M%S%f')

  @property
  def tournament(self):
    return self.kind != 'cash'

  @property
  def pot(self):
    if self.tournament:
      import poker_tour

      return poker_tour.replay(self.actions)[0]
    return poker.pot(self.actions)
