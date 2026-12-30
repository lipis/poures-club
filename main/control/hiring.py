"""The link of a contract, what a chat makes of it, and the open positions (hiring.py). The
contract itself is on the page of the training (control/training.py).

/contract/<ref>/ asks who it is and then leads whoever it is for to their contract. For everybody
else it is somebody else's, whichever job it is. The admins have it ready to send in
/admin/branches/<key>/, and /jobs/ is where the crew asks for one."""

import collections
from datetime import datetime

import flask
import wtforms

import auth
import branch_talk
import branches
import config
import hiring
import i18n
from i18n import gettext as _
import meetings
import og_cards
import training
import util

from main import app
from .history import viewer
from .og import drawn
from .og import jpg
from .team import TeamTapForm
from .team import tapped_or_400

CARDS_VERSION = 1  # goes up when their picture changes, so that chats fetch the new one

# What the one who gives a contract sends to whoever gets it, all of it in their language. link:
# where it is. text: the words before it. chat: their WhatsApp, or where to pick them in it.
# title, line, card: what the chat makes of it. tells_at: when their phone tells them by itself,
# None once it has.
Letter = collections.namedtuple('Letter', 'link text chat title line card tells_at')

# An open position. asked: what they have said already, while it waits for an answer.
Job = collections.namedtuple('Job', 'key branch asked')


class WantForm(TeamTapForm):
  """As much as they say about it, or nothing."""

  text = wtforms.TextAreaField(
    filters=[util.strip_filter],
    validators=[wtforms.validators.Length(max=branch_talk.LONGEST)],
  )


###############################################################################
# The link
###############################################################################
def letter_of(branch, user_db):
  ref, me = hiring.ref_of(branch, user_db), auth.current_user_db()
  given = training.told(user_db, branch).get('given')
  waits = training.is_news(branch, user_db, datetime.utcnow())
  with i18n.speaking(user_db.lang):
    title, line = words()
    return Letter(
      util.site_root() + flask.url_for('contract_link', ref=ref),
      _('Έχω ένα συμβόλαιο για σένα. Διάβασέ το ως το τέλος πριν υπογράψεις:'),
      (me.sees_phone_of(user_db) and user_db.whatsapp_url()) or 'https://wa.me/',
      title,
      line,
      card_url(ref),
      meetings.to_local(datetime.fromisoformat(given) + hiring.QUIET) if waits else None,
    )


def words():
  """What a chat says of it. It never says which job it is."""
  return _('Έχεις ένα συμβόλαιο'), _('Είναι μόνο για σένα. Πάτα για να το διαβάσεις.')


def card_url(ref):
  return flask.url_for('contract_card', ref=ref, v=CARDS_VERSION)


def lang_of(branch, ref):
  """That of whoever it is for, and otherwise of whoever asks."""
  holder_db = branch.holder()
  return holder_db.lang if hiring.is_for(ref, branch, holder_db) else i18n.get_lang()


def signed_out(title, line, card):
  """Who is it? Meanwhile a chat has something to show."""
  page = auth.signin_page(
    util.get_next_url(flask.request.path),
    share_title=title,
    description=line,
    og_image=card,
    picture=card,
  )
  response = flask.make_response(page)
  response.headers['Cache-Control'] = 'private, no-store'
  response.headers['X-Robots-Tag'] = 'noindex, nofollow'
  return response


def no_contract(scene, **more):
  """A page instead of it. scene: 'no' when they said so, 'gone' when it isn't theirs any more,
  'other' when it has another name on it."""
  return flask.render_template(
    'contract_none.html', html_class='training-page', title='Συμβόλαιο', scene=scene, **more
  )


@app.route('/contract/<ref>/')
def contract_link(ref):
  branch, me = hiring.job_of(ref) or flask.abort(404), viewer()
  if not me:
    with i18n.speaking(lang_of(branch, ref)):
      title, line = words()
    return signed_out(title, line, card_url(ref))
  is_mine = hiring.is_for(ref, branch, me)
  if (is_mine and training.takes(branch, me)) or (me.admin and branch.shows_to(me)):
    return flask.redirect(flask.url_for('branch_training', key=branch.key))
  return no_contract('gone' if is_mine else 'other')


