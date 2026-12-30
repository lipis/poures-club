"""The list of the houses of the families, /family/homes/ (family_homes.py): for the keeper of
the first one, who opens the rest, and for the head of the families, if there is one. For
everybody else it isn't there. The head has rules in it, and a line to whoever listens
(branches.py)."""

from datetime import datetime
import functools

import flask
import flask_wtf
import wtforms

import auth
import branches
import family
import family_homes
import model
import summits
import util

from main import app
from main import once
from .family import HOUSE
from .family import LetterForm
from .family import TapForm
from .family import begin
from .family import family_guest
from .family import family_only
from .family import family_person
from .family import has_key
from .family import invitation_url
from .family import keep
from .family import letter_of
from .family import lives_in
from .family import move_into
from .family import private
from .family import ways

LONGEST = 500  # letters of an idea


def list_keeper():
  """The one looking, as who they are in their own house, when the list is theirs. Or None."""
  if auth.is_logged_in():
    people = family.everywhere_of(auth.current_user_db())
  else:
    people = [family_guest()]
  return next((one for one in people if family_homes.keeps_the_list(one)), None)


def for_the_list(f):
  """Only for those two. The first argument is which of them it is."""

  @functools.wraps(f)
  def decorated_function(*args, **kwargs):
    me = list_keeper()
    if not me:
      flask.abort(404)
    if flask.request.method == 'POST' and not TapForm().validate_on_submit():
      flask.abort(400)
    return f(me, *args, **kwargs)

  return family_only(decorated_function)


class Families(branches.Branch, key='families'):
  """It goes with the house of a member of the club: a tick on it, in this list and nowhere
  else. For all the other admins there is no such branch."""

  name = 'Οι οικογένειες'
  icon = 'houses-fill'
  title = 'Αρχηγός των οικογενειών'
  room = 'family_homes_view'
  nobody = 'Nobody yet, so it is yours to run.'
  first = 'It goes with a house. Tick it on that house, in the list of the families.'
  fixed = True
  quiet = True
  can = (
    'Λες ποιος έχει οικογένεια και ποια είναι η επόμενη.',
    'Ανοίγεις σπίτια και γράφεις την πρόσκλησή τους.',
    'Διαλέγεις πώς φαίνονται τα σπίτια που ανοίγουν, και το δικό σου.',
    'Γράφεις ιδέες, και σβήνεις όσες έγιναν.',
  )
  cannot = (
    'Σε σπίτι άλλου μπαίνεις μόνο αν σου δώσει κλειδί.',
    'Τα email και τα τηλέφωνα των άλλων δεν φαίνονται εδώ.',
    'Σπίτι με κόσμο μέσα δεν κλείνει.',
  )
  asks = (
    'Πριν ανοίξεις ένα σπίτι, ρώτα την οικογένεια αν το θέλει.',
    'Ό,τι δεις σε ένα σπίτι μένει εκεί.',
    'Για τα παιδιά αποφασίζουν οι γονείς τους.',
  )
  steps = (
    branches.Step(
      'open',
      'Άνοιξε ένα σπίτι',
      'Ρώτα πρώτα την οικογένεια αν το θέλει. Μετά γράφεις την πρόσκλησή της.',
      tap=branches.Tap(
        'Άνοιξε το σπίτι',
        'Περιμένει την πρόσκληση',
        (('Οι Πατάτες', 'Τρεις σε ένα συρτάρι, και το θέλουν.'),),
      ),
      at='#next',
    ),
  )

  def has(self, user_db):
    return any(user_db.key == head_db.key for head_db in self.query())

  def query(self):
    return once('family_heads', '', family_homes.head_dbs)

  def shows_to(self, admin_db):
    opener = family_homes.opener()
    return family_homes.opens(opener) and opener.user_db.key == admin_db.key


def house_of(person_id):
  """The keeper with this id, of any house but the first."""
  keeper = family_homes.keeper_of(str(person_id))
  return keeper or flask.abort(404)


def to_list(anchor=''):
  return flask.redirect(flask.url_for('family_homes_view', _anchor=anchor or None))


