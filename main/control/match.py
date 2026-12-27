from google.appengine.ext import ndb
import flask

import importlib
import re
import zlib

import auth
import config
import eggs
import former
import i18n
import match_cache
import model
import util

from main import app
from .rally import rally_of


###############################################################################
# List
###############################################################################
@app.route('/match/')
def match_list():
  """Every match, which is what the homepage shows in full."""
  home = 'club_tennis' if importlib.import_module('control.club_home').tab() else 'welcome'
  return flask.redirect(flask.url_for(home, all=1))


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
  me_db = auth.current_user_db() if auth.is_logged_in() else None
  mine = me_db and me_db.key in (player1_db.key, player2_db.key)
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
    has_bagel=eggs.is_on(me_db) and eggs.bagel(match_db),
    rally=rally_of(me_db) if mine else None,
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
    share_url=util.site_root() + flask.request.path,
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
