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
import instagram
import invites
import meetings
import model
import poker_online
import poker_store
import push
import slam_store
import util
import watches

from main import app
from . import watch
from .club import say_in
from .instagram import valid_name


###############################################################################
# Profile: one page that shows your details and lets you change them
###############################################################################
class ProfileUpdateForm(flask_wtf.FlaskForm):
  nickname = wtforms.StringField(
    'Username', [wtforms.validators.DataRequired()], filters=[util.strip_filter]
  )
  name = wtforms.StringField(
    model.User.name._verbose_name,
    [wtforms.validators.DataRequired()],
    filters=[util.strip_filter],
    description='Στη σελίδα σου.',
  )
  phone = wtforms.StringField(
    'Κινητό (WhatsApp)',
    [
      wtforms.validators.Optional(),
      util.phone_validator('Γράψε το κινητό σου, π.χ. 69xxxxxxxx ή +44…'),
    ],
    filters=[util.phone_filter],
    description='Μόνο για τα μέλη των Πουρέδων, για να σε βρίσκουν στο WhatsApp. Δεν φαίνεται δημόσια.',
  )
  birthday = wtforms.DateField(
    model.User.birthday._verbose_name,
    [wtforms.validators.Optional()],
    description='Τα μέλη βλέπουν μόνο τη μέρα και τον μήνα. Η χρονιά μένει κρυφή.',
  )
  instagram = wtforms.StringField(
    model.User.instagram._verbose_name,
    [wtforms.validators.Optional(), valid_name],
    filters=[util.strip_filter],
    description='Το βλέπουν όλοι στη σελίδα σου, και είναι έτοιμο για tag σε κάθε Story με εσένα. Αν το σβήσεις, δεν βλέπεις ούτε κουμπιά Story.',
  )
  country = wtforms.RadioField(
    model.User.country._verbose_name,
    choices=countries.choices(),
    default=countries.DEFAULT,
    validate_choice=False,
  )
  chess = wtforms.StringField(
    model.User.chess._verbose_name,
    [wtforms.validators.Optional()],
    filters=[util.chess_filter],
    description='Για να μπουν οι παρτίδες σου στη σελίδα του σκακιού.',
  )
  watch = wtforms.RadioField(
    choices=[(key, name) for key, _, name in watches.SOURCES], validate_choice=False
  )
  garmin = wtforms.StringField(
    model.User.garmin._verbose_name,
    [wtforms.validators.Optional()],
    filters=[garmin_club.id_filter],
  )
  poker_site = wtforms.RadioField(
    model.User.poker_site._verbose_name,
    choices=[(key, name) for key, _, name in poker_online.SITES],
    validate_choice=False,
  )
  poker_username = wtforms.StringField(
    model.User.poker_username._verbose_name,
    [wtforms.validators.Optional()],
    filters=[poker_online.username_filter],
    description='Όπως το βλέπουν οι άλλοι παίχτες. Εδώ το βλέπουν μόνο τα μέλη του club.',
  )
  race = wtforms.RadioField(
    model.User.race._verbose_name,
    choices=races.choices(),
    validate_choice=False,
  )


def check_chess(name, user_db):
  """(chess.com username, error): spelled as on chess.com, or what is wrong
  with it. Whoever has no flag for chess yet gets the one of that account on user_db,
  which the caller saves. Also for the box on the Chess page (control/club_join.py)."""
  if not name:
    return name, None
  if not util.is_valid_chess(name):
    return name, i18n.gettext('Δεν μοιάζει με όνομα του chess.com.')
  if not model.User.is_chess_available(name, user_db.key):
    return name, i18n.gettext('Αυτό το όνομα το έχει βάλει ήδη άλλο μέλος.')
  if name != user_db.chess:
    # Check it on chess.com and keep their spelling (e.g. Chris-Top).
    account = chess_club.lookup(name)
    if not account:
      return name, i18n.gettext('Δεν βρήκαμε αυτό το όνομα στο chess.com.')
    name = account.name
    user_db.chess_flag = user_db.chess_flag or account.flag or ''
  return name, None


