"""The lobby of a special night: its own page for whoever comes for the evening and doesn't
play (lounge.py has the rules), and its list next to the night for whoever runs it.

What opens the page is its address, a secret of that one night (room_screen.key_of()). There
is one for everybody, that whoever runs the night sends on WhatsApp or shows as a QR code, and
one for each guest who is written down already, which knows their name. Neither needs an
account, a phone remembers who it belongs to (flask.session), and a member who comes for the
sofa has their own name and face.

The page says when it is and what there is to drink. Where, and who else comes, it says after
a yes, and the street only to whoever has a link of their own (poker_address.py). It says
nothing of what is played next door, also in its links and in the names of its classes: it
opens for people who aren't in the club (tests/app_test.py).

None of the functions here begins with poker_, or the page would wear the lights of the poker
ones (seasons.py)."""

from collections import namedtuple
from datetime import datetime
from datetime import timedelta
import hashlib
import hmac
import urllib.parse

import flask
import flask_wtf

import auth
import config
from i18n import gettext as _
import lounge
import model
import poker
import poker_address
import poker_store
import poker_tv as acts
import seasons
import slam_store
import util

from . import live
from . import room_screen
from .contact_pick import Picker
from .contact_pick import Row
from .poker import epoch
from .poker import invitation_qr
from .poker import me_db
from .poker import night_url

from main import app

SESSION = 'lounge'  # flask.session[SESSION]: {night id: guest id}

# Somebody on the list as the pages show them. said: lounge.YES, lounge.NO or nothing yet.
One = namedtuple('One', 'id name user_db number said sushi off')


class LoungeForm(flask_wtf.FlaskForm):
  """Only the CSRF token, for as long as the page may stay open on a phone."""

  class Meta:
    csrf_time_limit = 7 * 24 * 60 * 60  # seconds


class LoungePicker(Picker, name='lounge'):
  """A guest is only a name, whoever they are."""

  def row(self, contact):
    return Row({'name': poker.guest_name(contact.nickname or contact.first_name)})


###############################################################################
# Which night
###############################################################################
def key_of(night_db):
  return room_screen.key_of(night_db, b'lounge')


def night_of(key):
  """The night of a lobby, until everybody has woken up from it. While it is a demo only
  whoever runs it has a look."""
  now = datetime.utcnow()
  night_db = poker_store.special_night(now)
  if not night_db or not hmac.compare_digest(key.lower().encode(), key_of(night_db).encode()):
    flask.abort(404)
  if night_db.closed and now >= night_db.closed + acts.AFTER:
    flask.abort(404)
  if night_db.rehearsal and not poker_store.is_host(me_db(), night_db):
    flask.abort(404)
  return night_db


def link_to(night_db, guest=None):
  """As it is sent. A guest who is written down has their own."""
  who = guest['id'] if guest else None
  return util.site_root() + flask.url_for('lounge_page', key=key_of(night_db), guest_id=who)


def whatsapp(night_db, guest=None):
  """Opens WhatsApp with the invitation written in it. Whom it is for is picked there: their
  phone isn't kept here."""
  text = _(
    'Είσαι στη λίστα για το lobby: σαμπάνια, σούσι και καλή παρέα. {when}. Πες μας αν έρχεσαι:',
    when=poker_store.when_text(night_db),
  )
  text = '%s %s' % (text, link_to(night_db, guest))
  return 'https://wa.me/?text=' + urllib.parse.quote(text, safe='')


def people(lounge_db, guests):
  """The guests as One, with the account of whoever has one."""
  ids = [one['user'] for one in guests if one['user']]
  members = {db.key.id(): db for db in map(model.User.get_by_id, ids) if db and db.active}
  return [
    One(
      one['id'],
      one['name'],
      members.get(one['user']),
      lounge.number(lounge_db, one),
      one['said'],
      one['sushi'],
      one['off'],
    )
    for one in guests
  ]


def is_live():
  """A tap or a question of site/lounge.ts, that wants only its part of the page back."""
  return bool(flask.request.headers.get('X-Live'))


