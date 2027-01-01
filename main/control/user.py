import copy
from datetime import datetime

from google.appengine.ext import ndb
import flask
import flask_wtf
import wtforms

import academy_calls
import academy_friends
import annex_guests
import academy_store
import admins
import auth
import blackboard
import branch_talk
import bulldogs
import chess_club
import clubs
import countries
import config
import diplomas
import eggs
import garmin_club
import google_contacts
import i18n
import invites
import meetups
import member_views
import model
import my_year
import off_tour
import outings
import packs
import pacts
import poker_address
import poker_house
import poker_online
import poker_persona
import races
import sauna
import secret_pages
import slam_store
import stream_store
import summit_crew
import support
import task
import teams
import thoughts
import tour
import training
import util

from main import app
from .contact_pick import Picker
from .contact_pick import Row
from .diplomas import academy_people
from .my_year import players_of


###############################################################################
# New sign-ups, a badge in the header
###############################################################################
def new_sign_ups():
  """For the header: how many came in with Google in the last days, for the
  admins only. Never breaks a page."""
  try:
    if not (auth.is_logged_in() and auth.current_user_db().admin):
      return 0
    since = member_views.new_since()
    user_dbs = {}
    for prop in (model.User.created, model.User.connected):
      user_dbs.update((db.key, db) for db in model.User.query(prop >= since))
    return sum(1 for db in user_dbs.values() if member_views.is_new(db))
  except Exception:
    app.logger.exception('user.new_sign_ups failed')
    return 0


app.jinja_env.globals['new_sign_ups'] = new_sign_ups


###############################################################################
# User List
###############################################################################
def academy_keys():
  """Whoever the page of the Academy has by name, None while it is closed (member_views.py)."""
  if not diplomas.needed():
    return None
  return {person.worker.key for person in academy_people()}


