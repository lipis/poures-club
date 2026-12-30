from google.appengine.ext import ndb
from datetime import datetime
from datetime import timedelta
import flask
import flask_wtf
import wtforms

import auth
import club_notify
import config
import former
from i18n import gettext as _
import live_store
import match_cache
import model
import slam_notify
import slam_store
import slams
import task
import util

from . import live

from main import app


###############################################################################
# Helpers
###############################################################################
def edit_days():
  """Days players can fix their matches, the match day included (0 = admins only)."""
  return config.EDIT_DAYS


def edit_since():
  """Oldest match date players can still fix: with 3, a match played on
  Monday can be fixed until Wednesday. Older ones are admin only."""
  return slam_store.today() - timedelta(edit_days() - 1)


def is_recent(match_db, since=None):
  """Played within the edit window. Matches older than that are admin only,
  however recently they were logged."""
  since = since or edit_since()
  return bool(match_db.date and match_db.date >= since)


def is_mine(match_db, user_key):
  return user_key in (match_db.player1_key, match_db.player2_key, match_db.user_key)


def can_change_match(match_db, user_db=None):
  """Admins can change any match. Players can change a match they played in
  or logged, if it was played in the last config.EDIT_DAYS days."""
  user_db = user_db or auth.current_user_db()
  if not user_db or not user_db.key:
    return False, _('Μόνο οι παίχτες του αγώνα μπορούν να τον αλλάξουν.')
  if user_db.admin:
    return True, None
  if not user_db.is_player or not is_mine(match_db, user_db.key):
    return False, _('Μόνο οι παίχτες του αγώνα μπορούν να τον αλλάξουν.')
  if edit_days() <= 0 or not is_recent(match_db):
    return False, _('Ο αγώνας είναι παλιός. Μίλα με κάποιον admin για να τον αλλάξεις.')
  return True, None


def can_edit_match(match_db):
  """For templates: show the edit button only where it will work."""
  user_db = auth.current_user_db()
  # Nearly all the matches of a list are old ones, and that's the quick part.
  if user_db and not user_db.admin and not is_recent(match_db):
    return False
  return can_change_match(match_db, user_db)[0]


def my_recent_matches(user_db):
  """Matches the player can still fix: played in or logged by them, and
  played in the edit window. Newest first."""
  if not user_db or not user_db.key or edit_days() <= 0:
    return []
  me = user_db.key
  since = edit_since()
  match_dbs = []
  # From the shared copy of every match (oldest first): no datastore query,
  # and only the last few days are looked at.
  for match_db in reversed(match_cache.matches()):
    if not match_db.date or match_db.date < since:
      break
    if is_mine(match_db, me):
      match_dbs.append(match_db)
  return match_dbs


app.jinja_env.globals.update(can_edit_match=can_edit_match, edit_days=edit_days)


###############################################################################
# Update
###############################################################################
class MatchUpdateForm(flask_wtf.FlaskForm):
  date = wtforms.DateField(
    model.Match.date._verbose_name,
    [wtforms.validators.DataRequired()],
  )
  player1_key = wtforms.SelectField(
    model.Match.player1_key._verbose_name,
    [wtforms.validators.DataRequired()],
    choices=[],
  )
  player2_key = wtforms.SelectField(
    model.Match.player2_key._verbose_name,
    [wtforms.validators.DataRequired()],
    choices=[],
  )
  surface = wtforms.SelectField(
    model.Match.surface._verbose_name,
    [wtforms.validators.DataRequired()],
    choices=[(c, c.title()) for c in model.Match.surface._choices],
  )
  player1_sets = wtforms.IntegerField(
    model.Match.player1_sets._verbose_name,
    [wtforms.validators.Optional(), wtforms.validators.NumberRange(min=0)],
  )
  player2_sets = wtforms.IntegerField(
    model.Match.player2_sets._verbose_name,
    [wtforms.validators.Optional(), wtforms.validators.NumberRange(min=0)],
  )
  comments = wtforms.TextAreaField(
    model.Match.comments._verbose_name,
    [wtforms.validators.Optional(), wtforms.validators.Length(max=500)],
    filters=[util.strip_filter],
  )


