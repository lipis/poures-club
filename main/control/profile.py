# coding: utf-8

import datetime

import flask
import flask_wtf
import wtforms

import auth
import chess_club
import clubs
import config
import countries
import i18n
import model
import util
import task

from main import app


###############################################################################
# Profile: one page that shows your details and lets you change them
###############################################################################
class ProfileUpdateForm(flask_wtf.FlaskForm):
  name = wtforms.StringField(
    model.User.name._verbose_name,
    [wtforms.validators.DataRequired()], filters=[util.strip_filter],
    description=u'Στη σελίδα σου.',
  )
  nickname = wtforms.StringField(
    u'Παρατσούκλι',
    [wtforms.validators.DataRequired()], filters=[util.strip_filter],
    description=u'Στην κατάταξη και στους αγώνες.',
  )
  email = wtforms.StringField(
    model.User.email._verbose_name,
    [wtforms.validators.DataRequired(), wtforms.validators.Email()],
    filters=[util.email_filter],
  )
  phone = wtforms.StringField(
    u'Κινητό (WhatsApp)',
    [wtforms.validators.Optional(), wtforms.validators.Regexp(util._phone_re, message=u'Γράψε το κινητό σου, π.χ. 69xxxxxxxx ή +44…')],
    filters=[util.phone_filter],
    description=u'Μόνο για τα μέλη της λέσχης, για να σε βρίσκουν στο WhatsApp. Δεν φαίνεται δημόσια.',
  )
  username = wtforms.StringField(
    u'Διεύθυνση σελίδας',
    [wtforms.validators.DataRequired(), wtforms.validators.Length(min=2)],
    filters=[util.email_filter],
    description=u'Μικρά λατινικά γράμματα, αριθμοί και τελείες.',
  )
  birthday = wtforms.DateField(
    model.User.birthday._verbose_name,
    [wtforms.validators.Optional()],
    description=u'Κρυφό. Μόνο για τη λέσχη, δεν φαίνεται πουθενά.',
  )
  country = wtforms.RadioField(
    model.User.country._verbose_name, choices=countries.choices(), default=countries.DEFAULT, validate_choice=False,
  )
  clubs = wtforms.SelectMultipleField(u'Τα club σου', choices=clubs.choices(), validate_choice=False)
  chess = wtforms.StringField(
    model.User.chess._verbose_name,
    [wtforms.validators.Optional()], filters=[util.chess_filter],
    description=u'Για να μπουν οι παρτίδες σου στο Σκάκι της Ιστορίας.',
  )
  weapon = wtforms.StringField(
    model.User.weapon._verbose_name,
    [wtforms.validators.Optional(), wtforms.validators.Length(max=40)], filters=[util.strip_filter],
    description=u'Claude ή ό,τι άλλο πληρώνεις. Free δεν μετράει.',
  )
  email_match = wtforms.BooleanField(model.User.email_match._verbose_name)
  email_weekly = wtforms.BooleanField(model.User.email_weekly._verbose_name)
  email_challenge = wtforms.BooleanField(model.User.email_challenge._verbose_name)


