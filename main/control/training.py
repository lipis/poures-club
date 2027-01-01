"""The page of a training (training.py) with the contract at the end of it (hiring.py), and its
line on top of the other pages.

/branches/<key>/ is for whoever has the branch, before they sign and after. The admins see there
what it is like for them, and change nothing with it. While the room of a branch is locked, its
address leads whoever has it to this page. Next to a contract that is signed is the business card
of whoever signed it."""

import collections
from datetime import datetime

import flask

import auth
import branch_talk
import branches
import config
import hiring
import i18n
from i18n import gettext as _
import og_cards
import push
import slam_store
import training
import util

from main import app
from .hiring import letter_of
from .hiring import no_contract
from .hiring import WantForm
from .history import viewer
from .og import drawn
from .og import jpg
from .team import tapped_or_400

CARD = 1  # goes up when the picture of a business card changes

# No line on these, by the first class of the page: somebody is in the middle of something there,
# the page is a screen of its own, or it is the training itself.
BUSY = {
  'error-page',
  'family-page',
  'live-chair-page',
  'live-page',
  'lounge-page',
  'poker-big-page',
  'poker-invite-page',
  'poker-night-page',
  'tour-page',
  'training-page',
  'tv-page',
}


# What goes on top of a page. seen: how far they are with it, None when it is a contract of the CEO
# that waits for an admin.
Line = collections.namedtuple('Line', 'branch seen')


###############################################################################
# On the other pages
###############################################################################
@app.template_global('training_line')
def line_on(page):
  """The Line on top of a page with this html_class, or None. First comes what is theirs. Never
  breaks a page."""
  try:
    me = viewer()
    if not me or (page or '').split(' ')[0] in BUSY or me.training_hidden == slam_store.today():
      return None
    if flask.request.endpoint == 'admin_branch':
      return None  # the contract itself is on that page
    if seen := training.waiting(me, datetime.utcnow()):
      # In its room the card says the same (macro/branch.html).
      return None if seen.branch in rooms_here() else Line(seen.branch, seen)
    waits = next((one for one in hiring.for_the_club(me) if not one.quiet), None)
    return Line(waits, None) if waits else None
  except Exception:
    app.logger.exception('training_line failed')
    return None


@app.route('/branches/later/', methods=['POST'])
@auth.login_required
def training_later():
  """Not today."""
  tapped_or_400()
  me = auth.current_user_db()
  me.training_hidden = slam_store.today()
  me.put()
  return flask.redirect(util.get_next_url() or flask.url_for('welcome'))


@app.template_global('contracts')
def my_contracts():
  """The branches with a contract of whoever is looking, for the menu of their account."""
  me = viewer()
  return training.of(me, datetime.utcnow()) if me else []


def rooms_here():
  """The branches that are run from the page that somebody opens, if it is a room at all."""
  endpoint, args = flask.request.endpoint, flask.request.view_args or {}
  return [one for one in branches.BRANCHES.values() if one.is_room(endpoint, args)]


@app.before_request
def locked_room():
  if flask.request.method != 'GET':
    return None
  for branch in rooms_here():  # the rest of the site doesn't have to ask who is looking
    if (me := viewer()) and branch.is_locked(me):
      return flask.redirect(flask.url_for('branch_training', key=branch.key))
  return None


###############################################################################
# The page
###############################################################################
@app.route('/branches/<key>/')
@auth.login_required
def branch_training(key):
  branch, me = branches.BRANCHES.get(key), auth.current_user_db()
  mine = bool(branch) and branch.has(me)
  if not mine and not (branch and me.admin and branch.shows_to(me)):
    return no_contract('gone') if branch and key in me.training else flask.abort(404)
  told = training.told(me, branch) if mine else {}
  if told.get('no'):
    return no_contract('no', undo=flask.url_for('training_no', key=key, said='again'))
  asked, boss_db = hiring.asked_for(key, me) if mine else [], branches.listener()
  holder_db = None if mine or branch.fixed else branch.holder()
  return flask.render_template(
    'training.html',
    html_class='training-page',
    title='Το συμβόλαιό σου',
    quiet=branch.quiet,
    letter=letter_of(branch, holder_db) if holder_db else None,
    seen=training.progress(branch, me if mine else None),
    one=branch,
    mine=mine,
    name=branch_talk.name_of(me) if mine else '',
    my_card=card_url(branch, me),
    url=branch.url(),
    boss=None if mine and branches.listens(me) else boss_db,
    paper=hiring.paper(branch, signers(branch, me) if mine else [], boss_db),
    wants=told.get('wants') or next((note_db.text for note_db in asked), ''),
    new=branch.new_lines(me) if mine else [],
    can_refuse=mine and hiring.can_refuse(branch, me),
    is_new=mine and branch.is_locked(me) and not told.get('opened'),
    asked=branch_talk.asked(branch, me) if mine else {},
    is_fresh=branch_talk.is_fresh,
    longest=branch_talk.LONGEST,
    push_key=push.public_key(),
    rest=[other for other in training.of(me, datetime.utcnow()) if other is not branch]
    if mine
    else [],
  )


