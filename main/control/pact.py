"""The page of a word for two (pacts.py), and what there is of it on all the others.

/pact/ is for whoever has one and for whoever can begin one: for everybody else there is no such
page. It has one thing to do at a time: whom with, the paper to sign, the box to say it in, and
once it has been said only that they go on. Both of them may be on it next to each other, so it
is loaded again when the other one has done something (site/annex.ts), and so is any other page
that one of them has open.

What there is on the others: the box without looks where site/pact.ts says it, a line on top for
as long as it is out, and the style that makes each of them pale for the other one. Where they
are in the middle of something (training.BUSY) they can say it all the same, but there is no line,
and the page isn't loaded again under them for what the other one did.

A phone never says the word: others may be looking."""

import collections
from datetime import datetime
from urllib.parse import quote

import flask
from google.appengine.ext import deferred

import auth
import branch_talk
import branches
import club_notify
import contracts
import i18n
import model
import pacts
import push
import slam_store
import util

from i18n import gettext as _

from main import app
from .branch import by_name
from .branch import everybody
from .history import viewer
from .road import hidden
from .team import tapped_or_400
from .training import BUSY

# What goes on top of a page: who said it, and what there is to do about it.
Out = collections.namedtuple('Out', 'mine title text button url')

OUT = ('said', 'told', 'both')  # the stages with the word out

# What a chat says to whoever's phone doesn't take our notifications, with the address after it.
CHATS = {
  'waits': 'Μία λέξη για τους δυο μας. Υπογράφεις εδώ:',
  'said': 'Είπα τη λέξη.',
}


###############################################################################
# On the other pages
###############################################################################
def begins(user_db):
  """Who can ask somebody for one, for now."""
  return branches.listens(user_db)


@app.template_global('pact_side')
def side_here():
  """The pact of whoever is looking (pacts.Side), or None. Never breaks a page, and each of them
  asks for it a few times."""
  if 'pact_side' not in flask.g:
    flask.g.pact_side = None
    try:
      me = viewer()
      flask.g.pact_side = pacts.side_of(me.key.id()) if me else None
    except Exception:
      app.logger.exception('pact.side failed')
  return flask.g.pact_side


@app.template_global('pact_way')
def way():
  """The address of the page for the menu of an account, '' for whoever has none."""
  return flask.url_for('pact') if side_here() or begins(viewer()) else ''


@app.template_global('pact_pale')
def pale():
  """How the address of every photo of the other one begins, while it is out: as it is here, as
  Google has it or as Gravatar does (User.avatar_url_size())."""
  side = side_here()
  other_db = model.User.get_by_id(side.other) if side and (side.said or side.they_said) else None
  if not other_db:
    return ()
  if not other_db.photo:
    return (other_db.avatar_url_size(0).partition('?')[0].partition('=')[0],)
  return ('/photo/%d/' % other_db.key.id(),)


@app.template_global('pact_busy')
def is_busy(page):
  """Whether they are in the middle of something on a page with this html_class."""
  return (page or '').split(' ')[0] in BUSY


@app.template_global('pact_line')
def line_on(page):
  """What goes on top of a page with this html_class for as long as the word is out: an Out, or
  None. Whoever has heard of it has nothing more to do."""
  side = side_here()
  if not side or flask.request.endpoint == 'pact' or is_busy(page):
    return None
  if side.said:
    text = _('Με την ησυχία σου.')
    return Out(True, _('Έχετε σταματήσει'), text, _('Συνεχίζουμε'), flask.url_for('pact_on'))
  other_db = model.User.get_by_id(side.other) if side.they_said and not side.heard else None
  if not other_db:
    return None
  title = _('{name} είπε τη λέξη', name=branch_talk.name_of(other_db))
  text = _('Δεν ρωτάς γιατί.')
  return Out(False, title, text, _('Το άκουσα'), flask.url_for('pact_heard'))


###############################################################################
# The page
###############################################################################
def free():
  """Whoever has none yet."""
  me, taken = auth.current_user_db(), pacts.pairs()
  return [
    db
    for db in everybody()
    if db.active and not db.outsider and db.key != me.key and db.key.id() not in taken
  ]


