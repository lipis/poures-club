"""The control room of Poures TV, at /tv/control/, for its director (Tv, below) and the admins:
"what goes in, what goes out, ads, moods" (Lipis, 2026-12-30).

On top are the channels, with what is on each of them now. Under the one that they pick is a wall
of small screens: every show that it has at some hour of the day. Then come how the first channel
is dressed, the old match that it plays again, and a screen for each of the ads. The switch under
a screen takes it off the air, and a tap on it opens it big, to see it before they decide. A show
has one more button there: it goes on now, and everybody sees it together.

Whatever they change is on the desk (tv_desk.py), and one tap takes all of it back to how the
channels run by themselves. So they run also when nobody comes in here.

A switch answers in place, and the rest of the page goes on (site/tv-control.ts). A match that is
played comes before all this, and what is only for some of us isn't on the desk at all."""

from datetime import datetime
from datetime import timedelta
import functools

import flask

import branches
from i18n import gettext as _
import model
from once import asking_once
import slam_store
import tv_desk
import tv_guide
import tv_ratings
import util

from . import tv_programme
from . import tv_spots
from .history import viewer
from .music import directs
from .music import door as has_backstage
from .music import Music
from .music import shows_director
from .secret_page import TapForm
from .tv import on_air
from .tv_desk import ads
from .tv_desk import channels
from .tv_desk import moods
from .tv_desk import preview
from .tv_desk import repeats
from .tv_desk import show_item
from .tv_shows import event_on
from .tv_shows import SHOWS

from main import app

BEFORE = 'tv-before'  # what was on the desk before it was emptied, for whoever didn't mean it
TITLE = 2.6  # seconds, for the card with the name of a show (tv/ready.html)


