"""A member's own poker place: its house rules and what it covers of the deck, the
chips and the mat, all with taps (/poker/house/), and the swap of one card of its hand
(/poker/house/swap/). They are read on the page of a night there
(poker/night_house.html) and in the table of the places on the Poker page
(poker/houses.html). How it all goes is in poker_house.py.

Whoever runs the club has the same page for anybody's place (/poker/house/<id>/), and
goes from one that isn't set up to the next. The swap of a card is only for whoever won
it."""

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

app.jinja_env.filters['poker_card'] = poker_hands.face


UNDO = 'house-undo'  # flask.session[UNDO]: [whose place, what was said of it before]


def table_url():
  """The table of the places on the Poker page."""
  return flask.url_for('club_poker', _anchor='houses')


def form_url(user_db, night_db=None):
  """Where whoever is here changes a member's place: their own, or anybody's for whoever
  runs the club. '' for the rest. From the page of a night they go back there, and in a
  demo nobody touches somebody else's real place."""
  me = auth.current_user_db()
  mine = bool(me) and me.key == user_db.key
  if not mine and (not poker_store.runs_club(me) or (night_db and night_db.demo)):
    return ''
  back = flask.url_for('poker_night', ref=night_db.ref) if night_db else None
  return flask.url_for('poker_house_rules', user_id=None if mine else user_db.key.id(), next=back)


app.jinja_env.globals['house_form_url'] = form_url


def host_db():
  """Whoever is here, if they can have a place."""
  user_db = auth.current_user_db()
  if not poker_store.can_host(user_db):
    flask.abort(403)
  return user_db


def whose(me, user_id):
  """The member whose place it is: somebody else only for whoever runs the club."""
  if user_id in (None, me.key.id()):
    return me
  if not poker_store.runs_club(me):
    flask.abort(403)
  user_db = model.User.get_by_id(user_id)
  if not poker_store.can_host(user_db):
    flask.abort(404)
  return user_db


def say_changed(house, back):
  """Somebody else's place was just changed, and here is the Undo. In the table of the
  places it is next to that one, open (poker/houses.html). Anywhere else it is a message
  on top like the others, and `back` is where its tap goes."""
  undo = flask.url_for('poker_house_back', user_id=house.user.key.id(), next=back)
  if back:
    util.flash_undo(_('Το {place} είναι έτοιμο.', place=house.name), _('Αναίρεση'), undo)
  else:
    flask.flash({'user': house.user.key.id(), 'url': undo}, category='house')


@app.route('/poker/house/', methods=['GET', 'POST'])
@app.route('/poker/house/<int:user_id>/', methods=['GET', 'POST'])
@auth.login_required
def poker_house_rules(user_id=None):
  me = host_db()
  user_db = whose(me, user_id)
  mine = user_db.key == me.key
  form = NightActionForm()
  back = flask.request.values.get('next')
  was = poker_house.said(user_db)
  # Whoever runs the club can go on to the next place that isn't set up.
  rest = poker_house.missing(user_db.key) if poker_store.runs_club(me) and not back else []
  if form.validate_on_submit():
    data = flask.request.form
    rules = None  # the question on the Poker page is only about what the place has
    if 'order' in data:
      # The cards go in the order of the taps, which only the script knows.
      tapped = data['order'].split(',')
      rules = sorted(
        data.getlist('rule'), key=lambda key: tapped.index(key) if key in tapped else len(tapped)
      )
    dealt = poker_house.save(user_db, rules, data.getlist('has'))
    house = poker_house.of(user_db)
    to = form_url(rest[0]) if rest and 'on' in data else back
    if mine and dealt:
      flask.flash(_('Τα πρώτα σου φύλλα: {hand}', hand=house.hand), category='success')
    if not mine:
      flask.session[UNDO] = [user_db.key.id(), was]
      say_changed(house, to and (back or form_url(user_db)))
    return flask.redirect(util.get_next_url(to or table_url()))
  house = poker_house.of(user_db)
  return flask.render_template(
    'poker/house.html',
    html_class='poker-form-page',
    title=house.name,
    house=house,
    mine=mine,
    on_to=poker_store.own_place(rest[0].key) if rest and was is None else '',
    picked=[rule.key for rule in house.rules],
    topics=house_rules.TOPICS,
    most=house_rules.MOST,
    form=form,
    back=back,
  )


@app.route('/poker/house/<int:user_id>/back/', methods=['POST'])
@auth.login_required
def poker_house_back(user_id):
  """The Undo of the last change to somebody else's place."""
  user_db = whose(host_db(), user_id)
  if not NightActionForm().validate_on_submit():
    flask.abort(400)
  changed, was = flask.session.pop(UNDO, None) or (None, None)
  if changed == user_id:
    poker_house.put_back(user_db, was)
  return flask.redirect(util.get_next_url(flask.request.args.get('next') or table_url()))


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