def check_garmin(garmin_id, user_db):
  """What is wrong with a Garmin Connect id, or None."""
  if garmin_id and not garmin_club.is_valid_id(garmin_id):
    return i18n.gettext('Δεν μοιάζει με σύνδεσμο προφίλ του Garmin Connect.')
  if garmin_id and not model.User.is_garmin_available(garmin_id, user_db.key):
    return i18n.gettext('Αυτό το προφίλ το έχει βάλει ήδη άλλο μέλος.')
  return None


def check_poker_username(site, username, user_db):
  """What is wrong with a name on a poker site, or None."""
  if not username:
    return None
  error = poker_online.problem(username)
  if error:
    return i18n.gettext(error)
  if not model.User.is_poker_username_available(site, username, user_db.key):
    return i18n.gettext('Αυτό το όνομα το έχει βάλει ήδη άλλο μέλος.')
  return None


@app.route('/profile/', methods=['GET', 'POST'])
@auth.login_required
def profile():
  """The clubs are not in the form: a tap on one is saved at once (tap_club())."""
  user_db, now = auth.current_user_db(), datetime.datetime.utcnow()
  stands = invites.stands(user_db, now)
  # In them or at their door: what is typed for the rest goes.
  theirs = [key for key in clubs.KEYS if stands[key].how in ('in', 'waits')]
  form = ProfileUpdateForm(obj=user_db)
  if user_db.instagram_no:
    form.instagram.description = 'Έχεις πει όχι, και γι’ αυτό δεν βλέπεις ούτε κουμπιά Story. Γράψε το όνομά σου και μπαίνει παντού.'
  if user_db.world_open:
    form.birthday.description = (
      'Τα μέλη βλέπουν τη μέρα και τον μήνα. Τη χρονιά τη δείχνεις εσύ, αφού έχεις ανοίξει τον κόσμο'
      ' σου στο «Τα πάντα ρει».'
    )

  if form.validate_on_submit():
    if form.birthday.data and not util.is_valid_birthday(form.birthday.data):
      form.birthday.errors.append(i18n.gettext('Έλεγξε την ημερομηνία.'))
    form.chess.data, error = check_chess(form.chess.data, user_db)
    if error:
      form.chess.errors.append(error)
    error = check_garmin(form.garmin.data, user_db)
    if error:
      form.garmin.errors.append(error)
    # Out of Poker the name goes, whatever it was: an error would have no box to show in.
    if clubs.POKER in theirs:
      error = check_poker_username(form.poker_site.data, form.poker_username.data, user_db)
      if error:
        form.poker_username.errors.append(error)
    error = model.User.name_problem(form.nickname.data, user_db.key)
    if error:
      form.nickname.errors.append(i18n.gettext(error))

    if not form.errors:
      had_garmin, had_watch = user_db.garmin, user_db.watch
      form.poker_site.data, form.poker_username.data = poker_online.answer(
        user_db, form.poker_site.data, form.poker_username.data
      )
      user_db.instagram_no = instagram.says_no(user_db, form.instagram.data)
      form.populate_obj(user_db)
      user_db.rename(form.nickname.data)
      user_db.lang = i18n.get_lang()
      user_db.country = countries.clean(user_db.country)
      if clubs.CHESS not in theirs:
        user_db.chess = ''
      if not set(clubs.GARMIN) & set(theirs):
        user_db.garmin = ''
      # Picked, but with nothing from there yet: as it was.
      if not watch.has(user_db, user_db.watch):
        user_db.watch = had_watch
      if clubs.POKER not in theirs:
        user_db.poker_site = user_db.poker_username = ''
      user_db.race = races.clean(user_db.race, races.can_have(user_db.club_tags_keys()))
      user_db.put()
      # Back from a file, the last pulls went without them.
      push.queue_garmin(user_db, had_garmin if had_watch == watches.GARMIN else '')
      flask.flash(i18n.gettext('Αποθηκεύτηκε.'), category='success')
      # It opens the doors they are waiting at.
      say_in(invites.bring_key(user_db, now))
      # Show them their page with the changes, not the form again.
      return flask.redirect(flask.url_for('player_profile', username=user_db.username))

  return flask.render_template(
    'profile/profile.html',
    title='Το προφίλ μου',
    html_class='profile-view',
    form=form,
    user_db=user_db,
    clubs=poker_store.known_clubs(user_db),
    tennis=clubs.TENNIS,
    chess=clubs.CHESS,
    warcraft=clubs.WARCRAFT,
    garmin_clubs=clubs.GARMIN,
    poker=clubs.POKER,
    poker_sites=poker_online.SITES,
    stands=stands,
    has_key=lambda key: invites.has_key(user_db, key),
    to_local=meetings.to_local,
    garmin_missing=watch.garmin_missing(user_db),
    watch_file=watch.file_of(user_db),
    watch_waits=watch.waiting(user_db),
    brought=watch.just_brought(),
    races=races.RACES,
    countries=countries.NATIVE,
    today=slam_store.today(),
    # Phone notifications: every active member (club matches for all, bets
    # and Slams for the players).
    push_key=push.public_key() if user_db.active else '',
  )


