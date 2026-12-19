# coding: utf-8

import flask
import flask_wtf
import wtforms

import admin_mail
import auth
import config
import task
import util

from main import app


class FeedbackForm(flask_wtf.FlaskForm):
  message = wtforms.TextAreaField(
    'Message',
    [wtforms.validators.DataRequired()], filters=[util.strip_filter],
  )
  email = wtforms.StringField(
    'Your email',
    [wtforms.validators.Optional(), wtforms.validators.Email()],
    filters=[util.email_filter],
  )
  recaptcha = flask_wtf.RecaptchaField()


@app.route('/feedback/', methods=['GET', 'POST'])
def feedback():
  if not config.CONFIG_DB.feedback_email:
    return flask.abort(418)

  form = FeedbackForm(obj=auth.current_user_db())
  if not config.CONFIG_DB.has_anonymous_recaptcha or auth.is_logged_in():
    del form.recaptcha
  if form.validate_on_submit():
    kwargs = {'reply_to': form.email.data} if form.email.data else {}
    admin_mail.send(admin_mail.feedback(form.message.data, form.email.data, auth.current_user_db()), **kwargs)
    flask.flash('Thank you for your feedback!', category='success')
    return flask.redirect(flask.url_for('welcome'))

  return flask.render_template(
    'feedback.html',
    title='Feedback',
    html_class='feedback',
    form=form,
  )
