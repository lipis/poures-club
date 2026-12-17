# coding: utf-8

import flask
import flask_wtf
import wtforms

import auth
import config
import i18n
import model
import util
import task

from main import app


###############################################################################
# Profile View
###############################################################################
@app.route('/profile/')
@auth.login_required
def profile():
  user_db = auth.current_user_db()

  return flask.render_template(
    'profile/profile.html',
    title='Το προφίλ μου',
    html_class='profile-view',
    user_db=user_db,
  )


###############################################################################
# Profile Update
###############################################################################
class ProfileUpdateForm(flask_wtf.FlaskForm):
  name = wtforms.StringField(
    model.User.name._verbose_name,
    [wtforms.validators.DataRequired()], filters=[util.strip_filter],
    description=u'Το πλήρες όνομά σου, στη σελίδα σου.',
  )
  nickname = wtforms.StringField(
    u'Παρατσούκλι',
    [wtforms.validators.DataRequired()], filters=[util.strip_filter],
    description=u'Έτσι φαίνεσαι στην κατάταξη και στους αγώνες.',
  )
  email = wtforms.StringField(
    model.User.email._verbose_name,
    [wtforms.validators.DataRequired(), wtforms.validators.Email()],
    filters=[util.email_filter],
  )
  phone = wtforms.StringField(
    model.User.phone._verbose_name,
    [wtforms.validators.Optional()],
    filters=[util.phone_filter],
    description=u'Το βλέπουν μόνο οι συνδεδεμένοι παίκτες, για να κλείνετε αγώνες.',
  )
  username = wtforms.StringField(
    u'Διεύθυνση σελίδας',
    [wtforms.validators.DataRequired(), wtforms.validators.Length(min=2)],
    filters=[util.email_filter],
    description=u'Μικρά λατινικά γράμματα, αριθμοί και τελείες.',
  )


@app.route('/profile/update/', methods=['GET', 'POST'])
@auth.login_required
def profile_update():
  user_db = auth.current_user_db()
  form = ProfileUpdateForm(obj=user_db)

  if form.validate_on_submit():
    email = form.email.data
    if email and not user_db.is_email_available(email, user_db.key):
      form.email.errors.append(i18n.gettext('Αυτό το email το έχει ήδη άλλος λογαριασμός.'))
    if not util.is_valid_username(form.username.data):
      form.username.errors.append(i18n.gettext('Μόνο μικρά λατινικά γράμματα, αριθμοί και τελείες.'))
    elif not model.User.is_username_available(form.username.data, user_db.key):
      form.username.errors.append(i18n.gettext('Αυτή η διεύθυνση είναι πιασμένη.'))

    if not form.errors:
      send_verification = not user_db.token or user_db.email != email
      form.populate_obj(user_db)
      if send_verification:
        user_db.verified = False
        task.verify_email_notification(user_db)
      user_db.put()
      return flask.redirect(flask.url_for('profile'))

  return flask.render_template(
    'profile/profile_update.html',
    title='Διόρθωση προφίλ',
    html_class='profile-update',
    form=form,
    user_db=user_db,
  )


###############################################################################
# Profile Password
###############################################################################
class ProfilePasswordForm(flask_wtf.FlaskForm):
  old_password = wtforms.StringField(
    'Old Password', [wtforms.validators.DataRequired()],
  )
  new_password = wtforms.StringField(
    'New Password',
    [wtforms.validators.DataRequired(), wtforms.validators.Length(min=6)]
  )


@app.route('/profile/password/', methods=['GET', 'POST'])
@auth.login_required
def profile_password():
  if not config.CONFIG_DB.has_email_authentication:
    flask.abort(418)
  user_db = auth.current_user_db()
  form = ProfilePasswordForm(obj=user_db)

  if not user_db.password_hash:
    del form.old_password

  if form.validate_on_submit():
    errors = False
    old_password = form.old_password.data if form.old_password else None
    new_password = form.new_password.data
    if new_password or old_password:
      if user_db.password_hash:
        if util.password_hash(user_db, old_password) != user_db.password_hash:
          form.old_password.errors.append('Invalid current password')
          errors = True

      if not (form.errors or errors):
        user_db.password_hash = util.password_hash(user_db, new_password)
        flask.flash('Your password has been changed.', category='success')

    if not (form.errors or errors):
      user_db.put()
      return flask.redirect(flask.url_for('profile'))

  return flask.render_template(
    'profile/profile_password.html',
    title='Κωδικός πρόσβασης',
    html_class='profile-password',
    form=form,
    user_db=user_db,
  )
