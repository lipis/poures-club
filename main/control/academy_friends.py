"""The friends of the Academy (academy_friends.py): what each of us finds of them on its page and
on an invitation (macro/academy_friends.html), what whoever runs the Academy
does there, and the paper that the two clubs sign, behind a link (academy/agreement.html)."""

import urllib.parse

import flask
from google.appengine.ext import deferred

import academy
import academy_friends
import academy_store
import club_notify
import metrisis
import model
import outings
import push
import slam_store
import util

from i18n import gettext as _
from main import app
from .academy import branch_or_404
from .academy import may_or_404
from .academy import picture_url
from .history import viewer
from .team import TeamTapForm
from .team import tapped_or_400


def member_of(person):
  """The one of us that it is, None for somebody from outside and for whoever has left us."""
  user_db = model.User.get_by_id(person['user']) if person['user'] else None
  return user_db if outings.sees(user_db) else None


def people_of(club, me):
  """Whoever links us with it, without the ones of us who have left."""
  people = [{**person, 'member': member_of(person)} for person in club['people']]
  return [
    {**person, 'is_me': bool(me and person['member']) and person['member'].key == me.key}
    for person in people
    if person['member'] or not person['user']
  ]


@app.template_global('academy_friends')
def shown():
  """What macro/academy_friends.html shows to whoever is looking, None when there is nothing for
  them. people: None for whoever only hears how many they are."""
  if not academy_store.branch():
    return None
  me, found, today = viewer(), academy_friends.read(), slam_store.today()
  writes, sees = academy.runs_garmin(me), outings.sees(me)
  if not (found or writes):
    return None
  return {
    'clubs': [
      {
        **club,
        'count': len(people),
        'people': people if sees else None,
        'since': academy_friends.day_of(club['paper']['theirs'])
        if academy_friends.is_partner(club)
        else None,
        'paper': paper_of(club, today) if writes else None,
      }
      for club, people in ((club, people_of(club, me)) for club in found)
    ],
    'writes': writes,
    'crew': sorted(
      (db.nickname for db in model.User.members() if outings.sees(db)), key=str.casefold
    )
    if writes and found
    else [],
    'longest': {
      'name': academy_friends.NAME,
      'line': academy_friends.LINE,
      'url': academy_friends.LINK,
    },
    'tap': TeamTapForm() if sees else None,
  }


def paper_of(club, today):
  """How far its agreement is, for whoever runs the Academy, None without one."""
  if not academy_friends.opens(club, today):
    return None
  secret, is_signed = club['paper']['secret'], academy_friends.is_partner(club)
  text = _('Έχουμε ένα χαρτί για τα δύο club μας. Το υπογράψαμε ήδη, λείπει η δική σας υπογραφή:')
  link = util.site_root() + flask.url_for('academy_agreement', secret=secret)
  return {
    'url': flask.url_for('academy_agreement', secret=secret),
    'is_signed': is_signed,
    'said_no': club['paper']['no'],
    'chat': 'https://wa.me/?text='
    + urllib.parse.quote('%s\n%s\n\nPoures Academy' % (text, link), safe=''),
  }


app.jinja_env.globals['academy_sports'] = academy_friends.SPORTS


def there(is_done=True, text=''):
  if not is_done:
    flask.flash(_(text), category='warning')
  return flask.redirect(flask.url_for('academy_home', _anchor='friends'))


@app.route('/academy/friends/', methods=['POST'])
@app.route('/academy/friends/<club_id>/', methods=['POST'])
def academy_friend_save(club_id=None):
  may_or_404(academy.runs_garmin)
  tapped_or_400()
  said = flask.request.form
  line = said.get('line')
  if line == _(metrisis.LINE):
    line = metrisis.LINE  # untouched, and still in the language of whoever reads it
  is_done = academy_friends.save(said.get('name'), line, said.get('url'), club_id)
  return there(
    is_done, 'Θέλει ένα όνομα που δεν είναι ήδη εδώ, και αν έχει site, μια σωστή διεύθυνση.'
  )


@app.route('/academy/friends/<club_id>/off/', methods=['POST'])
def academy_friend_off(club_id):
  may_or_404(academy.runs_garmin)
  tapped_or_400()
  academy_friends.drop(club_id)
  return there()


