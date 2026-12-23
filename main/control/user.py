import copy
import datetime

from google.appengine.ext import ndb
import flask
import flask_wtf
import wtforms

import auth
import chess_club
import club_mail
import clubs
import countries
import config
import eggs
import member_views
import model
import my_year
import races
import slam_store
import task
import tour
import util

from main import app
from .my_year import players_of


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
  tree_year = my_year.tree_year(slam_store.today())
  return flask.render_template(
    'user/user_list.html',
    html_class='user-list',
    title='Members',
    user_dbs=member_views.apply(user_dbs, view, order),
    total=len(user_dbs),
    player_view=member_views.player_view(view),
    addable_dbs=member_views.addable(user_dbs, view),
    view=view,
    order=order,
    main_chips=main_chips,
    attention_chips=attention_chips,
    attention_keys=[key for key, _, _, _ in member_views.ATTENTION],
    sorts=member_views.SORTS,
    group_label=member_views.group_label if order == 'smart' else None,
    query=util.param('email') or '',
    # While it's on: a tree that opens the year of whoever has one, with its
    # lights on once they looked at it (my_year.py).
    tree_year=tree_year,
    tree_keys=players_of(tree_year),
    # And a compass next to whoever took the tour of the clubs (tour.py).
    eggs=eggs,
    mark_tour=slam_store.today() <= tour.MARK_UNTIL,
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
    [wtforms.validators.DataRequired()],
    filters=[util.strip_filter],
  )
  nickname = wtforms.StringField(
    'Nickname',
    [wtforms.validators.DataRequired()],
    filters=[util.strip_filter],
  )
  email = wtforms.StringField(
    'Email',
    [wtforms.validators.Optional(), wtforms.validators.Email()],
    filters=[util.email_filter],
  )
  phone = wtforms.StringField(
    'Phone (WhatsApp)',
    [
      wtforms.validators.Optional(),
      wtforms.validators.Regexp(
        util._phone_re, message='Digits with an optional +, e.g. +3069xxxxxxxx.'
      ),
    ],
    filters=[util.phone_filter],
    description='Members only: ranked players, founders and admins see a WhatsApp button.',
  )
  birthday = wtforms.DateField(
    'Birthday',
    [wtforms.validators.Optional()],
    description='Signed-in members see the day and month. The year stays with them and the admins.',
  )
  country = wtforms.SelectField(
    'Country of residence',
    choices=countries.choices(),
    validate_choice=False,
    description='Public only as a flag on the Chess page (/clubs/chess/).',
  )
  admin = wtforms.BooleanField(model.User.admin._verbose_name)
  active = wtforms.BooleanField(model.User.active._verbose_name)
  founder = wtforms.BooleanField(model.User.founder._verbose_name)
  named_poures = wtforms.BooleanField(model.User.named_poures._verbose_name)
  race = wtforms.SelectField(
    'Warcraft III race',
    choices=races.choices(),
    validate_choice=False,
  )
  owns = wtforms.SelectMultipleField(
    model.User.owns._verbose_name,
    choices=clubs.choices(),
    validate_choice=False,
  )
  prospect = wtforms.BooleanField(model.User.prospect._verbose_name)
  clubs = wtforms.SelectMultipleField(
    model.User.clubs._verbose_name,
    choices=clubs.choices(),
    validate_choice=False,
    description='Tennis is the ranking: tick it to put them on, untick it to take them off (matches and Elo stay).',
  )
  chess = wtforms.StringField(
    'chess.com username',
    [wtforms.validators.Optional()],
    filters=[util.chess_filter],
    description='Matched with the games on /clubs/chess/ (Chess club only).',
  )
  permissions = wtforms.SelectMultipleField(
    model.User.permissions._verbose_name,
    filters=[util.sort_filter],
  )

  _permission_choices = set()

  def __init__(self, *args, **kwds):
    super().__init__(*args, **kwds)
    self.permissions.choices = [(p, p) for p in sorted(UserUpdateForm._permission_choices)]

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


def new_title(user_db):
  """Title for the create page: 'New tennis player' from "Add player"."""
  for view in member_views.PLAYER_VIEWS.values():
    if view['club'] in (user_db.clubs or []):
      return 'New %s' % view['one']
  return 'New User'


