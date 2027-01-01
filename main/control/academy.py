"""The pages of the Poures Academy (academy.py).

/academy/ is for everybody, with a small link to it at the bottom of every page. It is there
while the Academy has a branch, and until then there is no such page.

/academy/bench/ is what the runners and the riders are run from, by whoever owns the branch: who
is what, one sheet for each of them, and a word to send on WhatsApp. All of it is worked out
(coach.py) from what the pages of the two clubs show to everybody. It begins with whoever waits
for them (academy_now.py), and for the owner there is something about themselves too
(academy_own.py). From the same place they fill in the everyday details of each athlete
(athlete_details.py).

/academy/courts/ is the same for the tennis, for whoever co-owns it: how everybody plays these
days and who should play next. The sheet of a player is the tennis profile that they have
already.

Next to the bench is /academy/staff/, the coaches and everybody else who sits in a box
(control/diplomas.py). Of the staff the page for everybody has whoever is in the list of the
teams.

All of them are for their owners and for the admins, and everybody else hears that they don't
exist. What is in this file only reads."""

import collections
from datetime import date
from functools import partial
import importlib
import urllib.parse
import zlib

import flask
from google.appengine.api import memcache

import academy
import academy_store
import clubs
import coach
import garmin_club
import i18n
import match_cache
import model
import my_runs
import og_cards
import road
import slam_store
import teams
import tennis_profile
import util

from i18n import gettext as _
from i18n import plural

from main import app
from . import watch as watch_pages
from .club_home import ranking_url
from .history import garmin_members
from .history import viewer
from .my_runs import page_file as runs_file
from .og import brand
from .og import drawn
from .og import jpg
from .player import played_matches
from .road import page_file as road_file
from .secret_page import is_open
from .tennis import notes_of
from .tennis import sees_notebook

DAY = 24 * 3600
PACES = 'pace', 'from', 'to'  # the values of coach.py that are seconds for a kilometre
COACHED = clubs.TENNIS, clubs.SNOW  # the sports with a coach of the house on the page
RESTING = 3  # people to send a word to, on top of the desk of the tennis
SPORT_ICONS = {garmin_club.MARATHON: 'person-walking', garmin_club.CYCLING: 'bicycle'}

app.jinja_env.globals.update(
  academy_branch=academy_store.branch,
  academy_title=academy.title,
  has_academy=academy.has_signed,
  manages_athletes=academy.manages,
)


###############################################################################
# Who gets in
###############################################################################
def branch_or_404():
  return academy_store.branch() or flask.abort(404)


def may_or_404(check):
  """Whoever is looking, if they run that part of it."""
  branch_or_404()
  me = viewer()
  return me if check(me) else flask.abort(404)


Desk = collections.namedtuple('Desk', 'endpoint icon name whose')
BENCH = Desk('academy_bench', 'person-walking', 'Τρέξιμο και ποδήλατο', 'Οι αθλητές μου')
STAFF = Desk('academy_staff', 'mortarboard', 'Επιτελείο', 'Το επιτελείο')
COURTS = Desk('academy_courts', 'grid-3x2-gap', 'Τένις', 'Οι παίχτες μου')


def desk_of(user_db):
  """What somebody runs it from, None for those who don't."""
  if user_db and academy_store.branch():
    if academy.runs_garmin(user_db) and not user_db.academy_tennis:
      return BENCH
    if academy.runs_tennis(user_db):
      return COURTS
  return None


@app.template_global('academy_desk')
def own_desk():
  """The one in the menu of whoever has a part of it. The other admins find both of them from
  the page of the Academy."""
  me = viewer()
  return desk_of(me) if me and me.academy else None


def desks(me):
  """The sides of the switch on top. Whoever has the tennis alone has only that."""
  if not academy.runs_garmin(me):
    return []
  return [BENCH, STAFF, COURTS] if academy.runs_tennis(me) else [BENCH, STAFF]


###############################################################################
# The runners and the riders
###############################################################################
Entry = collections.namedtuple('Entry', 'member athlete kinds')
# members: {club: whoever is in it}. everybody: all of them, once. entries: whoever has a
# record. boards: {club: garmin_club.rankings()} of the same records. hidden, pending, unlinked:
# whoever has none yet, and why.
Squad = collections.namedtuple('Squad', 'members everybody entries boards hidden pending unlinked')


