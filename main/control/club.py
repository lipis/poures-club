# coding: utf-8
"""Club owners run their club's members (Lipis, 2026-12-19: "Title + runs
members"): add or remove members and, for tennis, make or retire players and
lift Prospect. Matches and Elo stay with the admin."""

import flask
import flask_wtf
import wtforms

import auth
import clubs
import config
import i18n
import model
import task

from main import app


class ClubMemberForm(flask_wtf.FlaskForm):
  user_id = wtforms.IntegerField()
  action = wtforms.StringField()


ACTIONS = ('add', 'remove', 'player', 'retire', 'welcome')


def can_manage(user_db, key):
  return bool(user_db) and (user_db.admin or key in (user_db.owns or []))


def club_for(key):
  for club in clubs.CLUBS:
    if club[0] == key:
      return club
  return None


def apply_action(member_db, key, action):
  """Change one member; returns True when the ranking needs a recount."""
  is_player = 'player' in member_db.permissions
  if action == 'add':
    member_db.clubs = clubs.clean(list(member_db.clubs) + [key], player=is_player, owns=member_db.owns)
  elif action == 'remove':
    # Players can't leave tennis (Elo): they are retired instead. Owners
    # always stay in the club they own.
    if key == clubs.TENNIS and is_player:
      return False
    member_db.clubs = clubs.clean([c for c in member_db.clubs if c != key], player=is_player, owns=member_db.owns)
  elif action == 'player' and key == clubs.TENNIS and not is_player:
    member_db.permissions = sorted(set(member_db.permissions) | {'player'})
    member_db.clubs = clubs.clean(member_db.clubs, player=True, owns=member_db.owns)
    member_db.prospect = False
    return True
  elif action == 'retire' and key == clubs.TENNIS and is_player:
    # Same as the admin taking them off the ranking: matches and Elo stay.
    member_db.permissions = [p for p in member_db.permissions if p != 'player']
    member_db.clubs = clubs.clean([c for c in member_db.clubs if c != clubs.TENNIS], owns=member_db.owns)
    member_db.rank = config.MAX_PLAYERS ** 2
    return True
  elif action == 'welcome' and key == clubs.TENNIS:
    member_db.prospect = False
  return False


@app.route('/club/<key>/', methods=['GET', 'POST'])
@auth.login_required
def club_manage(key):
  club = club_for(key)
  if not club:
    flask.abort(404)
  me = auth.current_user_db()
  if not can_manage(me, key):
    flask.abort(403)

  form = ClubMemberForm()
  if form.validate_on_submit():
    member_db = model.User.get_by_id(form.user_id.data or 0)
    if not member_db or form.action.data not in ACTIONS:
      flask.abort(400)
    recount = apply_action(member_db, key, form.action.data)
    member_db.put()
    if recount:
      task.task_calculate_rank()
    return flask.redirect(flask.url_for('club_manage', key=key) + '#m%d' % member_db.key.id())

  member_dbs = sorted(
    (db for db in model.User.query(model.User.active == True)),
    key=lambda db: (db.nickname or db.name or '').lower(),
  )
  inside = [db for db in member_dbs if key in db.club_tags_keys()]
  outside = [db for db in member_dbs if key not in db.club_tags_keys()]
  tennis = key == clubs.TENNIS
  wants = [db for db in inside if tennis and 'player' not in db.permissions]
  players = [db for db in inside if tennis and 'player' in db.permissions]
  others = [db for db in inside if not tennis]
  owner_db = clubs.owners([db for db in member_dbs if db.owns]).get(key)

  return flask.render_template(
    'club_manage.html',
    html_class='club-manage',
    title=i18n.gettext(u'Διαχείριση: {club}', club=i18n.gettext(club[2])),
    club=club,
    tennis=tennis,
    form=form,
    owner_db=owner_db,
    wants=wants,
    players=players,
    others=others,
    outside=outside,
  )