@app.route('/profile/username/')
@auth.account_required
def username_check():
  """Asked while somebody types a username (site/username.ts): what the address of their
  page will be, and what is wrong with it if it can't be. user: the id of whoever it is
  for, or 0 for somebody new, when an admin types it. l: the language of that page."""
  me, user_id = auth.account_db(), flask.request.args.get('user', type=int)
  user_key = me.key
  if me.admin and user_id is not None:
    user_key = ndb.Key(model.User, user_id) if user_id else None
  name = util.strip_filter(flask.request.args.get('name'))
  problem = model.User.name_problem(name, user_key) if name else None
  with i18n.speaking(flask.request.args.get('l') or i18n.get_lang()):
    response = flask.jsonify(
      link=model.User.link_of(name), problem=i18n.gettext(problem) if problem else ''
    )
  response.headers['Cache-Control'] = 'private, no-store'
  return response


class ProfileAutoForm(flask_wtf.FlaskForm):
  pass  # only the CSRF token


@app.route('/profile/auto/', methods=['POST'])
@auth.login_required
def profile_auto():
  """One tap on the profile page, saved at once: a club (also at the end of the
  tour), the country, the Warcraft race or where their records come from."""
  if not ProfileAutoForm().validate_on_submit():
    flask.abort(400)
  name = flask.request.form.get('name')
  value = flask.request.form.get('value') or ''
  if name == 'clubs':
    how = tap_club(auth.current_user_db(), value, on=bool(flask.request.form.get('on')))
    if not how:
      flask.abort(400)
    return flask.jsonify(saved=True, club=how)
  user_key = auth.current_user_key()
  if not save_tap(user_key, name, value):
    flask.abort(400)
  if name == 'watch':
    push.queue_garmin(user_key.get(use_cache=False), '')
  return flask.jsonify(saved=True)


def tap_club(user_db, key, on):
  """On is a knock at the club's door, off takes it back or leaves the club. Returns
  how they stand with it now (invites.Stand), None for what a tap can't do."""
  is_in, now = invites.is_member(user_db, key), datetime.datetime.utcnow()
  # The Agents call you, nobody asks a locked club, and only whoever runs the ranking
  # takes a player off it.
  if key not in clubs.KEYS or (on and (key in clubs.BY_INVITATION or clubs.is_locked(key))):
    return None
  if is_in and not on:
    if key == clubs.TENNIS:
      return None
    user_db = leave_club(user_db.key, key)
  elif on:
    invites.knock(key, user_db, now)
    user_db = user_db.key.get(use_cache=False)
  else:
    invites.walk_away(key, user_db, now)
  return invites.stand(user_db, key, invites.of(user_db, key, now), now).how


@ndb.transactional()
def leave_club(user_key, key):
  """What was typed for it (the chess.com name) stays, in case it was a slip."""
  user_db = user_key.get(use_cache=False)
  user_db.clubs = clubs.clean(set(user_db.clubs) - {key}, owns=user_db.owns)
  user_db.put()
  return user_db


@ndb.transactional(xg=True)
def save_tap(user_key, name, value):
  user_db = user_key.get(use_cache=False)
  if not user_db:
    return False
  if name == 'country':
    user_db.country = countries.clean(value)
  elif name == 'race':
    user_db.race = races.clean(value, races.can_have(user_db.clubs))
  elif name == 'watch':
    # Only to a place that has something of theirs, or they'd leave the rankings.
    if not watch.has(user_db, value):
      return False
    user_db.watch = value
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