@app.route('/submit/', methods=['GET', 'POST'])
@app.route('/<int:match_id>/update/', methods=['GET', 'POST'])
@auth.player_required
def match_submit(match_id=0):
  old_date = None
  # "Log the match" on a Slam's page says which Slam it is for: it matters
  # when the same two players are due to meet in another one as well.
  slam_id = flask.request.values.get('slam_id', type=int)
  # From Admin > Forgotten matches: the live match that it is about.
  forgotten_db = forgotten()
  if match_id:
    match_db = model.Match.get_by_id(match_id)
    if not match_db:
      return flask.abort(404)
    old_date = match_db.date
    allowed, message = can_change_match(match_db)
    if not allowed:
      flask.flash(message, category='danger')
      return flask.redirect(flask.url_for('welcome'))
  else:
    match_db = model.Match(
      user_key=auth.current_user_key(),
      date=slam_store.match_day(),
      player1_key=auth.current_user_key(),
      player1_sets=0,
      player2_sets=0,
    )
    # The surface they picked last time they logged a match (hard if never),
    # and the opponent from the last match they played.
    match_db.surface = auth.current_user_db().last_surface or 'hard'
    me = auth.current_user_key()
    last_dbs = match_cache.player_matches(me)[:1]
    if last_dbs:
      last_db = last_dbs[0]
      match_db.player2_key = (
        last_db.player2_key if last_db.player1_key == me else last_db.player1_key
      )
    # "Log the match" on the Slam page names the opponent.
    versus = flask.request.args.get('vs', type=int)
    if versus and versus != me.id():
      match_db.player2_key = ndb.Key(model.User, versus)
    if forgotten_db:
      match_db.player1_key, match_db.player2_key = forgotten_db.player_keys
      match_db.date = slam_store.local_date(forgotten_db.created)
      match_db.surface = forgotten_db.surface
      match_db.player1_sets, match_db.player2_sets = live_store.score_of(forgotten_db).sets_won

  form = MatchUpdateForm(obj=match_db)

  user_dbs = model.User.players()
  # An old match can be of somebody who is no longer a player, or a member.
  here = {u.key for u in user_dbs}
  for key in (match_db.player1_key, match_db.player2_key) if match_id else ():
    if key not in here:
      user_dbs.append(former.member(key))
  # Active players by rank first, then everyone else by name.
  max_players = config.MAX_PLAYERS
  user_dbs = sorted(
    user_dbs,
    key=lambda u: (
      0 if u.rank and u.rank < max_players else 1,
      u.rank or max_players,
      (u.nickname or u.name or '').lower(),
    ),
  )
  player_choices = [
    {
      'key': u.key.urlsafe().decode(),
      'nickname': u.nickname or u.name,
      'name': u.name,
      'avatar': u.avatar_url_size(96),
      'rank': u.rank if u.rank and u.rank < max_players else None,
      'active': bool(u.rank and u.rank < max_players),
    }
    for u in user_dbs
  ]
  form.player1_key.choices = [(c.key.urlsafe().decode(), c.name) for c in user_dbs]
  form.player2_key.choices = [(c.key.urlsafe().decode(), c.name) for c in user_dbs]
  if flask.request.method == 'GET' and not form.errors:
    form.player1_key.data = (
      match_db.player1_key.urlsafe().decode() if match_db.player1_key else None
    )
    form.player2_key.data = (
      match_db.player2_key.urlsafe().decode() if match_db.player2_key else None
    )

  # They are playing right now: the match goes live instead of being saved (Lipis,
  # 2026-12-30), and the sets are those that they have so far.
  is_now = not match_id and bool(flask.request.form.get('now'))
  if form.validate_on_submit():
    form.player1_sets.data = form.player1_sets.data or 0
    form.player2_sets.data = form.player2_sets.data or 0
    if form.date.data > slam_store.today():
      form.date.errors.append(_('Δεν γίνεται μελλοντική ημερομηνία'))
    if form.player1_key.data == form.player2_key.data:
      form.player2_key.errors.append(_('Διάλεξε διαφορετικό παίχτη'))
    if form.player1_sets.data == form.player2_sets.data == 0 and not is_now:
      form.player2_sets.errors.append(_('Δεν γίνεται 0 - 0'))
    # Three sets win a best of five: no more than that for a player, and no 3-3.
    sets = sorted([form.player1_sets.data, form.player2_sets.data])
    if sets[1] > config.MAX_SETS or sets[0] == config.MAX_SETS:
      form.player2_sets.errors.append(_('Το πολύ best of five: αν συνεχίσατε, είναι νέος αγώνας'))
    if not form.errors:
      form.player1_key.data = (
        ndb.Key(urlsafe=form.player1_key.data) if form.player1_key.data else None
      )
      form.player2_key.data = (
        ndb.Key(urlsafe=form.player2_key.data) if form.player2_key.data else None
      )
      form.populate_obj(match_db)
      # Two players who are due to meet in the Slam: it counts for it, unless
      # they took the tick off (a friendly). Without the box on the form an
      # edit leaves it as it was.
      if flask.request.form.get('slam_box'):
        counts = bool(flask.request.form.get('slam'))
      else:
        counts = None if match_id else True
      if is_now:
        return go_live(match_db, slam_id, counts)
      if match_id:
        match_db.put()
        live_store.put_right(match_db, live_store.by_of(auth.current_user_db()))
        task.task_calculate_day(match_db.date, old_date)
        in_slam = slam_store.safely(
          slam_store.match_saved, match_db, counts, delay=club_notify.MATCH_DELAY, prefer=slam_id
        )
      else:
        match_db, in_slam = write_down(match_db, counts, slam_id, forgotten_db)
      flask.flash(
        _('Ο αγώνας καταγράφηκε. Η βαθμολογία ενημερώνεται σε λίγα δευτερόλεπτα.'),
        category='success',
      )
      if in_slam:
        flask.flash(slam_notify.saved_text(in_slam), category='info')
      if forgotten_db:
        return flask.redirect(flask.url_for('admin_forgotten'))
      return flask.redirect(flask.url_for('welcome', match_id=match_db.key.id()))

  title = 'Νέος αγώνας'
  if match_id:
    title = '%s vs %s' % (
      former.member(match_db.player1_key).nickname,
      former.member(match_db.player2_key).nickname,
    )
  return flask.render_template(
    'match/match_submit.html',
    title=title,
    html_class='match-register',
    form=form,
    match_db=match_db,
    player_choices=player_choices,
    today=slam_store.today(),
    max_sets=config.MAX_SETS,
    slam_box=slam_box(match_id, slam_id),
    slam_id=slam_id,
    forgotten_id=forgotten_db.key.id() if forgotten_db else None,
    was_live=bool(live_store.live_of(match_db)),
    is_now=is_now or (not match_id and bool(flask.request.args.get('now'))),
  )


