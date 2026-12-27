"""The bets (bets.py): /bets/ with all of them, a page for each, the form of an offer, and
the picture of the dinner. /the-bet/ is the first one, which is in code (bet.py)."""

import flask
import flask_wtf
from google.appengine.ext import ndb

import auth
import avatars
import bet
import bet_places
import bets
import club_notify
import model
import og_image
import photo
import seasons
import slam_store

from i18n import gettext as _

from main import app
from .club_home import ranking_url
from .google_photos import Place
from .history import viewer
from .og import brand
from .og import face
from .og import png
from .road import hidden

PICTURE = 6  # goes up when the share picture of the bets changes


class BetForm(flask_wtf.FlaskForm):
  """Only for the CSRF token of the forms."""


def show_bets():
  """Whether whoever is looking gets the links to the bets and hears about them."""
  return bets.can_see(auth.current_user_db())


def food_of(shown):
  return bet_places.FOODS[bet_places.PLACES[shown.place].food]


def bet_url(shown, **kwargs):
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


def on_homepage():
  """The first bet, on top of the homepage on bet.HOMEPAGE_DAY, for visitors and for the
  members who play tennis (Lipis, 2026-12-27), or None."""
  if slam_store.today() != bet.HOMEPAGE_DAY or not bets.can_see(viewer()):
    return None
  return bets.first()


app.jinja_env.globals['bet_on_homepage'] = on_homepage
app.jinja_env.globals['bet_christmas'] = is_christmas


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
    groups=[
      (_('Περιμένουν εσένα'), waiting),
      (_('Παίζονται'), of('on')),
      (_('Προτάσεις στο τραπέζι'), of('open', 'agreed')),
      (_('Κότες της εβδομάδας'), of('chicken')),
    ],
    over=over,
    me_db=me_db,
    opponents=bets.opponents(me_db) if plays else [],
    busy=bets.busy(everything, me_db) if plays else {},
    full=plays and bets.offers_of(everything, me_db.key) >= bets.MAX_OFFERS,
    most=bets.MAX_OFFERS,
  )


def _page(shown, **kwargs):
  place = bet_places.PLACES[shown.place]
  score = score_text(shown)
  me_db = auth.current_user_db()
  view, labels = bet_places.window(place)
  return flask.render_template(
    'bet.html',
    html_class='bet-page',
    title='The Bet',
    share_title='The Bet: %s' % score,
    description=_('Ένα στοίχημα, δύο παίχτες και ένα δείπνο.'),
    og_image=picture_url(shown),
    og_image_alt=score,
    shown=shown,
    place=place,
    food=food_of(shown),
    bill=bet_places.bill(place),
    place_url=bet_places.url(place),
    map_view=view,
    map_labels=labels,
    me_db=me_db,
    to_do=bets.to_do(shown, me_db),
    can_delete=may_delete(shown, me_db),
    can_add_dinner=bets.may_add_dinner(shown, me_db),
    **kwargs,
  )


@app.route('/the-bet/')
def bet_page():
  shown = bets.first()
  if not shown:
    flask.abort(404)
  return hidden(_page(shown))


@app.route('/bets/<int:bet_id>/')
def bet_view(bet_id):
  if not show_bets():
    return _tennis_only()
  shown = bets.by_id(bet_id)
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
  problem = bets.problem(me_db, user_db, everything)
  if problem == 'exists':
    return flask.redirect(bet_url(bets.busy(everything, me_db)[user_db.key]))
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
  """An admin, or whoever waits for an answer and takes their own offer back."""
  if not shown.db or not user_db:
    return False
  waits = shown.stage == 'open' and bets.is_in(shown, user_db)
  return bool(user_db.admin or (waits and shown.turn.key != user_db.key))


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
# The picture of the dinner
###############################################################################
class DinnerPhoto(Place, name='dinner'):
  """The one of a bet that is over, in the place of the one before. ref is bets.ref_of()."""

  def __init__(self, ref):
    super().__init__(ref)
    self.shown = bets.by_ref(ref)

  def may_add(self):
    return bets.may_add_dinner(self.shown, auth.current_user_db())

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
  ndb.delete_multi(bets.dinner_keys(ref))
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