def signers(branch, me):
  """Whoever has it, me first."""
  return [me, *(db for db in branch.holders() if db.key != me.key)] if branch.top else [me]


def card_url(branch, me):
  """The picture of their business card, '' until they have signed. It is there to be handed out,
  so it needs a job that everybody may hear of."""
  if not (branch.known or branch.top) or not branch.has(me) or not training.is_over(branch, me):
    return ''
  return flask.url_for('business_card', key=branch.key, lang=i18n.get_lang(), v=CARD)


@app.route('/branches/<key>/card.jpg')
@auth.login_required
def business_card(key):
  branch, me = branches.BRANCHES.get(key), auth.current_user_db()
  if not branch or not card_url(branch, me):
    flask.abort(404)
  if flask.request.args.get('lang') in i18n.LANGUAGES:
    flask.g.lang = flask.request.args['lang']
  page = flask.url_for('player_profile', username=me.username)
  card = drawn(
    og_cards.business_card,
    branch_talk.name_of(me),
    _(branch.title),
    _(branch.name),
    util.site_root().split('://')[-1] + page.rstrip('/'),
    _('Έδρα: όπου βρούμε γήπεδο. Φαξ: χαλασμένο από το {year}', year=config.FOUNDED_YEAR),
    config.BRAND_NAME,
  )
  return jpg(card, 3600, private=True)


def theirs_or_404(key):
  branch, me = branches.BRANCHES.get(key), auth.current_user_db()
  if not branch or not branch.has(me):
    flask.abort(404)
  tapped_or_400()
  return branch, me


def back_to(branch, step_key=None):
  """The page stays where it was tapped. The #anchor is for a browser without scripts."""
  anchor = 'step-%s' % step_key if step_key else None
  return flask.redirect(flask.url_for('branch_training', key=branch.key, _anchor=anchor))


def step_or_400(branch, me):
  key = flask.request.form.get('step')
  if key not in [step.key for step in training.steps_of(branch, me)]:
    flask.abort(400)
  return key


@app.route('/branches/<key>/did/', methods=['POST'])
@auth.login_required
def training_did(key):
  """ "I did it". The last step has a tap of its own."""
  branch, me = theirs_or_404(key)
  step_key = step_or_400(branch, me)
  own = next((step.own for step in branch.steps if step.key == step_key), '')
  if step_key == training.RULES or own:
    flask.abort(400)
  training.did(me.key, branch, step_key)
  return back_to(branch, step_key)


@app.route('/branches/<key>/opened/', methods=['POST'])
@auth.login_required
def training_opened(key):
  """A contract is in front of whoever it is for (site/opened.ts), and not just fetched
  ahead."""
  branch, me = theirs_or_404(key)
  if branch.is_locked(me) and not training.told(me, branch).get('opened'):
    training.change(me.key, branch, opened=datetime.utcnow().isoformat(timespec='seconds'))
  return '', 204


@app.route('/branches/<key>/sign/', methods=['POST'])
@auth.login_required
def training_sign(key):
  """Their signature. What is locked wants everything else done first."""
  branch, me = theirs_or_404(key)
  seen, form = training.progress(branch, me), WantForm()
  if seen.locked and seen.next and seen.next.key != training.RULES:
    return back_to(branch, seen.next.key)
  if form.validate():
    hiring.sign(branch, me, slam_store.today(), form.text.data or '')
  return back_to(branch)


@app.route('/branches/<key>/<any(no, again):said>/', methods=['POST'])
@auth.login_required
def training_no(key, said):
  """ "No, thanks", and its Undo."""
  branch, me = theirs_or_404(key)
  if said == 'again':
    hiring.take_no_back(branch, me)
  elif hiring.can_refuse(branch, me) and not training.told(me, branch).get('no'):
    hiring.refuse(branch, me, datetime.utcnow())
  return back_to(branch)


@app.route('/branches/<key>/ask/', methods=['POST'])
@auth.login_required
def training_ask(key):
  """ "I didn't get it", to the one who listens."""
  branch, me = theirs_or_404(key)
  step_key, form = step_or_400(branch, me), WantForm()
  if not branches.listener() or branches.listens(me):
    flask.abort(404)
  if form.validate():
    branch_talk.say(key, me, form.text.data or '', step=step_key)
  return back_to(branch, step_key)
