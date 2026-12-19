# coding: utf-8

import copy
import datetime

from google.appengine.ext import ndb
import flask
import flask_login
import flask_wtf
import wtforms

import auth
import chess_club
import cache
import clubs
import countries
import config
import i18n
import member_views
import model
import task
import util

from main import app


###############################################################################
# User List
###############################################################################
@app.route('/admin/user/')
@auth.admin_required
def user_list():
  # A club is a few dozen people: load them all, then views, counts and
  # sorting happen in member_views (no paging, no extra indexes).
  user_dbs = model.User.query().fetch()
  view = member_views.pick_view(flask.request.args)
  order = member_views.pick_sort(flask.request.args.get('order'))
  main_chips, attention_chips = member_views.chips(user_dbs)
  return flask.render_template(
    'user/user_list.html',
    html_class='user-list',
    title='Members',
    user_dbs=member_views.apply(user_dbs, view, order),
    total=len(user_dbs),
    view=view,
    order=order,
    main_chips=main_chips,
    attention_chips=attention_chips,
    sorts=member_views.SORTS,
    query=util.param('email') or '',
  )


###############################################################################
# User Update
###############################################################################
class UserUpdateForm(flask_wtf.FlaskForm):
  # Admin pages stay in English, so the labels here are English.
  username = wtforms.StringField(
    'Username',
    [wtforms.validators.DataRequired(), wtforms.validators.Length(min=2)],
    filters=[util.email_filter],
  )
  name = wtforms.StringField(
    'Name',
    [wtforms.validators.DataRequired()], filters=[util.strip_filter],
  )
  nickname = wtforms.StringField(
    'Nickname',
    [wtforms.validators.DataRequired()], filters=[util.strip_filter],
  )
  email = wtforms.StringField(
    'Email',
    [wtforms.validators.Optional(), wtforms.validators.Email()],
    filters=[util.email_filter],
  )
  phone = wtforms.StringField(
    'Phone (WhatsApp)',
    [wtforms.validators.Optional(), wtforms.validators.Regexp(util._phone_re, message='Digits with an optional +, e.g. +3069xxxxxxxx.')],
    filters=[util.phone_filter],
    description='Members only: ranked players, founders and admins see a WhatsApp button.',
  )
  birthday = wtforms.DateField(
    'Birthday', [wtforms.validators.Optional()],
    description='Private: only the member and admins see it.',
  )
  country = wtforms.SelectField(
    'Country of residence', choices=countries.choices(),
    validate_choice=False, description='Public only as a flag on the Chess page (/history/chess/).',
  )
  admin = wtforms.BooleanField(model.User.admin._verbose_name)
  active = wtforms.BooleanField(model.User.active._verbose_name)
  verified = wtforms.BooleanField(model.User.verified._verbose_name)
  founder = wtforms.BooleanField(model.User.founder._verbose_name)
  named_poures = wtforms.BooleanField(model.User.named_poures._verbose_name)
  owns = wtforms.SelectMultipleField(
    model.User.owns._verbose_name, choices=clubs.choices(), validate_choice=False,
  )
  prospect = wtforms.BooleanField(model.User.prospect._verbose_name)
  clubs = wtforms.SelectMultipleField(
    model.User.clubs._verbose_name, choices=clubs.choices(), validate_choice=False,
    description='Tennis is the ranking: tick it to put them on, untick it to take them off (matches and Elo stay).',
  )
  chess = wtforms.StringField(
    'chess.com username', [wtforms.validators.Optional()], filters=[util.chess_filter],
    description='Matched with the games on /history/chess/ (Chess club only).',
  )
  weapon = wtforms.StringField(
    'Agent', [wtforms.validators.Optional(), wtforms.validators.Length(max=40)], filters=[util.strip_filter],
    description='The AI agent they pay for, on /history/agents/ (Agents club only).',
  )
  permissions = wtforms.SelectMultipleField(
    model.User.permissions._verbose_name,
    filters=[util.sort_filter],
  )

  _permission_choices = set()

  def __init__(self, *args, **kwds):
    super(UserUpdateForm, self).__init__(*args, **kwds)
    self.permissions.choices = [
      (p, p) for p in sorted(UserUpdateForm._permission_choices)
      ]

  @auth.permission_registered.connect
  def _permission_registered_callback(sender, permission):
    UserUpdateForm._permission_choices.add(permission)


