from google.appengine.ext import ndb
import flask

import importlib
import re
import zlib

import auth
import avatars
import bet_places
import bets
import eggs
import former
import greek
import headlines
import i18n
import live_score
import live_store
import match_cache
import match_photos
import match_story
import model
import og_image
import press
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

  me_db = auth.current_user_db() if auth.is_logged_in() else None
  mine = me_db and me_db.key in (player1_db.key, player2_db.key)
  score_replay = importlib.import_module('control.score_replay')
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
    replay=score_replay.of_match(match_db),
    share_url=util.site_root() + flask.request.path,
    story=story_of(match_db),
  )


###############################################################################
# The story picture
###############################################################################
PHOTOS = 3  # on it at most
SPECIAL = {'title', 'bet', 'bet_lost', 'bet_draw'}  # headlines.LINES of a special edition


def issue_of(match_db):
  """The newspaper has come out once for every match there was, this one included."""
  order = match_cache.match_order(match_db)
  return sum(match_cache.match_order(db) <= order for db in match_cache.matches())


def sets_of(match_db):
  """The games of each set, the winner's first, if somebody kept the score of it live."""
  live_db = match_db.live_key.get() if match_db.live_key else None
  if not live_db:
    return []
  score = live_store.score_of(live_db)
  side = 0 if live_db.player1_key == match_db.player1_key else 1
  if (score.sets_won[side], score.sets_won[1 - side]) != (
    match_db.player1_sets,
    match_db.player2_sets,
  ):
    return []  # it was put right by hand since
  if any(one['bare'] for one in score.sets):
    return []  # and nobody knows the games of them all
  return [live_score.set_result(one, side) for one in score.sets]


def event_of(match_db, slam):
  """The tournament that it was in: a Slam, or the one of its day, as the homepage has it."""
  if slam:
    return dict(name=slam['name'], line=slam['round'], night=True)
  same_day = [db for db in match_cache.matches() if db.date == match_db.date]
  day = importlib.import_module('control.welcome').day_infos([same_day]).get(match_db.date)
  if not day or not day['tournament']:
    return None
  many = i18n.gettext('{n} παίχτες', n=day['players']), i18n.gettext('{n} αγώνες', n=day['matches'])
  return dict(name=i18n.gettext('Τουρνουά'), line=' · '.join(many), night=False)


def bet_of(match_db):
  """The bet that it counted for, as it stood right after it, for whoever sees the bets."""
  played = bets.played_for(match_db) if bets.can_see(auth.current_user_db()) else None
  if not played:
    return None
  now, food = played.now, bet_places.FOODS[bet_places.PLACES[played.place].food]
  sides = [played.keys.index(key) for key in (match_db.player1_key, match_db.player2_key)]
  return dict(
    name='The Bet',
    prize=i18n.gettext(food.prize),
    note=i18n.gettext('Σετ που μένουν' if now['winner'] is None else 'Το κερδίζει'),
    left=[now['left'][side] for side in sides],
    pieces=[food.pieces[side].name for side in sides],
    winner=None if now['winner'] is None else sides.index(now['winner']),
  )


def stake_of(match_db):
  slam = importlib.import_module('control.slam').slam_label(match_db)
  return headlines.at_stake(match_db, slam, bet_of(match_db))


def headline_of(match_db, player_dbs, stake, sets):
  """(what the newspaper writes over it, the name in it that gets the marker)."""
  order = match_cache.match_order(match_db)
  theirs = [
    [db for db in match_cache.player_matches(key) if match_cache.match_order(db) < order]
    for key in (match_db.player1_key, match_db.player2_key)
  ]
  names = [
    None if isinstance(db, former.FormerMember) else headlines.short(drawable(db))
    for db in player_dbs
  ]
  kinds = headlines.found(match_db, *theirs, stake, sets)
  line, n = headlines.pick(match_db.key.id(), kinds, *names)
  winner, loser = names
  text = i18n.gettext(line, winner=winner, loser=loser, n=n)
  return text, winner if '{winner}' in line else ''


def drawable(player_db):
  return og_image._plain(player_db.nickname) or '?'


