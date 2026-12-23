from google.appengine.ext import ndb
import flask
import flask_wtf
import wtforms

import importlib
import re
import zlib

import auth
import challenges
import club_mail
import config
import eggs
import former
import i18n
import match_cache
import match_split
import model
import push
import slam_store
import task
import util

from main import app


###############################################################################
# List
###############################################################################
@app.route('/match/')
def match_list():
  match_dbs, match_cursor = model.Match.get_dbs()
  return flask.render_template(
    'match/match_list.html',
    html_class='match-list',
    title='Match List',
    match_dbs=match_dbs,
    next_url=util.generate_next_url(match_cursor),
    api_url=flask.url_for('api.match.list'),
  )


###############################################################################
# View
###############################################################################
@app.route('/match/<int:match_id>/')
def match_view(match_id):
  match_db = model.Match.get_by_id(match_id)
  if not match_db:
    flask.abort(404)
  # A deleted member's matches stay: they show as "Former member".
  player1_db, player2_db = former.members([match_db.player1_key, match_db.player2_key])
  logger_db = match_db.user_key.get() if match_db.user_key else None
  name1, name2 = player1_db.nickname, player2_db.nickname
  sets1, sets2 = match_db.player1_sets, match_db.player2_sets
  title = '%s %d-%d %s' % (name1, sets1, sets2, name2)
  description = i18n.gettext(
    '{title}, σε {surface} στις {date}. Elo: {a} {d1}, {b} {d2}.',
    title=title,
    surface=i18n.surface_name(match_db.surface).lower(),
    date=i18n.format_date(match_db.date),
    a=name1,
    b=name2,
    d1='%+d' % round(match_db.elo1_diff),
    d2='%+d' % round(match_db.elo2_diff),
  )

  # Their rivalry: which meeting this was, and the set score up to today.
  h2h_dbs, wins1, wins2 = importlib.import_module('control.h2h').h2h_record(player1_db, player2_db)
  meetings = sorted(h2h_dbs, key=lambda m: (m.date, m.created))
  meeting = next((i + 1 for i, m in enumerate(meetings) if m.key == match_db.key), 0)

  # The rest of that day's matches, in the order they were played.
  same_day_dbs = [
    m for m in match_cache.matches() if m.date == match_db.date and m.key != match_db.key
  ]
  same_day_dbs.reverse()
  ndb.get_multi({k for m in same_day_dbs for k in (m.player1_key, m.player2_key) if k})

  parts = story_parts(match_db, player1_db, player2_db, wins1, wins2, len(meetings))
  version = story_version(parts, player1_db, player2_db)
  return flask.render_template(
    'match/match_view.html',
    html_class='match-page',
    title=title,
    description=description,
    og_image=flask.url_for(
      'og_match',
      match_id=match_id,
      v='%s-%s'
      % (
        match_db.modified.strftime('%Y%m%d%H%M%S') if match_db.modified else 0,
        importlib.import_module('control.player').share_version(player1_db, player2_db),
      ),
    ),
    og_image_alt=title,
    match_db=match_db,
    has_bagel=eggs.is_on(auth.current_user_db() if auth.is_logged_in() else None)
    and eggs.bagel(match_db),
    player1_db=player1_db,
    player2_db=player2_db,
    logger_db=logger_db
    if logger_db and logger_db.key not in (player1_db.key, player2_db.key)
    else None,
    wins1=wins1,
    wins2=wins2,
    meeting=meeting,
    meetings=len(meetings),
    match_dbs=same_day_dbs,
    share_url=(config.CANONICAL_ROOT if config.PRODUCTION else flask.request.url_root.rstrip('/'))
    + flask.request.path,
    story_url=story_url(match_db, version),
    story_download=story_url(match_db, version, download=1),
    story_file=story_file(player1_db, player2_db),
  )