@app.route('/contract/<ref>/card.jpg')
def contract_card(ref):
  """What a chat shows of the link. Everybody in the chat sees it, so there is no name on it, and
  the job only if everybody may know that there is one."""
  branch = hiring.job_of(ref) or flask.abort(404)
  boss_db = branches.listener()
  with i18n.speaking(lang_of(branch, ref)):
    job = (_(branch.title), _(branch.name), branch.icon) if branch.known else None
    card = drawn(
      og_cards.hired_card,
      _('Έχεις ένα συμβόλαιο'),
      _('Διάβασέ το ως το τέλος. Μετά υπογράφεις.'),
      _('Συμβόλαιο'),
      _('Εδώ'),
      job,
      branch_talk.name_of(boss_db) if boss_db else '',
      config.BRAND_NAME,
    )
  return jpg(card, 3600, private=True)


###############################################################################
# The open positions
###############################################################################
def job_of(key, branch, me):
  return Job(key, branch, next(iter(hiring.asked_for(key, me)), None))


@app.template_global('open_jobs')
def open_jobs():
  """How many somebody may have, for the page of the clubs. Never breaks it."""
  me = viewer()
  if not me or not me.in_crew or not hiring.looks_for() or not branches.listener():
    return 0
  return len(hiring.jobs_for(me))


@app.route('/jobs/')
def jobs():
  """What we look for somebody for. A visitor hears only that we do."""
  me, boss_db = viewer(), branches.listener()
  if not me:
    return signed_out(
      _('Προσλαμβάνουμε'),
      _('Το Poures Club μεγαλώνει και ψάχνει ανθρώπους.'),
      flask.url_for('jobs_card', v=CARDS_VERSION),
    )
  if not me.in_crew or not boss_db:
    flask.abort(404)
  return flask.render_template(
    'jobs.html',
    html_class='jobs-page',
    title='Προσλαμβάνουμε',
    jobs=[job_of(one.key, one, me) for one in hiring.jobs_for(me)],
    idea=job_of(hiring.IDEA, None, me),
    boss=boss_db,
    is_boss=branches.listens(me),
    longest=branch_talk.LONGEST,
  )


@app.route('/jobs/card.jpg')
def jobs_card():
  boss_db = branches.listener()
  card = drawn(
    og_cards.hired_card,
    _('Προσλαμβάνουμε'),
    _('Το Poures Club μεγαλώνει και ψάχνει ανθρώπους.'),
    _('Συμβόλαιο'),
    _('Εσύ;'),
    None,
    branch_talk.name_of(boss_db) if boss_db else '',
    config.BRAND_NAME,
  )
  return jpg(card, 3600)


@app.route('/jobs/<key>/', methods=['POST'])
@auth.crew_required
def job_want(key):
  """ "I want it", with whatever they have to say about it. An idea is nothing without that."""
  tapped_or_400()
  me, boss_db = auth.current_user_db(), branches.listener()
  form, here = WantForm(), flask.redirect(flask.url_for('jobs'))
  if not boss_db or branches.listens(me) or not form.validate() or hiring.asked_for(key, me):
    return here
  if key == hiring.IDEA:
    if not form.text.data:
      return here
  elif key not in [one.key for one in hiring.jobs_for(me)]:
    flask.flash(_('Αυτή η θέση πιάστηκε.'), category='warning')
    return here
  branch_talk.say(key, me, form.text.data or '', step=branch_talk.WANTS)
  return here  # where the page says so, with an Undo


@app.route('/admin/branches/<key>/job/', methods=['POST'])
@auth.admin_required
def admin_job(key):
  """The CEO looks for somebody for it, or not any more. For the other admins there is no such
  thing."""
  branch = branches.BRANCHES.get(key)
  if not branch or not branches.listens(auth.current_user_db()):
    flask.abort(404)
  tapped_or_400()
  if hiring.can_open(branch):
    hiring.open_up(branch, bool(flask.request.form.get('on')))
  return flask.redirect(flask.url_for('admin_branches', _anchor='jobs'))
