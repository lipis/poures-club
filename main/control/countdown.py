"""The one countdown (Lipis, 2026-12-31: "Show only one countdown", "so only one if it's
important"). Whoever looks has one at most, wherever they are:

- An invitation comes first (tv_header.next_night). For as long as they have one nothing else
  counts down, in the header or on a page (header.css).
- A page with a clock of its own, as that of the draw or of the first hand, has only that one.
- On any other page the header has the nearest of what is ahead for them, in the last two weeks
  before it: the draw of a Slam for the tennis players and the fans of it, and for whoever votes
  for the next summit the end of the vote and then the first hand. With nothing so near there is
  none."""

from datetime import datetime

import flask

from . import live
from .camps import AHEAD
from .slam import next_draw
from .summit_vote import first_hand
from .summit_vote import last_vote
from .tv_header import safely
from .tv_header import waits_for

from main import app

# Where each of them leads, and the page that it is about.
WAYS = {
  'draw': ('slam_current', 'slam_view'),
  'vote': ('summit_vote', 'summit_vote'),
  'hand': ('summit_vote', 'summit_vote'),
}


@app.template_global()
def one_countdown():
  """What the header counts down to (slam_store.until), with `what` it is and the `url` that it
  leads to. None too on the page that it is about."""
  if safely(waits_for, live.me_db()):
    return None
  vote = last_vote()
  ahead = [
    {**left, 'what': what}
    for what, left in (
      ('draw', next_draw()),
      ('vote', vote),
      ('hand', None if vote else first_hand()),
    )
    if left and left['at'] - datetime.utcnow() < AHEAD
  ]
  if not ahead:
    return None
  count = min(ahead, key=lambda left: left['at'])
  way, page = WAYS[count['what']]
  return None if flask.request.endpoint == page else {**count, 'url': flask.url_for(way)}
