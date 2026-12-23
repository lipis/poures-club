"""Ideas for changing the poker rules (rule_changes.py), under the rules on
/rules/poker/: every button there posts here and lands back on the page."""

import flask
import flask_wtf

import auth
from i18n import gettext as _
import model
import push
import rule_changes
import util

from main import app


class RuleChangeForm(flask_wtf.FlaskForm):
  """Only for the CSRF token: the texts are cleaned in rule_changes.py."""


def back(change_id=None):
  anchor = 'change-%d' % change_id if change_id else 'changes'
  return flask.redirect(flask.url_for('rules_poker') + '#' + anchor)


def member_or_403():
  user_db = auth.current_user_db()
  if not rule_changes.can_join(user_db) or not RuleChangeForm().validate_on_submit():
    flask.abort(403)
  return user_db


def not_saved():
  flask.flash(_('Δεν αποθηκεύτηκε. Δες πώς είναι τώρα και ξαναδοκίμασε.'), category='warning')


@app.route('/rules/poker/changes/', methods=['POST'])
@auth.login_required
def rule_change_add():
  user_db = member_or_403()
  change_db = rule_changes.add(user_db, util.param('text'))
  if not change_db:
    not_saved()
    return back()
  push.queue_rule_change(change_db, 'new')
  flask.flash(_('Η πρότασή σου μπήκε. Το μαθαίνουν οι ιδρυτές.'), category='success')
  return back(change_db.key.id())


@app.route('/rules/poker/changes/<int:change_id>/', methods=['POST'])
@auth.login_required
def rule_change_edit(change_id):
  if not rule_changes.edit(change_id, member_or_403(), util.param('text')):
    not_saved()
    return back()
  return back(change_id)


@app.route('/rules/poker/changes/<int:change_id>/comment/', methods=['POST'])
@auth.login_required
def rule_change_comment(change_id):
  saved, opened = rule_changes.comment(change_id, member_or_403(), util.param('text'))
  if not saved:
    not_saved()
    return back()
  if opened:
    push.queue_rule_change(model.RuleChange.get_by_id(change_id), 'answered')
  return back(change_id)


@app.route('/rules/poker/changes/<int:change_id>/vote/', methods=['POST'])
@auth.login_required
def rule_change_vote(change_id):
  value = {'yes': rule_changes.YES, 'no': rule_changes.NO}.get(util.param('vote'))
  if not rule_changes.vote(change_id, member_or_403(), value, util.param('comment', int)):
    not_saved()
    return back()
  return back(change_id)


@app.route('/rules/poker/changes/<int:change_id>/decide/', methods=['POST'])
@auth.admin_required
def rule_change_decide(change_id):
  accepted = util.param('decision') == 'accept'
  change_db = rule_changes.decide(change_id, member_or_403(), accepted)
  if not change_db:
    not_saved()
    return back()
  push.queue_rule_change(change_db, 'decided')
  if accepted:
    flask.flash(_('Εγκρίθηκε. Μένει να γραφτεί στους κανόνες.'), 'success')
  else:
    flask.flash(_('Απορρίφθηκε.'), category='success')
  return back(change_id)