def go_live(match_db, slam_id, counts):
  """The match of the form, as they play it: the two, the surface, the sets so far and whether
  it is for the Slam. Whoever filled it in goes on to its buttons."""
  user_db = auth.current_user_db()
  remember_surface(user_db.key, match_db.surface)
  # Somebody with three sets has won a best of five, and nobody has while they play.
  sets = [
    min(won or 0, config.MAX_SETS - 1) for won in (match_db.player1_sets, match_db.player2_sets)
  ]
  keys = [match_db.player1_key, match_db.player2_key]
  live_db = live.open_live(user_db, keys, match_db.surface, slam_id, counts, sets)
  return flask.redirect(flask.url_for('live_chair', ref=live_db.ref))


def forgotten():
  """The live match that an admin follows up in the form, from Admin > Forgotten matches, or
  None."""
  live_id = flask.request.values.get('forgotten', type=int)
  return model.LiveMatch.get_by_id(live_id) if live_id and auth.current_user_db().admin else None


def write_down(match_db, counts, slam_id=None, live_db=None):
  """A new match, from the form or from a Slam's page. If the two had it live and nobody
  counted it to its end, this is how it ended. live_db: the one that an admin says it is.
  Returns (match_db, the Slam place it counted for)."""
  user_db = auth.current_user_db()
  by = live_store.by_of(user_db)
  left_db = live_store.written_down(match_db, datetime.utcnow(), live_db)
  if left_db:
    match_db, in_slam, _error = live_store.finish(left_db, by, match_db, counts, slam_id)
    remember_surface(user_db.key, match_db.surface)
    return match_db, in_slam
  match_db.put()
  # After the match, which writes on both players too.
  remember_surface(user_db.key, match_db.surface)
  live_store.tell_saved(match_db)
  live_store.answered(match_db, by, live_db)
  task.task_calculate_day(match_db.date)
  return match_db, live_store.count_for_slam(match_db, counts, slam_id)


