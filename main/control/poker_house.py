"""A member's own poker place: its house rules, what it covers of the deck, the chips and
the mat, whether it has a fireplace, a balcony and kids, and which part of the city it is
in, all with taps, its photo and where it really is (/poker/house/), and the swap of one
card of its hand (/poker/house/swap/). They are read on the page of a night there
(poker/night_house.html) and in the table of the places on the Poker page
(poker/houses.html), and there is the street with all of them too. How it all goes is in
poker_house.py. What is said of a place is also drawn, as a house of its own (poker_home.py).
Where it is stays out of all that: poker_address.py.

Nobody has to save anything: every tap goes by itself as soon as it is made
(/poker/house/auto/), and the button at the end only says that they are done.

Whoever runs the club has the same page for anybody's place (/poker/house/<id>/), and
goes from one that isn't set up to the next. The swap of a card is only for whoever won
it."""

from collections import namedtuple

import flask
import itsdangerous

import auth
from i18n import gettext as _
import house_rules
import model
import photo
import poker_address
import poker_hands
import poker_home
import poker_house
import poker_store
import poker_turf
import util

from main import app
from . import gus_hand
from .google_photos import PickForm
from .google_photos import Place
from .poker import get_night
from .poker import me_db
from .poker import night_house
from .poker import NightActionForm
from .poker import player_view

app.jinja_env.filters['poker_card'] = poker_hands.face
# For the drawing of a house (macro/poker_home.html).
app.jinja_env.globals.update(
  home_look=poker_home.look, home_taken=poker_home.seats, home_seats=poker_home.SEATS
)
app.jinja_env.tests['home_part'] = poker_home.shows


UNDO = 'house-undo'  # flask.session[UNDO]: [whose place, what was said of it before]
VISIT = 'house-visit'  # the salt of a Visit
STAYS = 24 * 60 * 60  # seconds that one goes on for, to Google Photos and back


class Visit(namedtuple('Visit', 'user_id was dealt last form')):
  """What the form of a place carries with it, signed, because by its end every tap is saved
  already: `was` is what was said of the place when they came, for its housewarming and for
  the Undo, and `dealt` whether it had its cards. `form` is this one and `last` the one
  before it (poker_house.form_of())."""

  def is_old(self, user_db):
    """The place has changed from somewhere else since the form was opened. All of it goes
    with every tap, so it would put everything back as it shows it."""
    return poker_house.form_of(user_db) not in (self.last, self.form)

  def has_changed(self, user_db):
    """The place isn't what it was when they came, and it was this form that changed it."""
    return poker_house.form_of(user_db) == self.form and poker_house.said(user_db) != self.was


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


def order_url(key):
  """Where to order one of the three (house_rules.SUPPLIES): its part of the page of the
  chips. '' for as long as there isn't one."""
  there = 'poures_chips' in app.view_functions
  return flask.url_for('poures_chips', _anchor=key) if there else ''


app.jinja_env.globals.update(
  house_form_url=form_url, house_order_url=order_url, house_kinds=house_rules.KINDS
)


def street(user_db, houses, night_dbs):
  """The community of the places, for the Poker page (macro/poker_street.html): those of the
  members who haven't set theirs up are there too, and closed. The lights are on where one of
  these nights is, the ones that whoever looks knows of, the soonest first
  (poker_store.upcoming_for()), and the train is at the first of them with all who said yes."""
  houses = houses + [poker_house.of(db) for db in poker_house.missing()]
  nights = {}  # {whose place: the first night there}
  for night_db in night_dbs:
    house = night_house(night_db, user_db)
    if house:
      nights.setdefault(house.user.key.id(), night_db)
  stop = next(iter(nights), None)
  first = nights.get(stop)
  user_dbs = poker_store.user_dbs(first) if first else {}
  areas = poker_turf.street(houses)
  row = [house.user.key.id() for _area, there in areas for house in there]
  return {
    'areas': areas,
    'nights': nights,
    'stop': next((house for house in houses if house.user.key.id() == stop), None),
    # How far along the street it is, from 0 to 1.
    'at': row.index(stop) / max(len(row) - 1, 1) if stop in row else 0,
    'people': [player_view(player, user_dbs) for player in first.players] if first else [],
  }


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


def show_open(house, new, undo=''):
  """In the table of the places this one is open, with the Undo of what was just changed
  (poker/houses.html). One that has just got its rules has its housewarming there."""
  flask.flash({'user': house.user.key.id(), 'url': undo, 'new': new}, category='house')


