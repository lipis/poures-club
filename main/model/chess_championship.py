from google.appengine.ext import ndb

import model


class ChessChampionship(model.Base):
  """The World Championship of chess that closes a year of the Poures Chess Tour. The rules
  are in chess_title.py, and chess_store.py reads and writes these. The id is the year, or
  'demo' for the one rehearsal: that one has the real standings and pretend results, it is for
  whoever runs the championship and it tells nobody.

  Only what happened is kept, with members as ids. Who plays whom and who has won is worked
  out from it every time (chess_title.play)."""

  year = ndb.IntegerProperty(required=True)  # of the tour that it closes
  demo = ndb.BooleanProperty(default=False)

  # What the arbiter says about who plays. Everything else about it comes from the standings.
  # champion_id: who has the title to lose, 0 for nobody and None for whoever has it already.
  champion_id = ndb.IntegerProperty(indexed=False)
  declined = ndb.IntegerProperty(repeated=True, indexed=False)  # candidates who can't
  added = ndb.IntegerProperty(repeated=True, indexed=False)  # and more of them than the places

  # The draw (chess_title.draw), all of it from the moment somebody pressed the button. Its
  # names come out one by one from draw_at on (UTC).
  draw = ndb.JsonProperty()
  draw_at = ndb.DateTimeProperty(indexed=False)

  # opened: {match: {at, players}}, the games that these two begin after that count. games: the
  # ones that are over, dicts with match, white, black, result and what chess.com says about
  # them (chess_games.py), or by, for one that somebody wrote down. ignored: the addresses of
  # the ones that were taken out. rulings: {match: {winner, at, by}}, decided without a game.
  opened = ndb.JsonProperty()
  games = ndb.JsonProperty()
  ignored = ndb.JsonProperty()
  rulings = ndb.JsonProperty()

  # The end: who has the title after it.
  winner_id = ndb.IntegerProperty(indexed=False)
  finished = ndb.DateTimeProperty(indexed=False)

  # What the arbiter did, for everybody to read, and the way back: what all of the above was
  # before each of the last changes. step counts them, so that a tap can't come twice.
  log = ndb.JsonProperty()
  past = ndb.JsonProperty(compressed=True)
  step = ndb.IntegerProperty(default=0, indexed=False)
  told = ndb.JsonProperty()  # {what: when}, the notifications that went out

  @property
  def ref(self):
    """What goes in its address."""
    return 'demo' if self.demo else str(self.year)
