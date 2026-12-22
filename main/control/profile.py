import datetime

from google.appengine.ext import ndb
import flask
import flask_wtf
import wtforms

import auth
import chess_club
import races
import clubs
import countries
import garmin_club
import i18n
import model
import push
import util
import task

from main import app


###############################################################################
# Profile: one page that shows your details and lets you change them
###############################################################################
class ProfileUpdateForm(flask_wtf.FlaskForm):
  name = wtforms.StringField(
    model.User.name._verbose_name,
    [wtforms.validators.DataRequired()],
    filters=[util.strip_filter],
    description='Στη σελίδα σου.',
  )
  nickname = wtforms.StringField(
    'Παρατσούκλι',
    [wtforms.validators.DataRequired()],
    filters=[util.strip_filter],
    description='Στην κατάταξη και στους αγώνες.',
  )
  email = wtforms.StringField(
    model.User.email._verbose_name,
    [wtforms.validators.DataRequired(), wtforms.validators.Email()],
    filters=[util.email_filter],
  )
  phone = wtforms.StringField(
    'Κινητό (WhatsApp)',
    [
      wtforms.validators.Optional(),
      wtforms.validators.Regexp(
        util._phone_re, message='Γράψε το κινητό σου, π.χ. 69xxxxxxxx ή +44…'
      ),
    ],
    filters=[util.phone_filter],
    description='Μόνο για τα μέλη της λέσχης, για να σε βρίσκουν στο WhatsApp. Δεν φαίνεται δημόσια.',
  )
  username = wtforms.StringField(
    'Διεύθυνση σελίδας',
    [wtforms.validators.DataRequired(), wtforms.validators.Length(min=2)],
    filters=[util.email_filter],
    description='Μικρά λατινικά γράμματα, αριθμοί και τελείες.',
  )
  birthday = wtforms.DateField(
    model.User.birthday._verbose_name,
    [wtforms.validators.Optional()],
    description='Τα μέλη βλέπουν μόνο τη μέρα και τον μήνα. Η χρονιά μένει κρυφή.',
  )
  country = wtforms.RadioField(
    model.User.country._verbose_name,
    choices=countries.choices(),
    default=countries.DEFAULT,
    validate_choice=False,
  )
  clubs = wtforms.SelectMultipleField('Τα club σου', choices=clubs.choices(), validate_choice=False)
  chess = wtforms.StringField(
    model.User.chess._verbose_name,
    [wtforms.validators.Optional()],
    filters=[util.chess_filter],
    description='Για να μπουν οι παρτίδες σου στο Σκάκι της Ιστορίας.',
  )
  garmin = wtforms.StringField(
    model.User.garmin._verbose_name,
    [wtforms.validators.Optional()],
    filters=[garmin_club.id_filter],
  )
  weapon = wtforms.StringField(
    model.User.weapon._verbose_name,
    [wtforms.validators.Optional(), wtforms.validators.Length(max=40)],
    filters=[util.strip_filter],
    description='Claude ή ό,τι άλλο πληρώνεις. Free δεν μετράει.',
  )
  race = wtforms.RadioField(
    model.User.race._verbose_name,
    choices=races.choices(),
    validate_choice=False,
  )
  email_match = wtforms.BooleanField(model.User.email_match._verbose_name)
  email_weekly = wtforms.BooleanField(model.User.email_weekly._verbose_name)
  email_challenge = wtforms.BooleanField(model.User.email_challenge._verbose_name)
  email_slam = wtforms.BooleanField(model.User.email_slam._verbose_name)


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
    if form.garmin.data and not garmin_club.is_valid_id(form.garmin.data):
      form.garmin.errors.append(i18n.gettext('Δεν μοιάζει με σύνδεσμο προφίλ του Garmin Connect.'))
    elif form.garmin.data and not model.User.is_garmin_available(form.garmin.data, user_db.key):
      form.garmin.errors.append(i18n.gettext('Αυτό το προφίλ το έχει βάλει ήδη άλλο μέλος.'))
    if not util.is_valid_username(form.username.data):
      form.username.errors.append(
        i18n.gettext('Μόνο μικρά λατινικά γράμματα, αριθμοί και τελείες.')
      )
    elif model.User.is_username_reserved(form.username.data):
      form.username.errors.append(
        i18n.gettext('Αυτή η διεύθυνση είναι σελίδα του site. Διάλεξε άλλη.')
      )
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
      keys = [c for c in user_db.clubs if c != clubs.TENNIS] + (
        [clubs.TENNIS] if was_player else []
      )
      user_db.clubs = clubs.clean(keys, owns=user_db.owns)
      user_db.country = countries.clean(user_db.country)
      if clubs.CHESS not in user_db.clubs:
        user_db.chess = ''
      if clubs.AGENTS not in user_db.clubs:
        user_db.weapon = ''
      if not set(clubs.GARMIN) & set(user_db.clubs):
        user_db.garmin = ''
      user_db.race = races.clean(user_db.race, races.can_have(user_db.clubs))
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
    warcraft=clubs.WARCRAFT,
    garmin_clubs=clubs.GARMIN,
    races=races.RACES,
    countries=countries.NATIVE,
    today=datetime.date.today(),
    email_fields=[form[f] for f in clubs.emails_for(user_db.club_tags_keys())],
    # Phone notifications: every active member (club matches for all, challenges
    # and Slams for the players).
    push_key=push.public_key() if user_db.active else '',
  )


