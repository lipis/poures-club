"""Going out together (outings.py): the page with what is coming, the card of each on the other
pages, "I'm in", and the bench of the Academy, where they are called.

Only the crew sees when and where. Everybody else finds a door at the same address, so whoever
gets the link in a chat and isn't signed in comes back to it afterwards."""

from datetime import datetime
import re
import urllib.parse

import flask

import academy
import academy_friends
import academy_store
import auth
import i18n
import metrisis
import model
import outings
import push
import sauna
import slam_store
import util

from i18n import gettext as _

from main import app
from .academy import branch_or_404
from .academy import may_or_404
from .athletes import herd
from .history import viewer
from .og import scene
from .og import scene_url
from .team import TeamTapForm
from .team import tapped_or_400

TIME = '%Y-%m-%dT%H:%M'  # of a datetime-local
APART = re.compile(r'(?<=\d) | (?=\d\d:)|(?<=\d\.) ')  # a space where a line had better not end


###############################################################################
# For the pages
###############################################################################
def shown(outing_dbs, me, now):
  """Them for macro/outing.html, with whoever is in and the animal of each, None for somebody
  who neither runs nor rides."""
  if not outing_dbs:
    return []
  animals = {one.member.key: one.animal for one in herd(slam_store.today()).athletes}
  is_deaf = any(me.key in db.who_keys for db in outing_dbs) and not push.has_devices(me)
  return [
    {
      'id': outing_db.key.id(),
      'kind': outing_db.kind,
      'about': outings.KINDS[outing_db.kind],
      'when': when(outing_db, now),
      'where': outing_db.where,
      'line': outing_db.line,
      'who': [(db, animals.get(db.key)) for db in outings.those_in(outing_db)],
      'is_in': me.key in outing_db.who_keys,
      'is_deaf': is_deaf,
      'is_on': outings.is_on(outing_db, now),
      'is_off': outing_db.off,
    }
    for outing_db in outing_dbs
  ]


def when(outing_db, now):
  return APART.sub('\N{NO-BREAK SPACE}', outings.when_text(outing_db, now))


@app.template_global('outings_for')
def outings_for(club=None):
  """What is coming, of one club or all of it, for whoever is looking. That one is off is only
  for whoever is in it."""
  me = viewer()
  if not outings.sees(me) or not academy_store.branch():
    return []
  now = datetime.utcnow()
  found = [db for db in outings.coming(now, club) if not db.off or me.key in db.who_keys]
  return shown(found, me, now)


app.jinja_env.globals['outing_tap'] = TeamTapForm


@app.route('/academy/out/')
def academy_out():
  me = viewer()
  if not academy_store.branch():
    flask.abort(404)
  return flask.render_template(
    'academy/out.html',
    html_class='academy-page',
    title='Πάμε έξω;',
    description=_('Το κινητό μένει στην τσέπη.'),
    og_image=scene_url('og_out'),
    is_crew=outings.sees(me),
    me=me,
    runs=academy.runs_garmin(me),
  )


@app.route('/og/academy/out.jpg')
def og_out():
  """Also of the calls that go out on WhatsApp (academy_calls.py)."""
  branch_or_404()
  return scene('out', 'Πάμε έξω;', '', 'Το κινητό μένει στην τσέπη.')


@app.route('/academy/out/<int:outing_id>/', methods=['GET', 'POST'])
@auth.crew_required
def outing_answer(outing_id):
  """One tap on "I'm in", and one to take it back. Whoever had to sign in for it comes back here
  without the tap."""
  if flask.request.method != 'POST':
    return flask.redirect(flask.url_for('academy_out'))
  tapped_or_400()
  outing_db = outing_or_404(outing_id)
  going = bool(flask.request.form.get('going'))
  outings.answer(outing_db.key, viewer(), going, datetime.utcnow())
  return flask.redirect(util.get_next_url() or flask.url_for('academy_out'))


def outing_or_404(outing_id):
  return model.Outing.get_by_id(outing_id) or flask.abort(404)


###############################################################################
# On the bench
###############################################################################
def message(*lines):
  """Opens WhatsApp with these words, to pick the chat of the crew."""
  text = '\n'.join(filter(None, lines))
  return 'https://wa.me/?text=' + urllib.parse.quote(text, safe='')


def share(outing_db):
  link = util.site_root() + flask.url_for('academy_out')
  about = outings.KINDS[outing_db.kind]
  return message(
    '%s: %s.' % (outings.day_and_time(outing_db), _(about.says)),
    _('Ραντεβού: {place}', place=outing_db.where),
    outing_db.line,
    '\n' + _('Είσαι μέσα; Πες το εδώ:'),
    link,
  )


