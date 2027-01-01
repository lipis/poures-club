"""The pages of the diploma of the Academy (diplomas.py).

1. /academy/diploma/<username>/ is the paper of somebody: the contract with the Academy for as
   long as a signature is missing, and the diploma from then on. They sign there, and so does
   whoever owns the Academy, always on the paper itself and never from a list, and goes on to
   the next one. What isn't signed yet is for the two of them and for the admins. A diploma is
   for whoever may hear of the one who has it.
2. Most of the time it is known what somebody does. A member who isn't in a box picks it on the
   paper.
3. Everybody of the staff is on the page of the Academy, with a diploma or without
   (academy_people). /academy/staff/ is what the owner runs it from, next to the runners and the
   riders (control/academy.py): who waits for their signature, whom to hire, and the same people
   again. The admins see the same, and have no pen.
4. "Not this time" is only for whoever isn't in a box, and it has an undo. So has taking a
   diploma back. Neither of the two takes anybody out of a box."""

import collections
from datetime import datetime

import flask

import academy
import academy_store
import auth
import diplomas
import i18n
import model
import og_cards
import teams
import util

from i18n import gettext as _
from i18n import plural

from main import app
from .academy import desks
from .academy import may_or_404
from .academy import picture_url
from .og import brand
from .og import drawn
from .og import jpg
from .team import ACADEMY
from .team import can_join
from .team import choices
from .team import has_paper
from .team import hears_of
from .team import hears_of_person
from .team import is_me
from .team import pinned
from .team import tapped_or_400
from .team import TYPED
from .team import typed_work

app.jinja_env.globals.update(
  can_join_staff=can_join,
  diploma_url=diplomas.address,
  diploma_words=(diplomas.CERTIFIES, diplomas.SAYS),
  diploma_terms=diplomas.TERMS,
)


###############################################################################
# The paper
###############################################################################
def could_have(user_db):
  """Whether somebody has a paper or could have one."""
  is_there = bool(user_db) and user_db.active and diplomas.needed()
  return is_there and (user_db.outsider or teams.can_hire(user_db))


def whose(username):
  user_db = model.User.get_by('username', username)
  return user_db if could_have(user_db) else None


# How far somebody is with their own. state: as in diplomas.py. is_asked: the Academy waits for
# their signature, because they are in a box or in the list. again: when they can ask again.
Mine = collections.namedtuple('Mine', 'state paper url is_asked again')


@app.template_global('own_diploma')
def own_diploma():
  """The Mine of whoever is signed in, None for whoever could have none (macro/diploma.html)."""
  me = auth.account_db()
  if not could_have(me):
    return None
  paper = diplomas.of(me)
  state = diplomas.known(paper, datetime.utcnow())
  again = paper.changed + diplomas.KEPT if state == diplomas.NO else None
  return Mine(state, paper, diplomas.address(me), has_paper(me), again)


def scene_of(worker_db, paper, now):
  """What whoever looks has to do with it, None for nothing at all. 'sign' is for the one it is
  about, and then 'waits', 'no' or 'mine'. 'give' is for the owner of the Academy, or 'first'
  when nobody has signed yet and 'given' from then on, and after that 'refused' or 'theirs'.
  'watch' is for the admins, and 'done' for everybody else."""
  me, known = auth.current_user_db(), diplomas.known(paper, now)
  if is_me(worker_db):
    if diplomas.is_theirs(worker_db, paper, now):
      return 'sign'
    return {diplomas.WAITS: 'waits', diplomas.NO: 'no'}.get(known, 'mine')
  if diplomas.signs(me):
    scenes = {diplomas.WAITS: 'give', diplomas.NO: 'refused', diplomas.DONE: 'theirs'}
    return scenes.get(diplomas.state(paper), 'given' if paper and paper.given else 'first')
  if known == diplomas.DONE:
    return 'done' if hears_of(worker_db) else None
  return 'watch' if me and me.admin else None


def knows_work(worker_db, jobs, paper):
  """Whether anybody has said what they do."""
  return bool(jobs or paper or (worker_db.career and worker_db.career.role))


def had_the_plate(person, paper):
  """Whether they sat in a box before they had the diploma, with the mark on their photo."""
  day = max(paper.signed, paper.given)
  return any(one.since < day for job in person.on for one in job.periods)


