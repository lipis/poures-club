from google.appengine.ext import ndb

import model


class PokerHouses(model.Base):
  """The places of the poker club (poker_house.py), all of them in one, because
  their hands are out of the same deck."""

  # {member id: {
  #   'rules': the keys of its house rules (house_rules.py),
  #   'deck', 'chips', 'mat': whether the place has them, once its owner says,
  #   'fire', 'balcony': whether there is one,
  #   'area': its part of the city, once somebody says, and 'gang': whose turf it is
  #     there (poker_turf.py),
  #   'form': the one that said the last of these (poker_house.form_of()),
  #   'cards': its hand (poker_hands.py), once it is dealt,
  #   'since': when it got to this hand (UTC, ISO),
  #   'won': the ids of the nights that gave it a swap, the oldest first,
  #   'swaps': [[the card that went back, the one that came in, when]], one for
  #     each of those that is used,
  #   'photo': its version, once there is one}}
  houses = ndb.JsonProperty(default={})


class PokerHouseImage(ndb.Model):
  """The photo of a place in one size, keyed '<its version>-<size>'."""

  _use_memcache = False
  _use_cache = False
  data = ndb.BlobProperty(required=True)