def take_name_off_others(user_db):
  """Only one member ever came up with the name: it moves, never doubles."""
  others = [u for u in model.User.query(model.User.named_poures == True) if u.key != user_db.key]
  for other_db in others:
    other_db.named_poures = False
  if others:
    ndb.put_multi(others)


def name_holder(user_db):
  """The other member who holds the name badge now, or None."""
  for other_db in model.User.query(model.User.named_poures == True):
    if other_db.key != user_db.key:
      return other_db
  return None


def take_clubs_off_others(user_db):
  """One owner per club: the clubs this member owns now leave anyone else."""
  owned = set(user_db.owns)
  if not owned:
    return
  others = {}
  for other_db in model.User.query(model.User.owns.IN(sorted(owned))):
    if other_db.key == user_db.key or other_db.key in others:
      continue
    other_db.owns = [key for key in other_db.owns if key not in owned]
    others[other_db.key] = other_db
  if others:
    ndb.put_multi(list(others.values()))


def club_owners(user_db):
  """{club key: other member} who own a club now, for the admin user edit."""
  others = [u for u in model.User.query(model.User.owns > '') if u.key != user_db.key]
  return clubs.owners(others)


def chess_spelling(form):
  """Check the username on chess.com and keep their spelling; False if missing."""
  spelled = chess_club.lookup(form.chess.data)
  if spelled:
    form.chess.data = spelled
  return bool(spelled)


@app.route('/admin/user/create/', methods=['GET', 'POST'])
@app.route('/admin/user/<int:user_id>/update/', methods=['GET', 'POST'])
@auth.admin_required
def user_update(user_id=0):
  if user_id:
    user_db = model.User.get_by_id(user_id)
  else:
    user_db = model.User(name='', username='', elo=float(config.CONFIG_DB.elo))
  if not user_db:
    flask.abort(404)

  form = UserUpdateForm(obj=user_db)
  for permission in user_db.permissions:
    form.permissions.choices.append((permission, permission))
  form.permissions.choices = sorted(set(form.permissions.choices))
  if form.validate_on_submit():
    if form.birthday.data and not util.is_valid_birthday(form.birthday.data):
      form.birthday.errors.append('Check the date.')
    elif form.chess.data and not util.is_valid_chess(form.chess.data):
      form.chess.errors.append('Not a chess.com username.')
    elif form.chess.data and not model.User.is_chess_available(form.chess.data, user_db.key):
      form.chess.errors.append('Another member already has this chess.com username.')
    elif form.chess.data and form.chess.data != user_db.chess and not chess_spelling(form):
      form.chess.errors.append('No such player on chess.com.')
    elif not util.is_valid_username(form.username.data):
      form.username.errors.append('This username is invalid.')
    elif model.User.is_username_reserved(form.username.data):
      form.username.errors.append('This is the address of a site page.')
    elif not model.User.is_username_available(form.username.data, user_db.key):
      form.username.errors.append('This username is already taken.')
    else:
      was_player = user_db.is_player
      form.populate_obj(user_db)
      user_db.owns = clubs.clean(user_db.owns)
      user_db.clubs = clubs.clean(user_db.clubs, owns=user_db.owns)
      # Tennis is the ranking: ticking it puts them on, unticking takes them
      # off (their matches and Elo stay).
      is_player = user_db.is_player
      if was_player and not is_player:
        user_db.take_off_ranking()
      if user_db.founder or (is_player and not was_player):
        # Founders and new players on the ranking are in for good.
        user_db.prospect = False
      user_db.country = countries.clean(user_db.country)
      if auth.current_user_key() == user_db.key:
        user_db.admin = True
        user_db.active = True
      user_db.put()
      if user_db.named_poures:
        take_name_off_others(user_db)
      take_clubs_off_others(user_db)
      if was_player != is_player:
        task.task_calculate_rank()
      return flask.redirect(flask.url_for(
        'user_list', order='-modified',
      ))

  return flask.render_template(
    'user/user_update.html',
    title=user_db.name or 'New User',
    html_class='user-update',
    form=form,
    user_db=user_db,
    clubs=clubs.all_clubs(),
    chess=clubs.CHESS,
    agents=clubs.AGENTS,
    name_holder=name_holder(user_db),
    club_owners=club_owners(user_db),
    countries=countries.NATIVE,
    today=datetime.date.today(),
    api_url=flask.url_for('api.admin.user', user_key=user_db.key.urlsafe().decode()) if user_db.key else ''
  )


