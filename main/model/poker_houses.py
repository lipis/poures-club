from google.appengine.ext import ndb

import model


class PokerHouses(model.Base):
  """The places of the poker club (poker_house.py), all of them in one, because
  their hands are out of the same deck."""

  # {member id: {
  #   'rules': the keys of its house rules, in the order of the cards
  #     (house_rules.py),
  #   'deck', 'chips', 'mat': whether the place has them, once its owner says,
  #   'cards': its hand (poker_hands.py), once it is dealt,
  #   'since': when it got to this hand (UTC, ISO),
  #   'won': the ids of the nights that gave it a swap, the oldest first,
  #   'swaps': [[the card that went back, the one that came in, when]], one for
  #     each of those that is used}}
  houses = ndb.JsonProperty(default={})
