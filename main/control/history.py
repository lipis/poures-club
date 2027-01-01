from datetime import datetime
import importlib
import time

import flask
import flask_wtf
from google.appengine.api import memcache
from google.appengine.ext import ndb

import auth
import captains
import chess_club
import club_elo
import clubs as club_keys
import config
import eggs
import garmin_club
import i18n
import history as club_history
import invites
import match_cache
import meetings
import mentors
import model
import my_runs
from once import once
import poker_club
import poker_house
import poker_online
import poker_paper
import poker_persona
import poker_stats
import poker_store
import races
import slam_store
import trails
import watches

from main import app

from .club import say_handed
from .club_home import ranking_url
from . import invite as invite_pages
from . import meeting as meeting_pages
from . import watch as watch_pages
from .poker_house import street as poker_street


# Every Poures club: (icon, name, detail, anchor). Names and details are Greek
# source text with English in i18n.EN. Clubs without an anchor have no story
# on the page yet, so they are shown faded. The same order as clubs.CLUBS
# (open_clubs() sorts by it), with no headings.
# Icons are main/static/img/clubs/<icon>.svg.
CLUBS = [
  ('tennis', 'Τένις', 'Από το 2021, με βαθμολογία Elo', '#tennis'),
  (
    'poker',
    'Πόκερ',
    'Κάπου κάτω από τη Νέα Υόρκη. Ό,τι γίνεται εκεί κάτω μένει εκεί κάτω.',
    '/clubs/poker/',
  ),
  ('chess', 'Σκάκι', 'Στο chess.com από το 2012', '/clubs/chess/'),
  ('agents', 'Agents', 'Πληρώνεις για AI agent; Μπαίνεις μόνο με πρόσκληση.', '/clubs/agents/'),
  ('marathon', 'Μαραθώνιος', 'Τα ρεκόρ μας στο τρέξιμο, από τα ρολόγια μας', '/clubs/marathon/'),
  ('cycling', 'Ποδήλατο', 'Τα ρεκόρ μας στο ποδήλατο, από τα ρολόγια μας', '/clubs/cycling/'),
  ('trails', 'Trails', 'Βουνά, trail και πεζοπορία. Μετράμε υψομετρικά.', '/clubs/trails/'),
  (
    'snow',
    'Χιόνι',
    'Σκι και snowboard, σε ένα club. Το χιόνι είναι το ίδιο.',
    '/clubs/snow/',
  ),
  ('bulldogs', 'Bulldogs', 'Οι θαμώνες. Μπίρα με κάθε αφορμή.', '/clubs/bulldogs/'),
  ('studio', 'Studio', 'Βγάζουμε μπάντες, με όλους τους δίσκους τους.', '/clubs/studio/'),
  ('warcraft', 'Warcraft III', 'Εκεί που ξεκίνησαν όλα, το {year}', '/clubs/warcraft3/'),
  ('padel', 'Padel', '', None),
  ('beach-volley', 'Beach volley', '', None),
  ('3on3', '3 on 3', '', None),
]


@app.route('/history/')
def history():
  today = slam_store.today()
  active_days = config.ACTIVE_DAYS
  story = match_cache.cached(
    'history',
    lambda: club_history.history(match_cache.rows(), today, active_days),
    extra=(today, active_days),
  )

  player_dbs = model.User.players()
  players = {p.key: p for p in player_dbs}
  # The ranking went live when the first players signed up.
  launched = min([p.created for p in player_dbs], default=None)

  return flask.render_template(
    'history.html',
    html_class='history-page',
    title='Ιστορία',
    share_title=i18n.gettext(
      '{years} χρόνια Poures: η ιστορία μας', years=config.founded_years(today)
    ),
    description=i18n.gettext(
      'Η ιστορία του {brand}, est. {year}: από ένα internet café στη Ναυαρίνου μέχρι το τένις με Elo, το σκάκι και ό,τι άλλο παίζεται.',
      brand=config.BRAND_NAME,
      year=config.FOUNDED_YEAR,
    ),
    og_image=flask.url_for('og_history', v='clubs-%s' % match_cache.generation()),
    og_image_alt=i18n.gettext(
      'Τα club των Πουρέδων από το {year}, με το τένις πρώτο.', year=config.FOUNDED_YEAR
    ),
    story=story,
    players=players,
    launched=launched.date() if launched else None,
    founded=config.FOUNDED_YEAR,
    founders=founder_members(),
    clubs=open_clubs(viewer()),
    summit_rows=summit_rows(),
    players_by_username={p.username: p for p in player_dbs},
    today=today,
  )


