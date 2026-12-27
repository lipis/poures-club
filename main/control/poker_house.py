"""A member's own poker place: its house rules and what it has for the game, all
with taps (/poker/house/), and the swap of one card of its hand
(/poker/house/swap/). They are read on the page of a night there
(poker/night_house.html) and in the table of the places on the Poker page
(poker/houses.html). How it all goes is in poker_house.py."""

import flask

import auth
from i18n import gettext as _
import house_rules
import model
import poker_hands
import poker_house
import poker_store
import util

from main import app
from . import gus_hand
from .poker import NightActionForm

SAID = {'yes': True, 'no': False}

app.jinja_env.filters['poker_card'] = poker_hands.face


def table_url():
  """The table of the places on the Poker page."""
  return flask.url_for('club_poker', _anchor='houses')


def host_db():
  """Whoever is here, if they can have a place."""
  user_db = auth.current_user_db()
  if not poker_store.can_host(user_db):
    flask.abort(403)
  return user_db


@app.route('/poker/house/', methods=['GET', 'POST'])
@auth.login_required
def poker_house_rules():
  user_db = host_db()
  form = NightActionForm()
  back = flask.request.values.get('next')
  if form.validate_on_submit():
    data = flask.request.form
    # The cards go in the order of the taps, which only the script knows.
    tapped = data.get('order', '').split(',')
    rules = sorted(
      data.getlist('rule'), key=lambda key: tapped.index(key) if key in tapped else len(tapped)
    )
    supplies = {key: SAID.get(data.get(key)) for key, *_words in house_rules.SUPPLIES}
    if poker_house.save(user_db, rules, supplies):
      hand = poker_house.of(user_db).hand
      flask.flash(_('Τα πρώτα σου φύλλα: {hand}', hand=hand), category='success')
    return flask.redirect(util.get_next_url(back or table_url()))
  house = poker_house.of(user_db)
  return flask.render_template(
    'poker/house.html',
    html_class='poker-form-page',
    title=house.name,
    house=house,
    picked=[rule.key for rule in house.rules],
    has=dict((key, has) for key, has, _words in house.supplies),
    topics=house_rules.TOPICS,
    supplies=house_rules.SUPPLIES,
    most=house_rules.MOST,
    form=form,
    back=back,
  )


@app.route('/poker/house/swap/', methods=['GET', 'POST'])
@auth.login_required
def poker_house_swap():
  """Whoever beat Gus Hansen on a night at their place gets here: one of their
  cards goes back in the deck and a free one comes in."""
  user_db = host_db()
  house = poker_house.of(user_db)
  # The night that this one is for.
  night_db = model.PokerNight.get_by_id(house.waiting[0]) if house.waiting else None
  form = NightActionForm()
  if form.validate_on_submit():
    out, card = flask.request.form.get('out'), flask.request.form.get('card')
    stopped = poker_house.swap(user_db, out, card)
    if stopped == poker_house.TAKEN:
      flask.flash(_('Αυτό το φύλλο μόλις το πήρε άλλη γιάφκα. Διάλεξε άλλο.'), category='warning')
    if stopped in (poker_house.TAKEN, poker_house.NOT_HELD):
      return flask.redirect(flask.url_for('poker_house_swap'))
    if not stopped:
      if night_db:
        # Whoever still looks at the table where it was won sees it there.
        poker_store.save_change(night_db.key, lambda _night_db: None)
      flask.flash(poker_house.of(user_db).hand, category='success')
    return flask.redirect(table_url())
  if not house.waiting or not house.cards:
    return flask.redirect(table_url())
  # Whose each card is. The ones on loan are as good as free.
  holders = {card: one for one in poker_house.everyone() if one.owns for card in one.cards}
  # What every swap would make, for the script: {card out: [a name for each card
  # of the deck]}, the names once.
  names, makes = [], {}
  for out in house.cards:
    made = [
      '' if card in holders else poker_hands.name(poker_hands.swapped(house.cards, out, card))
      for card in poker_hands.DECK
    ]
    names += [name for name in dict.fromkeys(made) if name not in names]
    makes[out] = [names.index(name) for name in made]
  return flask.render_template(
    'poker/house_swap.html',
    html_class='poker-form-page',
    title=house.name,
    house=house,
    night=poker_store.when_text(night_db) if night_db else '',
    gus=gus_hand.recap(night_db),
    deck=[(card, holders.get(card)) for card in poker_hands.DECK],
    makes={'names': names, 'by': makes},
    form=form,
  )
