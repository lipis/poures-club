"""The bets (bets.py): /bets/ with all of them, a page for each, the form of an offer, the
dinner with its guests, its order and its bill, and its picture. /the-bet/ is the first
one, which is in code (bet.py)."""

import collections
from datetime import datetime
import urllib.parse
import zlib

import flask
import flask_wtf
import markupsafe
import segno
from google.appengine.ext import ndb

import auth
import avatars
import bet
import bet_guests
import bet_order
import bet_places
import bets
import club_notify
import google_contacts
import model
import og_image
import photo
import poker
import push
import seasons
import slam_store
import util

from i18n import gettext as _

from main import app
from .club_home import ranking_url
from .contact_pick import Picker
from .contact_pick import Row
from .google_photos import Place
from .og import brand
from .og import face
from .og import png
from .road import hidden

PICTURE = 6  # goes up when the share picture of the bets changes


class BetForm(flask_wtf.FlaskForm):
  """Only for the CSRF token of the forms. It outlasts a page that is open all through a
  dinner."""

  class Meta:
    csrf_time_limit = 7 * 24 * 60 * 60  # seconds


def show_bets():
  """Whether whoever is looking gets the links to the bets and hears about them."""
  return bets.can_see(auth.current_user_db())


def food_of(shown):
  return bet_places.FOODS[bet_places.PLACES[shown.place].food]


def bet_url(shown, **kwargs):
  """The page of a bet."""
  if not shown.db:
    return flask.url_for('bet_page', **kwargs)
  return flask.url_for('bet_view', bet_id=shown.db.key.id(), **kwargs)


def dinner_url(shown, size='full'):
  """The picture of its dinner. Every picture has its own address."""
  ref, version = bets.ref_of(shown.db), shown.dinner.version
  return flask.url_for('bet_dinner', ref=ref, version=version, size=size)


app.jinja_env.globals.update(
  bets=bets,
  show_bets=show_bets,
  bet_form=BetForm,
  bet_url=bet_url,
  bet_dinner_url=dinner_url,
  bet_food=food_of,
  bet_flags=bet.FLAGS,
  bet_guests=bet_guests,
  bet_order=bet_order,
  bet_places=bet_places,
)


def is_christmas():
  today = slam_store.today()
  return today.month == 12 or (today.month, today.day) <= seasons.CHRISTMAS_ENDS


def score_text(shown):
  first, second = shown.players
  return '%s %d-%d %s' % (first.nickname, *shown.now['sets'], second.nickname)


def picture_url(shown):
  """The share picture, with an address that changes whenever the picture does."""
  versions = [avatars.version(player_db) for player_db in shown.players]
  left = shown.now['left']
  v = '%d-%d-%d-%d-%d-%d-%d-%d' % (
    *(*shown.now['sets'], *left, *versions),
    *(is_christmas(), PICTURE),
  )
  if not shown.db:
    return flask.url_for('og_bet', v=v)
  v = '%s-%s' % (v, shown.place)
  return flask.url_for('og_bet_of', bet_id=shown.db.key.id(), v=v)


app.jinja_env.globals['bet_christmas'] = is_christmas


# The ticket of a bet with one player, on a page about them (macro/bet.html). people are its
# two, whoever is looking first, and left has the sets that each needs. state is one of these:
#   can     whoever is looking may offer one, and max with too many of their offers waiting
#   answer  it waits for their answer, and set for them to set it
#   open    it waits for the other's, and agreed for whoever sets it
#   on, chicken, and until the dinner is done pays for whoever treats, and eats for the other
Ticket = collections.namedtuple('Ticket', 'state people left url shown')


def ticket_with(user_db, me_db, all_bets):
  """The one for me_db, who is reading about user_db: first what waits for them, then what the
  two have to finish, then a new one. None for whoever can't bet with them."""
  if not me_db or not bets.can_see(me_db):
    return None
  waiting = (
    shown
    for shown in reversed(all_bets)  # the oldest first: it's the first to go away
    if bets.is_in(shown, user_db) and bets.to_do(shown, me_db) in ('answer', 'set')
  )
  shown = next(waiting, None) or bets.busy(all_bets, me_db).get(user_db.key)
  if not shown:
    problem = bets.problem(me_db, user_db, all_bets)
    if problem == 'not_player':
      return None
    url = flask.url_for('bet_offer', username=user_db.username)
    if problem:
      url = flask.url_for('bets_page')
    even = bets.even(me_db, user_db)
    return Ticket(problem or 'can', [me_db, user_db], even, url, None)
  state, people, left = shown.stage, shown.players, shown.now['left']
  if state == 'over':
    state = 'pays' if bets.owes(shown).key == me_db.key else 'eats'
  else:
    state = bets.to_do(shown, me_db) or state
  if people[1].key == me_db.key:
    people, left = people[::-1], left[::-1]
  return Ticket(state, people, left, bet_url(shown), shown)


