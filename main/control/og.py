"""Share images for every page, drawn on request from live data (og_image.py)."""

from datetime import date
import importlib

import flask
from google.appengine.ext import ndb

import chess_club
import club_elo
import clubs as club_keys
import config
import former
import i18n
import match_cache
import model
import og_image
import util

from main import app

SURFACES = {'clay': 'Χώμα', 'hard': 'Σκληρό', 'grass': 'Γρασίδι'}

# html_class -> (title, kicker, subtitle); None title means the brand name.
PAGES = {
  'rules': ('Κανόνες', 'Τένις · Elo', 'Πώς παίζεται: αγώνες, σετ, Elo και κατάταξη.'),
  'progress-page': ('Εξέλιξη', 'Τένις · Elo', 'Το Elo κάθε παίκτη στον χρόνο, από την πρώτη μέρα.'),
  'history-page': (
    'Ιστορία',
    'Από το {year}',
    'Οι Πουρέδες από το {year} και τα χρόνια του τένις.',
  ),
  'clubs-page': (
    'Club',
    'Από το {year}',
    'Τένις με Elo και ό,τι άλλο παίζουμε μαζί από το {year}.',
  ),
  'whats-new': ('Τι νέο', 'Νέα', 'Ό,τι καινούριο έχει το site, σε μία σελίδα.'),
  'challenges': ('Προκλήσεις', 'Τένις', 'Προκάλεσε σε αγώνα όποιον δεν παίζεις συχνά.'),
  'app-page': ('Εφαρμογή', 'Στο κινητό', 'Η βαθμολογία στην οθόνη του κινητού σου, με ένα πάτημα.'),
  'default': (None, 'Τένις · Elo', 'Βαθμολογία Elo, αγώνες και κανόνες. Κολλητοί από το {year}.'),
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
  return '1 αγώνας' if count == 1 else '%d αγώνες' % count


def brand():
  return config.CONFIG_DB.brand_name


@app.route('/og/page/<name>.png')
def og_page(name):
  if name not in PAGES:
    flask.abort(404)
  title, kicker, subtitle = PAGES[name]
  year = config.CONFIG_DB.founded_year
  return png(
    og_image.render(
      title or brand(),
      kicker=kicker.format(year=year),
      subtitle=subtitle.format(year=year),
      brand=brand(),
      icon='tennis' if name in ('rules', 'challenges') else None,
    ),
    86400,
  )


@app.route('/og/home.png')
def og_home():
  player_dbs = model.User.by_rank(10)
  top = [p for p in player_dbs if p.elo > 0 and p.active][:3]
  stats = [('#%d · %s' % (p.rank, number(p.elo)), p.nickname) for p in top]
  return png(
    og_image.render(
      brand(),
      kicker='Βαθμολογία',
      subtitle='Τένις με Elo από το %s. Κολλητοί από το %s.'
      % (tennis_year(), config.CONFIG_DB.founded_year),
      stats=stats,
      brand=brand(),
    ),
    3600,
  )


def tennis_year():
  """The year of the first match on the site."""
  rows = match_cache.rows()
  return rows[0][0].year if rows else config.CONFIG_DB.founded_year


def photo_of(user_db):
  """The uploaded photo's JPEG bytes, or None (the card then draws initials)."""
  if not user_db or not user_db.photo:
    return None
  photo_db = model.UserPhoto.get_by_id(user_db.key.id())
  return photo_db.data if photo_db else None


def player_line(user_db):
  if not user_db or user_db.elo <= 0:
    return ''
  return '#%d · Elo %s' % (user_db.rank, number(user_db.elo))


def form_of(user_db, count=8):
  """The player's last matches, newest first: (won, 'sets-sets')."""
  form = []
  for match_db in match_cache.player_matches(user_db.key)[:count]:
    mine, theirs = match_db.player1_sets, match_db.player2_sets
    if match_db.player2_key == user_db.key:
      mine, theirs = theirs, mine
    form.append((mine > theirs, '%d-%d' % (mine, theirs)))
  return form


def club_icons(user_db):
  """The History card icons of the member's clubs, tennis first."""
  icons = {key: icon for key, icon, _ in club_keys.CLUBS}
  return [icons[key] for key in club_keys.clean(user_db.clubs, user_db.owns)]


def club_names(user_db):
  names = {key: name for key, _, name in club_keys.CLUBS}
  return ' · '.join(names[key] for key in club_keys.clean(user_db.clubs, user_db.owns))


ELO_LABELS = {'chess': 'Elo σκάκι', 'poker': 'Elo πόκερ'}


@app.route('/og/player/<username>.png')
def og_player(username):
  user_db = model.User.get_by('username', username)
  if not user_db:
    flask.abort(404)
  # The Elos first: tennis, then chess and poker when they moved from their
  # starting value (issue 237). Alone, the tennis one is just "Elo".
  others = [(key, elo) for key, elo in club_elo.moved(user_db) if key != club_keys.TENNIS]
  stats = []
  if user_db.elo > 0:
    stats.append(('Elo τένις' if others else 'Elo', number(user_db.elo)))
  stats += [(ELO_LABELS[key], number(elo)) for key, elo in others]
  if user_db.elo > 0:
    stats.append(('Σετ', '%d-%d' % (user_db.sets_won, user_db.sets_lost)))
    if user_db.streak:
      stats.append(('Σερί', signed(user_db.streak)))
  matches = len(match_cache.player_matches(user_db.key))
  tennis = bool(matches) or user_db.plays_tennis
  if tennis:
    subtitle = matches_text(matches) if matches else 'Δεν έχει παίξει ακόμα'
  else:
    subtitle = club_names(user_db) or 'Μέλος των Πουρέδων'
  # Like the page: a tennis player's picture says nothing about founders.
  founder = user_db.founder and not tennis
  if founder:
    kicker = 'Ιδρυτής · από το %s' % config.CONFIG_DB.founded_year
  else:
    kicker = 'Παίκτης' if tennis else 'Μέλος'
  return png(
    og_image.player_card(
      user_db.name,
      nickname=user_db.nickname,
      photo=photo_of(user_db),
      rank=user_db.rank if user_db.elo > 0 else None,
      stats=stats,
      form=form_of(user_db),
      form_label='Τελευταίοι αγώνες',
      subtitle=subtitle,
      kicker=kicker,
      brand=brand(),
      icons=club_icons(user_db),
      founder=founder,
    ),
    3600,
  )


@app.route('/og/h2h/<username1>/<username2>.png')
def og_h2h(username1, username2):
  player1_db = model.User.get_by('username', username1)
  player2_db = model.User.get_by('username', username2)
  if not player1_db or not player2_db:
    flask.abort(404)
  match_dbs, wins1, wins2 = importlib.import_module('control.h2h').h2h_record(
    player1_db, player2_db
  )
  if match_dbs:
    middle = '%d-%d' % (wins1, wins2)
    below = 'σετ σε %s' % ('1 αγώνα' if len(match_dbs) == 1 else '%d αγώνες' % len(match_dbs))
  else:
    middle = 'VS'
    below = 'Πρώτη φορά αντιμέτωποι'
  odds = None
  if player1_db.elo > 0 and player2_db.elo > 0:
    player2_probability = util.elo_probability(player1_db.elo, player2_db.elo) * 100
    odds = (100 - player2_probability, player2_probability)
  return png(
    og_image.faceoff(
      dict(name=player1_db.nickname, photo=photo_of(player1_db), line=player_line(player1_db)),
      dict(name=player2_db.nickname, photo=photo_of(player2_db), line=player_line(player2_db)),
      middle,
      below=below,
      tag='VS' if match_dbs else '',
      kicker='Μονομαχία',
      odds=odds,
      odds_label='Πιθανότητα για το επόμενο σετ',
      brand=brand(),
    ),
    3600,
  )


@app.route('/og/match/<int:match_id>.png')
def og_match(match_id):
  match_db = model.Match.get_by_id(match_id)
  if not match_db:
    flask.abort(404)
  player1_db, player2_db = former.members([match_db.player1_key, match_db.player2_key])
  sets1, sets2 = match_db.player1_sets, match_db.player2_sets
  return png(
    og_image.faceoff(
      dict(
        name=player1_db.nickname if player1_db else '?',
        photo=photo_of(player1_db),
        line='Elo %s' % signed(match_db.elo1_diff),
        won=sets1 > sets2,
      ),
      dict(
        name=player2_db.nickname if player2_db else '?',
        photo=photo_of(player2_db),
        line='Elo %s' % signed(match_db.elo2_diff),
        won=sets2 > sets1,
      ),
      '%d-%d' % (sets1, sets2),
      below='%s · %s'
      % (SURFACES.get(match_db.surface, match_db.surface), match_db.date.strftime('%d/%m/%Y')),
      kicker='Αγώνας',
      brand=brand(),
    ),
    86400,
  )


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
    podium.append(
      dict(
        name=user_db.nickname if user_db else '?',
        photo=photo_of(user_db),
        line='Elo %s' % number(st['end_elo']),
      )
    )
  totals = story['totals']
  return png(
    og_image.year_card(
      year,
      podium,
      stats=[
        ('Αγώνες', number(totals['matches'])),
        ('Σετ', number(totals['sets'])),
        ('Παίχτες', number(totals['players'])),
      ],
      subtitle='Η χρονιά μας στο τένις',
      kicker='Ανασκόπηση',
      brand=brand(),
    ),
    3600,
  )


# Club pages ------------------------------------------------------------------


@app.route('/og/history.png')
def og_history():
  history = importlib.import_module('control.history')
  icons = [icon for icon, _, _, _ in history.CLUBS]
  today = date.today()
  rows = match_cache.rows()
  return png(
    og_image.render(
      '%d χρόνια' % config.CONFIG_DB.founded_years(today),
      kicker='Ιστορία · από το %s' % config.CONFIG_DB.founded_year,
      subtitle='Από το Dec στη Ναυαρίνου μέχρι σήμερα. Τένις πρώτα, και ό,τι άλλο παίζεται.',
      stats=[
        ('Club', number(len(club_keys.CLUBS))),
        ('Αγώνες τένις', number(len(rows))),
        ('Σετ', number(sum((row[3] or 0) + (row[4] or 0) for row in rows))),
      ],
      icons=icons,
      brand=brand(),
    ),
    3600,
  )


@app.route('/og/chess.png')
def og_chess():
  history = importlib.import_module('control.history')
  players = chess_club.handles(history.chess_members())
  stats = chess_club.load([handle.lower() for handle, _, _ in players])
  rows = chess_club.elo_table(players)
  podium = []
  for row in rows[:3]:
    member = row['member']
    podium.append(
      dict(
        name=(member.nickname if member else row['name']) or row['handle'],
        photo=photo_of(member),
        line='Elo %s' % number(row['elo']),
      )
    )
  numbers = [('Παρτίδες', number(stats['games'])), ('Παίκτες', number(len(players)))]
  if stats['first']:
    numbers.append(('Από το', str(stats['first'].year)))
  return png(
    og_image.podium_card(
      'Σκάκι',
      podium,
      stats=numbers,
      subtitle='Οι Poures στο chess.com, όλες οι παρτίδες μεταξύ μας.',
      kicker='Club · chess.com',
      brand=brand(),
    ),
    3600,
  )


@app.route('/og/agents.png')
def og_agents():
  members = importlib.import_module('control.history').agents_members()
  return png(
    og_image.render(
      'Agents',
      kicker='Club',
      subtitle='Claude ή το δικό σου όπλο. Αν πληρώνεις, είσαι μέσα.',
      stats=[('Μέλη', number(len(members)))] if members else None,
      icon='agents',
      theme='matrix',
      brand=brand(),
    ),
    3600,
  )


@app.route('/og/records.png')
def og_records():
  records = importlib.import_module('control.records')
  story = match_cache.cached(
    'records',
    lambda: records.all_records(date.today(), config.CONFIG_DB.days),
    extra=(date.today(), config.CONFIG_DB.days),
  )
  no1 = next((r for _, group in story['groups'] for r in group if r['key'] == 'no1_days'), None)
  top = [entry['players'][0] for entry in (no1['top'] if no1 else [])]
  player_dbs = dict(zip(top, ndb.get_multi(top)))
  podium = []
  for entry in no1['top'] if no1 else []:
    user_db = player_dbs.get(entry['players'][0])
    podium.append(
      dict(
        name=user_db.nickname if user_db else '?',
        photo=photo_of(user_db),
        line='%s μέρες' % number(entry['value']),
      )
    )
  totals = story['totals']
  return png(
    og_image.podium_card(
      'No. 1',
      podium,
      stats=[
        ('Αγώνες', number(totals['matches'])),
        ('Σετ', number(totals['sets'])),
        ('Μέρες', number(totals['days'])),
      ],
      subtitle='Οι περισσότερες μέρες στην κορυφή του τένις.',
      kicker='Ρεκόρ όλων των εποχών',
      brand=brand(),
    ),
    3600,
  )
