# coding: utf-8
"""Share images for every page, drawn on request from live data (og_image.py)."""

import importlib

import flask
from google.appengine.ext import ndb

import config
import i18n
import match_cache
import model
import og_image
import util

from main import app

SURFACES = {'clay': u'Χώμα', 'hard': u'Σκληρό', 'grass': u'Γρασίδι'}

PAGES = {
  'rules': (u'Κανόνες', u'Πώς παίζεται: αγώνες, σετ, Elo και κατάταξη.'),
  'progress-page': (u'Εξέλιξη', u'Το Elo κάθε παίκτη στον χρόνο.'),
  'court': (u'Γήπεδα', u'Πού παίζουμε.'),
  'history-page': (u'Ιστορία', u'Οι Πουρέδες από το {year} και τα χρόνια του τένις.'),
  'whats-new': (u'Τι νέο', u'Φωτογραφίες, σελίδες αγώνων, κάρτες για share, head-to-head και γήπεδα.'),
  'default': (None, u'Βαθμολογία Elo, αγώνες και κανόνες.'),
}


def png(data, max_age):
  response = flask.make_response(data)
  response.headers['Content-Type'] = 'image/png'
  response.headers['Cache-Control'] = 'public, max-age=%d' % max_age
  return response


def number(value):
  return i18n.format_number(value)


def signed(value):
  value = int(round(value))
  return '+%d' % value if value > 0 else '%d' % value


def matches_text(count):
  return u'1 αγώνας' if count == 1 else u'%d αγώνες' % count


def brand():
  return config.CONFIG_DB.brand_name


@app.route('/og/page/<name>.png')
def og_page(name):
  if name not in PAGES:
    flask.abort(404)
  title, subtitle = PAGES[name]
  subtitle = subtitle.format(year=config.CONFIG_DB.founded_year)
  return png(og_image.render(title or brand(), kicker=u'Τένις · Elo', subtitle=subtitle, brand=brand()), 86400)


@app.route('/og/home.png')
def og_home():
  player_dbs = model.User.query(model.User.permissions == 'player').order(model.User.rank).fetch(10)
  top = [p for p in player_dbs if p.elo > 0 and p.active][:3]
  stats = [(u'#%d · %s' % (p.rank, number(p.elo)), p.nickname) for p in top]
  return png(og_image.render(
    brand(), kicker=u'Βαθμολογία', subtitle=u'Η βαθμολογία Elo και οι τελευταίοι αγώνες.', stats=stats, brand=brand(),
  ), 3600)


def photo_of(user_db):
  """The uploaded photo's JPEG bytes, or None (the card then draws initials)."""
  if not user_db or not user_db.photo:
    return None
  photo_db = model.UserPhoto.get_by_id(user_db.key.id())
  return photo_db.data if photo_db else None


def player_line(user_db):
  if not user_db or user_db.elo <= 0:
    return u''
  return u'#%d · Elo %s' % (user_db.rank, number(user_db.elo))


def form_of(user_db, count=8):
  """The player's last matches, newest first: (won, 'sets-sets')."""
  form = []
  for match_db in match_cache.player_matches(user_db.key)[:count]:
    mine, theirs = match_db.player1_sets, match_db.player2_sets
    if match_db.player2_key == user_db.key:
      mine, theirs = theirs, mine
    form.append((mine > theirs, u'%d-%d' % (mine, theirs)))
  return form


@app.route('/og/player/<username>.png')
def og_player(username):
  user_db = model.User.get_by('username', username)
  if not user_db:
    flask.abort(404)
  stats = []
  if user_db.elo > 0:
    stats = [
      ('Elo', number(user_db.elo)),
      (u'Σετ', '%d-%d' % (user_db.sets_won, user_db.sets_lost)),
    ]
    if user_db.streak:
      stats.append((u'Σερί', signed(user_db.streak)))
  matches = len(match_cache.player_matches(user_db.key))
  return png(og_image.player_card(
    user_db.name,
    nickname=user_db.nickname,
    photo=photo_of(user_db),
    rank=user_db.rank if user_db.elo > 0 else None,
    stats=stats,
    form=form_of(user_db),
    form_label=u'Τελευταίοι αγώνες',
    subtitle=matches_text(matches) if matches else u'Δεν έχει παίξει ακόμα',
    kicker=u'Παίκτης',
    brand=brand(),
  ), 3600)


@app.route('/og/h2h/<username1>/<username2>.png')
def og_h2h(username1, username2):
  player1_db = model.User.get_by('username', username1)
  player2_db = model.User.get_by('username', username2)
  if not player1_db or not player2_db:
    flask.abort(404)
  match_dbs, wins1, wins2 = importlib.import_module('control.h2h').h2h_record(player1_db, player2_db)
  if match_dbs:
    middle = u'%d-%d' % (wins1, wins2)
    below = u'σετ σε %s' % (u'1 αγώνα' if len(match_dbs) == 1 else u'%d αγώνες' % len(match_dbs))
  else:
    middle = u'VS'
    below = u'Πρώτη φορά αντιμέτωποι'
  odds = None
  if player1_db.elo > 0 and player2_db.elo > 0:
    player2_probability = util.elo_probability(player1_db.elo, player2_db.elo) * 100
    odds = (100 - player2_probability, player2_probability)
  return png(og_image.faceoff(
    dict(name=player1_db.nickname, photo=photo_of(player1_db), line=player_line(player1_db)),
    dict(name=player2_db.nickname, photo=photo_of(player2_db), line=player_line(player2_db)),
    middle, below=below, tag=u'VS' if match_dbs else u'', kicker=u'Μονομαχία',
    odds=odds, odds_label=u'Πιθανότητα για το επόμενο σετ', brand=brand(),
  ), 3600)


@app.route('/og/match/<int:match_id>.png')
def og_match(match_id):
  match_db = model.Match.get_by_id(match_id)
  if not match_db:
    flask.abort(404)
  player1_db, player2_db = ndb.get_multi([match_db.player1_key, match_db.player2_key])
  sets1, sets2 = match_db.player1_sets, match_db.player2_sets
  return png(og_image.faceoff(
    dict(name=player1_db.nickname if player1_db else '?', photo=photo_of(player1_db),
         line=u'Elo %s' % signed(match_db.elo1_diff), won=sets1 > sets2),
    dict(name=player2_db.nickname if player2_db else '?', photo=photo_of(player2_db),
         line=u'Elo %s' % signed(match_db.elo2_diff), won=sets2 > sets1),
    u'%d-%d' % (sets1, sets2),
    below=u'%s · %s' % (SURFACES.get(match_db.surface, match_db.surface), match_db.date.strftime('%d/%m/%Y')),
    kicker=u'Αγώνας', brand=brand(),
  ), 86400)


@app.route('/og/review/<int:year>.png')
def og_review(year):
  story = importlib.import_module('control.review').review_of(year)
  if not story:
    flask.abort(404)
  top = [st['player'] for st in story['players'][:3]]
  player_dbs = dict(zip(top, ndb.get_multi(top)))
  podium = []
  for st in story['players'][:3]:
    user_db = player_dbs.get(st['player'])
    podium.append(dict(name=user_db.nickname if user_db else '?', photo=photo_of(user_db),
                       line=u'Elo %s' % number(st['end_elo'])))
  totals = story['totals']
  return png(og_image.year_card(
    year, podium,
    stats=[(u'Αγώνες', number(totals['matches'])), (u'Σετ', number(totals['sets'])), (u'Παίχτες', number(totals['players']))],
    subtitle=u'Η χρονιά μας στο τένις',
    kicker=u'Ανασκόπηση', brand=brand(),
  ), 3600)