###############################################################################
# The story picture
###############################################################################
def story_parts(match_db, player1_db, player2_db, wins1, wins2, meetings):
  """What the story picture of a match says, in the reader's language: all
  that match_story.story() takes but the photos and the address. The winner
  stands on the far side of the net."""
  sets1, sets2 = match_db.player1_sets, match_db.player2_sets

  def player(player_db, diff, won):
    diff = int(round(diff))
    elo = 'Elo %s' % ('+%d' % diff if diff > 0 else '%d' % diff)
    line = '#%d · %s' % (player_db.place, elo) if player_db.place else elo
    return dict(name=player_db.nickname, line=line, won=won)

  slam = importlib.import_module('control.slam').slam_label(match_db)
  winner_key = match_db.player1_key if sets1 > sets2 else match_db.player2_key
  champion = bool(slam and slam['final'] and sets1 != sets2 and slam['champion_key'] == winner_key)
  return dict(
    far=player(player1_db, match_db.elo1_diff, sets1 > sets2),
    near=player(player2_db, match_db.elo2_diff, sets2 > sets1),
    score=(sets1, sets2),
    surface=match_db.surface,
    facts='%s · %s' % (i18n.surface_name(match_db.surface), i18n.format_date(match_db.date)),
    rivalry=i18n.gettext('Μεταξύ τους {a}–{b} σετ', a=wins1, b=wins2)
    if meetings > 1
    else i18n.gettext('Ο πρώτος τους αγώνας'),
    slam=dict(name=slam['name'], round=slam['round']) if slam else None,
    win=i18n.gettext('Πρωταθλητής') if champion else i18n.gettext('Νίκη'),
    brand=config.BRAND_NAME,
  )


def story_version(parts, player1_db, player2_db):
  """Changes whenever the story picture would look different: its words, or
  a photo. For the address of the picture, so that a browser keeps its copy
  until then."""
  seen = '%r|%s' % (
    sorted(parts.items(), key=lambda item: item[0]),
    importlib.import_module('control.player').share_version(player1_db, player2_db),
  )
  return '%08x' % (zlib.crc32(seen.encode('utf-8')) & 0xFFFFFFFF)


def story_url(match_db, version, **kwargs):
  return flask.url_for(
    'match_story', match_id=match_db.key.id(), lang=i18n.get_lang(), v=version, **kwargs
  )


def story_file(player1_db, player2_db):
  """The name the story picture is saved under."""
  names = [util.slugify(player_db.nickname or '') for player_db in (player1_db, player2_db)]
  return '%s.png' % ('-'.join(name for name in names if name) or 'match')


@app.route('/match/<int:match_id>/story.png')
def match_story(match_id):
  """The story picture of a match (match_story.py): tall, for an Instagram
  story. lang: the language it is written in (else the reader's); download:
  sent as a file to keep."""
  import avatars
  import match_story as story

  match_db = model.Match.get_by_id(match_id)
  if not match_db:
    flask.abort(404)
  if flask.request.args.get('lang') in i18n.LANGUAGES:
    flask.g.lang = flask.request.args.get('lang')
  player1_db, player2_db = former.members([match_db.player1_key, match_db.player2_key])
  h2h_dbs, wins1, wins2 = importlib.import_module('control.h2h').h2h_record(player1_db, player2_db)
  parts = story_parts(match_db, player1_db, player2_db, wins1, wins2, len(h2h_dbs))
  photos = avatars.many([player1_db, player2_db])
  for side, player_db in (('far', player1_db), ('near', player2_db)):
    parts[side]['photo'] = photos.get(player_db.key.id()) if player_db.key else None
  data = story.story(link=re.sub(r'^www\.', '', flask.request.host), **parts)
  response = flask.make_response(data)
  response.headers['Content-Type'] = 'image/png'
  # The address changes with the picture (v), so a copy can be kept long.
  response.headers['Cache-Control'] = 'public, max-age=%d' % (
    86400 if flask.request.args.get('v') else 300
  )
  if flask.request.args.get('download'):
    response.headers['Content-Disposition'] = 'attachment; filename="%s"' % story_file(
      player1_db, player2_db
    )
  return response