def summit_rows():
  """The summits as History lists them, latest first, without the one that is ahead. None
  for whoever can't see them."""
  from . import summit as summit_pages

  if not summit_pages.can_read(viewer()):
    return []
  past_dbs, _ahead = summit_pages.split(summit_pages.all_summits())
  return [summit_pages.show(db) for db in reversed(past_dbs)]


@app.route('/clubs/')
def clubs():
  """Every club in one place, tennis first. Each club's
  own page lives under /clubs/<club>/."""
  if viewer():
    say_handed(viewer())
  return flask.render_template(
    'clubs.html',
    html_class='clubs-page',
    title='Club',
    share_title=i18n.gettext('Τα club των Πουρέδων | {brand}', brand=config.BRAND_NAME),
    description=i18n.gettext(
      'Τένις με Elo, σκάκι, Warcraft III, τρέξιμο και ό,τι άλλο παίζουμε από το {year}.',
      year=config.FOUNDED_YEAR,
    ),
    og_image_alt=i18n.gettext('Ένα κομμάτι από κάθε club των Πουρέδων, με το τένις πιο μεγάλο.'),
    founded=config.FOUNDED_YEAR,
    clubs=open_clubs(viewer(), tennis=ranking_url()),
    owners=club_owners(but=poker_store.closed_clubs(viewer())),
    captain_titles={icon: captains.title(key) for key, icon, _ in club_keys.CLUBS},
    manage=manageable(viewer()),
    at_door=invites.waiting(viewer(), datetime.utcnow()) if viewer() else {},
  )


@app.route('/start/')
def old_start():
  """The link in the first emails to the founders, December 2026."""
  return flask.redirect(flask.url_for('history'))


# Club pages lived under /history/ until December 2026: old links (shared
# pages, bookmarks, the chess and Garmin workflows) move for good.
OLD_CLUB_PATHS = (
  'chess/',
  'chess/usernames.json',
  'chess/poures.pgn',
  'warcraft3/',
  'agents/',
  'poker/',
  'marathon/',
  'cycling/',
  'garmin/ids.json',
)


@app.route('/history/<path:rest>')
def history_old_club(rest):
  if rest not in OLD_CLUB_PATHS:
    flask.abort(404)
  query = flask.request.query_string.decode()
  return flask.redirect('/clubs/' + rest + ('?' + query if query else ''), 301)


@once
def founder_members():
  """Every active founder, by username, for the (still faded) founders box."""
  founder_dbs = [db for db in model.User.query(model.User.founder == True) if db.active]  # noqa: E712
  return sorted(founder_dbs, key=lambda db: (db.username or '').lower())


def agents_members():
  return [db for db in model.User.query(model.User.clubs == club_keys.AGENTS) if db.active]


def viewer():
  """Whoever is looking: the signed-in member, or None."""
  return auth.current_user_db() if auth.is_logged_in() else None


def open_clubs(user_db=None, tennis=None):
  """CLUBS as user_db sees it, tennis first, without the ones that they don't get to hear of.
  Agents stays faded with no link until someone joins (Lipis asked). tennis
  replaces tennis's link (History's own #tennis part)."""
  key_of = {icon: key for key, icon, _ in poker_store.known_clubs(user_db)}
  cards = [card for card in CLUBS if card[0] in key_of]
  cards = club_keys.ordered(cards, key=lambda card: key_of[card[0]])
  closed = set()
  if not agents_members():
    closed.add('agents')
  if tennis:
    cards = [card if card[0] != 'tennis' else card[:3] + (tennis,) for card in cards]
  return [
    (icon, name, detail, None if icon in closed else url) for icon, name, detail, url in cards
  ]


