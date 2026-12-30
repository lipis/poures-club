"""The page of the club's own poker chips, /chips/ (poures_chips.py), for whoever is one of us. A
place that says it has no deck, chips or mat comes here for the shop: each of the three has its
key as its address on the page, /chips/#deck."""

import flask

import auth
import house_rules
import poker_tour
import poures_chips

from main import app

LINE = 'Οι δικές μας μάρκες του πόκερ. Πατάτα από τη μία, πουρές από την άλλη.'


@app.route('/chips/', endpoint='poures_chips')
@auth.crew_required
def chips_page():
  names = dict(house_rules.SUPPLIES)
  return flask.render_template(
    'poures_chips.html',
    html_class='chips-page',
    title='Poures Chips',
    line=LINE,
    chips=poures_chips,
    names=names,
    stacks=[(stack, poker_tour.chips_for(stack)) for stack in poker_tour.STACKS],
  )