@app.route('/academy/friends/<club_id>/people/', methods=['POST'])
def academy_friend_person(club_id):
  """An @ in front of the name is one of us, as the field proposes them."""
  may_or_404(academy.runs_garmin)
  tapped_or_400()
  name, does = flask.request.form.get('name', '').strip(), flask.request.form.get('does')
  user_db = None
  if name.startswith('@'):
    nickname = name[1:].strip().casefold()
    crew = (db for db in model.User.members() if outings.sees(db))
    user_db = next((db for db in crew if db.nickname.casefold() == nickname), None)
    if not user_db:
      return there(False, 'Με @ μπροστά γράφεις μόνο κάποιον από εμάς.')
  is_done = academy_friends.add_person(club_id, name, does, user_db)
  return there(is_done, 'Γράψε ποιος είναι.')


@app.route('/academy/friends/<club_id>/people/<person_id>/off/', methods=['POST'])
def academy_friend_person_off(club_id, person_id):
  """By whoever runs it, or by the one that it is about."""
  branch_or_404()
  me, person = viewer(), academy_friends.person_of(club_id, person_id)
  is_own = bool(me and person) and person['user'] == me.key.id()
  if not (is_own or academy.runs_garmin(me)):
    flask.abort(404)
  tapped_or_400()
  academy_friends.drop_person(club_id, person_id)
  return there()


###############################################################################
# The agreement
###############################################################################
@app.route('/academy/friends/<club_id>/agreement/', methods=['POST'])
def academy_agreement_offer(club_id):
  """It has the signature of whoever runs the Academy, and goes to the other club by hand."""
  me = may_or_404(academy.runs_garmin)
  tapped_or_400()
  academy_friends.offer(club_id, me, slam_store.today())
  return there()


@app.route('/academy/agreement/<secret>/')
def academy_agreement(secret):
  club = academy_friends.by_secret(secret, slam_store.today()) if academy_store.branch() else None
  paper = club and club['paper']
  day = academy_friends.day_of(paper) if paper else None
  page = flask.render_template(
    'academy/agreement.html',
    html_class='academy-join diploma-page',
    title=_('Σύμφωνο συνεργασίας'),
    description='Poures Academy',
    og_image=picture_url() if club else '',
    branch=academy_store.branch(),
    paper=paper,
    our_day=day,
    their_day=academy_friends.day_of(paper['theirs']) if paper and paper['theirs'] else None,
    until=day + academy_friends.KEPT if day else None,
    is_ours=academy.runs_garmin(viewer()),
    longest=academy_friends.NAME,
    tap=TeamTapForm(),
  )
  return page if club else (page, 404)


@app.route('/academy/agreement/<secret>/<any(sign, no, end):step>/', methods=['POST'])
def academy_agreement_step(secret, step):
  """Whoever has the link is the other club. Whoever runs the Academy can't sign for it, and can
  only end it."""
  branch_or_404()
  tapped_or_400()
  today, is_ours = slam_store.today(), academy.runs_garmin(viewer())
  club = academy_friends.by_secret(secret, today) or flask.abort(404)
  if step == 'end':
    if not (is_ours or academy_friends.is_partner(club)):
      flask.abort(404)
    is_done = academy_friends.end(secret)
  elif is_ours:
    flask.abort(404)
  elif step == 'sign':
    is_done = academy_friends.sign(secret, flask.request.form.get('name'), today)
  else:
    is_done = academy_friends.say_no(secret, today) and not club['paper']['no']
  if is_done and not is_ours and club['paper']['by']:
    deferred.defer(tell, club['paper']['by'], step, club['name'])
  if step == 'end':
    return there() if is_ours else flask.redirect(flask.url_for('academy_home'))
  return flask.redirect(flask.url_for('academy_agreement', secret=secret))


academy_agreement_step.takes_outsiders = True  # see auth.outsiders_only_watch()

TELLS = {
  'sign': 'Υπέγραψαν. Από σήμερα είμαστε συνεργάτες.',
  'no': 'Όχι αυτή τη φορά. Μένουμε φίλοι.',
  'end': 'Σταμάτησαν τη συνεργασία. Μένουμε φίλοι.',
}


def tell(user_id, step, name):
  """What the other club did, to whoever signed for the Academy, while they still run it."""
  club_notify.ensure_config()
  user_db = model.User.get_by_id(user_id)
  if not academy.runs_garmin(user_db):
    return
  with push.in_lang(user_db):
    url = flask.url_for('academy_home', _anchor='friends')
    push.send(user_db, name, _(TELLS[step]), url)