def _tennis_only():
  """Where a member whose clubs are not tennis ends up from the link of a bet."""
  flask.flash(_('Στοιχήματα μπαίνουν μόνο ανάμεσα σε παίχτες της κατάταξης.'), category='warning')
  return flask.redirect(ranking_url())


def _gone():
  flask.flash(_('Αυτό το στοίχημα δεν υπάρχει πια.'), category='warning')
  return flask.redirect(flask.url_for('bets_page'))


def _waits_for(bet_id, *needs):
  """(the bet, which of these it waits for from whoever is looking). When it doesn't, say
  because somebody was faster, its page says where it is now."""
  shown = bets.by_id(bet_id)
  if not shown:
    flask.abort(_gone())
  to_do = bets.to_do(shown, auth.current_user_db())
  if to_do not in needs:
    flask.abort(flask.redirect(bet_url(shown)))
  return shown, to_do


def _check_form():
  if not BetForm().validate_on_submit():
    flask.abort(400)


###############################################################################
# All of them, and one
###############################################################################
@app.route('/bets/')
def bets_page():
  if not show_bets():
    return _tennis_only()
  me_db = auth.current_user_db()
  everything = bets.everything()
  waiting = [shown for shown in everything if bets.to_do(shown, me_db)]
  of = lambda *stages: [
    shown for shown in everything if shown.stage in stages and shown not in waiting
  ]
  plays = bets.can_take_part(me_db)
  over = sorted(of('over'), key=lambda shown: shown.now['day'], reverse=True)
  return flask.render_template(
    'bets.html',
    html_class='bets-page',
    title=_('Στοιχήματα'),
    description=_('Τα στοιχήματα των Πουρέδων: ποιος με ποιον, για ένα δείπνο.'),
    live=[(_('Περιμένουν εσένα'), waiting), (_('Παίζονται'), of('on'))],
    offers=[
      (_('Προτάσεις στο τραπέζι'), of('open', 'agreed')),
      (_('Κότες της εβδομάδας'), of('chicken')),
    ],
    over=over,
    all_bets=everything,
    me_db=me_db,
    opponents=bets.opponents(me_db) if plays else [],
    busy=bets.busy(everything, me_db) if plays else {},
    full=plays and bets.offers_of(everything, me_db.key) >= bets.MAX_OFFERS,
    most=bets.MAX_OFFERS,
  )


def _page(shown):
  score = score_text(shown)
  me_db = auth.current_user_db()
  is_two = bets.seat_of(shown, who_is(shown)) == bet_order.TWO
  return flask.render_template(
    'bet.html',
    html_class='bet-page',
    title='The Bet',
    share_title='The Bet: %s' % score,
    description=_('Ένα στοίχημα, δύο παίχτες και ένα δείπνο.'),
    og_image=picture_url(shown),
    og_image_alt=score,
    to_do=bets.to_do(shown, me_db),
    can_delete=may_delete(shown, me_db),
    can_add_dinner=bets.may_add_dinner(shown, me_db),
    order_url=order_url(shown) if is_two else None,
    order_code=order_code(shown) if is_two else None,
    **_table(shown),
  )


SEATS = 'seats'  # flask.session[SEATS]: the links of guests that this browser has opened


def who_is(shown):
  """Whoever is looking, as the table knows them: a member, or a guest who isn't on the site
  and came with the link that the two sent them. None for any other visitor."""
  me_db, keys = auth.current_user_db(), flask.session.get(SEATS) or []
  if bets.is_member(me_db) or me_db and bets.is_in(shown, me_db):
    return bets.id_of(me_db)
  found = (guest.id for guest in shown.guests if guest.key and guest.key in keys)
  return next(found, me_db and bets.id_of(me_db))