def manageable(user_db):
  """[(key, icon, name)] of every club this member can run the members of:
  all of them for an admin or a founder, their own for an owner. The account menu only lists the ones they are in."""
  if not user_db:
    return []
  return [c for c in club_keys.CLUBS if user_db.admin or club_keys.runs(user_db, c[0])]


def club_owners(but=()):
  """{History card icon: active member} for the clubs that have an owner. but: the keys of
  those that whoever is looking doesn't get to know it of (poker_store.closed_clubs())."""
  owner_dbs = [db for db in model.User.query(model.User.owns > '') if db.active]
  by_key = club_keys.owners(owner_dbs)
  return {icon: by_key[key] for key, icon, _ in club_keys.CLUBS if key in by_key and key not in but}


chess_members = club_elo.chess_members


def chess_key(names):
  return 'chess-running:' + ','.join(sorted(names))


def chess_known(names):
  """(the running games between us as chess.com gave them last, whether it's time to ask it
  again). It takes a second or two to answer, so no page waits for it: the page has them as
  they were, and asks once it is there (chess_profile.stage())."""
  key = chess_key(names)
  known = memcache.get_multi([key, key + ':last'])
  return known.get(key, known.get(key + ':last', [])), key not in known


def chess_running(names):
  """The same games, asked from chess.com at most every 5 minutes. For when it doesn't
  answer, what it said last is kept for a day."""
  games, is_old = chess_known(names)
  if is_old:
    games, key = chess_club.running(names, before=games), chess_key(names)
    memcache.set(key, games, time=5 * 60)
    memcache.set(key + ':last', games, time=24 * 60 * 60)
  return games


