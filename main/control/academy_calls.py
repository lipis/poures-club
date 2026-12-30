"""The calls to run or to ride (academy_calls.py): the card on the bench of the Academy where they
are made, and the page behind the link of each one.

Whoever has the Academy sees the ones that they sent, and nobody else does, the admins neither.

The page is for whoever has the link, and it says no more than who calls them and what for. Their
yes is a tap there. Google asks who they are only after it, and they come back to it as one of us
(auth.py)."""

from datetime import datetime
import urllib.parse

import flask

import academy
import academy_calls
import academy_store
import auth
import config
import google_contacts
import model
import slam_store
import util

from i18n import gettext as _

from main import app
from .academy import may_or_404
from .academy import picture_url
from .academy_now import SPORTS
from .contact_pick import Picker
from .contact_pick import Row
from .team import TeamTapForm
from .team import tapped_or_400
from .watch import linked

# What the page asks them, for each thing that it can be about.
ASKS = {
  ('marathon',): '{name}, πάμε για τρέξιμο;',
  ('cycling',): '{name}, πάμε με τα ποδήλατα;',
  academy.CLUBS: '{name}, πάμε έξω;',
}


def manager_or_404():
  me = may_or_404(academy.runs_garmin)
  return me if academy.manages(me) else flask.abort(404)


class AthletePicker(Picker, name='athlete'):
  """Whoever runs and rides with us is there too, and can't be picked."""

  def __init__(self):
    self.members = google_contacts.Members(model.User.members())

  @staticmethod
  def may_pick():
    me = auth.current_user_db()
    return bool(me and academy.manages(me))

  def row(self, contact):
    user_db = self.members.called(contact)
    if user_db and set(academy.CLUBS) <= set(user_db.club_tags_keys()):
      return Row({}, '@' + user_db.username)
    # The message calls them by the first word of it.
    starts = contact.name.startswith(contact.first_name)
    name = contact.nickname or (contact.name if starts else contact.first_name)
    return Row({'name': name[: academy_calls.LONGEST], 'phone': contact.phone})


###############################################################################
# On the bench
###############################################################################
def link_of(call_db):
  return util.site_root() + academy_calls.address(call_db.key.id())


def chat(call_db):
  """Opens the chat with them, or WhatsApp to pick it, with the message written in it."""
  url = util.whatsapp_url(call_db.phone) or 'https://wa.me/'
  text = '%s\n\n%s\n%s' % (academy_calls.words(call_db), _(academy_calls.WAY_IN), link_of(call_db))
  return '%s?text=%s' % (url, urllib.parse.quote(text, safe=''))


def card_of(me):
  """What macro/academy_calls.html shows. is_new: the one that was just written."""
  new = flask.request.args.get('call')
  return {
    'tap': TeamTapForm(),
    'sports': SPORTS.items(),
    'longest': academy_calls.LONGEST,
    'way_in': _(academy_calls.WAY_IN),
    'sent': [
      {
        'secret': call_db.key.id(),
        'name': call_db.name,
        'what': ', '.join(_(SPORTS[club]) for club in call_db.clubs),
        'day': slam_store.local_date(call_db.at),
        'said_no': call_db.state == academy_calls.NO,
        'is_new': call_db.key.id() == new,
        'words': academy_calls.words(call_db),
        'link': link_of(call_db),
        'chat': chat(call_db),
      }
      for call_db in academy_calls.of(me, datetime.utcnow())
    ],
  }


def to_card(**args):
  return flask.redirect(flask.url_for('academy_bench', _anchor='call', **args))


@app.route('/academy/bench/call/', methods=['POST'])
def academy_call():
  me = manager_or_404()
  tapped_or_400()
  said = flask.request.form
  call_db = academy_calls.call(
    me, said.get('name'), said.get('phone'), said.getlist('clubs'), datetime.utcnow()
  )
  if not call_db:
    flask.flash(_('Γράψε ποιον καλείς, και διάλεξε τρέξιμο ή ποδήλατο.'), category='warning')
    return to_card()
  return to_card(call=call_db.key.id())