def log_of(member, today):
  """The coach.Log of somebody whose runs and rides are all on a page that anybody may open. It
  takes a while to read, so it is there for the day once it is found."""
  if member.known_as == road.RIDER and is_open('road'):
    page_file = road_file
  elif member.known_as == my_runs.OWNER:
    page_file = runs_file
  else:
    return None
  key = 'academy:log:%s:%s' % (member.key.id(), today)
  log = memcache.get(key)
  if log is None and (data := page_file(member)):
    log = coach.log_of(data['runs'], data.get('rides') or [], today)
    memcache.set(key, log, time=DAY)
  return log


def in_order(member_dbs):
  """As in the lists of the clubs, those of the first one first."""
  first, second = garmin_club.RECORDS
  own = [db for db in member_dbs if first in db.club_tags_keys()]
  rest = [db for db in member_dbs if first not in db.club_tags_keys()]
  return clubs.member_order(own, first) + clubs.member_order(rest, second)


def squad(today, logs=True):
  """Everybody in the two clubs, with the records that they show there. logs: whether to look
  for more than that (log_of)."""
  by_club = {club: garmin_members(club) for club in garmin_club.RECORDS}
  is_in = {club: {db.key for db in dbs} for club, dbs in by_club.items()}
  member_dbs = in_order({db.key: db for dbs in by_club.values() for db in dbs}.values())
  linked, data = watch_pages.linked(member_dbs)
  people, totals = data.get('people') or {}, data.get('totals') or {}
  waits = {db.key for db in garmin_club.pending(linked, data)}
  entries, hidden = [], []
  for whose, member in linked:
    # Somebody who is only in one of them shows nothing of the other.
    records = {
      int(type_id): coach.record_of(row)
      for type_id, row in (people.get(whose.lower()) or {}).items()
      if member.key in is_in[garmin_club.SPORT[int(type_id)]]
    }
    if records:
      metres = (totals.get(whose.lower()) or {}).get('lifetime')
      km = round(metres / 1000) if metres else None
      athlete = coach.Athlete(records, km, log_of(member, today) if logs else None)
      entries.append(Entry(member, athlete, coach.kinds(athlete)))
    elif member.key not in waits:
      hidden.append(member)
  shows = {member.key for _whose, member in linked}
  boards = {
    club: garmin_club.rankings(club, [one for one in linked if one[1].key in is_in[club]], data)
    for club in garmin_club.RECORDS
  }
  return Squad(
    by_club,
    member_dbs,
    entries,
    boards,
    hidden,
    [db for db in member_dbs if db.key in waits],
    [db for db in member_dbs if db.key not in shows],
  )


def is_whole(value):
  return float(value).is_integer()


def said(text, **values):
  """In the language of the page. What is short for something can be the last word, and one
  full stop is enough for both."""
  return _(text, **values).replace('..', '.')


def told(text, values):
  """A text of coach.py in the language of the page, with its numbers, its dates and its times
  the way they are written there."""
  shown = {}
  for key, value in values.items():
    if key in PACES:
      value = garmin_club.format_time(value)
    elif isinstance(value, coach.Measure):
      value = record_text(*value)
    elif key == 'what':
      value = _(value)
    elif isinstance(value, date):
      value = i18n.format_date(value)
    elif isinstance(value, (int, float)):
      value = i18n.format_number(value, 0 if is_whole(value) else 1)
    shown[key] = value
  return said(text, **shown)


def record_text(type_id, value):
  """A record with its unit."""
  kind = coach.KIND_OF[type_id]
  if kind == garmin_club.TIME:
    return garmin_club.format_time(value)
  if kind == garmin_club.DISTANCE:
    return _('{km} χλμ.', km=i18n.format_number(value / 1000, 1))
  return _('{n} μ.', n=i18n.format_number(value))


def name_of(user_db):
  return user_db.nickname or user_db.name


def whatsapp(me, user_db, *lines):
  """Opens the chat with somebody, or WhatsApp to pick it when whoever is looking doesn't see
  their phone, with the message written in it. user_db: None to pick it there. '' for whoever
  is looking: nobody needs a button to write to themselves."""
  if user_db and user_db.key == me.key:
    return ''
  chat = user_db.whatsapp_url() if user_db and me.sees_phone_of(user_db) else ''
  text = urllib.parse.quote('\n'.join(lines), safe='')
  return '%s?text=%s' % (chat or 'https://wa.me/', text)