###############################################################################
# Admin List
###############################################################################
@app.route('/admin/match/')
@auth.admin_required
def admin_match_list():
  match_dbs, match_cursor = model.Match.get_dbs(
    order=util.param('order') or '-modified',
  )
  user_keys = set()
  for match_db in match_dbs:
    user_keys.update(
      k for k in (match_db.player1_key, match_db.player2_key, match_db.user_key) if k
    )
  users = dict((db.key, db) for db in ndb.get_multi(list(user_keys)) if db)
  return flask.render_template(
    'match/admin_match_list.html',
    html_class='admin-match-list',
    title='Matches',
    match_dbs=match_dbs,
    users=users,
    next_url=util.generate_next_url(match_cursor),
    api_url=flask.url_for('api.admin.match.list'),
  )


###############################################################################
# Admin Update
###############################################################################


class MatchUpdateAdminForm(flask_wtf.FlaskForm):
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
    [wtforms.validators.Optional()],
  )
  player2_sets = wtforms.IntegerField(
    model.Match.player2_sets._verbose_name,
    [wtforms.validators.Optional()],
  )
  comments = wtforms.TextAreaField(
    model.Match.comments._verbose_name,
    [wtforms.validators.Optional(), wtforms.validators.Length(max=500)],
    filters=[util.strip_filter],
  )


@app.route('/admin/match/create/', methods=['GET', 'POST'])
@app.route('/admin/match/<int:match_id>/update/', methods=['GET', 'POST'])
@auth.admin_required
def admin_match_update(match_id=0):
  if match_id:
    match_db = model.Match.get_by_id(match_id)
  else:
    match_db = model.Match(user_key=auth.current_user_key())

  if not match_db:
    flask.abort(404)

  form = MatchUpdateAdminForm(obj=match_db)

  user_dbs, user_cursor = model.User.get_dbs(limit=-1)
  form.player1_key.choices = [(c.key.urlsafe().decode(), c.name) for c in user_dbs]
  form.player2_key.choices = [(c.key.urlsafe().decode(), c.name) for c in user_dbs]
  if flask.request.method == 'GET' and not form.errors:
    form.player1_key.data = (
      match_db.player1_key.urlsafe().decode() if match_db.player1_key else None
    )
    form.player2_key.data = (
      match_db.player2_key.urlsafe().decode() if match_db.player2_key else None
    )

  if form.validate_on_submit():
    old_date = match_db.date if match_db.key else None
    is_new = not match_db.key
    form.player1_key.data = (
      ndb.Key(urlsafe=form.player1_key.data) if form.player1_key.data else None
    )
    form.player2_key.data = (
      ndb.Key(urlsafe=form.player2_key.data) if form.player2_key.data else None
    )
    form.populate_obj(match_db)
    match_db.put()
    task.task_calculate_day(match_db.date, old_date)
    if is_new:
      # Admin work: no emails, only phone notifications (club_mail.match_logged).
      club_mail.queue_match_logged(match_db)
      push.queue_club_match(match_db)
      challenges.match_logged(match_db)
    else:
      push.queue_match_changed(match_db, auth.current_user_key())
    # A new match of two players due to meet in the Slam counts for it; an
    # edited one stays as it was (the Slam page has the switch).
    in_slam = slam_store.safely(
      slam_store.match_saved, match_db, True if is_new else None, delay=club_mail.MATCH_DELAY
    )
    if in_slam:
      flask.flash('Counts for %s.' % in_slam[0].name, category='info')
    return flask.redirect(flask.url_for('admin_match_list', order='-modified'))

  return flask.render_template(
    'match/admin_match_update.html',
    title='Edit match' if match_db.key else 'New match',
    html_class='admin-match-update',
    form=form,
    match_db=match_db,
    back_url_for='admin_match_list',
    api_url=flask.url_for(
      'api.admin.match', match_key=match_db.key.urlsafe().decode() if match_db.key else ''
    ),
  )


###############################################################################
# Admin Delete
###############################################################################
@app.route('/admin/match/<int:match_id>/delete/', methods=['POST'])
@auth.admin_required
def admin_match_delete(match_id):
  match_db = model.Match.get_by_id(match_id)
  if not match_db:
    flask.abort(404)
  match_db.key.delete()
  task.task_calculate_day(match_db.date)
  slam_store.safely(slam_store.match_deleted, match_id, delay=club_mail.MATCH_DELAY)
  flask.flash('Match deleted.', category='success')
  return flask.redirect(flask.url_for('admin_match_list'))


