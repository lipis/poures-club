"""The pages of the ten thoughts (thoughts.py).

/thoughts/ is the box, for whoever was asked: for everybody else there is no such page.
/admin/thoughts/ is where the one who listens asks somebody, reads what they said and says
something back, and for the other admins there is no such page either. What needs doing about
them is on top of the other pages: the sign and the line for whoever was asked, and for the one
who listens a sign with how many are new."""

import collections
from datetime import datetime

import flask
import wtforms

import auth
import branch_talk
import branches
import i18n
import model
import pacts
import push
import thoughts
import util

from i18n import gettext as _

from main import app
from .branch import by_name
from .branch import everybody
from .history import viewer
from .support import quiet
from .support import Sign
from .team import TeamTapForm
from .team import tapped_or_400
from .training import BUSY

# What goes on top of the pages, with how much there still is in words.
Asked = collections.namedtuple('Asked', 'week text')

# The way to send somebody the address of their box. off: none of their devices takes our
# notifications.
Way = collections.namedtuple('Way', 'chat text link off')

app.jinja_env.globals['asks_of'] = thoughts.asks
app.jinja_env.globals['left_text'] = thoughts.left_text


class ThoughtForm(TeamTapForm):
  text = wtforms.TextAreaField(
    filters=[util.strip_filter],
    validators=[
      wtforms.validators.DataRequired(),
      wtforms.validators.Length(max=thoughts.LONGEST),
    ],
  )


###############################################################################
# On the other pages
###############################################################################
def is_quiet(me):
  """Nothing reminds them of what the one who listens has asked for while the word is out between
  the two (pacts.py). The box is still there."""
  boss_db = branches.listener()
  return bool(boss_db) and pacts.is_quiet(me.key.id(), boss_db.key.id())


@app.template_global('thoughts_sign')
def sign():
  """How many are left to say, or for the one who listens to read. None for everybody else and
  on the pages of the thoughts themselves. Never breaks a page."""
  try:
    me = viewer()
    if not me or flask.request.endpoint in ('thoughts_box', 'admin_thoughts'):
      return None
    left, new = thoughts.signs(datetime.utcnow())
    if branches.listens(me):
      label = i18n.plural(new, '1 νέα σκέψη', '{n} νέες σκέψεις').format(n=new)
      return Sign(flask.url_for('admin_thoughts'), label, new) if new else None
    if left.get(me.key.id()) and not is_quiet(me):
      week = thoughts.week_of(me.key.id(), datetime.utcnow())
      label = '%s: %s' % (_('Δέκα σκέψεις'), thoughts.left_text(week))
      return Sign(flask.url_for('thoughts_box'), label, week.left) if week.left else None
  except Exception:
    app.logger.exception('thoughts.sign failed')
  return None


@app.template_global('thoughts_line')
def line_on(page):
  """What goes on top of a page with this html_class, on a day that they haven't said anything:
  an Asked, or None. Never breaks a page."""
  try:
    me = viewer()
    if not me or flask.request.endpoint == 'thoughts_box' or (page or '').split(' ')[0] in BUSY:
      return None
    now = datetime.utcnow()
    if not thoughts.signs(now)[0].get(me.key.id()) or is_quiet(me):
      return None
    week = thoughts.week_of(me.key.id(), now)
    if week.is_waiting and week.db.hidden != week.today:
      return Asked(week, thoughts.left_text(week))
  except Exception:
    app.logger.exception('thoughts.line failed')
  return None


@app.template_global('has_thoughts')
def is_asked():
  """For the menu of their account, also once their week is over. Never breaks a page."""
  try:
    me = viewer()
    return bool(me) and me.key.id() in thoughts.signs(datetime.utcnow())[0]
  except Exception:
    app.logger.exception('thoughts.menu failed')
    return False


@app.template_global('thoughts_new')
def new_ones():
  """How many the one who listens hasn't read, None for the other admins."""
  return thoughts.signs(datetime.utcnow())[1] if branches.listens(viewer()) else None


###############################################################################
# The box
###############################################################################
def mine_or_404():
  me = auth.current_user_db()
  week = thoughts.week_of(me.key.id(), datetime.utcnow())
  if not week or not branches.listener():
    flask.abort(404)
  return me, week


@app.route('/thoughts/')
@auth.login_required
def thoughts_box():
  if branches.listens(auth.current_user_db()):
    return flask.redirect(flask.url_for('admin_thoughts'))
  _me, week = mine_or_404()
  return quiet(
    flask.render_template(
      'thoughts.html',
      html_class='thoughts-page',
      title='Δέκα σκέψεις',
      week=week,
      boss=branches.listener(),
      longest=thoughts.LONGEST,
      push_key=push.public_key(),
    )
  )


@app.route('/thoughts/', methods=['POST'])
@auth.login_required
def thoughts_say():
  me, _week = mine_or_404()
  tapped_or_400()
  form, back = ThoughtForm(), flask.redirect(flask.url_for('thoughts_box'))
  if not form.validate():
    return back
  spark = flask.request.form.get('spark')
  ids = thoughts.say(me.key.id(), form.text.data, spark, datetime.utcnow())
  said = thoughts.week_of(me.key.id(), datetime.utcnow()).said
  text = (
    _('Το έχω! {n} από τις 10.', n=said)
    if said <= thoughts.TEN
    else _('Το έχω! {n}, κι ας ζήτησα δέκα.', n=said)
  )
  util.flash_undo(text, _('Αναίρεση'), flask.url_for('thoughts_back', id=ids))
  return back