def who_wants(worker_db):
  """The players who have said yes to them, and wait for the diploma."""
  found = [contract_db.user_key.get() for contract_db in teams.agreed_by(worker_db)]
  return [user_db for user_db in found if user_db and user_db.active]


@app.route('/academy/diploma/<username>/')
def diploma(username):
  worker_db, now = whose(username), datetime.utcnow()
  paper = diplomas.of(worker_db)
  scene = scene_of(worker_db, paper, now) if worker_db else None
  if not scene:
    if auth.account_db():
      flask.abort(404)
    return flask.redirect(flask.url_for('signin', next=flask.request.url))  # it may be for them
  jobs = teams.of_worker(worker_db)
  person = teams.person_of(worker_db, jobs, paper)
  is_boss = diplomas.signs(auth.current_user_db())
  state = diplomas.state(paper) if is_boss else diplomas.known(paper, now)
  is_done = state == diplomas.DONE
  after = [db for db, _paper in diplomas.waiting() if db.key != worker_db.key] if is_boss else []
  return flask.render_template(
    'academy/diploma.html',
    html_class='diploma-page',
    title=_('Δίπλωμα') if is_done else _('Συμβόλαιο'),
    share_title=_('{name}: με δίπλωμα', name=worker_db.name) if is_done else None,
    description=_('Το δίπλωμα της Poures Academy. Χωρίς αυτό δεν μπαίνει κανείς σε box.'),
    og_image=diploma_picture(worker_db, paper) if is_done else picture_url(),
    scene=scene,
    user_db=worker_db,
    person=person,
    paper=paper,
    is_done=is_done,
    had_the_plate=is_done and had_the_plate(person, paper),
    # The days of the two signatures.
    their_day=paper.signed if paper and state != diplomas.OPEN else None,
    boss_day=paper.given if paper and state in (diplomas.OPEN, diplomas.DONE) else None,
    boss=(paper and paper.by_key and paper.by_key.get()) or diplomas.owner(),
    is_boss=is_boss,
    place=academy_store.branch().place,
    picks=not knows_work(worker_db, jobs, paper),
    wanted=who_wants(worker_db),
    again=paper.changed + diplomas.KEPT if scene == 'no' else None,
    following=after[0] if after else None,
    link=util.site_root() + diplomas.address(worker_db),
    **choices(),
  )


@app.route('/academy/diploma/<username>/<any(sign, no, again):step>/', methods=['POST'])
def diploma_step(username, step):
  """Somebody signs, for themselves or for the Academy. Or its owner says no, to whoever waits
  or to whoever has one, and on second thoughts takes that back."""
  tapped_or_400()
  me, worker_db, now = auth.account_db(), whose(username), datetime.utcnow()
  if not worker_db:
    flask.abort(404)
  here = flask.redirect(diplomas.address(worker_db))
  if not me:
    return here  # which asks them to sign in
  if step == 'sign' and is_me(worker_db):
    sign_own(worker_db, now)
    return here
  if is_me(worker_db) or not diplomas.signs(me):
    flask.abort(404)
  if step == 'sign':
    teams.give_diploma(worker_db, me, now)
    return here
  had_it = diplomas.state(diplomas.of(worker_db)) == diplomas.DONE
  if step == 'again':
    teams.take_diploma_no_back(worker_db, now)
  elif teams.refuse_diploma(worker_db, now):
    name = worker_db.nickname
    text = _('Είπες όχι: {name}', name=name)
    if had_it:
      text = _('Το δίπλωμα γύρισε πίσω: {name}', name=name)
    undo_url = flask.url_for('diploma_step', username=username, step='again')
    util.flash_undo(text, _('Αναίρεση'), undo_url)
  return flask.redirect(flask.url_for('academy_staff'))


diploma_step.takes_outsiders = True  # see auth.outsiders_only_watch()


def sign_own(me, now):
  """What the owner of the Academy sent them, with one signature on it already, is the same
  paper."""
  paper, jobs = diplomas.of(me), teams.of_worker(me)
  if not diplomas.is_theirs(me, paper, now):
    return
  work = () if knows_work(me, jobs, paper) else typed_work()
  for job in teams.waiting_for(me.email, me):
    if not job.user and not job.db.for_academy:  # that one they read by itself
      teams.say_yes(job.ref, me, now)
  teams.sign_paper(me, now, *work)


