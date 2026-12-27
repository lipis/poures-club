"""The page of the admins' letter: how it works is on top of letter.py."""

import flask
import flask_wtf
from google.appengine.ext import ndb
import wtforms

import auth
import letter
import model
import util

from main import app


class SealForm(flask_wtf.FlaskForm):
  """Only for the CSRF token."""


class LetterForm(flask_wtf.FlaskForm):
  text = wtforms.TextAreaField(
    'The letter', [wtforms.validators.Length(max=letter.LONGEST)], filters=[util.strip_filter]
  )


@ndb.transactional
def change(user_key, text=None):
  """Breaks the seal for them and, with a text, keeps it as the letter."""
  letter_db = model.AdminLetter.get_master_db()
  if user_key not in letter_db.opened:
    letter_db.opened.append(user_key)
  if text is not None:
    letter_db.text = text
    letter_db.user_key = user_key
  letter_db.put()


def sealed_for(user_db):
  """What the envelope on the Admin home needs, or None once they have opened it."""
  return SealForm() if model.AdminLetter.get_master_db().is_sealed(user_db) else None


@app.route('/admin/letter/', methods=['GET', 'POST'])
@auth.admin_required
def admin_letter():
  me = auth.current_user_db()
  letter_db = model.AdminLetter.get_master_db()
  sealed = sealed_for(me)
  form = LetterForm(obj=letter_db)
  # Nobody writes over words they haven't read.
  if not sealed and form.validate_on_submit():
    change(me.key, form.text.data or '')
    flask.flash('The letter is saved.', category='success')
    return flask.redirect(flask.url_for('admin_letter'))
  return flask.render_template(
    'admin/admin_letter.html',
    title='The admins’ letter',
    html_class='admin-letter-page',
    back_url_for='admin',
    seal=sealed,
    form=form,
    letter_db=letter_db,
    letter_html='' if sealed else letter.to_html(letter_db.text or ''),
    by_db=letter_db.user_key.get() if letter_db.user_key else None,
  )


@app.route('/admin/letter/open/', methods=['POST'])
@auth.admin_required
def admin_letter_open():
  if not SealForm().validate_on_submit():
    flask.abort(400)
  change(auth.current_user_db().key)
  return flask.redirect(flask.url_for('admin_letter'))
