"""Ideas for changing the poker rules (rule_changes.py), under the rules on
/rules/poker/: every button there posts here and lands back on the page.
While the page is open it asks for the ideas again every few seconds, so votes
and comments show up by themselves. It tells nobody anything: no emails and no
notifications (Lipis, 2026-12-23)."""

import flask
import flask_wtf

import auth
from i18n import gettext as _
import rule_changes
import util

from main import app


class RuleChangeForm(flask_wtf.FlaskForm):
  """Only for the CSRF token: the texts are cleaned in rule_changes.py."""


def show_poker_rules():
  """Whether whoever is looking gets the poker rules and the links to them."""
  return rule_changes.can_join(auth.current_user_db())


app.jinja_env.globals['show_poker_rules'] = show_poker_rules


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
  flask.flash(_('Η πρότασή σου μπήκε. Τώρα περιμένει το συμβούλιο.'), category='success')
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
  if not rule_changes.comment(change_id, member_or_403(), util.param('text')):
    not_saved()
    return back()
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
  if accepted:
    flask.flash(_('Εγκρίθηκε. Μένει να γραφτεί στους κανόνες.'), 'success')
  else:
    flask.flash(_('Απορρίφθηκε.'), category='success')
  return back(change_id)


@app.route('/rules/poker/changes/live/')
def rule_change_live():
  """The ideas as they are now; 204 when nothing changed since ?step=."""
  user_db = auth.current_user_db()
  if not rule_changes.can_join(user_db):
    flask.abort(403)
  changes = rule_changes.for_page(user_db)
  if flask.request.args.get('step') == changes['step']:
    response = flask.make_response('', 204)
  else:
    response = flask.make_response(
      flask.render_template('rule_changes_live.html', changes=changes, form=RuleChangeForm())
    )
  response.headers['Cache-Control'] = 'no-store'
  return response