def say_changed(house, new, back):
  """Somebody else's place was just changed, and here is the Undo. In the table of the
  places it is next to that one. Anywhere else it is a message on top like the others,
  and `back` is where its tap goes."""
  undo = flask.url_for('poker_house_back', user_id=house.user.key.id(), next=back)
  if back:
    if new:
      words = _('Καλορίζικο το {place}!', place=house.name)
    else:
      words = _('Το {place} είναι έτοιμο.', place=house.name)
    util.flash_undo(words, _('Αναίρεση'), undo)
  else:
    show_open(house, new, undo)


def about(args):
  """What else of a place is tapped on its form, with the names it has in
  poker_house.save()."""
  area = poker_turf.BY_KEY.get(args.get('area'))
  return {**{key: key in args for key in ('fire', 'balcony', 'kids')}, 'area': area and area.key}


def say_dealt(house):
  flask.flash(_('Τα πρώτα σου φύλλα: {hand}', hand=house.hand), category='success')


def _signer():
  return itsdangerous.URLSafeTimedSerializer(flask.current_app.secret_key, salt=VISIT)


def visit_of(user_db):
  """The Visit that a form comes from, or that goes on after Google Photos, and a new one for
  whoever has just come."""
  token, came = flask.request.values.get('visit', ''), flask.request.method == 'GET'
  try:
    visit = Visit(*_signer().loads(token, max_age=STAYS if came else None))
  except itsdangerous.BadData:
    visit = None
  if visit and visit.user_id == user_db.key.id():
    return visit
  dealt, last = bool(poker_house.of(user_db).cards), poker_house.form_of(user_db)
  was = poker_house.said(user_db)
  return Visit(user_db.key.id(), was, dealt, last, poker_house.new_form())


def save_form(user_db, visit):
  """All that is tapped on the form."""
  data = flask.request.form
  rules, more = None, {}
  # The question on the Poker page is only about what the place has, and not where it is.
  if 'area' in data:
    rules, more = data.getlist('rule'), about(data)
  poker_house.save(user_db, rules, house_rules.covered(data), form=visit.form, **more)


@app.route('/poker/house/', methods=['GET', 'POST'])
@app.route('/poker/house/<int:user_id>/', methods=['GET', 'POST'])
@auth.login_required
def poker_house_rules(user_id=None):
  me = host_db()
  user_db = whose(me, user_id)
  mine = user_db.key == me.key
  form = NightActionForm()
  back = flask.request.values.get('next')
  visit = visit_of(user_db)
  # Whoever runs the club can go on to the next place that isn't set up.
  rest = poker_house.missing(user_db.key) if poker_store.runs_club(me) and not back else []
  if form.validate_on_submit():
    # With scripts it all is by now, and whoever tapped nothing leaves it as it was.
    if 'saved' not in flask.request.form:
      save_form(user_db, visit)
    house = poker_house.of(user_db)
    new = bool(house.rules) and not (visit.was or {}).get('rules')
    to = form_url(rest[0]) if rest and 'on' in flask.request.form else back
    if mine and house.cards and not visit.dealt:
      say_dealt(house)
    if not mine and visit.has_changed(user_db):
      flask.session[UNDO] = [user_db.key.id(), visit.was]
      say_changed(house, new, to and (back or form_url(user_db)))
    elif not to:
      show_open(house, new)
    return flask.redirect(util.get_next_url(to or table_url()))
  house = poker_house.of(user_db)
  visit = visit._replace(dealt=bool(house.cards), last=poker_house.form_of(user_db))
  token = _signer().dumps(visit)
  address = poker_address.written(user_db) if mine else None
  return flask.render_template(
    'poker/house.html',
    html_class='poker-form-page',
    title=house.name,
    house=house,
    mine=mine,
    visit=token,
    # Where every tap goes, and the same page again once a photo is in.
    auto_url=flask.url_for('poker_house_auto', user_id=user_id),
    here=flask.url_for('poker_house_rules', user_id=user_id, next=back, visit=token),
    on_to=poker_store.own_place(rest[0].key) if rest and not visit.was else '',
    # Where it really is. Of anybody else's they only learn whether it is there.
    address=address,
    address_map=poker_address.on_map(address[0]) if mine else '',
    has_address=poker_address.is_there(user_db),
    address_url=flask.url_for('poker_house_address', user_id=user_id),
    # Whose turf it would be in each part of the city.
    turfs=[(area, poker_house.gang_in(user_db, area)) for area in poker_turf.AREAS],
    topics=house_rules.TOPICS,
    along=house_rules.ALONG,
    form=form,
    back=back,
  )