def _says(shown, who, stands, may_ask):
  """What the club, who is the maître of the dinner, says to whoever is looking: the one thing
  that it needs from them next, or that there is nothing."""
  phase, people = bets.phase(shown), 2 + bets.coming(shown)
  waits = bets.press_waits(shown, who)
  if phase == bets.PAID:
    treat = bets.treat_of(shown)
    if not bets.seat_of(shown, who):
      return _('Το δείπνο έγινε. Μένει μόνο η φωτογραφία!')
    if treat == who:
      return _('Κερνάς όλο το τραπέζι. Αρχοντιά!')
    if treat:
      return _('{name} κερνάει όλο το τραπέζι!', name=bets.name_of(shown, treat))
    return _('Ορίστε ο λογαριασμός, μοιρασμένος.')
  if stands == bet_order.TWO:
    if phase == bets.ON and waits:
      return '%s %s' % (
        _('Καλή όρεξη! Το QR είναι για τον σερβιτόρο.'),
        bets.press_asks(shown, who),
      )
    if phase == bets.ON:
      return _('Καλή όρεξη! Δείξτε το QR στον σερβιτόρο, και τα υπόλοιπα είναι δικά μου.')
    needs = bets.next_step(shown, who)
    if needs == bets.TIME and shown.at:
      return _('Δεν έγινε το δείπνο; Πες μου άλλη μέρα, και το κανονίζω ξανά.')
    if needs == bets.TABLE and bets.booking(shown):
      return _(
        'Κλείσατε για {n}, και τώρα είστε {m}. Πάρε τους ξανά τηλέφωνο.',
        n=bets.booking(shown),
        m=people,
      )
    return {
      bets.DRINK: _(
        'Το δείπνο το αναλαμβάνω εγώ. Πες μου μόνο τι πίνεις, ποιοι έρχονται και πότε.'
      ),
      bets.GUESTS: _('Το σημείωσα. Ποιους να καλέσω;'),
      bets.TIME: _('Μου λείπει μόνο η μέρα.'),
      bets.TABLE: _('Μένει ένα τηλέφωνο στο εστιατόριο, και τα υπόλοιπα είναι δικά μου.'),
      bets.PRESS: bets.press_asks(shown, who),
      bets.WAITER: _('Όλα έτοιμα. Εκεί δείχνεις το QR στον σερβιτόρο, και ξέρει τι να φέρει.'),
    }[needs]
  if stands == bet_guests.YES:
    if waits:
      return '%s %s' % (_('Είσαι στο τραπέζι!'), bets.press_asks(shown, who))
    if phase == bets.ON:
      return _('Καλή όρεξη! Πίνεις κι άλλο; Πες το εδώ, και το βλέπει ο σερβιτόρος.')
    if phase == bets.SET:
      return _('Είσαι στο τραπέζι! Η παραγγελία σου θα είναι έτοιμη.')
    return _('Είσαι στο τραπέζι! Μόλις μάθω πότε, θα το δεις εδώ.')
  if stands == bet_guests.ASKED:
    names = [player_db.nickname for player_db in shown.players]
    return _('Το ζήτησες. Απαντάει: {name1} ή {name2}.', name1=names[0], name2=names[1])
  if stands == bet_guests.NO:
    return _('Δεν χωράει άλλος αυτή τη φορά.')
  if stands == bet_guests.INVITED:
    return _('Σε καλούν για δείπνο! Πες μου μόνο τι πίνεις.')
  if stands == bet_guests.CANT:
    return _('Κρίμα! Αν αλλάξεις γνώμη, πες μου τι πίνεις.')
  if may_ask:
    return _('Έλα κι εσύ! Πες μου τι πίνεις, και το ζητάω.')
  if bets.is_open(shown):
    return _('Έχει θέση και για σένα.')
  return _('Καλή όρεξη!') if phase == bets.ON else _('Το τραπέζι γέμισε.')


def _unaware(shown):
  """The invited members who have no notifications: they hear of it only from the two."""
  invited = [guest for guest in shown.guests if guest.user and guest.said == bet_guests.INVITED]
  reached = push.on_keys() if invited else ()
  return [guest for guest in invited if guest.user.key not in reached]


def _table(shown):
  """What bit/bet_table.html needs, for whoever is looking."""
  me_db, place = auth.current_user_db(), bet_places.PLACES[shown.place]
  view, labels = bet_places.window(place)
  who, runs, over = who_is(shown), bets.runs_dinner(shown, me_db), shown.stage == 'over'
  stands = bets.stand(shown, who) if over else None
  may_ask = bets.is_open(shown) and bets.is_member(me_db) and not stands
  return {
    'shown': shown,
    'place': place,
    'food': food_of(shown),
    'ref': bets.ref_of(shown.db),
    'place_url': bet_places.url(place),
    'map_view': view,
    'map_labels': labels,
    'me_db': me_db,
    'who': who,
    'runs': runs,
    # When it is and who comes is only for the members and the guests: anybody can open this.
    'member': bets.is_member(me_db) or bool(stands),
    'stands': stands,
    'may_ask': may_ask,
    # The bill and what each puts are only for whoever is at the table.
    'seat': bets.seat_of(shown, who),
    'phase': bets.phase(shown),
    'order': bets.order(shown) if over else None,
    'shares': bets.shares(shown) if over else [],
    'says': _says(shown, who, stands, may_ask) if over else '',
    'sides': bets.sides(shown, who, me_db if may_ask else None) if over else [],
    'steps': bets.steps(shown, who) if runs else {},
    'next_step': bets.next_step(shown, who) if runs else None,
    'evenings': [(at.strftime(TIME), at) for at in bets.evenings()] if runs else [],
    'time_for_form': time_for_form(shown) if runs else None,
    'company': bets.company(shown) if runs else [],
    'unaware': _unaware(shown) if runs else [],
    'outside': [guest for guest in shown.guests if bet_guests.is_outside(guest)] if runs else [],
    # What the others change shows up by itself (dinner.ts).
    'live': bets.is_going(shown) and bool(stands or may_ask),
    'step': _step(shown),
  }