###############################################################################
# Admin Split: old matches longer than best of five
###############################################################################
def too_long_dbs():
  """Matches with more sets than one best of five, newest first."""
  return [
    m
    for m in reversed(match_cache.matches())
    if match_split.too_long(m.player1_sets, m.player2_sets)
  ]


def split_match(match_db, split):
  """Turn match_db into len(split) matches on the same day. The match itself
  keeps the first score (and its comments); the rest are new matches with
  the same players, surface and logger. Returns the new matches, or None if
  the split doesn't add up or a part isn't a best of five."""
  sets1, sets2 = match_db.player1_sets or 0, match_db.player2_sets or 0
  if (
    not split or len(split) < 2 or split not in [list(s) for s in match_split.options(sets1, sets2)]
  ):
    return None
  new_dbs = [
    model.Match(
      user_key=match_db.user_key,
      date=match_db.date,
      player1_key=match_db.player1_key,
      player2_key=match_db.player2_key,
      surface=match_db.surface,
      player1_sets=a,
      player2_sets=b,
    )
    for a, b in split[1:]
  ]
  match_db.player1_sets, match_db.player2_sets = split[0]
  ndb.put_multi([match_db] + new_dbs)
  # A Slam match keeps counting, and so do its new parts while it's open.
  in_slam = slam_store.safely(slam_store.linked_anywhere, match_db.key.id())
  for part_db in [match_db] + new_dbs:
    slam_store.safely(
      slam_store.match_saved, part_db, None if part_db is match_db else bool(in_slam)
    )
  return new_dbs


@app.route('/admin/match/split/')
@auth.admin_required
def admin_match_split():
  match_dbs = too_long_dbs()
  users = dict(
    (db.key, db)
    for db in ndb.get_multi(list({k for m in match_dbs for k in (m.player1_key, m.player2_key)}))
    if db
  )
  rows = [
    dict(
      match_db=m,
      player1=users.get(m.player1_key),
      player2=users.get(m.player2_key),
      options=match_split.options(m.player1_sets, m.player2_sets),
    )
    for m in match_dbs
  ]
  return flask.render_template(
    'match/admin_match_split.html',
    html_class='admin-match-split',
    title='Split long matches',
    rows=rows,
    label=match_split.label,
  )


@app.route('/admin/match/<int:match_id>/split/', methods=['POST'])
@auth.admin_required
def admin_match_split_one(match_id):
  match_db = model.Match.get_by_id(match_id)
  if not match_db:
    flask.abort(404)
  split = match_split.parse(flask.request.form.get('split'))
  if split_match(match_db, split) is None:
    flask.flash("That split doesn't fit: pick one of the options.", category='danger')
    return flask.redirect(flask.url_for('admin_match_split'))
  task.task_calculate_day(match_db.date)
  flask.flash(
    'Split %s into %s on %s.'
    % (
      '%d-%d' % (sum(a for a, _ in split), sum(b for _, b in split)),
      match_split.label(split),
      match_db.date,
    ),
    category='success',
  )
  return flask.redirect(flask.url_for('admin_match_split'))


@app.route('/admin/match/split/all/', methods=['POST'])
@auth.admin_required
def admin_match_split_all():
  """Split every too long match with the suggested split, in one go."""
  count = 0
  dates = []
  for cached_db in too_long_dbs():
    match_db = cached_db.key.get()  # fresh copy, not the cached one
    if not match_db or not match_split.too_long(match_db.player1_sets, match_db.player2_sets):
      continue
    if (
      split_match(match_db, match_split.suggest(match_db.player1_sets, match_db.player2_sets))
      is not None
    ):
      count += 1
      dates.append(match_db.date)
  if dates:
    task.task_calculate_day(min(dates))
  flask.flash('Split %d %s.' % (count, 'match' if count == 1 else 'matches'), category='success')
  return flask.redirect(flask.url_for('admin_match_split'))