@app.route('/poker/house/auto/', methods=['POST'])
@app.route('/poker/house/<int:user_id>/auto/', methods=['POST'])
@auth.login_required
def poker_house_auto(user_id=None):
  """Every tap on the form, as soon as it is made (site/house.ts). It says nothing to anybody,
  and answers with the hand of the place: the first tap on a new one deals it. With `undo`
  all of the taps are taken back, and the place wasn't set up before them."""
  user_db = whose(host_db(), user_id)
  if not NightActionForm().validate_on_submit():
    flask.abort(400)
  visit = visit_of(user_db)
  if visit.is_old(user_db):
    flask.abort(409)
  if 'undo' in flask.request.form and visit.was is None:
    poker_house.put_back(user_db, None, visit.form)
  else:
    save_form(user_db, visit)
  hand = flask.get_template_attribute('macro/poker_house.html', 'hand')
  return str(hand(poker_house.of(user_db), all_five=True))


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


@app.route('/poker/house/address/', methods=['POST'])
@app.route('/poker/house/<int:user_id>/address/', methods=['POST'])
@auth.login_required
def poker_house_address(user_id=None):
  """Where it really is, for whoever comes (poker_address.py). It is a form of its own, so
  that the address never goes along with the taps of the other one, nor with their Undo. The
  script sends it as soon as it is written (`auto`), and gets its link to the map."""
  me = host_db()
  user_db = whose(me, user_id)
  if not NightActionForm().validate_on_submit():
    flask.abort(400)
  data = flask.request.form
  if 'delete' in data:
    poker_address.delete(user_db)
  elif not poker_address.save(user_db, data.get('street'), data.get('bell'), me):
    flask.abort(409)
  if 'auto' in data:
    url = poker_address.on_map(poker_address.written(user_db)[0])
    return url, {'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-store'}
  return flask.redirect(util.get_next_url(data.get('next') or form_url(user_db)))


###############################################################################
# Its photo
###############################################################################
class PhotoOfHouse(Place, name='house'):
  """One for each place, instead of the one before. ref is the id of whoever lives there."""

  def __init__(self, ref):
    super().__init__(ref)
    self.user_db = next((db for db in model.User.members() if str(db.key.id()) == ref), None)

  def may_add(self):
    me = auth.current_user_db()
    mine = self.user_db and self.user_db.key == me.key
    return poker_store.can_host(self.user_db) and (mine or poker_store.runs_club(me))

  def about(self):
    return [self.user_db.key.id()]

  def add(self, picked):
    full, thumb, _size = photo.full_and_thumb(picked.jpeg())
    images = full, photo.smaller(thumb, poker_house.SMALL)
    if poker_house.save_photo(self.user_db, images) and self.user_db.key == auth.current_user_key():
      say_dealt(poker_house.of(self.user_db))


def photo_url(house, size, night_db=None):
  """Where the photo of a place is, for the page of the place and the table of them all, or
  for that of a night there. Each has the door of its page."""
  if night_db:
    return flask.url_for('poker_night_photo', ref=night_db.ref, version=house.photo, size=size)
  user_id = house.user.key.id()
  return flask.url_for('poker_house_photo', user_id=user_id, version=house.photo, size=size)


app.jinja_env.globals['house_photo_url'] = photo_url


def photo_or_404(house, version, size):
  data = poker_house.image(version, size) if house and house.photo == version else None
  if not data:
    flask.abort(404)
  response = flask.Response(data, mimetype='image/jpeg')
  response.headers['X-Robots-Tag'] = 'noindex, nofollow'
  response.headers['Cache-Control'] = 'private, max-age=31536000, immutable'
  return response


@app.route('/poker/house/<int:user_id>/photo/<version>-<any(full, small):size>.jpg')
@auth.login_required
def poker_house_photo(user_id, version, size):
  """For whoever can change it."""
  return photo_or_404(poker_house.of(whose(host_db(), user_id)), version, size)


@app.route('/poker/<ref>/photo/<version>-<any(full, small):size>.jpg')
def poker_night_photo(ref, version, size):
  """For whoever sees it on the page of a night there."""
  night_db, user_db = get_night(ref), me_db()
  comes = poker_store.can_view(user_db, night_db)
  return photo_or_404(night_house(night_db, user_db) if comes else None, version, size)


@app.route('/poker/house/<int:user_id>/photo/delete/', methods=['POST'])
@auth.login_required
def poker_house_photo_delete(user_id):
  user_db = whose(host_db(), user_id)
  if not PickForm().validate_on_submit():
    flask.abort(400)
  poker_house.delete_photo(user_db)
  return flask.redirect(util.get_next_url(flask.request.form.get('next') or form_url(user_db)))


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