###############################################################################
# What a chat shows of it
###############################################################################
def diploma_picture(worker_db, paper):
  version = '%d-%s-%s' % (paper.number, worker_db.photo or 0, worker_db.country)
  return flask.url_for('og_diploma', username=worker_db.username, v=version, l=i18n.get_lang())


@app.route('/og/diploma/<username>.jpg')
def og_diploma(username):
  """In the language that the page of it had (?l=)."""
  worker_db = whose(username)
  paper = diplomas.of(worker_db)
  if diplomas.known(paper, datetime.utcnow()) != diplomas.DONE or not hears_of(worker_db):
    flask.abort(404)
  lang = flask.request.args.get('l')
  if lang in i18n.LANGUAGES:
    flask.g.lang = lang
  boss_db = paper.by_key.get() if paper.by_key else None
  role = teams.role_of(paper.role)
  card = drawn(
    og_cards.diploma_card,
    _('Δίπλωμα'),
    _(diplomas.CERTIFIES),
    _(diplomas.SAYS),
    worker_db.name,
    '%s · %s' % (_(role.name), _(teams.SPORTS[paper.sport])),
    _('Νο {n}', n=paper.number),
    pinned(worker_db)[0],
    boss_db.nickname if boss_db else 'Poures Academy',
    'Poures Academy',
    brand(),
  )
  return jpg(card, 3600)


###############################################################################
# The desk
###############################################################################
def by_state(people):
  """{what the paper of somebody is: whoever has one like that}, the staff that has an
  account."""
  found = {state: [] for state in (diplomas.OPEN, diplomas.WAITS, diplomas.NO, diplomas.DONE)}
  for person in people:
    if person.worker:
      found[diplomas.state(person.paper)].append(person)
  return found


@app.template_global('academy_people')
def academy_people():
  """The staff on the page of the Academy, as whoever looks may see it: everybody with a diploma,
  and whoever sits in a box without one. By what they do, and then by how many they do it for."""
  people = [one for one in teams.staff(teams.everything()) if one.worker and not one.is_coming]
  order = {key: number for number, key in enumerate(teams.ROLE)}
  return sorted(
    filter(hears_of_person, people),
    key=lambda one: (order.get(one.role.key, len(order)), -len(one.players), one.name),
  )


@app.route('/academy/staff/')
def academy_staff():
  me = may_or_404(academy.runs_garmin)
  everything = teams.everything()
  people = teams.staff(everything)
  papers = by_state(people)
  waits = sorted(papers[diplomas.WAITS], key=lambda one: (one.paper.signed, one.paper.changed))
  done = sorted(papers[diplomas.DONE], key=lambda one: one.paper.number)
  # Whoever sits in a box stays there with a no as well.
  missing = papers[diplomas.OPEN] + [one for one in papers[diplomas.NO] if not one.is_coming]
  refused = [one for one in papers[diplomas.NO] if one.is_coming]
  wanted = {}
  for job in everything:
    if job.is_agreed and job.user:
      wanted.setdefault(job.worker.key, []).append(job.user)
  is_boss = diplomas.signs(me)
  house, offers = teams.house(everything), teams.house_offers(everything)
  if is_boss:  # for the Academy's own team, whoever they work for and whatever they have signed
    busy = {me.key} | {job.worker.key for job in house + offers if job.worker}
    free = [one.worker for one in people if one.worker and one.worker.key not in busy]
  else:
    busy, free = {one.worker.key for one in waits + done}, []
  typed = flask.session.pop(TYPED, None) or {}
  return flask.render_template(
    'academy/staff.html',
    html_class='academy-page',
    title='Επιτελείο',
    og_image=picture_url(),
    branch=academy_store.branch(),
    desks=desks(me),
    me=me,
    is_boss=is_boss,
    house=house,
    offers=offers,
    counts=[
      (len(house), _('στην ομάδα μας')),
      (len(waits), plural(len(waits), 'περιμένει', 'περιμένουν')),
      (len(done), plural(len(done), 'δίπλωμα', 'διπλώματα')),
      (len(missing), _('χωρίς δίπλωμα')),
    ],
    waits=waits,
    done=done,
    missing=missing,
    refused=refused,
    sent=[one for one in people if one.offer],
    wanted=wanted,
    free=free,
    members=sorted(
      (db for db in teams.crew() if db.key not in busy and db not in free),
      key=lambda db: db.nickname.casefold(),
    ),
    typed=typed if typed.get('ref') == 'staff' else {},
    at=ACADEMY,
    **choices(),
  )