@app.route('/the-bet/')
def bet_page():
  shown = bets.first()
  if not shown:
    flask.abort(404)
  return hidden(_page(shown))


@app.route('/bets/<int:bet_id>/')
def bet_view(bet_id):
  shown = bets.by_id(bet_id)
  # Its dinner is for every member, whatever they play, and it may be on top of the page of
  # the Tennis club.
  if not show_bets() and not (shown and shown.stage in ('on', 'over')):
    return _tennis_only()
  return hidden(_page(shown)) if shown else _gone()


###############################################################################
# An offer
###############################################################################
def _asked():
  """(sets, place) of the form, or None when they are not a bet."""
  form = flask.request.form
  sets = [form.get('sets1', type=int) or 0, form.get('sets2', type=int) or 0]
  place = form.get('place_%s' % form.get('food'))
  return (sets, place) if bets.are_fine(sets, place) else None


def _form(player_dbs, sets, place, title, button, action, back, hint=''):
  """The rules, and under them the sets, the food and the restaurant."""
  rows = bets.rows_between(*(player_db.key for player_db in player_dbs))
  return flask.render_template(
    'bet_offer.html',
    html_class='bet-offer-page',
    title=title,
    players=player_dbs,
    now=[sum(row[n + 1] for row in rows) for n in (0, 1)],
    sets=sets,
    chosen=place,
    button=button,
    action=action,
    back=back,
    hint=hint,
    most_sets=bets.MOST_SETS,
  )


def _try_again(url):
  flask.flash(_('Κάτι λείπει από το στοίχημα. Δοκίμασε ξανά.'), category='danger')
  return flask.redirect(url)


@app.route('/bets/<username>/', methods=['GET', 'POST'])
@auth.login_required
def bet_offer(username):
  if not show_bets():
    return _tennis_only()
  me_db = auth.current_user_db()
  user_db = model.User.get_by('username', username)
  if not user_db:
    flask.abort(404)
  everything = bets.everything()
  theirs = bets.busy(everything, me_db).get(user_db.key)
  if theirs:
    text = _('Ένα στοίχημα τη φορά. Πρώτα τελειώνετε αυτό που έχετε.')
    flask.flash(text, category='warning')
    return flask.redirect(bet_url(theirs))
  problem = bets.problem(me_db, user_db, everything)
  if problem == 'max':
    text = _('Έχεις ήδη {n} προτάσεις που περιμένουν απάντηση.', n=bets.MAX_OFFERS)
    flask.flash(text, category='warning')
    return flask.redirect(flask.url_for('bets_page'))
  if problem:
    return _tennis_only()
  if flask.request.method == 'GET':
    return _form(
      [me_db, user_db],
      bets.even(me_db, user_db),
      next(iter(bet_places.PLACES)),
      title=_('Στοίχημα με {name}', name=user_db.nickname or user_db.name),
      button=_('Στείλε την πρόταση'),
      action=flask.url_for('bet_offer', username=username),
      back=flask.url_for('player_profile', username=username),
      hint=_('Έτσι είναι δίκαιο για τους δυο σας. Άλλαξέ το όπως θέλεις.'),
    )
  _check_form()
  asked = _asked()
  if not asked:
    return _try_again(flask.url_for('bet_offer', username=username))
  bet_db = bets.offer(me_db, user_db, *asked)
  club_notify.queue_bet(bet_db, auth.current_user_db())
  flask.flash(
    _('Η πρόταση για {name} στάλθηκε.', name=user_db.nickname or user_db.name), category='success'
  )
  return flask.redirect(flask.url_for('bet_view', bet_id=bet_db.key.id()))


@app.route('/bets/<int:bet_id>/change/', methods=['GET', 'POST'])
@auth.login_required
def bet_change(bet_id):
  """The same form, for a bet that is there: another offer from whoever has to answer it,
  or the last word of whoever sets it, which puts it on."""
  shown, to_do = _waits_for(bet_id, 'answer', 'set')
  sets_it = to_do == 'set'
  url = bet_url(shown)
  if flask.request.method == 'GET':
    return _form(
      shown.players,
      shown.db.sets,
      shown.place,
      title=_('Άλλαξε το στοίχημα') if sets_it else _('Αντιπρόταση'),
      button=_('Βάλε το στοίχημα') if sets_it else _('Στείλε την αντιπρόταση'),
      action=flask.url_for('bet_change', bet_id=bet_id),
      back=url,
    )
  _check_form()
  asked = _asked()
  if not asked:
    return _try_again(flask.url_for('bet_change', bet_id=bet_id))
  if sets_it:
    shown.db.sets, shown.db.place = asked
    return _put_on(shown)
  bets.counter(shown.db, *asked)
  club_notify.queue_bet(shown.db, auth.current_user_db())
  flask.flash(_('Η αντιπρόταση στάλθηκε.'), category='success')
  return flask.redirect(url)