def goal_of(entry, today):
  """What to go for, in words, with what the coach says about it."""
  goal = coach.goal(entry.athlete, today)
  if not goal:
    return None
  title, now = [told(*words) for words in coach.goal_words(goal)]
  return {
    'title': title,
    'now': now,
    'advice': _(coach.GOAL_ADVICE[goal.why]),
    'way': coach.way(goal),
    'scene': 'riding' if goal.type_id in coach.RIDES else 'running',
  }


def why_of(entry):
  words = coach.why(entry.athlete)
  return told(*words) if words else ''


def bring_together(me, one, two, theirs, ours):
  """(the link, what is on its button) for two who should meet. The message is theirs, for
  whoever is looking to send to both, or ours when it is about one of the two and them."""
  if me.key not in (one.key, two.key):
    return whatsapp(me, None, *theirs, 'Poures Academy'), _('Κάλεσέ τους')
  other = two if one.key == me.key else one
  return whatsapp(me, other, *ours, 'Poures Academy'), _('Πότε;')


def derby(me, boards):
  """The two who are the closest to each other, for the same start line."""
  found = coach.derby(boards)
  if not found:
    return None
  one, two = found.one['member'], found.two['member']
  what = _(coach.NAMES[found.type_id])
  # As far apart as the two times that are written there.
  seconds = round(found.two['value']) - round(found.one['value'])
  apart = _('{n} δευτ.', n=seconds) if seconds < 60 else garmin_club.format_time(seconds)
  names = {'name1': name_of(one), 'name2': name_of(two)}
  text = '{name1} και {name2}: {what}, στην ίδια γραμμή. Σας χωρίζουν {apart}.'
  theirs = said(text, what=what, apart=apart, **names), _('Πότε;')
  ours = said('{what}, στην ίδια γραμμή. Μας χωρίζουν {apart}.', what=what, apart=apart), _('Πότε;')
  return {
    'one': found.one,
    'two': found.two,
    'what': what,
    'apart': apart,
    'send': bring_together(me, one, two, theirs, ours),
  }


def remind(me, member):
  """What to tell somebody whose records don't show: the page of their club has the steps."""
  club = next(key for key in garmin_club.RECORDS if key in member.club_tags_keys())
  link = util.site_root() + flask.url_for('club_%s' % club) + '#join'
  line = _('Τα ρεκόρ σου δεν φαίνονται ακόμα. Εδώ λέει τι χρειάζεται:')
  return whatsapp(me, member, line, link, 'Poures Academy')


@app.route('/academy/bench/')
def academy_bench():
  me = viewer()
  if academy.runs_tennis(me) and not academy.runs_garmin(me) and academy_store.branch():
    return flask.redirect(flask.url_for('academy_courts'))
  me = may_or_404(academy.runs_garmin)
  today = slam_store.today()
  found = squad(today)
  cards = [
    {
      'member': entry.member,
      'kinds': entry.kinds,
      'why': why_of(entry),
      'goal': goal_of(entry, today),
      'is_me': entry.member.key == me.key,
    }
    for entry in found.entries
  ]
  on_wheels = [
    bool(entry.kinds) and entry.kinds[0].key in coach.ON_WHEELS for entry in found.entries
  ]
  km = sum(entry.athlete.km or 0 for entry in found.entries)
  # Out of the circle that the pages of the athletes would make with this one.
  front = importlib.import_module('control.academy_now')
  calls = importlib.import_module('control.academy_calls')
  own = importlib.import_module('control.academy_own')
  details = importlib.import_module('control.athlete_details')
  out = importlib.import_module('control.outings')
  pages = importlib.import_module('control.athlete_page')
  waiting = [
    ('eye-slash', 'Κρυφά στο Garmin', found.hidden),
    ('smartwatch', 'Χωρίς ρολόι ακόμα', found.unlinked),
  ]
  return flask.render_template(
    'academy/bench.html',
    html_class='academy-page',
    title='Ο πάγκος',
    og_image=picture_url(),
    branch=academy_store.branch(),
    desks=desks(me),
    own=own.page_of(me) if academy_store.branch().owner.key == me.key else None,
    me=me,
    line=coach.OF_THE_DAY[today.weekday()],
    counts=[
      (len(cards), plural(len(cards), 'αθλητής', 'αθλητές')),
      (km, _('χλμ. όλοι μαζί')),
    ],
    groups=[
      (key, name, [card for card, rides in zip(cards, on_wheels) if rides == on])
      for key, name, on in (('runners', 'Στα πόδια', False), ('riders', 'Στις ρόδες', True))
    ],
    front=front.card_of(me, found.entries, today),
    calls=calls.card_of(me) if academy.manages(me) else None,
    outing=out.desk_of(me),
    derby=derby(me, found.boards),
    pages=pages.card_of(me, found, today),
    waiting=[
      (icon, text, [(db, remind(me, db)) for db in member_dbs])
      for icon, text, member_dbs in waiting
      if member_dbs
    ],
    pending=found.pending,
    gaps=details.gaps(me, found.everybody),
  )