class Tv(branches.Branch, key='tv'):
  """Whoever has Poures TV. New York is on its desk too, so it takes one of us."""

  name = 'Poures TV'
  icon = '/p/img/tv/logo.svg'
  title = 'Διευθυντής'
  room = 'tv_control'
  nobody = 'Nobody. It runs by itself, and the admins can change it.'
  can = (
    'Λες ποιες εκπομπές και ποιες διαφημίσεις παίζουν, σε κάθε κανάλι.',
    'Βάζεις μια εκπομπή στον αέρα τώρα, και τη βλέπουν όλοι μαζί.',
    'Διαλέγεις για ποιο κύπελλο είναι ντυμένο το πρώτο κανάλι, και ποιον παλιό αγώνα ξαναπαίζει.',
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
  small = 'Αυτό το συμβόλαιο δεν διακόπτεται για διαφημίσεις.'
  why = 'Something is always on.'
  known = True
  steps = (
    branches.Step(
      'off',
      'Βγάλε μια εκπομπή από τον αέρα',
      'Ο διακόπτης είναι κάτω από κάθε οθόνη. Με άλλο ένα πάτημα ξαναμπαίνει.',
      tap=branches.Tap('Βγάλ’ τη', 'Εκτός αέρα', (('Μαγειρεύω πουρέ', 'Πέμπτη φορά σήμερα.'),)),
      at='#tennis',
    ),
    branches.Step(
      'now',
      'Βάλε μια εκπομπή στον αέρα τώρα',
      'Τη βλέπεις πρώτα εσύ, μεγάλη. Μετά αρχίζει για όλους μαζί.',
      tap=branches.Tap(
        'Τώρα', 'Στον αέρα, για όλους', (('Ο καιρός στην κουζίνα', 'Ατμοί, και το βράδυ λάδι.'),)
      ),
      at='#tennis',
    ),
  )

  def may_have(self, user_db):
    return user_db.in_crew


def door():
  """Whether whoever is looking has a way in."""
  return branches.runs(viewer(), 'tv')


@app.template_global()
def tv_tag(user_db):
  """(what they have, what they are called, the page that it opens) of somebody on Poures TV, None
  for whoever has nothing to do with it. Its director is one like the captains, from the day that
  they sign, and so is whoever has the channel with the music. The music between the ads has its
  own rules about who may know (music.py), and whoever has both goes by those."""
  tv, mtv = branches.BRANCHES['tv'], branches.BRANCHES['mtv']
  if tv.has(user_db) and not tv.is_locked(user_db):
    return Tv.name, Tv.title, flask.url_for('tv_control' if door() else 'tv_home')
  if directs(user_db) and not shows_director():
    return None
  if mtv.has(user_db) and not mtv.is_locked(user_db):
    channel = tv_programme.channel_url(tv_guide.BY_KEY[tv_guide.MTV])
    has_key = branches.runs(viewer(), 'mtv')
    return mtv.name, mtv.title, flask.url_for('mtv_studio') if has_key else channel
  if directs(user_db):
    return Tv.name, Music.title, flask.url_for('backstage' if has_backstage() else 'tv_home')
  return None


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


def is_on_desk(kind, name):
  """Whether there is such a show or ad, and somebody may turn it."""
  if kind == tv_desk.SPOT:
    return name in [one.name for one in tv_spots.KINDS]
  return name not in tv_desk.ALWAYS and tv_desk.channel_of(name) is not None


def item(kind, name):
  if not is_on_desk(kind, name):
    flask.abort(404)
  if kind == tv_desk.SPOT:
    return next(one for one in ads() if one.name == name)
  change = tv_desk.changes().get(kind, {}).get(name)
  return show_item(SHOWS[name], change, everybody(), tv_ratings.seen())


def everybody():
  """Whoever may see all that there is on the channels."""
  return tv_programme.viewer_of(True, True)


def put_on_now():
  """The show that somebody has put on, with its title, until it is over or a match begins."""
  special = tv_desk.special()
  if not special or is_taken(special['show']):
    return None
  one = SHOWS[special['show']]
  ready = tv_programme.ready_of(one, everybody())
  lasts = timedelta(seconds=TITLE + sum(scene.seconds for scene in ready.scenes) if ready else 0)
  is_over = datetime.utcnow() > datetime.fromisoformat(special['start']) + lasts
  return None if is_over else special | {'title': _(one.title)}


def is_taken(name):
  """Whether a match is played now on the channel that this show would go on. Of what only some
  of us may know there is no word here."""
  return tv_desk.channel_of(name) == tv_guide.CHANNELS[0] and bool(on_air())


@app.route('/tv/control/')
@owner_only
@asking_once()
def tv_control(me_db):
  walls, spots, matches = channels(), ads(), repeats()
  shows = {one.name: one for _channel, items in walls for one in items}
  return flask.render_template(
    'tv/control.html',
    html_class='tv-page',
    title=_('Κοντρόλ'),
    director=branches.runner('tv'),
    walls=[
      (tv_guide.number_of(channel), channel, tv_programme.channel_url(channel), shows)
      for channel, shows in walls
    ],
    ads=spots,
    screens={one.name: preview(one.kind, one.name) for one in spots if one.is_ready},
    moods=moods(),
    # How it would look without them.
    own_look=slam_store.look_of(event_on()) or tv_desk.PLAIN,
    special=put_on_now(),
    # What is not as it would be by itself. A show that was put on is over by itself.
    out=[one.title for one in [*shows.values(), *spots] if not one.is_on],
    picked=[one.title for items in (moods(), matches) for one in items if one.name and one.is_on],
    matches=matches,
    form=TapForm(),
  )


@app.route('/tv/control/look/<any(show, spot):kind>/<name>/')
@owner_only
@asking_once()
def tv_control_look(me_db, kind, name):
  """One of them on the big screen, with all that can be done with it."""
  one = item(kind, name)
  return flask.render_template(
    'tv/look.html',
    one=one,
    screen=preview(kind, name),
    is_taken=kind == tv_desk.SHOW and is_taken(name),
    number_of=tv_guide.number_of,
    form=TapForm(),
  )


@app.route('/tv/control/turn/<any(show, spot):kind>/<name>/', methods=['POST'])
@owner_only
def tv_control_turn(me_db, kind, name):
  """The switch of a show or an ad. It has turned already where they pressed it."""
  if not is_on_desk(kind, name):
    flask.abort(404)
  tv_desk.turn(kind, name, flask.request.form.get('on') == '1', me_db)
  return '', 204


@app.route('/tv/control/now/<name>/', methods=['POST'])
@owner_only
def tv_control_now(me_db, name):
  """This show, on the air, for everybody who is on its channel."""
  one = item(tv_desk.SHOW, name)
  if is_taken(name):
    flask.flash(_('Τώρα παίζεται αγώνας, και το κανάλι είναι δικό του.'), category='warning')
  elif one.is_on and one.is_ready:
    tv_desk.put_on(name, me_db)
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


@app.route('/tv/control/again/', methods=['POST'])
@owner_only
def tv_control_again(me_db):
  """The old match that the first channel plays, every day until they pick another one."""
  ref = flask.request.form.get('match') or ''
  if ref not in [one.name for one in repeats()]:
    flask.abort(404)
  tv_desk.pick_replay(ref, me_db)
  return back()


@app.route('/tv/control/reset/', methods=['POST'])
@owner_only
def tv_control_reset(me_db):
  """An empty desk. What was on it stays aside, for the undo."""
  before = tv_desk.reset(me_db)
  if before:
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