@app.route('/thoughts/back/', methods=['POST'])
@auth.login_required
def thoughts_back():
  """The Undo of what they just said."""
  me, _week = mine_or_404()
  tapped_or_400()
  thoughts.take_back(me.key.id(), flask.request.args.getlist('id'))
  return flask.redirect(flask.url_for('thoughts_box'))


@app.route('/thoughts/later/', methods=['POST'])
@auth.login_required
def thoughts_later():
  """Not today."""
  me, week = mine_or_404()
  tapped_or_400()
  thoughts.hide(me.key.id(), week.today)
  return flask.redirect(util.get_next_url() or flask.url_for('welcome'))


###############################################################################
# For the one who listens
###############################################################################
def listener_or_404():
  me = auth.current_user_db()
  if not branches.listens(me):
    flask.abort(404)
  return me


def way_to(user_db):
  """In the language of whoever gets it."""
  me = auth.current_user_db()
  with i18n.speaking(user_db.lang):
    return Way(
      (me.sees_phone_of(user_db) and user_db.whatsapp_url()) or 'https://wa.me/',
      _('Πες μου δέκα πράγματα μέσα στην εβδομάδα. Εδώ:'),
      util.site_root() + flask.url_for('thoughts_box'),
      not push.has_devices(user_db),
    )


@app.route('/admin/thoughts/')
@auth.admin_required
def admin_thoughts():
  me, now = listener_or_404(), datetime.utcnow()
  rows = thoughts.everything(now)
  busy = {week.user_id for week, _user_db in rows if week.is_on}
  return quiet(
    flask.render_template(
      'admin/admin_thoughts.html',
      html_class='admin-thoughts',
      title='Ten thoughts',
      back_url_for='admin',
      rows=[(week, user_db, way_to(user_db) if week.is_on else None) for week, user_db in rows],
      free=by_name(
        db
        for db in everybody()
        if db.active and not db.outsider and db.key != me.key and db.key.id() not in busy
      ),
      until=now.isoformat(),
      longest=branch_talk.LONGEST,
    )
  )


def asked_or_404(user_id):
  listener_or_404()
  tapped_or_400()
  return model.User.get_by_id(user_id) or flask.abort(404)


@app.route('/admin/thoughts/<int:user_id>/ask/', methods=['POST'])
@auth.admin_required
def thoughts_ask(user_id):
  """One tap on a face, and their week begins."""
  user_db = asked_or_404(user_id)
  if not user_db.active or user_db.outsider or branches.listens(user_db):
    flask.abort(404)
  if thoughts.ask(user_db, datetime.utcnow()):
    util.flash_undo(
      '%s has a week from now. Their phone says so in a minute.' % branch_talk.name_of(user_db),
      'Undo',
      flask.url_for('thoughts_stop', user_id=user_id, do='undo'),
    )
  return flask.redirect(flask.url_for('admin_thoughts'))


@app.route('/admin/thoughts/<int:user_id>/<any(stop, undo, on):do>/', methods=['POST'])
@auth.admin_required
def thoughts_stop(user_id, do):
  """Before the week is over, or by a slip. With "on" it goes on."""
  user_db = asked_or_404(user_id)
  if thoughts.stop(user_id, stopped=do != 'on') and do == 'stop':
    util.flash_undo(
      'Nothing reminds %s any more.' % branch_talk.name_of(user_db),
      'Undo',
      flask.url_for('thoughts_stop', user_id=user_id, do='on'),
    )
  return flask.redirect(flask.url_for('admin_thoughts'))


@app.route('/admin/thoughts/<int:user_id>/<line_id>/answer/', methods=['POST'])
@auth.admin_required
def thoughts_answer(user_id, line_id):
  """A line back, and with nothing in it the Undo of one."""
  user_db, form = asked_or_404(user_id), ThoughtForm()
  text = form.text.data if form.validate() else ''
  if not text and flask.request.args.get('do') != 'undo':
    return flask.redirect(flask.url_for('admin_thoughts'))
  if not thoughts.answer(user_id, line_id, text, datetime.utcnow()):
    flask.abort(404)
  if text:
    util.flash_undo(
      'Your answer goes to %s.' % branch_talk.name_of(user_db),
      'Undo',
      flask.url_for('thoughts_answer', user_id=user_id, line_id=line_id, do='undo'),
    )
  return flask.redirect(flask.url_for('admin_thoughts', _anchor='t-%s' % line_id))


@app.route('/admin/thoughts/read/', methods=['POST'])
@auth.admin_required
def thoughts_read():
  """All that the page has is in front of them, and wasn't just fetched ahead."""
  listener_or_404()
  tapped_or_400()
  try:
    until = datetime.fromisoformat(flask.request.form.get('until', ''))
  except ValueError:
    flask.abort(400)
  thoughts.have_read(min(until, datetime.utcnow()))
  return '', 204


###############################################################################
# Every evening
###############################################################################
@app.route('/admin/cron/thoughts/')
@auth.cron_required
def admin_cron_thoughts():
  line = 'cron.thoughts told=%d over=%d' % thoughts.remind_all(datetime.utcnow())
  app.logger.info(line)
  return line