###############################################################################
# The answers, one tap each
###############################################################################
def may_delete(shown, user_db):
  """Whoever waits for an answer can take their own offer back. After that there is no way
  out for the two, admins or not: only an admin who isn't in it can delete a bet, for a
  mistake."""
  if not shown.db or not user_db:
    return False
  if bets.is_in(shown, user_db):
    return shown.stage == 'open' and shown.turn.key != user_db.key
  return user_db.admin


def _put_on(shown):
  bets.put_on(shown.db)
  shown.db.put()
  club_notify.queue_bet(shown.db, auth.current_user_db())
  flask.flash(_('Το στοίχημα ισχύει. Τα λέμε στο γήπεδο!'), category='success')
  return flask.redirect(bet_url(shown))


@app.route('/bets/<int:bet_id>/yes/', methods=['POST'])
@auth.login_required
def bet_yes(bet_id):
  _check_form()
  shown, _to_do = _waits_for(bet_id, 'answer')
  bets.accept(shown)
  club_notify.queue_bet(shown.db, auth.current_user_db())
  flask.flash(
    _('Το στοίχημα ισχύει. Τα λέμε στο γήπεδο!')
    if shown.db.status == 'on'
    else _('Συμφωνήσατε! Τώρα το βάζει ο αρχηγός του τένις ή ένας admin.'),
    category='success',
  )
  return flask.redirect(bet_url(shown))


@app.route('/bets/<int:bet_id>/chicken/', methods=['POST'])
@auth.login_required
def bet_chicken(bet_id):
  _check_form()
  shown, _to_do = _waits_for(bet_id, 'answer')
  bets.chicken(shown.db)
  club_notify.queue_bet(shown.db, auth.current_user_db())
  return flask.redirect(bet_url(shown))


@app.route('/bets/<int:bet_id>/set/', methods=['POST'])
@auth.login_required
def bet_set(bet_id):
  _check_form()
  shown, _to_do = _waits_for(bet_id, 'set')
  return _put_on(shown)


@app.route('/bets/<int:bet_id>/delete/', methods=['POST'])
@auth.login_required
def bet_delete(bet_id):
  """Gone at once, and nobody is told."""
  _check_form()
  shown = bets.by_id(bet_id)
  if not shown:
    return _gone()
  if not may_delete(shown, auth.current_user_db()):
    flask.abort(403)
  ndb.delete_multi([shown.db.key, *bets.dinner_keys(bets.ref_of(shown.db))])
  flask.flash(_('Το στοίχημα σβήστηκε.'), category='success')
  return flask.redirect(flask.url_for('bets_page'))


###############################################################################
# The table: who comes, what they drink, when, and the bill
###############################################################################
TIME = '%Y-%m-%dT%H:%M'  # of a datetime-local


def _step(shown):
  """Another one whenever something at the table does, for the two or for a guest."""
  table = shown.table
  if not table:
    return ''
  state = [table.at, table.changes, table.booked, table.bill, table.tip, table.treat]
  state.append(table.press)
  state += [table.version, bets.phase(shown), bets.is_going(shown), shown.now['winner']]
  for guest in shown.guests:
    state.append((guest.id, bets.as_two(shown, guest), bets.stand(shown, guest.id)))
  return '%08x' % zlib.crc32(repr(state).encode())


def for_guests(view):
  """A tap that somebody who isn't on the site may do too, with the link of a guest. Every one
  of these views asks who_is() first. An account of the teams can't do anything else here
  (auth.outsiders_only_watch)."""
  view.takes_outsiders = True
  return view


def _seen(ref):
  """(the bet, who is looking), or off to sign in with whoever nobody knows."""
  shown = bets.by_ref(ref)
  if not shown or shown.stage != 'over':
    flask.abort(404)
  who = who_is(shown)
  if not who:
    flask.abort(flask.redirect(flask.url_for('signin', next=bet_url(shown))))
  return shown, who


@app.route('/bets/dinner/<ref>/table/')
def bet_table(ref):
  """The table alone, for a page that is open: 204 when it has this one already."""
  shown, _who = _seen(ref)
  if flask.request.args.get('step') == _step(shown):
    return '', 204
  return hidden(flask.render_template('bit/bet_table.html', alone=True, **_table(shown)))


def _again(ref):
  """The answer to every tap at the table: the table alone for the script of the page
  (dinner.ts), so that the rest of it stays still, and the whole page without it."""
  if flask.request.headers.get('X-Table'):
    return bet_table(ref)
  return flask.redirect(bet_url(bets.by_ref(ref)))