def story_parts(match_db, player_dbs):
  """What the story picture of a match says, in the reader's language: all that
  match_story.story() takes but the photos themselves and the address. The winner stands on
  the far side of the net."""
  _ = i18n.gettext
  sets1, sets2 = match_db.player1_sets, match_db.player2_sets
  names = {db.key: drawable(db) for db in player_dbs}

  def player(player_db, diff, won):
    diff = int(round(diff))
    elo = 'Elo %s' % ('+%d' % diff if diff > 0 else '%d' % diff)
    line = '#%d · %s' % (player_db.place, elo) if player_db.place else elo
    return dict(name=names[player_db.key], line=line, won=won)

  slam, bet = importlib.import_module('control.slam').slam_label(match_db), bet_of(match_db)
  stake, sets = headlines.at_stake(match_db, slam, bet), sets_of(match_db)
  headline, star = headline_of(match_db, player_dbs, stake, sets)
  h2h_dbs, wins1, wins2 = importlib.import_module('control.h2h').h2h_record(*player_dbs)
  score = _('Μεταξύ τους {a}–{b} σετ', a=wins1, b=wins2)

  photo_dbs = match_photos.of(match_db)[:PHOTOS]
  takers = [drawable(db) for db in former.members([db.user_key for db in photo_dbs])]
  credit = _('Φωτογραφία: {names}') if len(photo_dbs) == 1 else _('Φωτογραφίες: {names}')
  said = [(quote_db, og_image._plain(quote_db.answer)) for quote_db in press.of(match_db)]
  return dict(
    far=player(player_dbs[0], match_db.elo1_diff, sets1 > sets2),
    near=player(player_dbs[1], match_db.elo2_diff, sets2 > sets1),
    score=(sets1, sets2),
    headline=headline,
    star=star,
    surface=match_db.surface,
    strip=[
      _('Φύλλο {n}', n=issue_of(match_db)),
      i18n.format_date(match_db.date),
      i18n.surface_name(match_db.surface),
      _('Τιμή: ένα μπαλάκι'),
    ],
    rivalry=score if len(h2h_dbs) > 1 else _('Ο πρώτος τους αγώνας'),
    comment=og_image._plain(match_db.comments),
    sets=sets,
    photos=[(photo_db.key.id(), photo_db.version) for photo_db in photo_dbs],
    credit=credit.format(names=', '.join(takers)) if photo_dbs else '',
    quotes=[
      dict(
        user_id=quote_db.user_key.id(),
        name=names[quote_db.user_key],
        question=_(quote_db.question),
        answer=_('«{line}»', line=line),
      )
      for quote_db, line in said
      if line
    ],
    press=_('Συνέντευξη Τύπου'),
    event=event_of(match_db, slam),
    champion=_('Πρωταθλητής') if 'title' in stake else '',
    bet=bet,
    special=_('Έκτακτο παράρτημα') if SPECIAL & stake.keys() else '',
    name=_('Η Πατάτα'),
    motto=_('Ζεστά νέα από το γήπεδο'),
  )


def story_of(match_db):
  """The addresses of the story picture, for its box (macro/story.html). They change
  whenever it would look different: with its words, a photo or a face."""
  player_dbs = former.members([match_db.player1_key, match_db.player2_key])
  seen = '%r|%s' % (
    sorted(story_parts(match_db, player_dbs).items()),
    importlib.import_module('control.player').share_version(*player_dbs),
  )
  version = '%08x' % (zlib.crc32(seen.encode()) & 0xFFFFFFFF)
  args = {'match_id': match_db.key.id(), 'lang': i18n.get_lang(), 'v': version}
  return {
    'url': flask.url_for('match_story_picture', **args),
    'download': flask.url_for('match_story_picture', **args, download=1),
    'file': story_file(player_dbs),
  }


def story_file(player_dbs):
  """The name that the picture is saved under."""
  names = [util.slugify(greek.latin(player_db.nickname or '')) for player_db in player_dbs]
  return '%s.jpg' % ('-'.join(name for name in names if name) or 'match')


def front_page(photos, **parts):
  """match_story.story() with the photos of these: (id, version)."""
  keys = [match_photos.image_keys(photo_id)[0] for photo_id, _version in photos]
  images = [image_db.data for image_db in ndb.get_multi(keys) if image_db]
  return match_story.story(photos=images, **parts)


@app.route('/match/<int:match_id>/story.jpg')
def match_story_picture(match_id):
  """The story picture of a match (match_story.py): tall, for an Instagram story. lang: the
  language it is written in (else the reader's); download: sent as a file to keep."""
  og = importlib.import_module('control.og')
  match_db = model.Match.get_by_id(match_id)
  if not match_db:
    flask.abort(404)
  if flask.request.args.get('lang') in i18n.LANGUAGES:
    flask.g.lang = flask.request.args.get('lang')
  player_dbs = former.members([match_db.player1_key, match_db.player2_key])
  parts = story_parts(match_db, player_dbs)
  faces = avatars.many(player_dbs)
  for side, player_db in zip((parts['far'], parts['near']), player_dbs):
    side['photo'] = faces.get(player_db.key.id())
  for quote in parts['quotes']:
    quote['photo'] = faces.get(quote.pop('user_id'))
  data = og.drawn(front_page, link=re.sub(r'^www\.', '', flask.request.host), **parts)
  # The address changes with the picture (v), so a copy can be kept long. With their photos
  # on it only the browser may, as with the photos themselves, and also without the bet that
  # the others see.
  private = bool(parts['photos']) or not bets.can_see(auth.current_user_db())
  response = og.jpg(data, 86400 if flask.request.args.get('v') else 300, private)
  if flask.request.args.get('download'):
    response.headers['Content-Disposition'] = 'attachment; filename="%s"' % story_file(player_dbs)
  return response