###############################################################################
# The page
###############################################################################
def mark_of(night_db, guest_id):
  """What a phone keeps of who it said it was. Not the id: that makes the link of their own,
  which only whoever runs the night can give them, and anybody can read what they keep."""
  told = '%s %s' % (night_db.key.id(), guest_id)
  return hmac.new(config.SECRET_KEY + b'guest', told.encode(), hashlib.sha256).hexdigest()[:20]


def guest_here(night_db, lounge_db, guest_id):
  """Whoever has the page open: the guest of the link, the member who is signed in, or the
  one that this phone said it was."""
  guests, mine = lounge_db.guests, flask.session.get(SESSION) or {}
  guest = lounge.called(guests, guest_id) or lounge.member(guests, me_db())
  kept = mine.get(str(night_db.key.id()))
  if kept and not guest:
    guest = next((one for one in guests if kept == mark_of(night_db, one['id'])), None)
    guest = guest or lounge.called(guests, kept)  # from before there were marks
  return guest if guest and not guest['off'] else None


def is_tonight(night_db):
  """On the last evening of the year, before a start right after it: its date is tomorrow's."""
  starts, now = poker_store.to_local(night_db.starts_at), poker_store.to_local(datetime.utcnow())
  is_new_year = (starts.month, starts.day) == (1, 1) and starts.hour < poker_store.SMALL_HOURS
  return is_new_year and now.date() == starts.date() - timedelta(days=1)


def page_context(night_db, guest_id):
  user_db, lounge_db = me_db(), lounge.of(night_db)
  guest = guest_here(night_db, lounge_db, guest_id)
  plays = poker_store.at_table(user_db, night_db)
  runs_it = poker_store.is_host(user_db, night_db)
  comes = bool(guest) and guest['said'] == lounge.YES
  # Whoever is at the table finds nothing to answer here.
  state = 'plays' if plays and not guest_id else guest['said'] or 'asked' if guest else 'new'
  if night_db.status == 'closed':
    state = 'over'
  sees = comes or plays or runs_it
  # The link for everybody isn't enough for the street (poker_address.py).
  asked = bool(guest) and guest['id'] == guest_id and state in ('asked', lounge.YES)
  return {
    'url': flask.request.path,
    'state': state,
    'me': people(lounge_db, [guest])[0] if guest else None,
    'my_name': user_db.nickname or user_db.name if user_db else None,
    'when': poker_store.when_text(night_db),
    'is_tonight': is_tonight(night_db),
    'place': poker_store.place_name(night_db) if sees else None,
    'address': poker_address.for_guest(night_db, comes) if asked else None,
    'ref': night_db.ref,
    'people': people(lounge_db, lounge.coming(lounge_db)) if sees else [],
    'toasts': lounge_db.toasts,
    'back': night_url(night_db) if plays or runs_it else None,
    'sushi': lounge.SUSHI,
    'form': LoungeForm(),
  }


def tap(night_db, guest_id):
  """What a tap on the page does. The champagne is for everybody."""
  form = flask.request.form
  if not LoungeForm().validate_on_submit() or night_db.status == 'closed':
    flask.abort(400)
  do, user_db = form.get('do'), me_db()
  if do == 'toast':
    lounge.toast(night_db)
    return
  guest = guest_here(night_db, lounge.of(night_db), guest_id)
  if do == 'sushi':
    if guest:
      lounge.keep_sushi(night_db, guest['id'], form.get('piece'))
    return
  if do not in (lounge.YES, lounge.NO):
    flask.abort(400)
  plays = poker_store.at_table(user_db, night_db)
  if plays and not guest_id:
    return
  if plays or (guest_id and poker_store.is_host(user_db, night_db)):
    user_db = None  # they answer for the guest whose link it is
  said_id = lounge.answer(night_db, do, guest['id'] if guest else None, form.get('name'), user_db)
  if said_id and not me_db():  # the code at the door finds them too
    mine = flask.session.get(SESSION) or {}
    flask.session[SESSION] = {**mine, str(night_db.key.id()): mark_of(night_db, said_id)}
    flask.session.permanent = True