@app.route('/bets/dinner/<ref>/seat/<key>/')
def bet_seat(ref, key):
  """The link of a guest who isn't on the site. This browser is theirs from now on, and the
  page of the bet has the one question for them (bet_guests.py)."""
  shown = bets.by_ref(ref)
  if not shown or shown.stage != 'over':
    flask.abort(404)
  if any(guest.key == key for guest in shown.guests):
    others = [other for other in flask.session.get(SEATS) or [] if other != key]
    flask.session[SEATS] = [*others, key][-5:]
    flask.session.permanent = True  # the dinner may be days away
  return hidden(flask.redirect(bet_url(shown, _anchor='dinner')))


def whatsapp(shown, guest=None):
  """Opens WhatsApp with the invitation to the dinner written in it: in the chat of one guest,
  or in whichever one of the two picks there. Whoever comes already only gets when and where.
  The link of somebody who isn't on the site is only theirs."""
  me_db, phone, link = auth.current_user_db(), None, util.site_root() + bet_url(shown)
  if guest and guest.key:
    path = flask.url_for('bet_seat', ref=bets.ref_of(shown.db), key=guest.key)
    phone, link = guest.phone, util.site_root() + path
  elif guest and guest.user and me_db.sees_phone_of(guest.user):
    phone = guest.user.phone
  first_db, second_db = shown.players
  text = _('Δείπνο με {name1} και {name2}', name1=first_db.nickname, name2=second_db.nickname)
  where = _(bet_places.PLACES[shown.place].name)
  if bets.phase(shown) == bets.SET:
    where = '%s, %s' % (bets.when_text(shown), where)
  text = '%s: %s. ' % (text, where)
  if not guest or not bets.comes(shown, guest):
    text += _('Έλα κι εσύ, πληρώνεις το δικό σου. Πες μας μόνο τι πίνεις:') + ' '
  text += link
  chat = util.whatsapp_url(phone) or 'https://wa.me/'
  return '%s?text=%s' % (chat, urllib.parse.quote(text, safe=''))


app.jinja_env.globals['bet_whatsapp'] = whatsapp


def _news(shown, guest, by_db=None):
  """After a step of a guest, for whoever has to hear of it (club_notify.guest_moved)."""
  if guest and not guest.told:
    club_notify.queue_guest(shown, guest, by_db)


@app.route('/bets/dinner/<ref>/drink/', methods=['POST'])
@for_guests
def bet_drink(ref):
  """The one question. Whoever answers it is coming, or asks to (bets.say). The two also
  answer it for a guest who isn't on the site and told them."""
  _check_form()
  shown, me = _seen(ref)
  who, me_db = flask.request.form.get('who') or me, auth.current_user_db()
  if who != me:
    guest = bets.guest_of(shown, who)
    if not guest or not bet_guests.is_outside(guest) or not bets.runs_dinner(shown, me_db):
      flask.abort(404)
  elif not bets.stand(shown, me) and not bets.is_member(me_db):
    flask.abort(404)
  _news(shown, bets.say(shown, who, flask.request.form.get('drink')), me_db)
  return _again(ref)


@app.route('/bets/dinner/<ref>/cant/', methods=['POST'])
@for_guests
def bet_cant(ref):
  _check_form()
  shown, me = _seen(ref)
  _news(shown, bets.cant(shown, me))
  return _again(ref)


def _dinner_of_two(ref):
  """The bet, for one of the two who say what happens at its dinner."""
  _check_form()
  shown, _who = _seen(ref)
  if not bets.runs_dinner(shown, auth.current_user_db()):
    flask.abort(404)
  return shown


class DinnerPicker(Picker, name='dinner'):
  """Somebody who isn't on the site, out of the contacts of one of the two, with the phone
  that gets the link. The members have a face to tap instead."""

  def __init__(self):
    self.members = google_contacts.Members(filter(bets.is_member, model.User.members()))

  def row(self, contact):
    user_db = self.members.called(contact)
    if user_db:
      return Row({}, '@' + user_db.nickname)
    name = contact.nickname or contact.first_name
    return Row({'name': name[: bets.NAME].strip(), 'phone': contact.phone})


@app.route('/bets/dinner/<ref>/guests/', methods=['POST'])
@auth.login_required
def bet_guest_list(ref):
  """One of the two invites a member or says yes to one who asked, takes that back, or adds
  somebody who isn't on the site."""
  shown, form, me_db = _dinner_of_two(ref), flask.request.form, auth.current_user_db()
  if form.get('refuse'):
    _news(shown, bets.refuse(shown, form['refuse']), me_db)
  elif form.get('other'):
    phone = util.phone_filter(form.get('phone'))
    phone = phone if util.is_valid_phone(phone) else None
    bets.add_other(shown, form['other'], form.get('name', ''), phone)
  elif form.get('invite', '').isdecimal():
    user_db = model.User.get_by_id(int(form['invite']))
    if bets.is_member(user_db) and not bets.is_in(shown, user_db):
      _news(shown, bets.invite(shown, bets.id_of(user_db)), me_db)
  return _again(ref)