def mine_or_404(holds=False):
  """(whoever is looking, their pact, whoever it is with). Whoever can begin one hasn't got a pact
  until they sign it, and nobody it is with until they pick them. holds: only one that does."""
  me = auth.current_user_db()
  side = pacts.side_of(me.key.id())
  if side:
    other_db = model.User.get_by_id(side.other)
    if other_db and (side.holds or not holds):
      return me, side, other_db
  elif begins(me) and not holds:
    asked = flask.request.values.get('with', type=int)
    if not asked:
      return me, None, None
    for db in free():
      if db.key.id() == asked:
        return me, None, db
  flask.abort(404)


def stage_of(side, other_db):
  """What there is to do on the page."""
  if not other_db:
    return 'pick'
  if not side:
    return 'sign'
  if side.said:
    return 'both' if side.they_said else 'said'
  if side.they_said:
    return 'told'
  if side.holds:
    return 'calm'
  if side.typed:
    return 'differs' if side.they_typed else 'waits'
  return 'sign'


def chat_to(user_db, stage):
  """The address of a chat with the words in it, in the language of whoever gets it. '' when
  there is nothing to say, or their phone rings by itself."""
  if stage not in CHATS or push.has_devices(user_db):
    return ''
  me = auth.current_user_db()
  chat = (me.sees_phone_of(user_db) and user_db.whatsapp_url()) or 'https://wa.me/'
  with i18n.speaking(user_db.lang):
    text = '%s %s' % (_(CHATS[stage]), util.site_root() + flask.url_for('pact'))
  return '%s?text=%s' % (chat, quote(text))


@app.route('/pact/', endpoint='pact')
@auth.login_required
def pact_page():
  me, side, other_db = mine_or_404()
  stage = stage_of(side, other_db)
  return hidden(
    flask.render_template(
      'pact.html',
      html_class='pact-page',
      title='Safe word',
      **contracts.graph(),
      quiet=True,
      stage=stage,
      me_db=me,
      side=side,
      other_db=other_db,
      they=branch_talk.name_of(other_db) if other_db else '',
      free=by_name(free()) if stage == 'pick' else (),
      chat=chat_to(other_db, stage),
      at=slam_store.to_local(side.said or side.they_said) if stage in OUT else None,
      longest=pacts.LONGEST,
      push_key=push.public_key(),
    )
  )


@app.route('/pact/now/')
@auth.login_required
def pact_now():
  """Another line once anything has changed."""
  _me, side, _other_db = mine_or_404()
  return hidden(flask.Response(side.mark if side else '', mimetype='text/plain'))


def back(**values):
  return flask.redirect(flask.url_for('pact', **values))


@app.route('/pact/sign/', methods=['POST'])
@auth.login_required
def pact_sign():
  me, side, other_db = mine_or_404()
  tapped_or_400()
  if not other_db:
    flask.abort(404)
  values = {} if side else {'with': other_db.key.id()}
  word = flask.request.form.get('word', '')[: pacts.LONGEST]
  if pacts.is_short(word):
    text = _('Θέλει τουλάχιστον {n} γράμματα, για να μην τη λέτε κατά λάθος.', n=pacts.LEAST)
    flask.flash(text, category='warning')
    return back(**values)
  became, is_news = pacts.sign(me.key.id(), other_db.key.id(), word, slam_store.today())
  if became == pacts.SAME:
    flask.flash(_('Αυτή είναι ήδη η λέξη σας.'), category='info')
    return back()
  if is_news or became == pacts.HOLDS:
    is_first = not (side and side.holds)
    wait = branch_talk.SLIP if became == pacts.WAITS else 0
    tell_other(me, other_db, became if is_first else 'new-%s' % became, wait)
  if became == pacts.HOLDS and side and side.holds:
    flask.flash(_('Η καινούρια λέξη ισχύει.'), category='success')
  return back()


