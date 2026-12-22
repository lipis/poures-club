"""Club owners run their club's members (Lipis, 2026-12-19: "Title + runs
members"): add or remove members. Founders do the same for every club but
Tennis (clubs.runs). Tennis is the ranking, so the Tennis owner
puts members on it (which lifts Prospect) or takes them off. Matches and Elo
stay with the admin."""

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


ACTIONS = ('add', 'remove')


def can_manage(user_db, key):
  return bool(user_db) and bool(user_db.admin or clubs.runs(user_db, key))


def club_for(key):
  for club in clubs.CLUBS:
    if club[0] == key:
      return club
  return None


def apply_action(member_db, key, action):
  """Change one member; returns True when the ranking needs a recount.
  Tennis is the ranking: adding to Tennis puts them on it, removing takes
  them off (their matches and Elo stay)."""
  tennis = key == clubs.TENNIS
  if action == 'add' and key not in member_db.club_tags_keys():
    if tennis:
      member_db.put_on_ranking()
      return True
    member_db.clubs = clubs.clean(list(member_db.clubs) + [key], owns=member_db.owns)
  elif action == 'remove' and key not in (member_db.owns or []):
    # Owners always stay in the club they own.
    if tennis:
      if member_db.is_player:
        member_db.take_off_ranking()
        return True
      return False
    member_db.clubs = clubs.clean([c for c in member_db.clubs if c != key], owns=member_db.owns)
  return False


@app.route('/club/<key>/')
def club_manage_old(key):
  """Where the manage page lived before the clubs moved to /clubs/."""
  return flask.redirect(flask.url_for('club_manage', key=key), 301)


@app.route('/clubs/<key>/manage/', methods=['GET', 'POST'])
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

  tennis = key == clubs.TENNIS
  # Founders first, Prospects last; Tennis goes by the ranking.
  member_dbs = clubs.member_order(
    model.User.query(model.User.active == True),  # noqa: E712
    rank=(lambda db: (not db.is_player, db.rank or config.MAX_PLAYERS)) if tennis else None,
  )
  inside = [db for db in member_dbs if key in db.club_tags_keys()]
  outside = [db for db in member_dbs if key not in db.club_tags_keys()]
  owner_db = clubs.owners([db for db in member_dbs if db.owns]).get(key)

  return flask.render_template(
    'club_manage.html',
    html_class='club-manage',
    title=i18n.gettext('Διαχείριση: {club}', club=i18n.gettext(club[2])),
    club=club,
    tennis=tennis,
    form=form,
    owner_db=owner_db,
    members=inside,
    outside=outside,
  )
