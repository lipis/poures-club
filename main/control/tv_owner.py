"""The control room of Poures TV, at /tv/control/, for whoever runs it (Tv, below) and the admins:
"what goes in, what goes out, ads, moods" (Lipis, 2026-12-30).

On top are the channels, with what is on each of them now. Under the one that they pick is a wall
of small screens: every show that it has at some hour of the day. Then comes how the first channel
is dressed, and a screen for each of the ads. The switch under a screen takes it off the air, and
a tap on it opens it big, to see it before they decide. A show has one more button there: it goes
on now, and everybody sees it together.

Whatever they change is on the desk (tv_desk.py), and one tap takes all of it back to how the
channels run by themselves. So they run also when nobody comes in here.

A switch answers in place, and the rest of the page goes on (site/tv-control.ts). A match that is
played comes before all this, and what is only for some of us isn't on the desk at all."""

import functools

import flask

import branches
from i18n import gettext as _
import model
import slam_store
import tv_desk
import tv_guide
import util

from . import tv_programme
from .history import viewer
from .secret_page import TapForm
from .tv_desk import ads
from .tv_desk import channels
from .tv_desk import moods
from .tv_desk import preview
from .tv_shows import event_on
from .tv_shows import SHOWS

from main import app

BEFORE = 'tv-before'  # what was on the desk before it was emptied, for whoever didn't mean it


class Tv(branches.Branch, key='tv'):
  """Whoever has Poures TV. New York is on its desk too, so it takes one of us."""

  name = 'Poures TV'
  icon = '/p/img/tv/logo.svg'
  room = 'tv_control'
  nobody = 'Nobody. It runs by itself, and the admins can change it.'
  can = (
    'Λες ποιες εκπομπές και ποιες διαφημίσεις παίζουν, σε κάθε κανάλι.',
    'Βάζεις μια εκπομπή στον αέρα τώρα, και τη βλέπουν όλοι μαζί.',
    'Διαλέγεις για ποιο κύπελλο είναι ντυμένο το πρώτο κανάλι.',
  )
  cannot = (
    'Όταν παίζεται αγώνας, το πρώτο κανάλι είναι δικό του.',
    'Το τι λέει μια εκπομπή βγαίνει από όσα έγιναν. Δεν το γράφει κανείς.',
    'Ό,τι είναι μόνο για εμάς δεν βγαίνει παραέξω, όποιος κι αν έχει το κανάλι.',
  )
  asks = (
    'Δεν χρειάζεται να κάνεις τίποτα. Ό,τι δεν πειράζεις παίζει μόνο του.',
    'Πριν βγάλεις κάτι, δες το πρώτα στο μόνιτορ.',
  )

  def may_have(self, user_db):
    return user_db.in_crew


@app.template_global('tv_control_door')
def door():
  """Whether whoever is looking has a way in."""
  return branches.runs(viewer(), 'tv')


def owner_only(view):
  """Anybody else hears that there is no such page. The view gets whoever it is."""

  @functools.wraps(view)
  def wrapper(*args, **kwargs):
    if not door():
      flask.abort(404)
    if flask.request.method == 'POST' and not TapForm().validate_on_submit():
      flask.abort(400)
    return view(viewer(), *args, **kwargs)

  return wrapper


def back():
  return flask.redirect(flask.url_for('tv_control'))


def items(kind):
  """Every show or ad on the desk, by its name."""
  if kind == tv_desk.SPOT:
    return {one.name: one for one in ads()}
  return {one.name: one for _channel, shows in channels() for one in shows}


def item(kind, name):
  return items(kind).get(name) or flask.abort(404)


def is_dressed():
  """Whether there is something on the desk that no switch shows: a mood, or a match that they
  picked. A show that was put on is over by itself."""
  return bool(tv_desk.mood() or tv_desk.replay())


def is_touched():
  """Whether anything on it isn't as it would be by itself."""
  changes = tv_desk.changes()
  return is_dressed() or any(changes.get(kind) for kind in (tv_desk.SHOW, tv_desk.SPOT))


@app.route('/tv/control/')
@owner_only
def tv_control(me_db):
  special, spots = tv_desk.special(), ads()
  return flask.render_template(
    'tv/control.html',
    html_class='tv-page',
    title=_('Κοντρόλ'),
    walls=[
      (tv_guide.number_of(channel), channel, tv_programme.channel_url(channel), shows)
      for channel, shows in channels()
    ],
    ads=spots,
    screens={one.name: preview(one.kind, one.name) for one in spots if one.is_ready},
    moods=moods(),
    # How it would look without them.
    own_look=slam_store.look_of(event_on()) or tv_desk.PLAIN,
    special=special and special | {'title': _(SHOWS[special['show']].title)},
    is_dressed=is_dressed(),
    is_touched=is_touched(),
    form=TapForm(),
  )


@app.route('/tv/control/look/<any(show, spot):kind>/<name>/')
@owner_only
def tv_control_look(me_db, kind, name):
  """One of them on the big screen, with all that can be done with it."""
  return flask.render_template(
    'tv/look.html',
    one=item(kind, name),
    screen=preview(kind, name),
    number_of=tv_guide.number_of,
    form=TapForm(),
  )


@app.route('/tv/control/turn/<any(show, spot):kind>/<name>/', methods=['POST'])
@owner_only
def tv_control_turn(me_db, kind, name):
  """The switch of a show or an ad. It has turned already where they pressed it."""
  item(kind, name)
  tv_desk.turn(kind, name, flask.request.form.get('on') == '1', me_db)
  return '', 204


@app.route('/tv/control/now/<name>/', methods=['POST'])
@owner_only
def tv_control_now(me_db, name):
  """This show, on the air, for everybody who is on its channel."""
  one = item(tv_desk.SHOW, name)
  if one.is_on and one.is_ready:
    tv_desk.put_on(name, me_db)
    text = _('Βγαίνει στον αέρα: {show}', show=one.title)
    util.flash_undo(text, _('Πίσω στο πρόγραμμα'), flask.url_for('tv_control_back'))
  return back()


@app.route('/tv/control/back/', methods=['POST'])
@owner_only
def tv_control_back(me_db):
  tv_desk.back(me_db)
  return back()


@app.route('/tv/control/mood/', methods=['POST'])
@owner_only
def tv_control_mood(me_db):
  mood = flask.request.form.get('mood') or ''
  if mood and mood not in tv_desk.MOODS:
    flask.abort(400)
  tv_desk.set_mood(mood, me_db)
  return back()


@app.route('/tv/control/reset/', methods=['POST'])
@owner_only
def tv_control_reset(me_db):
  """An empty desk. What was on it stays aside, for the undo."""
  before = tv_desk.reset(me_db)
  model.TvDesk(id=BEFORE, changes=before).put()
  text = _('Όλα παίζουν μόνα τους.')
  util.flash_undo(text, _('Αναίρεση'), flask.url_for('tv_control_restore'))
  return back()


@app.route('/tv/control/restore/', methods=['POST'])
@owner_only
def tv_control_restore(me_db):
  before_db = model.TvDesk.get_by_id(BEFORE)
  if before_db:
    tv_desk.restore(before_db.changes, me_db)
    before_db.key.delete()
  return back()