def record_rows(entry, boards, today):
  """Every record of theirs: how good it is among ours, and what today would give."""
  form = coach.shape(entry.athlete, today)
  rows = []
  for club, some in boards.items():
    for (type_id, *_rest), board in zip(garmin_club.RECORDS[club], some, strict=True):
      record = entry.athlete.records.get(type_id)
      if not record:
        continue
      members = [row['member'].key for row in board['rows']]
      today_text = ''
      if form and type_id in coach.TIMED and type_id != form.by:
        today_text = garmin_club.format_time(coach.time_today(form, type_id))
      rows.append(
        {
          'icon': SPORT_ICONS[club],
          'name': _(board['name']),
          'shown': record_text(type_id, record.value),
          'date': record.date,
          'race': record.race,
          'place': members.index(entry.member.key) + 1,
          'of': len(members),
          'today': today_text,
        }
      )
  return rows


def week_of(me, entry, today):
  """(the days of the week, the link that sends it)."""
  days = [
    {
      'day': i18n.WEEKDAYS[i18n.get_lang()][one.day],
      'icon': one.icon,
      'name': _(one.name),
      'text': told(one.text, one.values),
    }
    for one in coach.week(entry.athlete, today)
  ]
  lines = ['%s: %s' % (upper_first(day['day']), day['text']) for day in days]
  rest = _('Τις άλλες μέρες ξεκούραση. Κι αυτή προπόνηση είναι.')
  first = _('Η βδομάδα σου, {name}:', name=name_of(entry.member))
  return days, whatsapp(me, entry.member, first, '', *lines, '', rest, 'Poures Academy')


def upper_first(text):
  return text[:1].upper() + text[1:]


@app.route('/academy/bench/<username>/')
def academy_athlete(username):
  me = may_or_404(academy.runs_garmin)
  today = slam_store.today()
  found = squad(today)
  names = [entry.member.username for entry in found.entries]
  if username not in names:
    flask.abort(404)
  here = names.index(username)
  entry = found.entries[here]
  is_me = entry.member.key == me.key
  details = importlib.import_module('control.athlete_details')
  week, week_url = week_of(me, entry, today)
  form = coach.shape(entry.athlete, today)
  notes = [
    (note.icon, told(note.text, note.values), _(note.advice))
    for note in coach.notes(entry.athlete, today)
  ]
  return flask.render_template(
    'academy/athlete.html',
    html_class='academy-page',
    title=name_of(entry.member),
    og_image=picture_url(),
    member=entry.member,
    is_me=is_me,
    gaps='' if is_me else details.in_words(details.missing(entry.member)),
    kinds=entry.kinds,
    why=why_of(entry),
    goal=goal_of(entry, today),
    notes=notes,
    week=week,
    week_url=week_url,
    rows=record_rows(entry, found.boards, today),
    km=entry.athlete.km,
    has_form=bool(form),
    everybody=[(one.member, one is entry) for one in found.entries],
    following=found.entries[(here + 1) % len(names)].member if len(names) > 1 else None,
  )


###############################################################################
# The tennis
###############################################################################
def on_the_courts():
  """[(a player, their matches)] twice: whoever has a place on the ranking, the first one
  first, and whoever hasn't played for so long that they have none, or not at all yet."""
  players = [(db, played_matches(db)) for db in model.User.by_rank()]
  return [row for row in players if row[0].place], [row for row in players if not row[0].place]


