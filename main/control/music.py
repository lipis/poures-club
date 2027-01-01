"""Who runs the music of Poures TV, what comes with the title, and how anything of it is changed.
Their room is in backstage.py, and what they do in it there and in tracks.py and flyers.py.

Everybody else hears that there is no such room, the admins too: what they need to know of it is
on the channel."""

from datetime import datetime
import functools

import flask
from google.appengine.ext import ndb

import branches
import model
import secret_pages

from .band import saved as band_file
from .gigs import KEY
from .history import viewer
from .secret_page import TapForm
from .secret_page import is_open

from main import app


class Music(branches.Branch, key='music'):
  """It goes with the page of the band: whoever that one is about has it, and it is there only
  for those who see the page while it is private."""

  name = 'Η μουσική της Poures TV'
  icon = 'sliders'
  title = 'Μουσικός διευθυντής'
  room = 'backstage'
  nobody = 'Nobody with an account yet, so it is yours to run.'
  first = 'It goes with the page of the band. Pick whose that is in Hidden pages.'
  fixed = True
  can = (
    'Ανεβάζεις τραγούδια σου, και λες εσύ ποια ακούγονται.',
    'Βάζεις συναυλίες στην Poures TV, αληθινές και από άλλα σύμπαντα, και γράφεις όσες έγιναν.',
    'Γράφεις τις διαφημίσεις της μπάντας, και ανάβεις όσες είναι έτοιμες.',
    'Ανοίγεις και κλείνεις το show του ημιχρόνου, και διαλέγεις το τραγούδι.',
    'Δίνεις τραγούδια σου ολόκληρα στο Poures MTV, και τα παίρνεις πίσω όποτε θέλεις.',
    'Γράφεις στον πίνακα ό,τι σκεφτείς.',
    'Βγάζεις ό,τι παίζει στο κανάλι και στο Instagram της μπάντας, με έτοιμο Story.',
  )
  cannot = (
    'Κάθε αγώνας είναι των παιχτών του.',
    'Τα κουμπιά του admin τα έχουν οι admin. Κανένας rock star δεν τα ζήτησε ποτέ.',
  )
  asks = (
    'Ανεβάζουμε μόνο μουσική που είναι δική μας.',
    'Μέρα βάζουμε μόνο σε συναυλία που έγινε ή θα γίνει. Κάποιος θα έρθει, και θα τη φοράει στην πλάτη.',
    'Για τους άλλους γράφουμε μόνο ό,τι θα τους λέγαμε και μπροστά τους.',
  )
  small = 'Τα ψιλά γράμματα παίζονται και ανάποδα.'
  why = 'Μια τηλεόραση θέλει μπάντα.'
  under = 'tv'
  steps = (
    branches.Step(
      'song',
      'Πες ναι σε ένα τραγούδι',
      'Τίποτα δεν ακούγεται στο κανάλι πριν το ανάψεις εσύ.',
      tap=branches.Tap('Στον αέρα', 'Στην Poures TV', (('Μπλουζ της κατσαρόλας', 'Οι Τηγανητές'),)),
      at='#tracks',
    ),
    branches.Step(
      'gig',
      'Βάλε μια συναυλία στην Poures TV',
      'Αληθινή ή από άλλο σύμπαν. Παίζει μόνη της, ανάμεσα στους αγώνες.',
      tap=branches.Tap('Στον αέρα', 'Στην Poures TV', (('Οι Τηγανητές', 'Απόψε, στην κουζίνα.'),)),
      at='#gigs',
    ),
  )

  def url(self):
    """Without the file of the band there is nothing to run."""
    return super().url() if band_file() else ''

  def has(self, user_db):
    return secret_pages.is_about(KEY, user_db)

  def query(self):
    return [user_db] if (user_db := director()) else []

  def is_run_by(self, user_db):
    return secret_pages.has_switch(KEY, user_db)

  def shows_to(self, admin_db):
    return secret_pages.always_sees(KEY, admin_db)

  def is_heard_by(self, user_db):
    return is_open(KEY) and bool(band_file())


@app.template_global('backstage_door')
def door():
  """Whether whoever is looking has a way into the room."""
  me = viewer()
  return bool(me and branches.runs(me, 'music') and band_file())


@app.template_global()
def directs(user_db):
  """Whether somebody is the one whose room it is, and not only has the keys."""
  return secret_pages.is_about(KEY, user_db) and bool(band_file())


@app.template_global()
def shows_director():
  """Whether whoever is looking may know who the music director is: everybody while the page of
  the band is public."""
  return is_open(KEY) or door()


def director_only(view):
  @functools.wraps(view)
  def wrapper(*args, **kwargs):
    if not door():
      flask.abort(404)
    if flask.request.method == 'POST' and not TapForm().validate_on_submit():
      flask.abort(400)
    return view(*args, **kwargs)

  return wrapper


def director():
  """The member whose room it is, or None when they have no account."""
  return secret_pages.person_of(KEY)


def is_director():
  """Whether whoever is looking is the one whose room it is. Some things only they can say."""
  return secret_pages.is_about(KEY, viewer())


@ndb.transactional()
def change(fn):
  """Whatever fn() does to what the band has on the channel, also when two do it at once."""
  room_db = model.Backstage.get_by_id(KEY) or model.Backstage(id=KEY)
  fn(room_db)
  room_db.put()


def back():
  """To the top, where the TV has what they have just done."""
  return flask.redirect(flask.url_for('backstage'))


def stamp():
  return datetime.utcnow().isoformat()