def time_for_form(shown):
  """What the form starts with: the time there is, or the first evening that there may be."""
  if bets.phase(shown) == bets.SET:
    return slam_store.to_local(shown.at).strftime(TIME)
  return bets.evenings()[0].strftime(TIME)


@app.route('/bets/dinner/<ref>/time/', methods=['POST'])
@auth.login_required
def bet_time(ref):
  """From now on every member knows of it (club_notify.dinner_time). With off they don't know
  when after all."""
  shown, form = _dinner_of_two(ref), flask.request.form
  if form.get('off'):
    bets.set_time(ref, None)
    return _again(ref)
  try:
    local = datetime.strptime(form.get('at', ''), TIME)
  except ValueError:
    return _again(ref)
  at = slam_store.to_utc(local)
  if at != shown.at:
    bets.set_time(ref, at)
    club_notify.queue_dinner_time(ref, at, auth.current_user_db())
  return _again(ref)


@app.route('/bets/dinner/<ref>/booked/', methods=['POST'])
@auth.login_required
def bet_booked(ref):
  """They called the restaurant, or not yet after all (off)."""
  shown = _dinner_of_two(ref)
  if bets.phase(shown) == bets.SET:
    bets.book(shown, off=bool(flask.request.form.get('off')))
  return _again(ref)


