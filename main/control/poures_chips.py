"""The page of the club's own poker chips, /chips/ (poures_chips.py), for everybody (Lipis,
2026-12-31: "just have it open"). It is all that a visitor gets to see of a closed club
(clubs.CLOSED), so to them it says what the chips are and where to buy some, and never who plays
with them, when or where.

A place that says it has no deck, chips or mat comes here for the shop: each of the three has its
key as its address on the page, /chips/#deck."""

import flask

import house_rules
import i18n
import og_cards
import poker_tour
import poures_chips

from main import app
from .og import jpg

LINE = 'Οι δικές μας μάρκες του πόκερ. Πατάτα από τη μία, πουρές από την άλλη.'
# Goes up with every other picture, so that chat apps ask for it again.
PICTURE = 1


@app.route('/chips/', endpoint='poures_chips')
def chips_page():
  names = dict(house_rules.SUPPLIES)
  return flask.render_template(
    'poures_chips.html',
    html_class='chips-page',
    title='Poures Chips',
    description=i18n.gettext(LINE),
    og_image=flask.url_for('og_chips', v=PICTURE),
    og_image_alt='Poures Chips',
    line=LINE,
    chips=poures_chips,
    names=names,
    stacks=[(stack, poker_tour.chips_for(stack)) for stack in poker_tour.STACKS],
  )


@app.route('/og/chips.jpg')
def og_chips():
  return jpg(og_cards.drawing('chips'), 86400)
