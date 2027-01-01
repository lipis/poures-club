"""Share images for every page, drawn on request from live data (og_image.py)."""

import collections
import contextlib
import hashlib
import importlib
import threading

import flask
from google.appengine.api import memcache
from google.appengine.ext import ndb

import avatars
import chess_club
import chess_store
import chess_title
import chess_tour
import club_elo
import clubs as club_keys
import config
import former
import i18n
import match_cache
import model
import og_cards
import og_image
import races
import slam_store
import studio
import teams
import util

from main import app

SURFACES = {'clay': 'Χώμα', 'hard': 'Σκληρό', 'grass': 'Γρασίδι'}

# html_class -> (title, kicker, subtitle). A page of one club goes on the
# club's scene, see PAGE_CLUBS. 'default' is the homepage and every page with
# no line here: it is about all the clubs, not only tennis (Lipis, 2026-12-26).
PAGES = {
  'rules': ('Κανόνες', 'Τένις · Elo', 'Πώς παίζεται: αγώνες, σετ, Elo και κατάταξη.'),
  'progress-page': ('Εξέλιξη', 'Τένις · Elo', 'Το Elo κάθε παίχτη στον χρόνο, από την πρώτη μέρα.'),
  'slam-list': ('Slam', 'Τένις', 'Τα τουρνουά τένις της παρέας και οι πρωταθλητές τους.'),
  'slam-view': ('Slam', 'Τένις', 'Κλήρωση, ταμπλό και αποτελέσματα.'),
  'race-page': ('Race', 'Τένις · Slam', 'Ο δρόμος για τα Poures Finals.'),
  'history-page': (
    'Ιστορία',
    'Από το {year}',
    'Οι Πουρέδες από το {year} και ό,τι έχουμε παίξει μαζί.',
  ),
  'clubs-page': (
    'Club',
    'Από το {year}',
    'Τένις, σκάκι και ό,τι άλλο παίζουμε μαζί.',
  ),
  'stoixismash': (
    'Stoixismash',
    'Τένις',
    'Put your money where your mouth is. We talk on the court.',
  ),
  'app-page': ('Εφαρμογή', 'Στο κινητό', 'Η βαθμολογία στην οθόνη του κινητού σου, με ένα πάτημα.'),
  'default': (
    'Ό,τι παίζεται',
    'Από το {year}',
    'Τένις, σκάκι, τρέξιμο, ποδήλατο, βουνό, χιόνι, μουσική και Warcraft III.',
  ),
}


# The page's club, for its scene.
PAGE_CLUBS = {
  'rules': club_keys.TENNIS,
  'progress-page': club_keys.TENNIS,
  'stoixismash': club_keys.TENNIS,
  'slam-list': club_keys.TENNIS,
  'slam-view': club_keys.TENNIS,
  'race-page': club_keys.TENNIS,
}
# Goes up when these pictures change, so chat apps fetch the new ones.
PAGES_VERSION = 12


@app.template_global()
def og_page_url(html_class):
  """The picture of a page with none of its own. A page that not everybody opens takes a chat
  app to the sign-in page, and like that of a closed club it says nothing: it gets the one of
  the site."""
  name = html_class if html_class in PAGES else 'default'
  return flask.url_for('og_page', name=name, v=PAGES_VERSION)


def png(data, max_age, private=False, kind='png'):
  """private: of a page that not everybody opens, so nothing on the way keeps it."""
  response = flask.make_response(data)
  response.headers['Content-Type'] = 'image/' + kind
  who = 'private' if private else 'public'
  response.headers['Cache-Control'] = '%s, max-age=%d' % (who, max_age)
  if private:
    response.headers['X-Robots-Tag'] = 'noindex, nofollow'
  return response


def jpg(data, max_age, private=False):
  return png(data, max_age, private, kind='jpeg')


# How many are drawn at the same time: a page with a lot of them asks for all at once,
# and an instance is a small one.
DRAWING = threading.BoundedSemaphore(2)
_BIG = threading.Lock()
KEEP = 7 * 24 * 3600


@contextlib.contextmanager
def drawing_alone():
  """For what is as big as its print. That takes a third of an instance, so nothing else is drawn
  next to it."""
  with _BIG, DRAWING, DRAWING:
    yield