@app.route('/academy/courts/')
def academy_courts():
  me = may_or_404(academy.runs_tennis)
  today = slam_store.today()
  players, others = on_the_courts()
  ranked = [db for db, _played in players]
  cards = []
  for player_db, played in players:
    # The notebook has a door of its own, whoever is looking.
    notes = notes_of(player_db, played, today, ranked) if sees_notebook(player_db, []) else []
    cards.append(
      {
        'member': player_db,
        'kinds': tennis_profile.kinds(played),
        'form': [one.result for one in reversed(played[: tennis_profile.FORM])],
        'note': next((note for note in notes if note[0] != 'telephone'), None),
      }
    )
  pair = tennis_profile.overdue(ranked, {db.key: played for db, played in players}, today)
  year = sum(match.date.year == today.year for match in match_cache.matches() if match.date)
  return flask.render_template(
    'academy/courts.html',
    html_class='academy-page',
    title='Τα γήπεδα',
    og_image=picture_url(),
    branch=academy_store.branch(),
    desks=desks(me),
    line=TENNIS_OF_THE_DAY[today.weekday()],
    counts=[
      (len(cards), plural(len(cards), 'παίχτης', 'παίχτες')),
      (year, plural(year, 'αγώνας φέτος', 'αγώνες φέτος')),
    ],
    cards=cards,
    # The longest first, before they lose their place.
    resting=missing(me, players, today, tennis_profile.REST)[::-1][:RESTING],
    others=missing(me, others, today),
    pair=pair,
    pair_send=pair_send(me, pair) if pair else None,
  )


def missing(me, players, today, least=0):
  """Whoever hasn't been on court for so many days, those of the last ones first, each with a
  word to send. Whoever has never played is at the end, with None for the days."""
  rows = []
  for player_db, played in players:
    days = (today - played[0].date).days if played and played[0].date else None
    if player_db.key == me.key:
      continue
    if days is None:
      line = _('Κανένας αγώνας ακόμα. Από κάπου πρέπει να αρχίσουμε.')
    elif days < least:
      continue
    else:
      shown = i18n.format_number(days)
      line = _('{n} μέρες χωρίς τένις. Τα πόδια ξεχνάνε, η ρακέτα όχι.', n=shown)
    url = whatsapp(me, player_db, line, _('Πότε παίζουμε;'), 'Poures Academy')
    rows.append({'member': player_db, 'days': days, 'whatsapp': url})
  return sorted(rows, key=lambda row: (row['days'] is None, row['days'] or 0))


def pair_send(me, pair):
  names, gap = (
    {'name1': name_of(pair.one), 'name2': name_of(pair.two)},
    i18n.format_number(pair.gap),
  )
  theirs = _('{name1} και {name2}, εσείς πότε παίζετε;', **names), _('Σας χωρίζουν {n} Elo.', n=gap)
  ours = _('Εμείς πότε παίζουμε;'), _('Μας χωρίζουν {n} Elo.', n=gap)
  return bring_together(me, pair.one, pair.two, theirs, ours)


# What the coach says today, by date.weekday().
TENNIS_OF_THE_DAY = [
  'Δευτέρα. Όποιος έχασε χθες κλείνει γήπεδο σήμερα.',
  'Τρίτη. Σερβίς. Το μόνο χτύπημα που δεν φταίει ο άλλος.',
  'Τετάρτη. Πόδια πρώτα, ρακέτα μετά.',
  'Πέμπτη. Το δεύτερο σερβίς είναι κι αυτό σερβίς.',
  'Παρασκευή. Κλείσε γήπεδο για το Σάββατο. Τώρα.',
  'Σάββατο. Λίγα λόγια, πολλά φορχάντ.',
  'Κυριακή. Στο φιλέ δίνουμε τα χέρια, όποιος κι αν κέρδισε.',
]


###############################################################################
# Its own page
###############################################################################
def best_of(boards, club, key):
  """The first of a record, None when nobody has one."""
  board = next(board for board in boards[club] if board['key'] == key)
  return board['rows'][0]['value'] if board['rows'] else None