@app.route('/pact/back/', methods=['POST'])
@auth.login_required
def pact_back():
  """What only they have typed, for as long as the other one hasn't typed the same."""
  me, side, _other_db = mine_or_404()
  tapped_or_400()
  if side:
    pacts.take_back(me.key.id(), side.other)
  return back()


@app.route('/pact/say/', methods=['POST'])
@auth.login_required
def pact_say():
  """From its page, or from any other one (site/pact.ts)."""
  me, side, other_db = mine_or_404(holds=True)
  tapped_or_400()
  if not pacts.is_word(side, flask.request.form.get('word', '')):
    flask.flash(_('Δεν είναι αυτή.'), category='warning')
    return back()
  if pacts.say(me.key.id(), side, datetime.utcnow()):
    tell_other(me, other_db, 'said')
  return back()


@app.route('/pact/heard/', methods=['POST'])
@auth.login_required
def pact_heard():
  me, side, other_db = mine_or_404(holds=True)
  tapped_or_400()
  if pacts.hear(me.key.id(), side):
    tell_other(me, other_db, 'heard')
  return flask.redirect(util.get_next_url() or flask.url_for('pact'))


@app.route('/pact/on/', methods=['POST'])
@auth.login_required
def pact_on():
  me, side, other_db = mine_or_404(holds=True)
  tapped_or_400()
  if pacts.go_on(me.key.id(), side):
    tell_other(me, other_db, 'yours' if side.they_said else 'on')
  return flask.redirect(util.get_next_url() or flask.url_for('pact'))


###############################################################################
# What the other one hears
###############################################################################
def tell_other(me, other_db, news, wait=0):
  deferred.defer(tell, news, other_db.key.id(), me.key.id(), _countdown=wait)


def is_so(side, news):
  """Whether it still is, by the time that a phone would say so."""
  if news in (pacts.WAITS, 'new-waits'):
    return side.they_typed and not side.typed
  if news in ('said', 'heard'):
    return bool(side.they_said if news == 'said' else side.said)
  if news in ('on', 'yours'):
    return not side.they_said
  return True


def words_for(news, name):
  """(title, body) on the phone of the other one."""
  return {
    'waits': (
      _('{name} υπέγραψε', name=name),
      _('Μία λέξη για δύο. Μένει η δική σου υπογραφή.'),
    ),
    'differs': (_('Δεν γράψατε την ίδια λέξη'), _('Πείτε την ξανά μεταξύ σας.')),
    'holds': (_('Υπογράφηκε'), _('Η λέξη σας ισχύει από τώρα, για πάντα.')),
    'new-waits': (
      _('{name} θέλει άλλη λέξη', name=name),
      _('Πείτε την μεταξύ σας, και γράψε την κι εσύ.'),
    ),
    'new-differs': (_('Δεν γράψατε την ίδια λέξη'), _('Πείτε την ξανά μεταξύ σας.')),
    'new-holds': (_('Η καινούρια λέξη ισχύει.'), _('Η παλιά δεν πιάνει πια.')),
    'said': (
      _('{name} είπε τη λέξη', name=name),
      _('Όλα ανάμεσά σας σταματάνε. Πες ότι το άκουσες.'),
    ),
    'heard': (_('{name} το άκουσε', name=name), _('Με την ησυχία σου.')),
    'on': (_('{name}: συνεχίζουμε', name=name), _('Όλα όπως πριν.')),
    'yours': (_('{name}: συνεχίζουμε', name=name), _('Μένει να το πεις κι εσύ, όποτε θες.')),
  }[news]


def tell(news, user_id, by_id):
  """The word itself is never in it, nor anything that says what it is about. It rings while the
  word is out too, as it is what they are waiting for."""
  club_notify.ensure_config()
  user_db, by_db = model.User.get_by_id(user_id), model.User.get_by_id(by_id)
  side = pacts.side_of(user_id)
  if not user_db or not by_db or not side or side.other != by_id or not is_so(side, news):
    return
  with push.in_lang(user_db):
    title, body = words_for(news, branch_talk.name_of(by_db))
    push.send(user_db, title, body, flask.url_for('pact'), tag='pact', again=True)