@app.route('/admin/user/create/', methods=['GET', 'POST'])
@app.route('/admin/user/<int:user_id>/update/', methods=['GET', 'POST'])
@auth.admin_required
def user_update(user_id=0):
  if user_id:
    user_db = model.User.get_by_id(user_id)
  else:
    user_db = model.User(name='', username='', elo=float(config.START_ELO))
    # "Add player" on a club's players list starts them in that club.
    club = member_views.player_view(flask.request.args.get('view'))
    if club:
      user_db.clubs = clubs.clean([club['club']])
  if not user_db:
    flask.abort(404)

  # ?back=player: "Edit" on a player page sends the admin back there.
  from_player = (
    bool(user_db.key)
    and (flask.request.args.get('back') or flask.request.form.get('back')) == 'player'
  )

  form = UserUpdateForm(obj=user_db)
  email_locked = user_db.email_locked
  if email_locked:
    # Off the form, so nothing posted can change it.
    del form.email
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
    elif (
      not email_locked
      and form.email.data
      and form.email.data != user_db.email
      and not model.User.is_email_available(form.email.data, user_db.key)
    ):
      form.email.errors.append('Another member already has this email.')
    else:
      is_new = not user_db.key
      was_player = user_db.is_player
      old_email = user_db.email
      form.populate_obj(user_db)
      if not email_locked and (user_db.active or user_db.email != old_email):
        # The admin's word is enough until they sign in with Google.
        user_db.verified = bool(user_db.email)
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
      user_db.race = races.clean(user_db.race, races.can_have(user_db.clubs))
      if auth.current_user_key() == user_db.key:
        user_db.admin = True
        user_db.active = True
      user_db.put()
      if user_db.named_poures:
        take_name_off_others(user_db)
      take_clubs_off_others(user_db)
      if was_player != is_player:
        task.task_calculate_rank()
      if is_new:
        # Their page has the invitation to send next.
        flask.flash(
          '%s is added. The invitation is at the bottom of this page.'
          % (user_db.nickname or user_db.name),
          category='success',
        )
        return flask.redirect(
          flask.url_for('user_update', user_id=user_db.key.id(), _anchor='emails')
        )
      # Opened from the player page: back there (under the new username if
      # it changed).
      if from_player:
        return flask.redirect(flask.url_for('player_profile', username=user_db.username))
      return flask.redirect(
        flask.url_for(
          'user_list',
        )
      )

  return flask.render_template(
    'user/user_update.html',
    title=user_db.name or new_title(user_db),
    eggs=eggs,
    html_class='user-update',
    form=form,
    user_db=user_db,
    email_locked=email_locked,
    from_player=from_player,
    admin_mails=club_mail.admin_mails(user_db) if user_db.key else [],
    clubs=clubs.CLUBS,
    races=races.RACES,
    warcraft=clubs.WARCRAFT,
    chess=clubs.CHESS,
    name_holder=name_holder(user_db),
    club_owners=club_owners(user_db),
    countries=countries.NATIVE,
    today=datetime.date.today(),
    api_url=flask.url_for('api.admin.user', user_key=user_db.key.urlsafe().decode())
    if user_db.key
    else '',
  )


###############################################################################
# Emails to a member, one button each (club_mail.ADMIN_MAILS)
###############################################################################
@app.route('/admin/user/<int:user_id>/email/<kind>/', methods=['POST'])
@auth.admin_required
def user_email(user_id, kind):
  user_db = model.User.get_by_id(user_id)
  titles = {key: title for key, title, _, _ in club_mail.ADMIN_MAILS}
  if not user_db or kind not in titles:
    flask.abort(404)
  if not flask_wtf.FlaskForm().validate_on_submit():
    flask.abort(400)
  who = user_db.nickname or user_db.name
  blocker = club_mail.queue_admin_mail(user_db, kind)
  if blocker:
    flask.flash('%s not sent to %s. %s' % (titles[kind], who, blocker), category='warning')
  else:
    flask.flash('%s on its way to %s.' % (titles[kind], user_db.email), category='success')
  back = 'player' if flask.request.form.get('back') == 'player' else None
  return flask.redirect(flask.url_for('user_update', user_id=user_id, back=back, _anchor='emails'))


###############################################################################
# User Merge
###############################################################################
class UserMergeForm(flask_wtf.FlaskForm):
  user_key = wtforms.StringField('User Key', [wtforms.validators.DataRequired()])
  user_keys = wtforms.StringField('User Keys', [wtforms.validators.DataRequired()])
  username = wtforms.StringField('Username', [wtforms.validators.Optional()])
  name = wtforms.StringField(
    'Name (merged)',
    [wtforms.validators.DataRequired()],
    filters=[util.strip_filter],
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
  # Once one of them has signed in with Google the email is locked: the kept
  # member's own, or else the one that came with the sign-in.
  google_dbs = [u for u in user_dbs if u.email_locked]
  email_locked = bool(google_dbs)
  if email_locked:
    google_dbs.sort(key=lambda u: (not u.verified, u.key != merged_user_db.key))
    merged_user_db.email = google_dbs[0].email
    merged_user_db.verified = google_dbs[0].verified

  form_obj = copy.deepcopy(merged_user_db)
  form_obj.user_key = merged_user_db.key.urlsafe().decode()
  form_obj.user_keys = ','.join(user_keys)

  form = UserMergeForm(obj=form_obj)
  if email_locked:
    del form.email
  if form.validate_on_submit():
    form.populate_obj(merged_user_db)
    if not email_locked:
      merged_user_db.verified = bool(merged_user_db.email)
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
    email_locked=email_locked,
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