###############################################################################
# User Verify
###############################################################################
@app.route('/user/verify/<token>/')
@auth.login_required
def user_verify(token):
  user_db = auth.current_user_db()
  if user_db.token != token:
    if user_db.verified:
      flask.flash(i18n.gettext(u'Το email σου είναι ήδη επιβεβαιωμένο.'), category='success')
      return flask.redirect(flask.url_for('welcome'))
    flask.flash(i18n.gettext(u'Αυτό το link έληξε. Ζήτησε καινούριο.'), category='danger')
    return flask.redirect(flask.url_for('welcome'))
  user_db.verified = True
  user_db.token = util.uuid()
  user_db.put()
  flask.flash(i18n.gettext(u'Τέλεια! Το email σου επιβεβαιώθηκε.'), category='success')
  return flask.redirect(flask.url_for('welcome'))


@app.route('/verify/', methods=['GET', 'POST'])
@auth.login_required
def email_verify_send():
  """One tap from the reminder bar, or a link shared in the group chat:
  sends the signed-in member a link that confirms their email."""
  user_db = auth.current_user_db()
  if not user_db.email:
    flask.flash(i18n.gettext(u'Πρόσθεσε πρώτα το email σου.'), category='warning')
    return flask.redirect(flask.url_for('profile'))
  if user_db.verified:
    flask.flash(i18n.gettext(u'Το email σου είναι ήδη επιβεβαιωμένο.'), category='success')
  else:
    task.verify_email_notification(user_db)
  return flask.redirect(flask.url_for('welcome'))


###############################################################################
# User Forgot
###############################################################################
class UserForgotForm(flask_wtf.FlaskForm):
  email = wtforms.StringField(
    'Email',
    [wtforms.validators.DataRequired(), wtforms.validators.Email()],
    filters=[util.email_filter],
  )
  recaptcha = flask_wtf.RecaptchaField()


@app.route('/user/forgot/', methods=['GET', 'POST'])
def user_forgot(token=None):
  if not config.CONFIG_DB.has_email_authentication:
    flask.abort(418)

  form = auth.form_with_recaptcha(UserForgotForm(obj=auth.current_user_db()))
  if form.validate_on_submit():
    cache.bump_auth_attempt()
    email = form.email.data
    user_dbs, cursors = util.get_dbs(
      model.User.query(), email=email, active=True, limit=2,
    )
    count = len(user_dbs)
    if count == 1:
      task.reset_password_notification(user_dbs[0])
      return flask.redirect(flask.url_for('welcome'))
    elif count == 0:
      form.email.errors.append('This email was not found')
    elif count == 2:
      task.email_conflict_notification(email)
      form.email.errors.append(
        '''We are sorry but it looks like there is a conflict with your
        account. Our support team is already informed and we will get back to
        you as soon as possible.'''
      )

  if form.errors:
    cache.bump_auth_attempt()

  return flask.render_template(
    'user/user_forgot.html',
    title='Forgot Password?',
    html_class='user-forgot',
    form=form,
  )


###############################################################################
# User Reset
###############################################################################
class UserResetForm(flask_wtf.FlaskForm):
  new_password = wtforms.StringField(
    'New Password',
    [wtforms.validators.DataRequired(), wtforms.validators.Length(min=6)],
  )


@app.route('/user/reset/<token>/', methods=['GET', 'POST'])
@app.route('/user/reset/')
def user_reset(token=None):
  user_db = model.User.get_by('token', token)
  if not user_db:
    flask.flash('That link is either invalid or expired.', category='danger')
    return flask.redirect(flask.url_for('welcome'))

  if auth.is_logged_in():
    flask_login.logout_user()
    return flask.redirect(flask.request.path)

  form = UserResetForm()
  if form.validate_on_submit():
    user_db.password_hash = util.password_hash(user_db, form.new_password.data)
    user_db.token = util.uuid()
    user_db.verified = True
    user_db.put()
    flask.flash('Your password was changed successfully.', category='success')
    return auth.signin_user_db(user_db)

  return flask.render_template(
    'user/user_reset.html',
    title='Reset Password',
    html_class='user-reset',
    form=form,
    user_db=user_db,
  )


