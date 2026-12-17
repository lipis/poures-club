# coding: utf-8
"""Share images for every page, drawn on request from live data (og_image.py)."""

import importlib

import flask
from google.appengine.ext import ndb

import config
import model
import og_image

from main import app

SURFACES = {'clay': u'Χώμα', 'hard': u'Σκληρό', 'grass': u'Γρασίδι'}

PAGES = {
  'rules': (u'Κανόνες', u'Πώς παίζεται: αγώνες, σετ, Elo και κατάταξη.'),
  'progress-page': (u'Εξέλιξη', u'Το Elo κάθε παίκτη στον χρόνο.'),
  'court': (u'Γήπεδα', u'Πού παίζουμε.'),
  'history-page': (u'Ιστορία', u'Οι Πουρέδες από το 2001 και τα χρόνια του τένις.'),
  'default': (None, u'Βαθμολογία Elo, αγώνες και κανόνες.'),
}


def png(data, max_age):
  response = flask.make_response(data)
  response.headers['Content-Type'] = 'image/png'
  response.headers['Cache-Control'] = 'public, max-age=%d' % max_age
  return response


def number(value):
  return '{:,}'.format(int(round(value)))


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
  return png(og_image.render(title or brand(), kicker=u'Τένις · Elo', subtitle=subtitle, brand=brand()), 86400)


@app.route('/og/home.png')
def og_home():
  player_dbs = model.User.query(model.User.permissions == 'player').order(model.User.rank).fetch(10)
  top = [p for p in player_dbs if p.elo > 0 and p.active][:3]
  stats = [(u'#%d · %s' % (p.rank, number(p.elo)), p.nickname) for p in top]
  return png(og_image.render(
    brand(), kicker=u'Βαθμολογία', subtitle=u'Η βαθμολογία Elo και οι τελευταίοι αγώνες.', stats=stats, brand=brand(),
  ), 3600)


@app.route('/og/player/<username>.png')
def og_player(username):
  user_db = model.User.get_by('username', username)
  if not user_db:
    flask.abort(404)
  stats = []
  if user_db.elo > 0:
    stats = [
      (u'Θέση', '#%d' % user_db.rank),
      ('Elo', number(user_db.elo)),
      (u'Σετ', '%d-%d' % (user_db.sets_won, user_db.sets_lost)),
    ]
    if user_db.streak:
      stats.append((u'Σερί', signed(user_db.streak)))
  matches = model.Match.query(ndb.OR(
    model.Match.player1_key == user_db.key, model.Match.player2_key == user_db.key,
  )).count()
  subtitle = matches_text(matches)
  if user_db.seen:
    subtitle += u' · τελευταίος %s' % user_db.seen.strftime('%d/%m/%Y')
  return png(og_image.render(user_db.name, kicker=u'Παίκτης', subtitle=subtitle, stats=stats, brand=brand()), 3600)


@app.route('/og/h2h/<username1>/<username2>.png')
def og_h2h(username1, username2):
  player1_db = model.User.get_by('username', username1)
  player2_db = model.User.get_by('username', username2)
  if not player1_db or not player2_db:
    flask.abort(404)
  match_dbs, wins1, wins2 = importlib.import_module('control.h2h').h2h_record(player1_db, player2_db)
  if match_dbs:
    subtitle = u'%s · τελευταίος %s' % (matches_text(len(match_dbs)), match_dbs[0].date.strftime('%d/%m/%Y'))
  else:
    subtitle = u'Δεν έχουν παίξει ακόμα μεταξύ τους.'
  stats = [
    (player1_db.nickname, u'%d σετ' % wins1),
    (player2_db.nickname, u'%d σετ' % wins2),
  ]
  return png(og_image.render(
    u'%s vs %s' % (player1_db.nickname, player2_db.nickname),
    kicker=u'Μονομαχία', subtitle=subtitle, stats=stats, brand=brand(),
  ), 3600)


@app.route('/og/match/<int:match_id>.png')
def og_match(match_id):
  match_db = model.Match.get_by_id(match_id)
  if not match_db:
    flask.abort(404)
  player1_db, player2_db = ndb.get_multi([match_db.player1_key, match_db.player2_key])
  name1 = player1_db.nickname if player1_db else '?'
  name2 = player2_db.nickname if player2_db else '?'
  stats = [
    (u'Elo %s' % name1, signed(match_db.elo1_diff)),
    (u'Elo %s' % name2, signed(match_db.elo2_diff)),
  ]
  return png(og_image.render(
    u'%s %d-%d %s' % (name1, match_db.player1_sets, match_db.player2_sets, name2),
    kicker=u'Αγώνας · %s' % SURFACES.get(match_db.surface, match_db.surface),
    subtitle=match_db.date.strftime('%d/%m/%Y'), stats=stats, brand=brand(),
  ), 86400)