def slam_box(match_id, prefer=None):
  """For the box on the form that says "this one counts for the Slam":
  the pairs who are due to meet, each with the Slam and its round and the
  day from which their matches count, and whether the match being edited
  counts already. None when no Slam is being played. A Slam and the Finals
  can be on side by side: two players due to meet in both get the one their
  match would count for (slam_store.match_saved): the one whose page they
  came from (prefer, its id), else the first drawn."""
  found = slam_store.safely(slam_store.for_match_form, match_id, prefer)
  if not found:
    return None

  def urlsafe(user_id):
    return ndb.Key(model.User, user_id).urlsafe().decode()

  pairs = []
  seen = set()
  for slam_db, slam_pairs, rounds, linked in found:
    since = slam_store.first_day(slam_db).isoformat()
    for a, b, round_index in slam_pairs:
      if frozenset((a, b)) in seen:
        continue
      seen.add(frozenset((a, b)))
      label, blanks = slams.round_label(rounds, round_index)
      pairs.append(
        dict(
          keys=[urlsafe(a), urlsafe(b)], round=_(label, **blanks), name=slam_db.name, since=since
        )
      )
  return dict(
    pairs=pairs,
    # A new match counts unless they say it's a friendly; an old one counts
    # only if it does already.
    checked=not match_id or any(linked for _slam_db, _pairs, _rounds, linked in found),
  )


@ndb.transactional()
def remember_surface(user_key, surface):
  # Read fresh in a transaction so a rating update isn't overwritten.
  user_db = user_key.get()
  if user_db and user_db.last_surface != surface:
    user_db.last_surface = surface
    user_db.put()


###############################################################################
# Delete
###############################################################################
@app.route('/<int:match_id>/delete/', methods=['POST'])
@auth.player_required
def match_delete(match_id):
  match_db = model.Match.get_by_id(match_id)
  if not match_db:
    return flask.abort(404)
  allowed, message = can_change_match(match_db)
  if not allowed:
    flask.flash(message, category='danger')
    return flask.redirect(flask.url_for('welcome'))
  back = flask.redirect(flask.url_for('admin_forgotten' if forgotten() else 'welcome'))
  live_db = live_store.live_of(match_db)
  if live_db:
    # Its broadcast goes too, and both can come back.
    live.delete(live_db, auth.current_user_db(), with_match=True)
    return back
  match_db.key.delete()
  task.task_calculate_day(match_db.date)
  slam_store.safely(slam_store.match_deleted, match_id, delay=club_notify.MATCH_DELAY)
  flask.flash(_('Το ματς διαγράφτηκε.'), category='success')
  return back