@app.route('/admin/user/')
@auth.admin_required
def user_list():
  # A club is a few dozen people: load them all, then views, counts and
  # sorting happen in member_views (no paging, no extra indexes).
  user_dbs = model.User.query().fetch()
  view = member_views.pick_view(flask.request.args)
  order = member_views.pick_sort(flask.request.args.get('order'))
  staff = academy_keys()
  main_chips, attention_chips = member_views.chips(user_dbs, staff)
  tree_year = my_year.tree_year(slam_store.today())
  in_view = member_views.apply(user_dbs, view, order, staff)
  return flask.render_template(
    'user/user_list.html',
    html_class='user-list',
    title='Members',
    user_dbs=in_view,
    # Hidden until somebody types: the search is always for everybody (site/list-search.ts).
    other_dbs=member_views.others(user_dbs, in_view, order),
    total=len(user_dbs),
    player_view=member_views.player_view(view),
    addable_dbs=member_views.addable(user_dbs, view),
    to_tennis=invites.states(clubs.TENNIS, datetime.utcnow()),
    view=view,
    order=order,
    main_chips=main_chips,
    attention_chips=attention_chips,
    attention_keys=[key for key, _, _, _ in member_views.ATTENTION],
    sorts=member_views.SORTS,
    group_label=member_views.labels(view, staff) if order == 'smart' else None,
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
  nickname = wtforms.StringField(
    'Username',
    [wtforms.validators.DataRequired()],
    filters=[util.strip_filter],
  )
  name = wtforms.StringField(
    'Name',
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
      util.phone_validator(
        'Not a phone number. Outside Greece it needs its country code, e.g. +44…'
      ),
    ],
    filters=[util.phone_filter],
    description='Members only: ranked players, founders, admins and the owners of their clubs see a WhatsApp button.',
  )
  birthday = wtforms.DateField(
    'Birthday',
    [wtforms.validators.Optional()],
    description='Members see the day and month. The year stays with them and the admins.',
  )
  country = wtforms.SelectField(
    'Country of residence',
    choices=countries.choices(),
    validate_choice=False,
    description='Only they and the admins see it.',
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
  clubs = wtforms.SelectMultipleField(
    model.User.clubs._verbose_name,
    choices=clubs.choices(),
    validate_choice=False,
    description='To put right who is where, or for somebody who has never signed in: nobody is asked. The rest get in with a request that the owner of the club says yes to. Tennis is the ranking, and whoever comes off it keeps their matches and Elo.',
  )
  chess = wtforms.StringField(
    'chess.com username',
    [wtforms.validators.Optional()],
    filters=[util.chess_filter],
    description='Matched with the games on /clubs/chess/ (Chess club only).',
  )
  garmin = wtforms.StringField(
    'Garmin Connect',
    [wtforms.validators.Optional()],
    filters=[garmin_club.id_filter],
    description='The end of their Garmin profile link, or the whole link. Marathon, Cycling and Trails clubs only; their records show after the next Garmin pull.',
  )
  poker_site = wtforms.RadioField(
    'Plays poker online',
    choices=[(key, name) for key, _, name in poker_online.SITES],
    validate_choice=False,
  )
  poker_username = wtforms.StringField(
    'Name at the table',
    [wtforms.validators.Optional()],
    filters=[poker_online.username_filter],
    description='Poker club only, for the eyes of its members. One site and one name: empty it to take it off.',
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


def admin_dbs():
  return model.User.query(model.User.admin == True).fetch()


def admins_refusal(user_db, form):
  """Why the edit form can't be saved: two admins at least, three at most."""
  if auth.current_user_key() == user_db.key:
    return ''  # nobody takes it off themselves
  is_on = bool(form.active.data and form.admin.data)
  return admins.refusal(admin_dbs(), {user_db.key: (is_on, is_on and user_db.email_locked)})


def named_by_others(user_db):
  """The other members who have the tag of whoever came up with the name: one at most."""
  query = model.User.query(model.User.named_poures == True)
  return [other_db for other_db in query if other_db.key != user_db.key]


def take_name_off_others(user_db):
  """It moves, never doubles."""
  others = named_by_others(user_db)
  for other_db in others:
    other_db.named_poures = False
  ndb.put_multi(others)


def chess_spelling(form, user_db):
  """Check the username on chess.com and keep their spelling, and the flag they have there
  if they have none here yet; False if missing."""
  account = chess_club.lookup(form.chess.data)
  if account:
    form.chess.data = account.name
    user_db.chess_flag = user_db.chess_flag or account.flag or ''
  return bool(account)


class MemberPicker(Picker, name='member'):
  """All of a new member, or what is missing from one we have. Whoever is a member
  already is never typed in again: their name leads to their own page."""

  in_english = True

  def __init__(self):
    self.members = google_contacts.Members(model.User.query())
    self.nobody = model.User()

  @staticmethod
  def may_pick():
    me = auth.current_user_db()
    return bool(me and me.admin)

  def row(self, contact):
    user_db = self.members.who(contact)
    if user_db:
      news = self.members.news(contact, user_db) if user_db.active else {}
      user_id = user_db.key.id()
      url = flask.url_for('user_update', user_id=user_id) if news else ''
      return Row(news, '@' + user_db.nickname, user_id, url)
    nickname = self.members.nickname_for(contact)
    return Row(
      {
        'nickname': model.User.free_name(nickname, self.members.taken),
        'name': contact.name,
        'country': contact.country,
        **self.members.news(contact, self.nobody),
      }
    )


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
  if user_db.outsider:  # there is much less to them
    return flask.redirect(flask.url_for('box_desk', user_id=user_id))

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
    elif form.chess.data and form.chess.data != user_db.chess and not chess_spelling(form, user_db):
      form.chess.errors.append('No such player on chess.com.')
    elif form.garmin.data and not garmin_club.is_valid_id(form.garmin.data):
      form.garmin.errors.append('Not a Garmin Connect profile link.')
    elif form.garmin.data and not model.User.is_garmin_available(form.garmin.data, user_db.key):
      form.garmin.errors.append('Another member already has this Garmin profile.')
    elif form.poker_username.data and poker_online.problem(form.poker_username.data):
      form.poker_username.errors.append('Not a name at a poker table.')
    elif form.poker_username.data and not model.User.is_poker_username_available(
      form.poker_site.data, form.poker_username.data, user_db.key
    ):
      form.poker_username.errors.append('Another member already has this name there.')
    elif problem := model.User.name_problem(form.nickname.data, user_db.key):
      form.nickname.errors.append(i18n.EN[problem])
    elif (
      not email_locked
      and form.email.data
      and form.email.data != user_db.email
      and not model.User.is_email_available(form.email.data, user_db.key)
    ):
      form.email.errors.append('Another member already has this email.')
    elif refused := admins_refusal(user_db, form):
      form.admin.errors = [refused]
    else:
      was_player = user_db.is_player
      old_email = user_db.email
      form.poker_site.data, form.poker_username.data = poker_online.answer(
        user_db, form.poker_site.data, form.poker_username.data
      )
      form.populate_obj(user_db)
      user_db.rename(form.nickname.data)
      if not email_locked and (user_db.active or user_db.email != old_email):
        # The admin's word is enough until they sign in with Google.
        user_db.verified = bool(user_db.email)
      # Whoever runs a club stays in it: that is changed in Departments.
      user_db.clubs = clubs.clean(user_db.clubs, owns=user_db.owns)
      if not set(clubs.GARMIN) & set(user_db.clubs):
        user_db.garmin = ''
      if clubs.POKER not in user_db.clubs:
        user_db.poker_site = user_db.poker_username = ''
      # Tennis is the ranking: ticking it puts them on, unticking takes them
      # off (their matches and Elo stay).
      is_player = user_db.is_player
      if was_player and not is_player:
        user_db.take_off_ranking()
      user_db.country = countries.clean(user_db.country)
      user_db.race = races.clean(user_db.race, races.can_have(user_db.clubs))
      if auth.current_user_key() == user_db.key:
        user_db.admin = True
        user_db.active = True
      user_db.put()
      # The admin put them in: they are at no door of these any more.
      invites.forget([user_db.key.id()], user_db.club_tags_keys())
      if user_db.named_poures:
        take_name_off_others(user_db)
      if was_player != is_player:
        task.task_calculate_rank()
      # Opened from the player page: back there, wherever it is by now.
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
    # The club's players list a new one was added from.
    new_view=not user_db.key and flask.request.args.get('view'),
    clubs=clubs.CLUBS,
    races=races.RACES,
    warcraft=clubs.WARCRAFT,
    chess=clubs.CHESS,
    garmin_clubs=clubs.GARMIN,
    poker=clubs.POKER,
    poker_sites=poker_online.SITES,
    name_holder=next(iter(named_by_others(user_db)), None),
    countries=countries.NATIVE,
    today=slam_store.today(),
    api_url=flask.url_for('api.admin.user', user_key=user_db.key.urlsafe().decode())
    if user_db.key
    else '',
  )


###############################################################################
# User Merge
###############################################################################
class UserMergeForm(flask_wtf.FlaskForm):
  user_key = wtforms.StringField('User Key', [wtforms.validators.DataRequired()])
  user_keys = wtforms.StringField('User Keys', [wtforms.validators.DataRequired()])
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

  is_on = is_admin and is_active
  after = {db.key: (False, False) for db in user_dbs}
  after[merged_user_db.key] = (is_on, is_on and any(db.email_locked for db in user_dbs))
  refused = admins.refusal(admin_dbs(), after)
  if refused:
    flask.flash(refused, category='danger')
    return flask.redirect(flask.url_for('user_list', view='admins'))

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
    poker_house.forget([k.id() for k in deprecated_keys], kept=merged_user_db.key.id())
    poker_address.forget([k.id() for k in deprecated_keys], kept=merged_user_db.key.id())
    poker_persona.forget([k.id() for k in deprecated_keys], kept=merged_user_db.key.id())
    merge_user_dbs(merged_user_db, deprecated_keys)
    academy_store.forget()
    teams.move(merged_user_db.key, deprecated_keys)
    academy_calls.forget(deprecated_keys, kept=merged_user_db.key)
    outings.forget(deprecated_keys, kept=merged_user_db.key)
    sauna.forget(deprecated_keys, kept=merged_user_db.key)
    blackboard.forget(deprecated_keys, kept=merged_user_db.key)
    academy_friends.forget(deprecated_keys, kept=merged_user_db.key)
    bulldogs.move(merged_user_db.key, deprecated_keys)
    meetups.move(merged_user_db.key, deprecated_keys)
    packs.move(merged_user_db.key, deprecated_keys)
    secret_pages.move(merged_user_db.key, deprecated_keys)
    summit_crew.move(merged_user_db.key, deprecated_keys)
    off_tour.move(merged_user_db.key, deprecated_keys)
    annex_guests.merge(merged_user_db.key.id(), [k.id() for k in deprecated_keys])
    branch_talk.forget(deprecated_keys, kept=merged_user_db.key)
    support.forget(deprecated_keys, kept=merged_user_db.key)
    thoughts.forget(deprecated_keys, kept=merged_user_db.key)
    pacts.forget(deprecated_keys, kept=merged_user_db.key)
    model.Backstage.forget(deprecated_keys, kept=merged_user_db.key)
    stream_store.forget([k.id() for k in deprecated_keys], kept=merged_user_db.key.id())
    task.task_calculate_rank()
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
  """Closes the accounts that were merged into user_db. Their clubs and whatever they
  run (branches.py) move to the kept member."""
  # TODO: Merge the rest of the user data (matches) too
  user_db = user_db.key.get()
  deprecated_dbs = ndb.get_multi(deprecated_keys)
  for deprecated_db in deprecated_dbs:
    user_db.owns = clubs.clean(list(user_db.owns) + list(deprecated_db.owns))
    user_db.clubs = clubs.clean(list(user_db.clubs) + list(deprecated_db.clubs), owns=user_db.owns)
    deprecated_db.owns = []
    user_db.owns_smash = user_db.owns_smash or deprecated_db.owns_smash
    deprecated_db.owns_smash = False
    if deprecated_db.academy and not user_db.academy:
      user_db.academy = deprecated_db.academy
      user_db.academy_tennis = deprecated_db.academy_tennis
    deprecated_db.academy, deprecated_db.academy_tennis = '', False
    user_db.branches = list(dict.fromkeys([*user_db.branches, *deprecated_db.branches]))
    user_db.rules_read = {**deprecated_db.rules_read, **user_db.rules_read}
    training.merge(user_db, deprecated_db)
    deprecated_db.branches = []
    user_db.summits = user_db.summits or deprecated_db.summits
    deprecated_db.summits = ''
    deprecated_db.clubs = []
    deprecated_db.auth_ids = []
    deprecated_db.active = False
    deprecated_db.verified = False
    # Their username is free again, and what the code has for them goes with the person.
    user_db.code_name = user_db.code_name or deprecated_db.code_name
    deprecated_db.code_name = ''
    if not deprecated_db.username.startswith('_'):
      deprecated_db.username = '_%s' % deprecated_db.username
  ndb.put_multi(deprecated_dbs + [user_db])
  invites.forget([key.id() for key in deprecated_keys])
  invites.forget([user_db.key.id()], user_db.club_tags_keys())