def sent_or_404(secret):
  """One that whoever is signed in has sent, also after they took it back."""
  me = manager_or_404()
  tapped_or_400()
  call_db = model.AcademyCall.get_by_id(secret)
  return call_db if call_db and call_db.by_key == me.key else flask.abort(404)


@app.route('/academy/bench/call/<secret>/off/', methods=['POST'])
def academy_call_off(secret):
  call_db = sent_or_404(secret)
  if academy_calls.take_back(call_db):
    text = _('{name}: ο σύνδεσμος δεν ανοίγει πια.', name=call_db.name)
    util.flash_undo(text, _('Αναίρεση'), flask.url_for('academy_call_undo', secret=secret))
  return to_card()


@app.route('/academy/bench/call/<secret>/undo/', methods=['POST'])
def academy_call_undo(secret):
  academy_calls.bring_back(sent_or_404(secret))
  return to_card()


###############################################################################
# Behind the link
###############################################################################
def join_page(title, call_db, **values):
  """call_db: None when there is nothing to say yes to."""
  by_db = call_db and call_db.by_key.get()
  return flask.render_template(
    'academy/join.html',
    html_class='academy-join',
    title=title,
    og_image=picture_url() if by_db else '',
    branch=academy_store.branch(),
    call=call_db,
    by=by_db,
    # Under the title of the link in a chat.
    description=_('{name} σε περιμένει.', name=by_db.nickname or by_db.name) if by_db else '',
    **values,
  )


def welcome_page(call_db, me):
  """For whoever got in with it. Without a watch they are an egg among the animals
  (animals.py)."""
  return join_page(
    _('{name}, είσαι μέσα.', name=academy_calls.called(me.nickname or me.name)),
    call_db,
    is_inside=True,
    has_watch=bool(linked([me])[0]),
    club_url=flask.url_for('club_%s' % call_db.clubs[0], _anchor='join'),
  )


@app.route('/academy/join/<secret>/')
def academy_join(secret):
  me = auth.current_user_db() if auth.is_logged_in() else None
  call_db = model.AcademyCall.get_by_id(secret)
  if call_db and me and call_db.who_key == me.key:
    return welcome_page(call_db, me)
  if not call_db or not academy_calls.is_good(call_db, datetime.utcnow()):
    return join_page('Poures Academy', None), 404
  return join_page(
    _(ASKS[tuple(call_db.clubs)], name=academy_calls.called(call_db.name)),
    call_db,
    me=me,
    is_mine=bool(me) and me.key == call_db.by_key,
    is_in=bool(me) and academy_calls.is_in(call_db, me),
    # Somebody of a team, from outside: their account gets into no club.
    is_outside=bool(auth.current_outsider_db()),
    said_no=call_db.state == academy_calls.NO,
    until=slam_store.local_date(call_db.at + academy_calls.KEPT),
    club_url=flask.url_for('club_%s' % call_db.clubs[0]),
    tap=TeamTapForm(),
  )


@app.route('/academy/join/<secret>/', methods=['POST'])
def academy_join_answer(secret):
  tapped_or_400()
  here, say = academy_calls.address(secret), flask.request.form.get('say')
  call_db = academy_calls.by_secret(secret, datetime.utcnow())
  if call_db and say == 'no':
    academy_calls.say_no(call_db)
  elif call_db and say == 'yes':
    if not auth.is_logged_in():
      flask.session[auth.CALLED] = secret
      signin = 'signin_google' if config.CONFIG_DB.has_google else 'signin_gae'
      return flask.redirect(flask.url_for(signin, next=here, remember='true'))
    academy_calls.say_yes(call_db, auth.current_user_db(), datetime.utcnow())
  return flask.redirect(here)