@app.route('/bets/dinner/<ref>/order/', methods=['POST'])
@for_guests
def bet_changes(ref):
  """What somebody drinks once the dinner has started, and the dishes from the two. The
  buttons say how many there should be, not one more, so a tap that arrives twice changes
  nothing."""
  _check_form()
  shown, me = _seen(ref)
  form, now = flask.request.form, datetime.utcnow()
  who = form.get('who')
  if who not in bets.orders_for(shown, me):
    flask.abort(404)
  many, _space, what = form.get('put', '').partition(' ')
  name, price = form.get('name', ''), poker.parse_cents(form.get('price'))
  if many.isdecimal():
    bets.change_order(shown, lambda order: bet_order.put(order, who, what, int(many), now))
  elif name and price and who == bet_order.TWO:
    euros = max((price + 50) // 100, 1)
    bets.change_order(shown, lambda order: bet_order.add(order, name, euros, now))
  return _again(ref)


def _at_table(ref):
  """(the bet, who is looking), for whoever is at the table while something can change."""
  _check_form()
  shown, me = _seen(ref)
  if not bets.seat_of(shown, me) or not bets.is_going(shown):
    flask.abort(404)
  return shown, me


@app.route('/bets/dinner/<ref>/bill/', methods=['POST'])
@auth.login_required
def bet_bill(ref):
  """The number of the waiter, from one of the two. Typing it again corrects it, and off
  takes it back, when it was too early or only to see what it does."""
  shown, me = _at_table(ref)
  if bets.seat_of(shown, me) != bet_order.TWO or bets.phase(shown) == bets.SET:
    flask.abort(404)
  cents = poker.parse_cents(flask.request.form.get('bill'))
  if flask.request.form.get('off'):
    bets.set_bill(ref, None)
  elif cents and cents // 100 in bets.BILLS and cents != shown.table.bill:
    bets.set_bill(ref, cents)
    club_notify.queue_bill(ref, cents, auth.current_user_db())
  return _again(ref)


@app.route('/bets/dinner/<ref>/tip/', methods=['POST'])
@auth.login_required
def bet_tip(ref):
  """From whoever lost, on their own screen (Lipis, 2026-12-28: "The tip is up to the
  loser")."""
  shown, me = _at_table(ref)
  tip = flask.request.form.get('tip', type=int)
  if not shown.table.bill or tip not in bet_order.TIPS or bets.id_of(bets.loser(shown)) != me:
    flask.abort(404)
  bets.set_tip(ref, tip)
  return _again(ref)


@app.route('/bets/dinner/<ref>/treat/', methods=['POST'])
@for_guests
def bet_treat(ref):
  """Somebody at the table takes the whole bill, or didn't mean it (off)."""
  shown, me = _at_table(ref)
  if not shown.table.bill:
    flask.abort(404)
  off = bool(flask.request.form.get('off'))
  bets.set_treat(ref, me, off)
  if not off:
    club_notify.queue_treat(ref, me)
  return _again(ref)


@app.route('/bets/dinner/<ref>/press/', methods=['POST'])
@auth.login_required
def bet_press(ref):
  """What somebody says to the paparazzi of Poures TV: the two about the dinner, and a guest
  about themselves (bets.meets_press). They can change their mind for as long as it's news."""
  _check_form()
  shown, me = _seen(ref)
  said = flask.request.form.get('said')
  if not bets.meets_press(shown, me) or said not in ('yes', 'no'):
    flask.abort(404)
  bets.tell_press(ref, me, said == 'yes')
  return _again(ref)


def order_url(shown):
  return flask.url_for('bet_waiter', ref=bets.ref_of(shown.db))


def order_code(shown):
  """That page as a QR code, inside the page of the bet: the signal at a table may be bad."""
  code = segno.make(util.site_root() + order_url(shown), error='m', micro=False)
  return markupsafe.Markup(code.svg_inline(border=0, omitsize=True, dark='#212529'))


@app.route('/order/<ref>/')
def bet_waiter(ref):
  """Only what to bring, for the waiter who scans it, on a phone with no account. No
  prices, and not a word about the bet, the two or their guests. Always in Greek, and as the
  restaurant's own menu has it, whatever language the bet is read in."""
  shown = bets.by_ref(ref)
  if not shown or not bets.is_going(shown):
    flask.abort(404)
  order, phase = bets.order(shown), bets.phase(shown)
  if phase == bets.PAID:  # there is nothing more to bring: they only correct what each had
    order = order._replace(start=None)
  return hidden(
    flask.render_template(
      'bet_order.html',
      place=order.place,
      people=len(order.people),
      # A table that is booked for later today, or on another day.
      at=slam_store.to_local(shown.at) if phase == bets.SET else None,
      today=slam_store.today(),
      tickets=[
        (when and slam_store.to_local(when).strftime('%H:%M'), dishes)
        for when, dishes in bet_order.tickets(order)
      ],
    )
  )


###############################################################################
# The picture of the dinner
###############################################################################
class DinnerPhoto(Place, name='dinner'):
  """The one of a bet that is over, in the place of the one before. ref is bets.ref_of()."""

  def __init__(self, ref):
    super().__init__(ref)
    self.shown = bets.by_ref(ref)

  def may_add(self):
    return bets.may_add_dinner(self.shown, auth.current_user_db())

  def about(self):
    return [user_db.key.id() for user_db in self.shown.players]

  def add(self, picked):
    full, thumb, size = photo.full_and_thumb(picked.jpeg())
    me_db = auth.current_user_db()
    bets.save_dinner(self.ref, me_db, (full, thumb), size)
    if not self.shown.dinner:
      club_notify.queue_dinner(self.ref, me_db)


@app.route('/bets/dinner/<ref>/<version>-<any(full, thumb):size>.jpg')
def bet_dinner(ref, version, size):
  shown = bets.by_ref(ref)
  if not shown or not shown.dinner or shown.dinner.version != version:
    flask.abort(404)
  image_db = model.BetImage.get_by_id('%s-%s' % (ref, size))
  if not image_db:
    flask.abort(404)
  response = flask.Response(image_db.data, mimetype='image/jpeg')
  response.headers['X-Robots-Tag'] = 'noindex, nofollow'
  response.headers['Cache-Control'] = 'private, max-age=31536000, immutable'
  return response


@app.route('/bets/dinner/<ref>/delete/', methods=['POST'])
@auth.login_required
def bet_dinner_delete(ref):
  _check_form()
  shown = bets.by_ref(ref)
  if not bets.may_add_dinner(shown, auth.current_user_db()):
    flask.abort(404)
  bets.delete_picture(ref)
  return flask.redirect(bet_url(shown))


# The challenges were here before the bets; phones still have links to them.
@app.route('/challenges/')
@app.route('/challenges/<path:rest>')
def challenges_moved(rest=''):
  return flask.redirect(flask.url_for('bets_page'), 301)


###############################################################################
# The share picture
###############################################################################
def _picture(shown):
  if not shown:
    flask.abort(404)
  photos = avatars.many(shown.players)
  food = food_of(shown)
  left = [bet_places.left_text(food.pieces[n], shown.now['left'][n]) for n in (0, 1)]
  response = png(
    og_image.bet_card(
      [
        {
          'name': player_db.nickname,
          'photo': face(photos, player_db),
          'sets': shown.now['sets'][n],
          'left': left[n][0].format(**left[n][1]),
          'pieces': [food.pieces[n].name] * shown.now['pieces'][n],
          'climber': food.climbers[n],
          'spot': shown.now['spots'][n],
          'flag': bet.FLAGS[shown.legends[n]],
        }
        for n, player_db in enumerate(shown.players)
      ],
      house=food.house,
      kicker=food.short,
      christmas=is_christmas(),
      brand=brand(),
    ),
    3600,
  )
  response.headers['X-Robots-Tag'] = 'noindex'
  return response


@app.route('/og/the-bet.png')
def og_bet():
  return _picture(bets.first())


@app.route('/og/bet/<int:bet_id>.png')
def og_bet_of(bet_id):
  return _picture(bets.by_id(bet_id))