def drawn(card, *args, **kwargs):
  """What a function that draws makes of these. With the same words, numbers and faces
  it was drawn before, and memcache has it until the next deploy."""
  told = repr((card.__name__, args, sorted(kwargs.items())))
  key = hashlib.sha256(told.encode('utf-8')).hexdigest()
  key = 'og:%s:%s' % (config.CURRENT_VERSION_ID, key)
  data = memcache.get(key)
  if data is None:
    with DRAWING:
      data = card(*args, **kwargs)
    memcache.set(key, data, time=KEEP)
  return data


@app.route('/og/teapot.jpg')
def og_teapot():
  line = 'Είμαι τσαγιέρα. Ούτε φρέντο, ούτε φραπέ. Μόνο τσάι.'
  return jpg(drawn(og_cards.teapot_card, line, brand()), 86400)


@app.route('/og/tv.jpg')
def og_tv():
  line = 'Αγώνες live, εκπομπές όλο το 24ωρο, διαφημίσεις που δεν πουλάνε τίποτα.'
  return jpg(drawn(og_cards.tv_card, 'Poures TV', line, brand()), 86400)


@app.route('/og/radio.jpg')
def og_station():
  line = 'Τραγούδια άνω των εκατό ετών, σε δικά μας remix. Τα νέα, στις ακριβώς.'
  return jpg(drawn(og_cards.station_card, 'Poures Radio', line, brand()), 86400)


@app.route('/og/fans.jpg')
def og_fans():
  line = 'Τρεις θύρες: για το τένις, για όσους τρέχουν, και για τις μπάντες.'
  return jpg(drawn(og_cards.fans_card, 'Poures Fan Club', line, brand()), 86400)


@app.route('/og/guide.jpg')
def og_guide():
  title, line = 'Πώς δουλεύει όλο αυτό', 'Ζωγραφισμένο στο χέρι.'
  return jpg(drawn(og_cards.guide_card, title, 'Ο οδηγός', line, brand()), 86400)


@app.route('/og/privacy.jpg')
def og_privacy():
  line = 'Κανένα προϊόν, καμία επιχείρηση. Ένα site για πλάκα, για τη μικρή μας παρέα.'
  return jpg(drawn(og_cards.privacy_card, 'Απόρρητο και όροι', line, brand()), 86400)


def number(value):
  return i18n.format_number(value)


def signed(value):
  value = int(round(value))
  return '+%d' % value if value > 0 else '%d' % value


def matches_text(count):
  return '1 αγώνας' if count == 1 else '%d αγώνες' % count


def brand():
  return config.BRAND_NAME


@app.route('/og/contract.jpg')
@app.route('/og/teams/<ref>.jpg')  # these two are still in some chats
@app.route('/contract/<ref>/card.jpg')
def og_contract(ref=None):
  """The same for every contract (contracts.py), in the language that its page had (?l=)."""
  with i18n.speaking(flask.request.args.get('l') or i18n.get_lang()):
    word = i18n.gettext('Για:')
  return jpg(drawn(og_cards.folder_card, word, brand()), 86400)


def scene_url(endpoint, **values):
  """Where one of og_cards.SCENES is, in the language of the page that it is for (?l=)."""
  return flask.url_for(endpoint, l=i18n.get_lang(), v=og_cards.SCENES_VERSION, **values)


def scene(name, title, kicker, line, short=False):
  """One of og_cards.SCENES with the words of its page on it, in the language that it had. short:
  of the line only its first sentence."""
  with i18n.speaking(flask.request.args.get('l') or i18n.get_lang()):
    title, kicker, line = (i18n.gettext(text) for text in (title, kicker, line))
  if short:
    line = line.split('. ')[0] + '.'
  return jpg(drawn(og_cards.scene_card, name, title, kicker, line, brand()), 86400)


@app.route('/og/off-tour.jpg')
def og_off_tour():
  line = 'Προπονήσεις και ματς που δεν μετράνε πουθενά.'
  return scene('off-tour', 'Εκτός tour', 'Τένις', line)