def sports(squad_now, today):
  """The four of them with how many we are and the best of what we have done. Nobody by name:
  those are on the page of each club. No watch keeps anything of the snow, so there it is what
  everybody needs to know."""
  runs, rides = garmin_club.RECORDS
  boards = squad_now.boards
  players = model.User.ranked()
  matches = [match for match in match_cache.matches() if match.date]
  this_year = sum(match.date.year == today.year for match in matches)

  def records(club, *keys):
    ids = {key: type_id for type_id, key, _name, _kind in garmin_club.RECORDS[club]}
    found = [(ids[key], best_of(boards, club, key)) for key in keys]
    return [(record_text(one, value), _(coach.NAMES[one])) for one, value in found if value]

  def people(count, one, many):
    # The word stands before its number here, so it is a plain one.
    return [(i18n.format_number(count), _(one if count == 1 else many))] if count else []

  runners, riders = (len(squad_now.members[club]) for club in (runs, rides))
  return [
    {
      'key': 'running',
      'dress': 'marathon',
      'name': 'Τρέξιμο',
      'line': 'Από το πρώτο χιλιόμετρο ως τον μαραθώνιο. Και λίγο πιο πέρα.',
      'facts': people(runners, 'δρομέας', 'δρομείς') + records(runs, 'marathon', 'farthest'),
      'url': flask.url_for('club_marathon'),
      'more': 'Τα ρεκόρ στο τρέξιμο',
    },
    {
      'key': 'riding',
      'dress': 'cycling',
      'name': 'Ποδήλατο',
      'line': 'Στην ανηφόρα μιλάνε τα πόδια. Στην κατηφόρα η παρέα.',
      'facts': people(riders, 'ποδηλάτης', 'ποδηλάτες') + records(rides, 'climb', 'farthest'),
      'url': flask.url_for('club_cycling'),
      'more': 'Τα ρεκόρ στο ποδήλατο',
    },
    {
      'key': 'tennis',
      'dress': 'tennis',
      'name': 'Τένις',
      'line': 'Κερδίζει όποιος σηκώθηκε νωρίτερα. Ή όποιος έχει σερβίς.',
      'facts': people(len(players), 'παίχτης', 'παίχτες')
      + people(this_year, 'αγώνας φέτος', 'αγώνες φέτος')
      + people(len(matches), 'αγώνας από την αρχή', 'αγώνες από την αρχή'),
      'url': ranking_url(),
      'more': 'Η κατάταξη στο τένις',
    },
    {
      'key': 'snow',
      'dress': 'snow',
      'name': 'Χιόνι',
      'line': 'Σκι ή snowboard, το ίδιο κάνει. Ανεβαίνουμε όλοι μαζί, κατεβαίνουμε όπως μπορούμε.',
      'facts': people(len(garmin_members(clubs.SNOW)), 'μέλος στο χιόνι', 'μέλη στο χιόνι')
      + [
        (_('{one} ή {two}', one=1, two=2), _('σανίδες στα πόδια')),
        ('∞', _('τρόποι να πέσεις')),
      ],
      'url': flask.url_for('club_snow'),
      'more': 'Ποιοι είναι στο λιφτ',
    },
  ]


# On the wall of the house, for whoever comes in.
RULES = [
  'Κάθε μικρό βήμα μετράει.',
  'Δικαιολογίες δεν έχουμε. Έχουμε κορδόνια.',
  'Την τσάντα σου την κουβαλάς εσύ.',
  'Πονάς; Ξεκουράσου. Ο δρόμος δεν φεύγει.',
  'Το κινητό μένει στα αποδυτήρια.',
]
MOTTO = 'Ο αγώνας είναι η γιορτή. Η δουλειά γίνεται πριν.'


@app.route('/academy/')
def academy_home():
  branch, me = branch_or_404(), viewer()
  today = slam_store.today()
  found = squad(today, logs=False)
  km = sum(entry.athlete.km or 0 for entry in found.entries)
  return flask.render_template(
    'academy/home.html',
    html_class='academy-page',
    title='Poures Academy',
    description=i18n.gettext(MOTTO),
    og_image=picture_url(),
    og_image_alt='Poures Academy',
    branch=branch,
    motto=MOTTO,
    sports=sports(found, today),
    coaches=[job for job in map(partial(first_coach, branch), COACHED) if job],
    rules=RULES,
    km=km,
    laps=km / garmin_club.EARTH,
    desk=desk_of(me),
  )


def first_coach(branch, sport):
  """The coach of the players, or whoever teaches the snow: whoever sits first in that box of
  the one who runs it (teams.py), None for an empty seat. Until they sign, only the members
  read who it is."""
  jobs = teams.of_member(branch.tennis or branch.owner if sport == clubs.TENNIS else branch.owner)
  seat = teams.SEATS[sport][0]
  return next(
    (job for job in jobs if (job.sport, job.role.key) == (sport, seat) and not job.is_over),
    None,
  )


def picture_url():
  """Another one for another place, so that chat apps ask for it again."""
  place = academy_store.branch().place
  version = '%d-%08x' % (og_cards.ACADEMY, zlib.crc32(place.encode()))
  return flask.url_for('og_academy', v=version)


@app.route('/og/academy.jpg')
def og_academy():
  """As the page: there while the Academy has a branch. Everybody can see it, and it says no
  name but its own."""
  place = branch_or_404().place
  line = '%s. %s' % ('Τρέξιμο, ποδήλατο, τένις και χιόνι', MOTTO)
  return jpg(drawn(og_cards.academy_card, 'Poures Academy', place, line, brand()), DAY)