@app.route('/profile/', methods=['GET', 'POST'])
@auth.login_required
def profile():
  user_db = auth.current_user_db()
  form = ProfileUpdateForm(obj=user_db)

  if form.validate_on_submit():
    email = form.email.data
    if email and not user_db.is_email_available(email, user_db.key):
      form.email.errors.append(i18n.gettext('Αυτό το email το έχει ήδη άλλος λογαριασμός.'))
    if form.birthday.data and not util.is_valid_birthday(form.birthday.data):
      form.birthday.errors.append(i18n.gettext('Έλεγξε την ημερομηνία.'))
    if form.chess.data and not util.is_valid_chess(form.chess.data):
      form.chess.errors.append(i18n.gettext('Δεν μοιάζει με όνομα του chess.com.'))
    elif form.chess.data and not model.User.is_chess_available(form.chess.data, user_db.key):
      form.chess.errors.append(i18n.gettext('Αυτό το όνομα το έχει βάλει ήδη άλλο μέλος.'))
    elif form.chess.data and form.chess.data != user_db.chess:
      # Check it on chess.com and keep their spelling (e.g. Chris-Top).
      spelled = chess_club.lookup(form.chess.data)
      if spelled:
        form.chess.data = spelled
      else:
        form.chess.errors.append(i18n.gettext('Δεν βρήκαμε αυτό το όνομα στο chess.com.'))
    if not util.is_valid_username(form.username.data):
      form.username.errors.append(i18n.gettext('Μόνο μικρά λατινικά γράμματα, αριθμοί και τελείες.'))
    elif model.User.is_username_reserved(form.username.data):
      form.username.errors.append(i18n.gettext('Αυτή η διεύθυνση είναι σελίδα του site. Διάλεξε άλλη.'))
    elif not model.User.is_username_available(form.username.data, user_db.key):
      form.username.errors.append(i18n.gettext('Αυτή η διεύθυνση είναι πιασμένη.'))

    if not form.errors:
      # Only a new address needs confirming (saving the profile used to
      # un-verify everyone who had no token, e.g. Google sign-ins).
      send_verification = (user_db.email or '').lower() != (email or '').lower()
      was_player = user_db.is_player
      # Switches of clubs they're not in aren't on the form: keep them as is.
      hidden = [f for f, _ in clubs.EMAILS if f not in clubs.emails_for(user_db.club_tags_keys())]
      kept = dict((f, getattr(user_db, f)) for f in hidden)
      form.populate_obj(user_db)
      for field, value in kept.items():
        setattr(user_db, field, value)
      user_db.lang = i18n.get_lang()
      # Tennis is the ranking: only the admin or the Tennis owner changes it.
      keys = [c for c in user_db.clubs if c != clubs.TENNIS] + ([clubs.TENNIS] if was_player else [])
      user_db.clubs = clubs.clean(keys, owns=user_db.owns)
      user_db.country = countries.clean(user_db.country)
      if clubs.CHESS not in user_db.clubs:
        user_db.chess = ''
      if clubs.AGENTS not in user_db.clubs:
        user_db.weapon = ''
      if send_verification:
        user_db.verified = False
        task.verify_email_notification(user_db)
      user_db.put()
      flask.flash(i18n.gettext('Αποθηκεύτηκε.'), category='success')
      # Show them their page with the changes, not the form again.
      return flask.redirect(flask.url_for('player_profile', username=user_db.username))

  return flask.render_template(
    'profile/profile.html',
    title='Το προφίλ μου',
    html_class='profile-view',
    form=form,
    user_db=user_db,
    clubs=clubs.all_clubs(),
    tennis=clubs.TENNIS,
    chess=clubs.CHESS,
    agents=clubs.AGENTS,
    countries=countries.NATIVE,
    today=datetime.date.today(),
    email_fields=[form[f] for f in clubs.emails_for(user_db.club_tags_keys())],
  )


@app.route('/profile/update/', methods=['GET', 'POST'])
@auth.login_required
def profile_update():
  # The old edit page: the profile page is the form now.
  if flask.request.method == 'POST':
    return profile()
  return flask.redirect(flask.url_for('profile'))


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


###############################################################################
# Email off: the link at the bottom of the club emails, no sign-in needed
###############################################################################
@app.route('/email/off/<int:user_id>/<kind>/<signature>/')
def email_off(user_id, kind, signature):
  import club_mail
  import hmac
  if kind not in club_mail.KINDS or not hmac.compare_digest(signature, club_mail.off_signature(user_id, kind)):
    flask.abort(404)
  user_db = model.User.get_by_id(user_id)
  if not user_db:
    flask.abort(404)
  setattr(user_db, 'email_%s' % kind, False)
  user_db.put()
  flask.flash(i18n.gettext(u'Έγινε. Δεν θα σου ξαναστείλουμε αυτό το email. Το αλλάζεις όποτε θες στο προφίλ σου.'), category='success')
  return flask.redirect(flask.url_for('welcome'))