@app.route('/og/support.jpg')
def og_support():
  return scene('support', 'Poures Support', '', 'Μίλα με το support. Σου απαντάει άνθρωπος.')


@app.route('/og/page/<name>.png')
def og_page(name):
  if name not in PAGES:
    flask.abort(404)
  title, kicker, subtitle = PAGES[name]
  year = config.FOUNDED_YEAR
  scenes = [key for key in club_keys.in_public(club_keys.KEYS) if og_image.has_look(key)]
  return png(
    og_image.render(
      title,
      kicker=kicker.format(year=year),
      subtitle=subtitle.format(year=year),
      brand=brand(),
      theme=PAGE_CLUBS.get(name),
      tiles=scenes if name == 'clubs-page' else None,
      around=scenes if name == 'default' else None,
    ),
    86400,
  )


@app.route('/og/home.png')
def og_home():
  """The homepage's picture until December 2026, the tennis top three. Links
  already in the chats still ask for it, so they get the new one."""
  return og_page('default')


def face(photos, user_db):
  """The member's picture out of avatars.many(), or None (draws initials)."""
  return photos.get(user_db.key.id()) if user_db and user_db.key else None


def player_line(user_db):
  if not user_db or user_db.elo <= 0:
    return ''
  elo = 'Elo %s' % number(user_db.elo)
  return '#%d · %s' % (user_db.place, elo) if user_db.place else elo


def form_of(user_db, count=8):
  """The player's last matches, newest first: (won, 'sets-sets')."""
  form = []
  for match_db in match_cache.player_matches(user_db.key)[:count]:
    mine, theirs = match_db.player1_sets, match_db.player2_sets
    if match_db.player2_key == user_db.key:
      mine, theirs = theirs, mine
    form.append((mine > theirs, '%d-%d' % (mine, theirs)))
  return form


def club_icons(user_db, skip=None):
  """The icons of the member's clubs in club order, without the skipped one. Like all of a
  picture, only of those that everybody may know."""
  icons = {key: icon for key, icon, _ in club_keys.CLUBS}
  return [icons[key] for key in user_db.public_club_keys if key != skip]


def club_names(user_db):
  names = {key: name for key, _, name in club_keys.CLUBS}
  return ' · '.join(names[key] for key in user_db.public_club_keys)


ELO_LABELS = {'chess': 'Elo σκάκι'}


