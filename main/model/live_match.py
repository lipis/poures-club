from google.appengine.ext import ndb

import model
import seasons


class LiveMatch(model.Base):
  """A tennis match kept live, tap by tap (live_score.py has the rules,
  live_store.py reads and writes these).

  What was tapped lives in one JSON list, `actions`, and the score is worked out
  from it. Every change goes through live_store.change(), in a transaction, and
  bumps `step`, so whoever keeps the score or watches knows when to look again.

  When it is over, the sets they finished become a normal Match. This one stays:
  it is that match as it was counted, tap by tap, and when somebody puts its score
  right the Match follows (live_store.follow()). It can also be the other way round:
  a Match that somebody has written down goes on live (live_store.convert()).

  A demo is a virtual match (for whoever runs Tennis): it plays itself (live_demo.py), has a
  secret link for an address and never counts for anything."""

  # Its id too: 1, 2, 3..., so that the address stays short and its QR code easy to
  # scan from the other side of the net. A demo has none.
  number = ndb.IntegerProperty()
  user_key = ndb.KeyProperty(kind=model.User)  # who opened it
  # The two sides, in the order it was opened. Unlike in a Match they never swap.
  player1_key = ndb.KeyProperty(kind=model.User, required=True)
  player2_key = ndb.KeyProperty(kind=model.User, required=True)
  surface = ndb.StringProperty(default='hard', choices=['hard', 'clay', 'grass'])
  # Player 1's chance to win a set by the Elo of the two when it was opened, for
  # the line of chances: it mustn't move once the match has changed their Elo.
  chance = ndb.FloatProperty(default=0.5)
  # on (from the warm-up) -> closed (everybody forgot about it, live_store.QUIET) -> over, or
  # cancelled if they never started: then only the admins still see it.
  status = ndb.StringProperty(default='on', choices=['on', 'closed', 'over', 'cancelled'])
  ended = ndb.DateTimeProperty()
  # The umpire's chair: a member, or only a name for somebody without an account.
  umpire_key = ndb.KeyProperty(kind=model.User)
  umpire = ndb.StringProperty(default='')
  # The chair's link (/live/<id>/chair/?k=<token>, the QR code): whoever opens it sits in
  # the chair, and then it changes. A demo's address is its token, and stays.
  token = ndb.StringProperty(default='')
  # The Slam it counts for, as it was when they started: {'id', 'name', 'round':
  # [text, blanks], 'final'} (slams.round_label()), and its 'look' (slam_store.look_of()).
  # {}: it could, and they said no.
  slam = ndb.JsonProperty()
  match_key = ndb.KeyProperty(kind=model.Match)  # what it became
  told = ndb.BooleanProperty(default=False)  # the members heard that it is on
  demo = ndb.BooleanProperty(default=False)
  length = ndb.StringProperty(default='')  # of a demo, one of live_demo.LENGTHS
  actions = ndb.JsonProperty(default=[])
  step = ndb.IntegerProperty(default=0)
  touched = ndb.DateTimeProperty()  # the last tap
  # What else happened to it, the oldest first (live_store.happened()): [{'what': 'closed',
  # 'on' again, 'over', 'cancelled', 'fixed', 'settled' or, in the first ones, 'deleted', 'at':
  # ISO time in UTC, 'by': as in the actions, None when it happened by itself}] and, by kind:
  # 'rang', the ids of the members whose phone asked them if they still play, 'sets' and 'match'.
  log = ndb.JsonProperty(default=[])
  # The last of these happened by itself, and nobody has said since how it really went.
  unsettled = ndb.BooleanProperty(default=False)

  @property
  def ref(self):
    """What goes in its address."""
    return 'demo-%s' % self.token if self.demo else str(self.key.id())

  @property
  def sign(self):
    """What it says wherever it shows, on a page, in a picture and on a phone: nobody takes a
    virtual one for real."""
    return 'VIRTUAL' if self.demo else 'LIVE'

  @property
  def player_keys(self):
    return [self.player1_key, self.player2_key]

  @property
  def is_open(self):
    """On, or closed by itself: whoever keeps its score can go on at any moment."""
    return self.status in ('on', 'closed')

  @property
  def look(self):
    """What its court looks like on Poures TV (seasons.look_on()): the arena of the Finals or
    one of the real Slams. '' for the normal court, which every other match has."""
    look = (self.slam or {}).get('look')
    return seasons.look_on(look, self.surface) if look else ''

  @property
  def court(self):
    """The same in one word, for its pictures: its look, or its surface."""
    return self.look or self.surface

  @property
  def has_umpire(self):
    return bool(self.umpire_key or self.umpire)


class LiveCrowd(model.Base):
  """Who has watched a live match; same id as the match. It is kept apart so that
  people who come and go never get in the way of a tap."""

  people = ndb.JsonProperty(default=[])  # 'u<user id>' or 'f<fan number>', once each
  views = ndb.IntegerProperty(default=0)  # every time somebody opened it
  peak = ndb.IntegerProperty(default=0)  # the most at once


class Fan(model.Base):
  """A tennis fan: somebody outside the Tennis club who joined a live match to
  watch it. They get a number, in the order they came, and a ticket with it. No
  name and nothing else about them, unless they sign in to keep it
  (live_store.fan_for())."""

  number = ndb.IntegerProperty(required=True)  # and its id
  user_key = ndb.KeyProperty(kind=model.User)  # once they sign in
  matches = ndb.JsonProperty(default=[])  # the ids of the live matches they watched
  seen = ndb.DateTimeProperty()  # the last time they came