###############################################################################
# User Activate
###############################################################################
class UserActivateForm(flask_wtf.FlaskForm):
  name = wtforms.StringField(
    model.User.name._verbose_name,
    [wtforms.validators.DataRequired()], filters=[util.strip_filter],
  )
  password = wtforms.StringField(
    'Password',
    [wtforms.validators.DataRequired(), wtforms.validators.Length(min=6)],
  )


@app.route('/user/activate/<token>/', methods=['GET', 'POST'])
def user_activate(token):
  if auth.is_logged_in():
    flask_login.logout_user()
    return flask.redirect(flask.request.path)

  user_db = model.User.get_by('token', token)
  if not user_db:
    flask.flash('That link is either invalid or expired.', category='danger')
    return flask.redirect(flask.url_for('welcome'))

  form = UserActivateForm(obj=user_db)
  if form.validate_on_submit():
    form.populate_obj(user_db)
    user_db.password_hash = util.password_hash(user_db, form.password.data)
    user_db.token = util.uuid()
    user_db.verified = True
    user_db.put()
    return auth.signin_user_db(user_db)

  return flask.render_template(
    'user/user_activate.html',
    title='Activate Account',
    html_class='user-activate',
    user_db=user_db,
    form=form,
  )


###############################################################################
# User Merge
###############################################################################
class UserMergeForm(flask_wtf.FlaskForm):
  user_key = wtforms.StringField('User Key', [wtforms.validators.DataRequired()])
  user_keys = wtforms.StringField('User Keys', [wtforms.validators.DataRequired()])
  username = wtforms.StringField('Username', [wtforms.validators.Optional()])
  name = wtforms.StringField(
    'Name (merged)',
    [wtforms.validators.DataRequired()], filters=[util.strip_filter],
  )
  email = wtforms.StringField(
    'Email (merged)',
    [wtforms.validators.Optional(), wtforms.validators.Email()],
    filters=[util.email_filter],
  )


@app.route('/admin/user/merge/', methods=['GET', 'POST'])
@auth.admin_required
def user_merge():
  user_keys = util.param('user_keys', list)
  if not user_keys:
    flask.abort(422)
  user_db_keys = [ndb.Key(urlsafe=k) for k in user_keys]
  user_dbs = ndb.get_multi(user_db_keys)
  if len(user_dbs) < 2:
    flask.abort(400)

  user_dbs.sort(key=lambda user_db: user_db.created)
  merged_user_db = user_dbs[0]
  auth_ids = []
  permissions = []
  is_admin = False
  is_active = False
  for user_db in user_dbs:
    auth_ids.extend(user_db.auth_ids)
    permissions.extend(user_db.permissions)
    is_admin = is_admin or user_db.admin
    is_active = is_active or user_db.active
    if user_db.key.urlsafe().decode() == util.param('user_key'):
      merged_user_db = user_db

  auth_ids = sorted(list(set(auth_ids)))
  permissions = sorted(list(set(permissions)))
  merged_user_db.permissions = permissions
  merged_user_db.admin = is_admin
  merged_user_db.active = is_active
  merged_user_db.verified = False

  form_obj = copy.deepcopy(merged_user_db)
  form_obj.user_key = merged_user_db.key.urlsafe().decode()
  form_obj.user_keys = ','.join(user_keys)

  form = UserMergeForm(obj=form_obj)
  if form.validate_on_submit():
    form.populate_obj(merged_user_db)
    merged_user_db.auth_ids = auth_ids
    merged_user_db.put()

    deprecated_keys = [k for k in user_db_keys if k != merged_user_db.key]
    merge_user_dbs(merged_user_db, deprecated_keys)
    return flask.redirect(
      flask.url_for('user_update', user_id=merged_user_db.key.id()),
    )

  return flask.render_template(
    'user/user_merge.html',
    title='Merge members',
    html_class='user-merge',
    user_dbs=user_dbs,
    merged_user_db=merged_user_db,
    form=form,
    auth_ids=auth_ids,
    api_url=flask.url_for('api.admin.user.list'),
  )


@ndb.transactional(xg=True)
def merge_user_dbs(user_db, deprecated_keys):
  # TODO: Merge possible user data before handling deprecated users
  deprecated_dbs = ndb.get_multi(deprecated_keys)
  for deprecated_db in deprecated_dbs:
    deprecated_db.auth_ids = []
    deprecated_db.active = False
    deprecated_db.verified = False
    if not deprecated_db.username.startswith('_'):
      deprecated_db.username = '_%s' % deprecated_db.username
  ndb.put_multi(deprecated_dbs)