def share_off(outing_db):
  return message('%s: %s' % (outings.day_and_time(outing_db), _('δεν βγαίνουμε τελικά.')))


def good_word(outing_db):
  """For everybody who came, once it is over."""
  names = i18n.listed([outings.name_of(db) for db in outings.those_in(outing_db)])
  text = _('{names}: μπράβο σε όλους! Όποιος το έχασε, την άλλη φορά.', names=names)
  return message(text, 'Poures Academy')


def values_of(outing_db):
  """For the form."""
  local = slam_store.to_local(outing_db.starts_at)
  return {
    'kind': outing_db.kind,
    'at': local.strftime(TIME),
    'where': outing_db.where,
    'line': outing_db.line,
  }


def desk_of(me):
  """What macro/outing.html shows on the bench."""
  now = datetime.utcnow()
  coming = [db for db in outings.coming(now) if not db.off]
  over_db = outings.just_over(now)
  new_db = outings.suggested(now)
  return {
    'coming': [
      {**one, 'share': share(db), 'saved': None if one['is_on'] else values_of(db)}
      for one, db in zip(shown(coming, me, now), coming, strict=True)
    ],
    'over': over_db and {**shown([over_db], me, now)[0], 'bravo': good_word(over_db)},
    'new': {
      **values_of(new_db),
      'about': outings.KINDS[new_db.kind],
      'when': when(new_db, now),
    },
    'kinds': [
      (key, kind)
      for key, kind in outings.KINDS.items()
      if key != outings.MEASURE or academy_friends.by_id(metrisis.ID)
    ],
    'longest': {'where': outings.WHERE, 'line': outings.LINE},
  }


def typed():
  """(kind, at in UTC or None, where, line) of the form."""
  said = flask.request.form
  try:
    at = slam_store.to_utc(datetime.strptime(said.get('at', ''), TIME))
  except ValueError, OverflowError:
    at = None
  return said.get('kind'), at, said.get('where'), said.get('line')


def back(text='', outing_db=None, **more):
  """To the card, which says what was done, because the top of the page is far from it
  (macro/outing.html). outing_db: with that, None when it couldn't be done. more: undo and
  share, where its two buttons go."""
  if outing_db:
    on, me = push.on_keys(), viewer()
    deaf = [db for db in outings.those_in(outing_db) if db.key not in on and db.key != me.key]
    said = {'text': text, 'deaf': ', '.join(map(outings.name_of, deaf)), **more}
  else:
    said = {'text': _('Θέλει μια ώρα που δεν έχει περάσει και ένα μέρος.'), 'is_bad': True}
  flask.flash(said, category='outing')
  return to_the_card()


def to_the_card():
  return flask.redirect(flask.url_for('academy_bench', _anchor='out'))


@app.route('/academy/bench/out/', methods=['POST'])
def outing_call():
  me = may_or_404(academy.runs_garmin)
  tapped_or_400()
  outing_db = outings.call(me, *typed(), datetime.utcnow())
  return back(_('Βγαίνουμε! Σε δέκα λεπτά το μαθαίνουν.'), outing_db)


@app.route('/academy/bench/out/<int:outing_id>/', methods=['POST'])
def outing_change(outing_id):
  me = may_or_404(academy.runs_garmin)
  tapped_or_400()
  key = outing_or_404(outing_id).key
  outing_db = outings.change(key, me, *typed(), datetime.utcnow())
  return back(_('Άλλαξε. Σε δέκα λεπτά το μαθαίνει όποιος είναι μέσα.'), outing_db)


@app.route('/academy/bench/out/<int:outing_id>/<do>/', methods=['POST'])
def outing_off(outing_id, do):
  """off, or on: the Undo of it."""
  me = may_or_404(academy.runs_garmin)
  tapped_or_400()
  if do not in ('off', 'on'):
    flask.abort(404)
  key = outing_or_404(outing_id).key
  outing_db = outings.call_off(key, me, datetime.utcnow(), off=do == 'off')
  if not outing_db or do == 'on':
    return to_the_card()
  undo = flask.url_for('outing_off', outing_id=outing_id, do='on')
  text = _('Δεν βγαίνουμε τελικά.')
  return back(text, outing_db, undo=undo, share=share_off(outing_db))


@app.route('/admin/cron/outings/')
@auth.cron_required
def admin_cron_outings():
  now = datetime.utcnow()
  told, over = outings.evening_before(now), outings.forget_old(now)
  line = 'cron.outings told=%d over=%d sauna=%d' % (told, over, sauna.forget_old(now))
  app.logger.info(line)
  return line