class ProfileAutoForm(flask_wtf.FlaskForm):
  pass  # only the CSRF token


@app.route('/profile/auto/', methods=['POST'])
@auth.login_required
def profile_auto():
  """One tap on the profile page, saved at once: a club, the country, the
  Warcraft race or an email switch."""
  if not ProfileAutoForm().validate_on_submit():
    flask.abort(400)
  name = flask.request.form.get('name')
  value = flask.request.form.get('value') or ''
  on = bool(flask.request.form.get('on'))
  if not save_tap(auth.current_user_key(), name, value, on):
    flask.abort(400)
  return flask.jsonify(saved=True)


@ndb.transactional()
def save_tap(user_key, name, value, on):
  user_db = user_key.get(use_cache=False)
  if not user_db:
    return False
  if name == 'clubs':
    # Tennis is the ranking: only the admin or the Tennis owner changes it.
    # A club left by a slip keeps what was typed for it (the chess.com name).
    if value not in clubs.KEYS or value == clubs.TENNIS:
      return False
    keys = set(user_db.clubs) | {value} if on else set(user_db.clubs) - {value}
    user_db.clubs = clubs.clean(keys, owns=user_db.owns)
  elif name == 'country':
    user_db.country = countries.clean(value)
  elif name == 'race':
    user_db.race = races.clean(value, races.can_have(user_db.clubs))
  elif name in clubs.emails_for(user_db.club_tags_keys()):
    setattr(user_db, name, on)
  else:
    return False
  user_db.put()
  return True


@app.route('/profile/update/', methods=['GET', 'POST'])
@auth.login_required
def profile_update():
  # The old edit page: the profile page is the form now.
  if flask.request.method == 'POST':
    return profile()
  return flask.redirect(flask.url_for('profile'))


###############################################################################
# Email off: the link at the bottom of the club emails, no sign-in needed
###############################################################################
@app.route('/email/off/<int:user_id>/<kind>/<signature>/')
def email_off(user_id, kind, signature):
  import club_mail
  import hmac

  if kind not in club_mail.KINDS or not hmac.compare_digest(
    signature, club_mail.off_signature(user_id, kind)
  ):
    flask.abort(404)
  user_db = model.User.get_by_id(user_id)
  if not user_db:
    flask.abort(404)
  setattr(user_db, 'email_%s' % kind, False)
  user_db.put()
  flask.flash(
    i18n.gettext(
      'Έγινε. Δεν θα σου ξαναστείλουμε αυτό το email. Το αλλάζεις όποτε θες στο προφίλ σου.'
    ),
    category='success',
  )
  return flask.redirect(flask.url_for('welcome'))