def moved_ago(epoch):
  """'πριν 3 ώρες': how long since the last move of a running game."""
  if not epoch:
    return ''
  minutes = max(0, int(time.time() - epoch) // 60)
  if minutes < 1:
    return i18n.gettext('μόλις τώρα')
  if minutes < 60:
    return i18n.gettext('πριν {n} λ.', n=minutes)
  if minutes < 24 * 60:
    return i18n.gettext('πριν {n} ώ.', n=minutes // 60)
  return i18n.gettext('πριν {n} μ.', n=minutes // (24 * 60))


@app.route('/clubs/chess/')
def club_chess():
  players = chess_club.handles(chess_members())
  names = [handle.lower() for handle, _, _ in players]
  stats = chess_club.load([handle.lower() for handle, _, _ in players])
  first_year = stats['first'].year if stats['first'] else None
  elo_rows = chess_club.elo_table(players, everyone=True)
  everyone = chess_club.table(stats, players)
  # Only the top of the club Elo get the head-to-head table; everyone is in
  # the Elo ranking, so the page stays small as more players join.
  top = {row['username'] for row in elo_rows[: chess_club.TOP] if row['games']}
  return flask.render_template(
    'history_chess.html',
    html_class='clubs-page',
    title='Σκάκι',
    share_title=i18n.gettext('Οι Πουρέδες στο σκάκι | {brand}', brand=config.BRAND_NAME),
    description=i18n.gettext(
      'Οι Πουρέδες στο σκάκι: {n} παρτίδες μεταξύ μας στο chess.com από το {year}, σε έναν πίνακα.',
      n=stats['games'],
      year=first_year,
    ),
    og_image=flask.url_for('og_chess', v='board-%s-%s' % (stats['games'], len(players))),
    og_image_alt=i18n.gettext(
      'Οι τρεις πρώτοι στο Elo του club στο σκάκι και οι παρτίδες μας στο chess.com.'
    ),
    rows=chess_club.table(stats, [p for p in players if p[0].lower() in top]),
    player_count=len(everyone),
    top=chess_club.TOP,
    elo_rows=elo_rows,
    challenge_url=chess_club.CHALLENGE_URL,
    recent=chess_club.recent(names),
    moved_ago=moved_ago,
    by_handle={handle.lower(): (handle, name, member) for handle, name, member in players},
    games=stats['games'],
    first_year=first_year,
    last_game=stats['last'],
    updated=chess_club.updated(),
  )


@app.route('/clubs/chess/usernames.json')
def club_chess_usernames():
  # bin/chess_update.py downloads the games of everyone on this list.
  return flask.jsonify(chess_club.usernames(chess_members()))


@app.route('/clubs/chess/poures.pgn')
def club_chess_pgn():
  response = flask.send_file(chess_club.PGN_PATH, mimetype='application/x-chess-pgn', max_age=3600)
  response.headers['Content-Disposition'] = 'inline; filename="poures.pgn"'
  return response


def warcraft_members():
  return [db for db in model.User.query(model.User.clubs == club_keys.WARCRAFT) if db.active]


def warcraft_cards(member_dbs):
  """[(member, race or None)]: one gamer card per member, the captain first,
  then founders, then the rest, in each group by race in game order and then by name;
  members with no race yet (the tavern) after the others."""
  order = {key: i for i, key in enumerate(races.KEYS)}
  member_dbs = club_keys.member_order(
    member_dbs,
    club_keys.WARCRAFT,
    rank=lambda db: order[db.wc3_race[0]] if db.wc3_race else len(order),
  )
  return [(db, db.wc3_race) for db in member_dbs]


@app.route('/clubs/warcraft3/')
def club_warcraft():
  """The Warcraft III club, where it all started: the founders by race."""
  member_dbs = warcraft_members()
  cards = warcraft_cards(member_dbs)
  return flask.render_template(
    'history_warcraft.html',
    html_class='clubs-page',
    title='Warcraft III',
    share_title=i18n.gettext(
      'Warcraft III: εκεί που ξεκίνησαν όλα | {brand}', brand=config.BRAND_NAME
    ),
    description=i18n.gettext(
      'Οι Πουρέδες ξεκίνησαν το {year} σε ένα internet café, με το Warcraft III. Και η φυλή του καθενός.',
      year=config.FOUNDED_YEAR,
    ),
    og_image=flask.url_for(
      'og_warcraft',
      v='%d-%s-2' % (len(member_dbs), ''.join(race[0][0] if race else '-' for _, race in cards)),
    ),
    og_image_alt=i18n.gettext(
      'Το Warcraft III των Πουρέδων: τα λάβαρα των τεσσάρων φυλών σε νυχτερινό ουρανό.'
    ),
    members=member_dbs,
    cards=cards,
    founded=config.FOUNDED_YEAR,
    owner=club_owners().get('warcraft'),
  )


@app.route('/clubs/agents/')
def club_agents():
  """The Agents club: for whoever pays for an AI agent, by invitation only."""
  member_dbs = club_keys.member_order(agents_members(), club_keys.AGENTS)
  now = datetime.utcnow()
  is_member = meetings.is_member(viewer(), club_keys.AGENTS)
  return flask.render_template(
    'history_agents.html',
    html_class='clubs-page',
    title='Agents',
    share_title=i18n.gettext('Agents: το club των AI | {brand}', brand=config.BRAND_NAME),
    description=i18n.gettext(
      'Το club των agents στους Πουρέδες, η Dead Pixel Society. Μπαίνεις μόνο με πρόσκληση.'
    ),
    og_image=flask.url_for('og_agents', v='%d-pills' % len(member_dbs)),
    og_image_alt=i18n.gettext(
      'Το club των Agents στους Πουρέδες: μια πατάτα με μαύρα γυαλιά σε οθόνη με ένα καμένο pixel.'
    ),
    members=member_dbs,
    rows=[club_keys.ls_row(db, club_keys.AGENTS, slam_store.today()) for db in member_dbs],
    second_name=club_keys.SECOND_NAMES.get(club_keys.AGENTS),
    # The mentor of the Poures (mentors.py). While no account is theirs, a
    # name shows with their link elsewhere.
    mentor=mentors.USERNAME,
    mentor_db=mentors.find(),
    mentor_link=mentors.LINK,
    door=invite_pages.for_page(club_keys.AGENTS, viewer()),
    # Only for the club's members: None for everybody else.
    meetings=meeting_pages.for_page(club_keys.AGENTS, viewer()),
    slot=meeting_pages.slot_words(club_keys.AGENTS),
    # The rule book is for the members, and for the invited in their invitation:
    # not even for an admin from outside (Lipis, 2026-12-27).
    shows_rules=is_member,
    rabbit=eggs.is_on(viewer()) and eggs.rabbit_is_out(now),
    shaman_says=eggs.shaman_says(now) if is_member else None,
  )


###############################################################################
# Poker: a closed club, with a door for everybody who isn't in it (poker_store.py)
###############################################################################
def poker_door():
  """What the rest of us find at the address of the club, and nothing more: a door under a
  pub in New York, the potato that says it is closed, what the owner of the place lets the
  paper say (poker_news.py), and the characters who play down there, by their Elo
  (poker_persona.py). Whoever is in can see it too (?view=door)."""
  me, nights = viewer(), poker_store.played()
  among = poker_persona.players(nights)
  return flask.render_template(
    'poker/door.html',
    html_class='clubs-page',
    title='Πόκερ',
    me=me,
    is_in=poker_store.is_member(me),
    among=poker_persona.masked(among),
    greats=poker_persona.all_time(nights, among),
    owner=poker_persona.owner(among),
    papers=poker_paper.papers(nights, among, inside=False, most=poker_paper.FRONTS),
  )


@app.route('/clubs/poker/')
@auth.crew_required
def club_poker():
  """The page of the club, for whoever is in it: the nights to come, the Elo, the
  money, the records, the nights that were played, who is in and the names the others
  play with online. The rest of us get its door."""
  me = viewer()
  if not poker_store.is_member(me) or flask.request.args.get('view') == 'door':
    return poker_door()
  owner = club_owners().get('poker')
  played = poker_store.played()
  can_demo = poker_store.can_demo(me)
  new_year = poker_store.new_year_start(me)
  coming = poker_store.upcoming_for(me)
  nights = {
    'upcoming': poker_store.rehearsals(me) + coming,
    'next': coming[0] if coming else None,
    'demo': poker_store.demo() if can_demo else None,
    'can_demo': can_demo,
    # The year that is ending, as in the night's name.
    'new_year': poker_store.new_year_name(new_year) if new_year else '',
    'form': flask_wtf.FlaskForm(),
  }
  ratings, per_night = poker_store.elo(played)
  user_ids = set(p['user'] for night_db in played for p in night_db.players or [] if p['user'])
  users = dict(
    (user_db.key.id(), user_db)
    for user_db in ndb.get_multi([ndb.Key(model.User, uid) for uid in sorted(user_ids)])
    if user_db
  )
  elo_rows = [
    row for row in poker_stats.elo_table(played, ratings, per_night) if row['user'] in users
  ]
  year = poker_store.table_year(played)
  this_year = [n for n in played if poker_store.year_of(n) == year]
  money = {
    'year': year,
    'this_year': [r for r in poker_stats.money_table(this_year) if r['user'] in users],
    'all_time': [r for r in poker_stats.money_table(played) if r['user'] in users],
  }
  found = poker_stats.records(played, per_night)
  records = [r for r in found['open'] if r['user'] in users]
  records += [r for r in found['money'] if r['user'] is None or r['user'] in users]
  past = []
  for night_db in reversed(played[-PAST:]):
    summary = poker_stats.summary(night_db)
    summary['seconds'] = poker_stats.seconds(night_db)
    summary['first'] = [
      player_name(player, users)
      for player in summary['players']
      if player['id'] in summary['winners']
    ]
    summary['names'] = [player_name(player, users) for player in summary['players']]
    past.append((night_db, summary))
  launched = bool(played)
  # The sneak peek is there only until the first night they know of, played or to
  # come (Lipis, 2026-12-23).
  peek = None if past or nights['upcoming'] else poker_club.PEEK
  members = poker_club.seats(poker_store.members(), [row['user'] for row in elo_rows])
  # Who they are for everybody outside (poker_persona.py).
  among = poker_persona.players(played)
  personas = {one.user.key.id(): one.persona for one in among}
  come = [p['user'] for p in coming[0].players or []] if coming else []
  houses = poker_house.everyone()
  return flask.render_template(
    'history_poker.html',
    nights=nights,
    houses=houses,
    street=poker_street(me, houses, coming),
    my_house=poker_house.of(me),
    # Whoever runs the club sets up everybody else's too.
    houses_missing=[db for db in poker_house.missing() if db.key != me.key]
    if poker_store.runs_club(me)
    else [],
    poker_own_place=poker_store.own_place,
    launched=launched,
    elo_rows=elo_rows,
    money=money,
    records=records,
    past=past,
    users=users,
    my_id=me.key.id(),
    my_key=me.key,
    personas=personas,
    greats=poker_persona.all_time(played, among, inside=True),
    table=poker_persona.across(among, me, come),
    # Behind the camera of the card room (poker_cameras.py), and what gets out of here.
    watches=bool(owner) and (me.admin or me.key == owner.key),
    papers=poker_paper.papers(played, among, inside=True, most=poker_paper.FRONTS),
    # The next night with a name of its own has its front page already.
    held=next((night_db for night_db in coming if night_db.special), None),
    totals={
      'nights': len(played),
      'tournaments': len([1 for night_db in played if night_db.tournament]),
      'players': len(users),
      'seconds': sum(poker_stats.seconds(night_db) for night_db in played),
    },
    first_year=poker_store.year_of(played[0]) if played else None,
    poker_when=poker_store.when_text,
    poker_day=poker_store.day_text,
    poker_name=poker_store.name_text,
    poker_place=poker_store.place_text,
    html_class='clubs-page',
    title='Πόκερ',
    peek=peek,
    suit=poker_club.SUIT,
    members=members,
    owner=owner,
    joined=club_keys.POKER in me.club_tags_keys(),
    # Where they play online: asked for here, and shown to whoever sees the money.
    asks_online=poker_online.asks(me),
    poker_sites=poker_online.SITES,
    poker_site_name=poker_online.site_name,
    online=poker_online.by_site(members),
  )


PAST = 20  # past nights on the Poker page


def player_name(player, users):
  """A night's player as the Poker page names them: the member's name, or
  the guest's as the host typed it."""
  user_db = users.get(player['user']) if player['user'] else None
  if user_db:
    return user_db.nickname or user_db.name
  return player['name'] or i18n.gettext('Πρώην μέλος')


###############################################################################
# Marathon, Cycling and Trails: personal records from the watches (garmin_club.py,
# trails.py, watches.py), one ranking per record
###############################################################################
GARMIN_PAGES = {
  club_keys.MARATHON: {
    'icon': 'marathon',
    'symbol': 'stopwatch',
    'title': 'Μαραθώνιος',
    'kicker': 'Τρέξιμο',
    'intro': 'Τα ρεκόρ μας στο τρέξιμο, όπως τα γράφουν τα ρολόγια μας. Μια κατάταξη για πλάκα σε κάθε απόσταση.',
    'ask': 'Κρατάς ρεκόρ; Μπες στο club!',
    'share': 'Μαραθώνιος: τα ρεκόρ μας στο τρέξιμο | {brand}',
    'picture': 'Ο Μαραθώνιος των Πουρέδων: η στροφή ενός στίβου και τα ρεκόρ του club.',
  },
  club_keys.CYCLING: {
    'icon': 'cycling',
    'symbol': 'bicycle',
    'title': 'Ποδήλατο',
    'kicker': 'Ποδήλατο',
    'intro': 'Τα ρεκόρ μας στο ποδήλατο, όπως τα γράφουν τα ρολόγια μας. Μια κατάταξη για πλάκα σε κάθε ρεκόρ.',
    'ask': 'Κρατάς ρεκόρ; Μπες στο club!',
    'share': 'Ποδήλατο: τα ρεκόρ μας | {brand}',
    'picture': 'Το Ποδήλατο των Πουρέδων: ορεινή ανάβαση με φουρκέτες και τα ρεκόρ του club.',
  },
  club_keys.TRAILS: {
    'icon': 'trails',
    'symbol': 'triangle-fill',
    'title': 'Trails',
    'kicker': 'Trail και πεζοπορία',
    'intro': 'Όσοι βγαίνουμε στο βουνό, τρέχοντας ή περπατώντας. Εδώ μετράνε τα υψομετρικά, όπως τα γράφουν τα ρολόγια μας.',
    'ask': 'Ανεβαίνεις βουνά; Μπες στο club!',
    'share': 'Trails: τα βουνά μας | {brand}',
    'picture': 'Τα Trails των Πουρέδων: ένας χάρτης με υψομετρικές καμπύλες, το μονοπάτι μέχρι την κορυφή και τα ρεκόρ του club.',
  },
}


@once
def garmin_members(club):
  """Active members of the club, with records or without any."""
  return [db for db in model.User.query(model.User.clubs == club) if db.active]


def face_url(user_db):
  """Where the face of somebody leads: to all of their records, if they run or ride
  (athletes.py), and to their own page if not."""
  athletes = importlib.import_module('control.athletes')
  if athletes.is_athlete(user_db):
    return athletes.athlete_url(user_db)
  return flask.url_for('player_profile', username=user_db.username)


def club_garmin(club):
  page, ranks = GARMIN_PAGES[club], watch_pages.ranks_of(club)
  member_dbs = garmin_members(club)
  linked, data = watch_pages.linked(member_dbs)
  boards = ranks.rankings(club, linked, data)
  total = ranks.total_board(linked, data)
  ranked = {member.key for _, member in linked}
  empty = ranks.hidden(club, linked, data)
  # A Garmin without records hides them. One without a mountain may just have none.
  secret = [db for db in empty if db.watch == watches.GARMIN and club != club_keys.TRAILS]
  me = auth.current_user_db()
  return flask.render_template(
    'history_garmin.html',
    html_class='clubs-page',
    club=club,
    page=page,
    pages=GARMIN_PAGES,
    title=page['title'],
    share_title=i18n.gettext(page['share'], brand=config.BRAND_NAME),
    description=i18n.gettext(page['intro']),
    og_image=flask.url_for('og_%s' % club, v=garmin_club.best_version(boards)),
    og_image_alt=i18n.gettext(page['picture']),
    boards=boards + [total],
    egg=my_runs.egg(boards) if eggs.is_on(me) else None,
    ranked=any(board['rows'] for board in boards + [total]),
    hidden=club_keys.member_order(secret, club),
    # Theirs are in, without a run, a ride or a mountain that counts.
    without=club_keys.member_order([db for db in empty if db not in secret], club),
    pending=club_keys.member_order(ranks.pending(linked, data), club),
    unlinked=club_keys.member_order([db for db in member_dbs if db.key not in ranked], club),
    updated=garmin_club.updated(),
    owner=club_owners().get(page['icon']),
    face_url=face_url,
    profile_url=garmin_club.profile_url,
    garmin_missing=watch_pages.garmin_missing(me, club),
    brought=watch_pages.just_brought(),
    my_places=places_of(me, boards + [total]) if me else [],
    skyline=trails.skyline(boards[1]['rows']) if club == club_keys.TRAILS else None,
  )


def places_of(user_db, boards):
  """Where they stand in each ranking they are in."""
  return [
    {'key': board['key'], 'name': board['name'], 'place': place}
    | {key: row[key] for key in ('shown', 'unit')}
    for board in boards
    for place, row in enumerate(board['rows'], 1)
    if row['member'].key == user_db.key
  ]


@app.route('/clubs/marathon/')
def club_marathon():
  return club_garmin(club_keys.MARATHON)


@app.route('/clubs/cycling/')
def club_cycling():
  return club_garmin(club_keys.CYCLING)


@app.route('/clubs/trails/')
def club_trails():
  return club_garmin(club_keys.TRAILS)


@app.route('/clubs/garmin/ids.json')
def club_garmin_ids():
  # bin/garmin_snapshot.py: whose records to pull from Garmin Connect, or only those of a club.
  club = flask.request.args.get('club')
  member_dbs = [
    db
    for db in model.User.query(model.User.garmin > '')
    if db.active and db.watch == watches.GARMIN and (not club or club in db.club_tags_keys())
  ]
  return flask.jsonify(garmin_club.ids([(db.garmin, db) for db in member_dbs]))