class OpenForm(flask_wtf.FlaskForm):
  """Whose the next house is: a member of the club, or somebody by name. And how it looks, so
  that their letter comes in the same colours."""

  user_id = wtforms.IntegerField(validators=[wtforms.validators.Optional()])
  nickname = wtforms.StringField(
    'Παρατσούκλι',
    [wtforms.validators.Optional(), wtforms.validators.Length(max=30)],
    filters=[util.strip_filter],
  )
  sex = wtforms.RadioField(choices=[('f', 'Εκείνη'), ('m', 'Εκείνος')])
  look = wtforms.RadioField(choices=list(family_homes.LOOKS_BY_KEY), default='')


###############################################################################
# The list
###############################################################################
def candidates(me, homes):
  """The members of the club who may have a family: not those who have a house, nor those who
  live in one that whoever is looking can go into."""
  housed = {home.keeper.db.user_key for home in homes}
  open_ones = [home.keeper.home for home in homes if family_homes.has_key(me, home.keeper)]
  for home in [me.home, *open_ones]:
    housed.update(person.db.user_key for person in family.everyone(home))
  user_dbs = [db for db in model.User.members() if db.key not in housed]
  return sorted(user_dbs, key=lambda db: (db.nickname or db.name).lower())


@app.route('/family/homes/')
@for_the_list
def family_homes_view(me):
  homes, board_db = family_homes.homes(), family_homes.board()
  members = candidates(me, homes)
  have = set(board_db.have)
  return private(
    'family_homes.html',
    home='',  # of all of them
    title='Οι οικογένειες',
    og_image=flask.url_for('og_family'),
    me=me,
    opens=family_homes.opens(me),
    homes=homes,
    keys={home.keeper.id for home in homes if family_homes.has_key(me, home.keeper)},
    members=members,
    have=have,
    families=[db for db in members if db.key.id() in have],
    coming=next((db for db in members if db.key.id() == board_db.coming), None),
    looks=family_homes.LOOKS,
    ideas=family_homes.ideas(),
    authors={home.keeper.db.key: home.keeper for home in homes},
    form=OpenForm(formdata=None),
    in_a_row=summits.in_a_row,
    tap=TapForm(),
    longest=LONGEST,
  )


@app.route('/family/homes/who/', methods=['POST'])
@for_the_list
def family_homes_who(me):
  """A tap on a face: this member has a family, or not. Or whose family is next."""
  board_db = family_homes.board()
  user_id = flask.request.form.get('user_id', type=int)
  if not user_id or not model.User.get_by_id(user_id):
    flask.abort(404)
  if flask.request.form.get('is') == 'next':
    board_db.coming = user_id
    board_db.have = sorted({*board_db.have, user_id})
  elif user_id in board_db.have:
    board_db.have = [one for one in board_db.have if one != user_id]
    if board_db.coming == user_id:
      board_db.coming = None
  else:
    board_db.have = sorted([*board_db.have, user_id])
  board_db.put()
  return to_list('next' if board_db.coming == user_id else 'who')


@app.route('/family/homes/open/', methods=['POST'])
@for_the_list
def family_homes_open(me):
  """A new house, and on to the letter for whoever gets it."""
  form = OpenForm()
  if not form.validate_on_submit():
    return to_list('next')
  user_db = model.User.get_by_id(form.user_id.data) if form.user_id.data else None
  if user_db and user_db not in candidates(me, family_homes.homes()):
    flask.abort(404)
  if not user_db and not family.username_of(form.nickname.data or ''):
    return to_list('next')
  begin()
  keeper_db = family_homes.open_home(me, form.sex.data, user_db, form.nickname.data, form.look.data)
  board_db = family_homes.board()
  if user_db and user_db.key.id() == board_db.coming:
    board_db.coming = None
    board_db.put()
  return flask.redirect(flask.url_for('family_homes_letter', person_id=keeper_db.key.id()))