@app.route('/lobby/<key>/', methods=['GET', 'POST'])
@app.route('/lobby/<key>/<guest_id>/', methods=['GET', 'POST'])
def lounge_page(key, guest_id=None):
  night_db = night_of(key)
  if flask.request.method == 'POST':
    tap(night_db, guest_id)
    if not is_live():
      return flask.redirect(flask.request.path)
  context = page_context(night_db, guest_id)
  if is_live():
    return room_screen.sealed(
      flask.make_response(flask.render_template('lounge/part.html', **context))
    )
  return room_screen.sealed(
    flask.make_response(
      flask.render_template(
        'lounge/page.html',
        html_class='lounge-page',
        title='Lobby',
        share_title=_('Σε περιμένουμε στο lobby'),
        description=_('Σαμπάνια, σούσι και καλή παρέα. Πάτα για να μπεις.'),
        og_image='/p/img/lounge/lobby.jpg',
        quiet=True,
        midnight=epoch(poker_store.midnight(night_db)),
        year=night_db.key.id(),
        **seasons.shelter(slam_store.today()),
        **context,
      )
    )
  )


lounge_page.takes_outsiders = True  # see auth.outsiders_only_watch()


@app.route('/lobby/<key>/qr.svg')
def lounge_qr(key):
  """The link for everybody, for whoever stands next to you."""
  response = flask.make_response(invitation_qr(link_to(night_of(key))))
  response.headers['Content-Type'] = 'image/svg+xml'
  return room_screen.sealed(response)


###############################################################################
# The list next to the night
###############################################################################
def box(night_db, undo=None):
  """What the page of the night and the invitation of whoever comes show of the lobby, or None:
  all of it for whoever runs the night, and for its players the names."""
  user_db = me_db()
  runs_it = poker_store.is_host(user_db, night_db)
  if not night_db.special or not (runs_it or poker_store.at_table(user_db, night_db)):
    return None
  lounge_db = lounge.of(night_db)
  coming = people(lounge_db, lounge.coming(lounge_db))
  url = flask.url_for('night_lounge', ref=night_db.ref, undo=undo)
  if not runs_it or night_db.status == 'closed':
    return {'coming': coming, 'url': url, 'runs_it': False} if coming else None
  listed = [one for one in lounge_db.guests if not one['off'] or one['id'] == undo]
  key = key_of(night_db)
  return {
    'runs_it': True,
    'url': url,
    'coming': coming,
    # The newest first: it is the one that was just written down.
    'rows': [
      (one, whatsapp(night_db, guest))
      for one, guest in zip(people(lounge_db, listed), listed, strict=True)
    ][::-1],
    'board': [(lounge.SUSHI[piece], count) for piece, count in lounge.board(lounge_db)],
    # Its link opens for nobody else before the night is a real one.
    'sends': not night_db.rehearsal,
    'link': link_to(night_db),
    'whatsapp': whatsapp(night_db),
    'page': flask.url_for('lounge_page', key=key),
    'qr': flask.url_for('lounge_qr', key=key),
    'form': LoungeForm(),
  }


app.jinja_env.globals['lounge_box'] = box


@app.route('/poker/<ref>/lobby/', methods=['GET', 'POST'])
@auth.login_required
def night_lounge(ref):
  """The same list by itself, that the page asks for again every now and then, and what is
  tapped on it."""
  night_db, form = poker_store.by_ref(ref), flask.request.form
  if not night_db or not box(night_db):
    flask.abort(404)
  undo = flask.request.args.get('undo')
  if flask.request.method == 'POST':
    if not poker_store.is_host(me_db(), night_db) or not LoungeForm().validate_on_submit():
      flask.abort(400)
    undo = form.get('off')
    if undo:
      lounge.take_off(night_db, undo)
    elif form.get('back'):
      lounge.take_off(night_db, form['back'], off=False)
    else:
      lounge.write_down(night_db, form.get('name'))
  if not is_live():
    return flask.redirect(night_url(night_db) + '#lobby')
  return live.no_store(
    flask.make_response(flask.render_template('lounge/box.html', lobby=box(night_db, undo)))
  )