@app.route('/og/player/<username>.png')
def og_player(username):
  user_db = model.User.get_by('username', username)
  if not user_db or user_db.outsider:  # theirs is another one: og_outsider()
    flask.abort(404)
  # The Elos first: tennis, then chess when it moved from its starting value
  # (issue 237). Alone, the tennis one is just "Elo".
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
  # A tennis player gets the tennis card, with small icons for their other
  # clubs. Anyone else gets the look of their first club, with icons for the
  # rest (issue 242).
  keys = user_db.public_club_keys
  theme = keys[0] if keys and not tennis and og_image.has_look(keys[0]) else None
  if tennis:
    subtitle = matches_text(matches) if matches else 'Δεν έχει παίξει ακόμα'
  else:
    subtitle = club_names(user_db) or 'Μέλος των Πουρέδων'
    if user_db.wc3_race:
      stats.append(('Φυλή', user_db.wc3_race[2]))
  if theme:
    kicker = dict((key, name) for key, _, name in club_keys.CLUBS)[theme]
  else:
    kicker = 'Παίκτης' if tennis else 'Μέλος'
  return png(
    og_image.player_card(
      user_db.name,
      nickname=user_db.nickname,
      photo=avatars.one(user_db),
      rank=user_db.place,
      stats=stats,
      form=form_of(user_db),
      form_label='Τελευταίοι αγώνες',
      subtitle=subtitle,
      kicker=kicker,
      brand=brand(),
      icons=club_icons(user_db, skip=club_keys.TENNIS if tennis else theme),
      # Their potato on the photo, and no word of it. The picture of a tennis player is about
      # their tennis.
      founder=user_db.founder and not tennis,
      theme=theme,
      court=tennis,
      flag=og_cards._flag(teams.flag_of(user_db), 136) if tennis else None,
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
  photos = avatars.many([player1_db, player2_db])
  return png(
    og_image.faceoff(
      dict(
        name=player1_db.nickname,
        photo=face(photos, player1_db),
        line=player_line(player1_db),
      ),
      dict(
        name=player2_db.nickname,
        photo=face(photos, player2_db),
        line=player_line(player2_db),
      ),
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
  photos = avatars.many([player1_db, player2_db])
  return png(
    og_image.faceoff(
      dict(
        name=player1_db.nickname if player1_db else '?',
        photo=face(photos, player1_db),
        line='Elo %s' % signed(match_db.elo1_diff),
        won=sets1 > sets2,
      ),
      dict(
        name=player2_db.nickname if player2_db else '?',
        photo=face(photos, player2_db),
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
  photos = avatars.many(player_dbs.values())
  podium = []
  for st in story['players'][:3]:
    user_db = player_dbs.get(st['player'])
    podium.append(
      dict(
        name=user_db.nickname if user_db else '?',
        photo=face(photos, user_db),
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
  icons = [icon for icon, _, _, _ in history.open_clubs()]
  today = slam_store.today()
  # A number of each club that keeps score, tennis first.
  stats = [('Αγώνες τένις', number(len(match_cache.rows())))]
  handles = chess_club.handles(history.chess_members())
  games = chess_club.load([handle.lower() for handle, _, _ in handles])['games']
  if games:
    stats.append(('Παρτίδες σκάκι', number(games)))
  return png(
    og_image.render(
      '%d χρόνια' % config.founded_years(today),
      kicker='Ιστορία · est. %s' % config.FOUNDED_YEAR,
      subtitle='Από το Dec στη Ναυαρίνου μέχρι σήμερα, ό,τι παίζεται.',
      stats=stats,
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
  photos = avatars.many([row['member'] for row in rows[:3]])
  podium = []
  for row in rows[:3]:
    member = row['member']
    podium.append(
      dict(
        name=(member.nickname if member else row['name']) or row['handle'],
        photo=face(photos, member),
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
      subtitle='Οι Πουρέδες στο chess.com, όλες οι παρτίδες μεταξύ μας.',
      kicker='Club · chess.com',
      brand=brand(),
      theme=club_keys.CHESS,
    ),
    3600,
  )


@app.route('/og/chess/<username>.jpg')
def og_chess_player(username):
  """Somebody of the club as the god of chess that they are, as on the top of their page."""
  chess_profile = importlib.import_module('control.chess_profile')
  user_db = model.User.get_by('username', username)
  one = chess_profile.poster_of(user_db)
  if not one:
    flask.abort(404)
  kicker = '#%d · Elo %d' % (one.place, round(one.elo)) if one.place else 'Σκάκι'
  return jpg(
    drawn(
      og_cards.god_card,
      user_db.nickname,
      chess_profile.tagline(one.school.god),
      kicker,
      face(avatars.many([user_db]), user_db),
      chess_profile.flag_of(user_db),
      one.school.god.key if one.school.god else None,
      brand(),
    ),
    3600,
  )


@app.route('/og/chess-tour/<int:year>.png')
def og_chess_tour(year):
  """The first three of a tour, or only the board of the club while nobody has points."""
  if year not in chess_tour.years(slam_store.today()):
    flask.abort(404)
  rows = chess_store.standings(year)
  first = [row for row in rows if row['place']][:3]
  look = dict(
    kicker='Poures Chess Tour',
    subtitle='Ένας χρόνος σκάκι με πόντους. Οι %d πρώτοι παίζουν για τον τίτλο.'
    % chess_tour.PLACES,
    brand=brand(),
    theme=club_keys.CHESS,
  )
  if not first:
    return png(drawn(og_image.render, 'Tour %d' % year, **look), 3600)
  photos = avatars.many([row['member'] for row in first])
  podium = [
    dict(
      name=row['member'].nickname,
      photo=face(photos, row['member']),
      line='1 πόντος' if row['points'] == 1 else '%d πόντοι' % row['points'],
    )
    for row in first
  ]
  stats = [
    ('Παρτίδες', number(sum(row['games'] for row in rows) // 2)),
    ('Παίχτες', number(len(rows))),
  ]
  return png(drawn(og_image.podium_card, str(year), podium, stats=stats, **look), 3600)


@app.route('/og/chess-title/<int:year>.png')
def og_chess_title(year):
  """The World Champion and whoever plays them for the title, with the score when it is over."""
  if year not in chess_store.championships():
    flask.abort(404)
  title_db = chess_store.of_year(year)
  champion_id, other_id, match = chess_store.title_pair(title_db)
  look = dict(kicker='World Championship %d' % year, brand=brand(), theme=club_keys.CHESS)
  if not champion_id:
    line = 'Ο τίτλος είναι ανοιχτός. Ποιος θα τον πάρει;'
    return png(drawn(og_image.render, 'World Champion', subtitle=line, **look), 3600)
  keys = [ndb.Key(model.User, user_id) for user_id in (champion_id, other_id) if user_id]
  member_dbs = former.members(keys)
  photos = avatars.many(member_dbs)
  sides = [dict(name=db.nickname, photo=face(photos, db)) for db in member_dbs]
  if not match:
    sides.append(dict(name='Candidates', mark='?', line='Παίζουν μεταξύ τους'))
  is_over = match and match.winner is not None
  holder = match.winner if is_over else 0
  sides[holder].update(won=is_over, line='Παγκόσμιος πρωταθλητής')
  return png(
    drawn(
      og_image.faceoff,
      *sides,
      '-'.join(map(chess_title.halves, match.score)) if is_over else 'VS',
      below='Title match' if match else 'Ποιος θα πάρει τον τίτλο;',
      footer='Για να γίνεις πρωταθλητής, πρέπει να κερδίσεις τον πρωταθλητή.',
      **look,
    ),
    3600,
  )


@app.route('/og/agents.png')
def og_agents():
  members = importlib.import_module('control.history').agents_members()
  return png(
    og_image.render(
      'Agents',
      kicker='Club · %s' % club_keys.SECOND_NAMES[club_keys.AGENTS],
      subtitle='Πληρώνεις για AI agent; Μπαίνεις μόνο με πρόσκληση.',
      stats=[('Μέλη', number(len(members)))] if members else None,
      theme=club_keys.AGENTS,
      brand=brand(),
    ),
    3600,
  )


@app.route('/og/warcraft3.png')
def og_warcraft():
  """The banners of the four races, and how many of us play each."""
  member_dbs = importlib.import_module('control.history').warcraft_members()
  counts = collections.Counter(db.wc3_race[0] for db in member_dbs if db.wc3_race)
  stats = [(name, number(counts[key])) for key, _, name, _ in races.RACES if counts[key]]
  if not stats and member_dbs:
    stats = [('Μέλη', number(len(member_dbs)))]
  return png(
    og_image.render(
      'Warcraft III',
      kicker='Club · από το %s' % config.FOUNDED_YEAR,
      subtitle='Εκεί που ξεκίνησαν όλα, στο Dec της Ναυαρίνου.',
      stats=stats or None,
      theme=club_keys.WARCRAFT,
      brand=brand(),
    ),
    3600,
  )


# Marathon, Cycling and Trails: (title, subtitle, the records to show as the club's
# best, first three that somebody has: (record key, short label)).
GARMIN_CARDS = {
  club_keys.MARATHON: (
    'Μαραθώνιος',
    'Τα ρεκόρ μας στο τρέξιμο, από τα ρολόγια μας.',
    [('10k', '10 χλμ.'), ('half', 'Ημιμαραθώνιος'), ('marathon', 'Μαραθώνιος'), ('5k', '5 χλμ.')],
  ),
  club_keys.CYCLING: (
    'Ποδήλατο',
    'Τα ρεκόρ μας στο ποδήλατο, από τα ρολόγια μας.',
    [('40k', '40 χλμ.'), ('climb', 'Ανάβαση'), ('farthest', 'Διαδρομή')],
  ),
  club_keys.TRAILS: (
    'Trails',
    'Βουνά, trail και πεζοπορία. Μετράμε υψομετρικά.',
    [('climb', 'Υψομετρικά'), ('top', 'Πιο ψηλά'), ('hike', 'Πεζοπορία'), ('run', 'Trail')],
  ),
}


def og_garmin(club):
  """The club's best in each record (one that nobody has is not there to show)."""
  title, subtitle, wanted = GARMIN_CARDS[club]
  member_dbs = importlib.import_module('control.history').garmin_members(club)
  rankings = importlib.import_module('control.watch').rankings
  boards = {board['key']: board['rows'] for board in rankings(club, member_dbs)}
  stats = []
  for key, label in wanted:
    if boards.get(key):
      best = boards[key][0]
      stats.append((label, ('%s %s' % (best['shown'], best['unit'])).strip()))
  return png(
    og_image.render(
      title,
      kicker='Club · Ρεκόρ',
      subtitle=subtitle,
      stats=stats[:3] or None,
      theme=club,
      brand=brand(),
    ),
    3600,
  )


@app.route('/og/marathon.png')
def og_marathon():
  return og_garmin(club_keys.MARATHON)


@app.route('/og/cycling.png')
def og_cycling():
  return og_garmin(club_keys.CYCLING)


@app.route('/og/trails.png')
def og_trails():
  return og_garmin(club_keys.TRAILS)


@app.route('/og/snow.png')
def og_snow():
  """The slope in the evening. The page is the same for everybody, and so is this."""
  member_dbs = importlib.import_module('control.history').garmin_members(club_keys.SNOW)
  return png(
    og_image.render(
      'Χιόνι',
      kicker='Club · Σκι και snowboard',
      subtitle='Δύο σανίδες ή μία. Το χιόνι είναι το ίδιο.',
      stats=[('Μέλη', number(len(member_dbs)))] if member_dbs else None,
      theme=club_keys.SNOW,
      brand=brand(),
    ),
    3600,
  )


@app.route('/og/bulldogs.png')
def og_bulldogs():
  """The same for everybody: a link in a chat says nothing of what goes on in there."""
  return png(
    og_image.render(
      'Bulldogs',
      kicker='Club · Οι θαμώνες',
      subtitle='Ένα μαγαζί μάς ξέρει όλους με το μικρό μας.',
      theme=club_keys.BULLDOGS,
      brand=brand(),
    ),
    3600,
  )


@app.route('/og/studio.png')
def og_studio():
  return png(
    og_image.render(
      'Studio',
      kicker='Club · Οι μπάντες μας',
      subtitle='Όλοι οι δίσκοι τους, και οι συναυλίες που έρχονται.',
      theme=club_keys.STUDIO,
      brand=brand(),
    ),
    3600,
  )


@app.route('/og/studio/<string(length=8):ref>.jpg')
def og_studio_band(ref):
  """A band, with the sleeves of its newest records. Nobody hears of one that hasn't said yes."""
  control = importlib.import_module('control.studio')
  row = control.row_or_404(ref)
  if not studio.is_out(row):
    flask.abort(404)
  acts = importlib.import_module('control.mtv_acts')
  shelf = studio.discography(row.records, row.songs)
  covers = acts.covers_of(ref, [record for record, _songs in shelf if record['cover']][:3])
  songs = sum(len(songs) for _record, songs in shelf)
  told = [
    '%d %s' % (count, one if count == 1 else many)
    for count, one, many in (
      (len(shelf), 'δίσκος', 'δίσκοι'),
      (songs, 'τραγούδι', 'τραγούδια'),
    )
    if count
  ]
  return jpg(drawn(og_cards.studio_band_card, row.name, ' · '.join(told), covers, brand()), 3600)


@app.route('/og/records.png')
def og_records():
  records = importlib.import_module('control.records')
  story = records.kept_records()
  no1 = next((r for _, group in story['groups'] for r in group if r['key'] == 'no1_days'), None)
  top = [entry['players'][0] for entry in (no1['top'] if no1 else [])]
  player_dbs = dict(zip(top, ndb.get_multi(top)))
  photos = avatars.many(player_dbs.values())
  podium = []
  for entry in no1['top'] if no1 else []:
    user_db = player_dbs.get(entry['players'][0])
    podium.append(
      dict(
        name=user_db.nickname if user_db else '?',
        photo=face(photos, user_db),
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