@app.route('/family/homes/<int:person_id>/letter/', methods=['GET', 'POST'])
@for_the_list
def family_homes_letter(me, person_id):
  """The invitation to a new house, on the same desk as all the others."""
  keeper = house_of(person_id)
  if flask.request.method == 'POST':
    form = LetterForm()
    if not form.validate_on_submit():
      flask.abort(400)
    values = {'line': form.line.data, 'sender': family_homes.sender_id(me)}
    if form.sent.data:
      values['sent'] = datetime.utcnow()
    keep(keeper.db, **values)
    return '', 204
  if not family.is_new(keeper.db):
    return to_list()
  # A name is all that the head has of a member of the club.
  if not family_homes.opens(me):
    keeper.email = keeper.chat_url = ''
  return private(
    'family_letter.html',
    'letter-page',
    home=keeper.home,
    title='Πρόσκληση',
    letters=[],
    small=set(),
    next_one=None,
    receivers=[keeper],
    ways=ways(keeper, me, [keeper]),
    invitation_url=invitation_url(keeper),
    form=LetterForm(obj=keeper.db),
    me=me,
    **letter_of(keeper, [keeper], me),
  )


@app.route('/family/homes/<int:person_id>/close/', methods=['POST'])
@for_the_list
def family_homes_close(me, person_id):
  """Only while it waits for its keeper with nobody else in it."""
  keeper = house_of(person_id)
  if not family.is_new(keeper.db) or len(family.everyone(keeper.home)) > 1:
    flask.abort(400)
  keep(keeper.db, gone=True)
  return to_list()


@app.route('/family/homes/<int:person_id>/look/', methods=['POST'])
@for_the_list
def family_homes_look(me, person_id):
  """How a house looks, for any of them but the first."""
  person, look = house_of(person_id), flask.request.form.get('look')
  if look not in family_homes.LOOKS_BY_KEY:
    flask.abort(400)
  keep(person.db, look=look)
  return to_list('house-%d' % person_id)


@app.route('/family/homes/<int:person_id>/head/', methods=['POST'])
@for_the_list
def family_homes_head(me, person_id):
  """The head of the families, or not any more. Only for whoever opens the houses."""
  if not family_homes.opens(me):
    flask.abort(404)
  keeper = house_of(person_id)
  keep(keeper.db, heads=not keeper.db.heads)
  return to_list('house-%d' % person_id)


###############################################################################
# In and out
###############################################################################
@app.route('/family/homes/enter/', methods=['POST'])
def family_homes_enter():
  """Into another house: of a family they are in, the first time as well, or with a key."""
  if not TapForm().validate_on_submit():
    flask.abort(400)
  home = flask.request.form.get('home', '')
  mine = lives_in(home)
  if mine:
    move_into(mine)
  elif has_key(family_homes.keeper_of(home)):
    flask.session[HOUSE] = home
  else:
    flask.abort(404)
  return flask.redirect(flask.url_for('family'))


@app.route('/family/homes/key/', methods=['POST'])
@family_only
def family_homes_key():
  """The keeper of a house gives the head of the families a key to it, or takes it back."""
  me = family_person()
  if not me.is_keeper or me.guest:
    flask.abort(404)
  if not TapForm().validate_on_submit():
    flask.abort(400)
  keep(me.db, lets_in=not me.db.lets_in)
  return flask.redirect(flask.url_for('family'))


###############################################################################
# The ideas
###############################################################################
@app.route('/family/homes/ideas/', methods=['POST'])
@for_the_list
def family_homes_idea(me):
  text = (flask.request.form.get('text') or '').strip()[:LONGEST]
  if text:
    model.FamilyIdea(text=text, by=me.db.key).put()
  return to_list('ideas')


@app.route('/family/homes/ideas/<int:idea_id>/', methods=['POST'])
@for_the_list
def family_homes_idea_done(me, idea_id):
  """A tick on it, or taken off the board."""
  idea_db = model.FamilyIdea.get_by_id(idea_id) or flask.abort(404)
  if flask.request.form.get('is') == 'gone':
    idea_db.key.delete()
  else:
    idea_db.done = not idea_db.done
    idea_db.put()
  return to_list('ideas')
