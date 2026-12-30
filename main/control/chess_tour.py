"""The pages of the Poures Chess Tour and of the World Championship that closes it.

/clubs/chess/tour/ has the standings of a year, how its points work and the way to the title.
/clubs/chess/championship/ has who plays for the title, the show of the draw, the matches with
the games of chess.com on the board, and who won. Whatever can change there is its live part
(chess/championship_live.html). site/chess-title.ts asks for it again every few seconds, and
that is also how the page knows who is watching (audience.py). The answer is 204 while nothing
has changed, and it says when to ask next: in a draw that is when the next name comes out, so
that everybody sees it together.

A name that hasn't come out yet is never in what a browser gets. The rules are in chess_tour.py
and chess_title.py, who plays and the results in chess_store.py, and the room of the arbiter in
control/chess_arbiter.py."""

from datetime import datetime
import zlib

import flask
from google.appengine.ext import ndb

import audience
import chess_club
import chess_store
import chess_title
from chess_title import halves
import chess_tour
import former
from i18n import gettext as _
import model
import slam_store

from main import app
from .chess_profile import material_bar
from .history import moved_ago
from .history import viewer
from .live import no_store
from .team import TeamTapForm
from .team import tapped_or_400

EVERY = 15  # seconds between two questions of a page that is open
AFTER = 0.15  # seconds after something was to happen, so that it has
START = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'  # nobody has moved


###############################################################################
# Words
###############################################################################
app.add_template_filter(halves)


@app.template_global('chess_titles')
def titles_text(champion):
  """What a champion has won (chess_store.Champion), in one line."""
  if champion.titles > 1:
    return _('{n} φορές παγκόσμιος πρωταθλητής', n=champion.titles)
  if champion.titles:
    return _('Παγκόσμιος πρωταθλητής για πρώτη φορά')
  if champion.leads:
    return _('Νο 1 στο Elo του club από το {year}', year=champion.leads.year)
  return _('Κανένας τίτλος ακόμα')


@app.template_global('chess_champion')
def reigning():
  """The World Champion, once in a page."""
  if 'chess_champion' not in flask.g:
    flask.g.chess_champion = chess_store.reigning()
  return flask.g.chess_champion


def version(shown):
  """For the address of a picture: another one whenever something else is on it."""
  return '%08x' % zlib.crc32(repr(shown).encode('utf-8'))


def title_url(title_db):
  if title_db.demo:
    return flask.url_for('chess_rehearsal')
  return flask.url_for('chess_championship', year=title_db.year)


###############################################################################
# The tour
###############################################################################
TOUR, CANDIDATES, TITLE, DONE = range(4)  # the way of a year to the title (chess_title.way)


def step_of(title_db):
  """How far on it a year is. Without a championship its tour is still open."""
  if not title_db:
    return TOUR
  phase = chess_store.phase(title_db)
  if phase == chess_store.OVER:
    return DONE
  is_on = phase == chess_store.PLAYING
  return (
    TITLE
    if is_on and chess_title.title_match(chess_store.rounds(title_db)).is_known
    else CANDIDATES
  )


@app.route('/clubs/chess/tour/', endpoint='chess_tour')
@app.route('/clubs/chess/tour/<int(min=2000, max=2100):year>/', endpoint='chess_tour')
def tour_page(year=None):
  today = slam_store.today()
  years = chess_tour.years(today)
  year = year or chess_tour.current(today)
  if year not in years:
    flask.abort(404)
  me, rows = viewer(), chess_store.standings(year)
  mine = next((row for row in rows if me and row['member'].key == me.key), None)
  line = next((row for row in rows if row['place'] == chess_tour.PLACES), None)
  updated, is_open = chess_club.updated(), chess_tour.is_open(year, today)
  title_db = None if is_open else chess_store.of_year(year)
  # A year that is over has a champion of its own.
  winner = (
    former.member(ndb.Key(model.User, title_db.winner_id)) if step_of(title_db) == DONE else None
  )
  first = next((row for row in rows if row['place'] == 1), None)
  description = _(
    'Ένας χρόνος σκάκι με πόντους. Οι {n} πρώτοι παίζουν μεταξύ τους, κι όποιος μείνει παίζει για τον τίτλο.',
    n=chess_tour.PLACES,
  )
  if first:
    description += ' ' + _(
      'Πρώτη θέση: {name}, {points} πόντοι.',
      name=first['member'].nickname,
      points=first['points'],
    )
  return flask.render_template(
    'chess/tour.html',
    html_class='chess-tour-page',
    title='Poures Chess Tour %d' % year,
    description=description,
    og_image=flask.url_for(
      'og_chess_tour', year=year, v=version([(row['place'], row['points']) for row in rows])
    ),
    year=year,
    years=years,
    is_open=is_open,
    is_final=chess_tour.is_final(year, updated),
    days_left=chess_tour.days_left(year, today),
    next_update=chess_tour.next_update(today),
    updated=updated,
    rows=rows,
    top=rows[0]['points'] if rows else 0,
    mine=mine,
    gap=line['points'] - mine['points'] if line and mine and mine['place'] else None,
    can_play=bool(me and me.key.id() in chess_store.by_id()),
    games=sum(row['games'] for row in rows) // 2,
    events=chess_store.events(year),
    step=step_of(title_db),
    champion=chess_store.champion(winner) if winner else reigning(),
    is_past=bool(winner),
    places=chess_tour.PLACES,
    win=chess_tour.WIN,
    draw=chess_tour.DRAW,
    match_games=chess_title.GAMES,
    title_games=chess_title.TITLE_GAMES,
  )


###############################################################################
# The World Championship
###############################################################################
def get_title(ref=None):
  """The championship of an address: a year, the rehearsal for whoever runs it, or without
  any the last one."""
  if ref == chess_store.DEMO:
    title_db = chess_store.demo() if chess_store.runs(viewer()) else None
    return title_db or flask.abort(404)
  years = chess_store.championships()
  year = int(ref) if ref and ref.isdigit() else years[-1] if years and not ref else None
  if year not in years:
    flask.abort(404)
  return chess_store.of_year(year)


def people_of(title_db, *more):
  """{id: member} of everybody who has something to do with a championship. Whoever was
  deleted is there too (former.py)."""
  field = chess_store.field(title_db)
  ids = {field.champion, *field.candidates, *field.next, *title_db.declined, *more}
  ids |= {game[side] for game in title_db.games or [] for side in ('white', 'black')}
  for entry in title_db.log or []:
    ids |= {entry.get(name) for name in ('player', 'out', 'white', 'by')}
  keys = [ndb.Key(model.User, user_id) for user_id in sorted(filter(None, ids))]
  return {key.id(): user_db for key, user_db in zip(keys, former.members(keys))}


@app.template_global('chess_door')
def door():
  """What the chess page shows of the two, on the way in (chess/door.html): what the last
  championship is at, and who is ahead in the tour that is open. Its year begins in December,
  while the one before plays for the title."""
  today = slam_store.today()
  year, title_db = chess_tour.years(today)[-1], chess_store.of_year(chess_store.current_year(today))
  phase, field = chess_store.phase(title_db), chess_store.field(title_db)
  rounds = chess_store.rounds(title_db) if phase in (chess_store.PLAYING, chess_store.OVER) else []
  running = chess_store.live(title_db) or {} if phase == chess_store.PLAYING else {}
  shown = [match for match in chess_title.matches(rounds) if match.state == chess_title.OPEN]
  if phase == chess_store.OVER:
    shown = [chess_title.title_match(rounds)]
  people = people_of(title_db)
  rows = [row for row in chess_store.standings(year) if row['place']]
  return dict(
    year=year,
    days_left=chess_tour.days_left(year, today),
    rows=rows[: chess_tour.PLACES],
    title_year=title_db.year,
    phase=phase,
    draw_at=slam_store.to_local(title_db.draw_at) if title_db.draw_at else None,
    is_live=phase == chess_store.DRAW or any(running.get(match.key) for match in shown),
    candidates=[people[user_id] for user_id in field.candidates],
    matches=[(match, [people[user_id] for user_id in match.players]) for match in shown],
  )


###############################################################################
# What the live part shows
###############################################################################
def chips(match, running=()):
  """The games of a match, one next to the other, as the first of its two players sees them."""
  found = []
  for slot in match.slots(running):
    game, live = slot['game'], slot['running']
    chip = dict(slot, text='', url=(game or live or {}).get('url'), points=None)
    if game:
      points = chess_title.SCORES[game['result']][slot['white']]
      chip.update(points=points, text='%s–%s' % (halves(points), halves(1 - points)))
    found.append(chip)
  return found


def on_board(match, running):
  """What there is on the board of a match: the game that is being played, the end of the one
  before, or the pieces as they wait for somebody to begin. A dict for macro/chess_title.html."""
  live = max(running, key=lambda game: game['moved'], default=None)
  last = match.games[-1] if match.games else None
  game = live or (last if last and last.get('fen') else None)
  if not game:
    return dict(fen=START, last=None, bar=None, game=None, is_live=False, moved='')
  # Out of the datastore the squares come back as lists.
  squares = [tuple(square) for square in (game.get('last') or [])[:2]]
  if live:
    bar = material_bar(game['fen'])
  else:
    bar = dict(white=100 * chess_title.SCORES[game['result']][0], text=game['result'], title=' ')
  moved = moved_ago(game['moved']) if live else ''
  return dict(fen=game['fen'], last=squares, bar=bar, game=game, is_live=bool(live), moved=moved)


def table_of(title_db, match, running, people, elos, me):
  """An open match as on the broadcast: the two on camera with their clocks, the board, the
  score and what comes next."""
  board, slots = on_board(match, running), match.slots(running)
  game = board['game']
  waiting = next((slot for slot in slots if not slot['game'] and not slot['running']), None)
  shown = next((slot['number'] for slot in slots if game in (slot['game'], slot['running'])), None)
  sides = []
  for index, user_id in enumerate(match.players):
    white = game['white'] == user_id if game else waiting['white'] == index
    is_on = board['is_live'] and game['turn'] == ('white' if white else 'black')
    side = dict(
      member=people[user_id],
      color='white' if white else 'black',
      elo=elos.get(user_id),
      score=match.score[index],
      needs=match.needs(index),
      is_champion=user_id == title_db.draw['champion'],
      is_on=is_on,
      until=None,
      out_of=None,
      text='',
      point='',
    )
    if board['is_live']:
      days = game.get('days')
      side.update(
        until=game['until'] if is_on else None,
        out_of=(days or 0) * 86400,
        text=_('Σε διακοπές')
        if is_on and not game['until']
        else (_('1 μέρα') if days == 1 else _('{n} μέρες', n=days) if days else ''),
      )
    elif game:
      side['point'] = halves(chess_title.SCORES[game['result']][0 if white else 1])
    sides.append(side)
  following = None
  if waiting and not board['is_live']:
    following = dict(number=waiting['number'], white=people[match.players[waiting['white']]])
    if me and me.key.id() in match.players:
      mine = match.players.index(me.key.id())
      other = people[match.players[1 - mine]]
      following.update(
        is_mine=True,
        has_white=waiting['white'] == mine,
        other=other,
        url=chess_club.CHALLENGE_URL % other.chess.strip() if getattr(other, 'chess', '') else None,
      )
  return dict(
    match=match, board=board, sides=sides, number=shown, chips=chips(match, running), next=following
  )


def bracket(title_db, rounds, running, people, out=None):
  """The boxes of the draw, round by round. out: how many of its names are out already, while
  the show is on: who comes next is a secret, and only where they go is not."""
  drawn, found = title_db.draw, []
  is_show = out is not None
  coming = drawn['steps'][out][0] if is_show and out < len(drawn['steps']) else None
  for number, matches in enumerate(rounds):
    boxes = []
    for index, match in enumerate(matches):
      rows = []
      for side, user_id in enumerate(match.players):
        text = ''
        if user_id is None and match.how == chess_title.BYE:
          text = _('Δεν παίζει κανείς')
        elif user_id is None:
          before = rounds[number - 1][0 if match.is_title else 2 * index + side]
          text = _('Από: {stage}', stage=before.label)
        rows.append(
          dict(
            member=people.get(user_id),
            is_hidden=user_id is not None and user_id < 0,
            is_next=not number and coming == 2 * index + side,
            is_champion=match.is_title and user_id == drawn['champion'],
            text=text,
            score=match.score[side] if match.games else None,
            won=match.winner == side and match.how != chess_title.BYE,
            lost=match.winner == 1 - side,
            has_white=not is_show and match.first == side,
          )
        )
      boxes.append(
        dict(
          match=match,
          rows=rows,
          note=note_of(match),
          is_on=not is_show and match.state == chess_title.OPEN,
          chips=chips(match, running.get(match.key, ())) if match.is_known and not is_show else [],
        )
      )
    found.append(boxes)
  return found


def note_of(match):
  """Why somebody goes through who didn't win more."""
  if match.how == chess_title.BYE:
    return _('Περνάει χωρίς αγώνα')
  if match.how == chess_title.RULING:
    return _('Απόφαση του διαιτητή')
  if match.how != chess_title.LEVEL:
    return ''
  if match.is_title:
    return _('Ισοπαλία, κι ο τίτλος μένει εκεί που ήταν')
  return _('Ισοπαλία, και περνάει η καλύτερη θέση στο Tour')


def decisions_of(title_db, people):
  """What the arbiter decided, the last one first. A draw alone is no news: it is right there."""
  log = title_db.log or []
  if all(entry['what'] == 'draw' for entry in log):
    return []
  return [
    dict(
      at=slam_store.to_local(datetime.utcfromtimestamp(entry['at'])),
      text=said(entry, people),
      by=people[entry['by']].nickname if entry['by'] in people else '',
    )
    for entry in reversed(log)
  ]


def said(entry, people):
  """What the arbiter decided, in one line. The names of the matches are as they were then."""
  name = lambda key: people[entry[key]].nickname if entry.get(key) else ''
  what = entry['what']
  if what == 'in':
    return _('Μπαίνει στους Candidates: {name}', name=name('player'))
  if what == 'out':
    return _('Βγαίνει από τους Candidates: {name}', name=name('player'))
  if what == 'swap':
    return _('Μπαίνει: {name}, στη θέση: {other}', name=name('player'), other=name('out'))
  if what == 'draw':
    return _('Κλήρωση')
  if what == 'cancel':
    return _('Η κλήρωση ακυρώθηκε')
  if what == 'champion':
    if entry['player']:
      return _('Υπερασπίζεται τον τίτλο: {name}', name=name('player'))
    return _('Ο τίτλος είναι ανοιχτός, και κανείς δεν τον υπερασπίζεται')
  if what == 'rule':
    if entry['player']:
      return _('{stage}: περνάει {name}', stage=entry['match'], name=name('player'))
    return _('{stage}: κρίνεται πάλι στις παρτίδες', stage=entry['match'])
  if not entry['result']:
    return _('{stage}, παρτίδα {n}: δεν μετράει', stage=entry['match'], n=entry['number'])
  return _(
    '{stage}, παρτίδα {n}: {result}, με τα λευκά: {name}',
    stage=entry['match'],
    n=entry['number'],
    result=entry['result'].replace('1/2-1/2', '½-½').replace('-', '–'),
    name=name('white'),
  )


def seen(title_db, me, now=None):
  """Everything that the page says about a championship as it stands now, for `me`."""
  now = now or datetime.utcnow()
  phase, field = chess_store.phase(title_db, now), chess_store.field(title_db)
  people = people_of(title_db)
  found = dict(
    title_db=title_db,
    year=title_db.year,
    phase=phase,
    field=field,
    people=people,
    places={row['member'].key.id(): row for row in chess_store.standings(title_db.year)},
    champion=chess_store.champion(people[title_db.winner_id or field.champion])
    if title_db.winner_id or field.champion
    else None,
    rounds=[],
    tables=[],
    decisions=decisions_of(title_db, people),
    wait=EVERY,
  )
  if phase == chess_store.COUNTDOWN:
    found['draw_stamp'] = slam_store.stamp(title_db.draw_at)
    found['wait'] = min(EVERY, (title_db.draw_at - now).total_seconds() + AFTER)
  elif phase == chess_store.DRAW:
    passed, out = (now - title_db.draw_at).total_seconds(), chess_store.revealed(title_db, now)
    rounds = chess_title.play(chess_title.curtain(title_db.draw, out))
    line, last_id = title_db.draw['steps'][out - 1] if out else (None, None)
    found.update(
      wait=chess_title.STEP - passed % chess_title.STEP + AFTER,
      rounds=bracket(title_db, rounds, {}, people, out),
      out=out,
      last=people.get(last_id),
      last_match=rounds[0][line // 2] if out and len(title_db.draw['lines']) > 1 else None,
    )
  elif phase in (chess_store.PLAYING, chess_store.OVER):
    rounds, running = chess_store.rounds(title_db), chess_store.live(title_db) or {}
    open_now = [match for match in chess_title.matches(rounds) if match.state == chess_title.OPEN]
    # The one with the latest move is the first, and the ones that nobody plays now are last.
    latest = lambda match: max([game['moved'] for game in running.get(match.key, ())], default=0)
    elos = chess_store.elos()
    found.update(
      rounds=bracket(title_db, rounds, running, people),
      final=chess_title.title_match(rounds),
      end=on_board(chess_title.title_match(rounds), []),
      tables=[
        table_of(title_db, match, running.get(match.key, []), people, elos, me)
        for match in sorted(open_now, key=latest, reverse=True)
      ],
    )
    found['is_live'] = any(table['board']['is_live'] for table in found['tables'])
  return found


def live_part(title_db, me, here, now=None):
  """(the live part of the page, seconds to the next question)."""
  found = seen(title_db, me, now)
  html = flask.render_template(
    'chess/championship_live.html',
    runs=chess_store.runs(me),
    crowd=audience.crowd(here, me),
    has_account=bool(me),
    **found,
  )
  return html, found['wait']


def room_of(title_db):
  """Its name in audience.py."""
  return 'chess:' + title_db.ref


def championship_now():
  """(its address, who is watching it), for as long as there is something of it to watch: from the
  countdown of its draw to the last game. None before that and after."""
  title_db = chess_store.of_year(chess_store.current_year())
  if chess_store.phase(title_db) in (chess_store.FIELD, chess_store.OVER):
    return None
  return title_url(title_db), audience.here(room_of(title_db))


###############################################################################
# The page
###############################################################################
@app.route('/clubs/chess/championship/', endpoint='chess_championship')
@app.route(
  '/clubs/chess/championship/<int(min=2000, max=2100):year>/', endpoint='chess_championship'
)
def championship_page(year=None):
  return show(get_title(str(year) if year else None))


@app.route('/clubs/chess/championship/%s/' % chess_store.DEMO)
def chess_rehearsal():
  return no_store(show(get_title(chess_store.DEMO)))


def show(title_db):
  me, years = viewer(), chess_store.championships()
  html, wait = live_part(title_db, me, audience.here(room_of(title_db)))
  field, my_id = chess_store.field(title_db), me.key.id() if me else None
  pair = chess_store.title_pair(title_db)
  match = pair[2]
  return flask.render_template(
    'chess/championship.html',
    html_class='chess-title-page',
    title='World Championship %d' % title_db.year,
    og_image=flask.url_for(
      'og_chess_title',
      year=title_db.year,
      v=version([pair[:2], match.winner_id and match.score if match else None]),
    ),
    description=_(
      'Παίζουμε για τον παγκόσμιο πρωταθλητή του {year}. Για να γίνεις πρωταθλητής, πρέπει να κερδίσεις τον πρωταθλητή.',
      year=title_db.year,
    ),
    title_db=title_db,
    year=title_db.year,
    years=years,
    live=html,
    wait=wait,
    phase=chess_store.phase(title_db),
    arbiter_db=chess_store.arbiter(),
    is_candidate=my_id in field.candidates,
    has_declined=my_id in chess_store.said_no(title_db),
    champions=champions(),
    tap=TeamTapForm(),
    games=chess_title.GAMES,
    title_games=chess_title.TITLE_GAMES,
  )


@app.route('/clubs/chess/championship/<ref>/live/')
def chess_championship_live(ref):
  """The live part again, for a page that is open (site/chess-title.ts). ?tag= is the one that
  it has already."""
  title_db, me = get_title(ref), viewer()
  chess_store.look_soon(title_db)
  html, wait = live_part(title_db, me, audience.here(room_of(title_db), audience.who_asks(me)))
  tag = '%08x' % zlib.crc32(html.encode('utf-8'))
  is_same = flask.request.args.get('tag') == tag
  response = no_store(('', 204) if is_same else html)
  response.headers['X-Tag'] = tag
  response.headers['X-Wait'] = '%d' % (1000 * wait)
  return response


@app.route('/clubs/chess/championship/<int(min=2000, max=2100):year>/answer/', methods=['POST'])
def chess_answer(year):
  """A candidate can't play, or can after all. Nobody hears of it: whoever looks sees it."""
  tapped_or_400()
  title_db, me = get_title(str(year)), viewer()
  if not me:
    flask.abort(403)
  if flask.request.form.get('can'):
    chess_store.come_back(title_db, me.key.id())
  else:
    chess_store.take_out(title_db, me.key.id())
  return flask.redirect(title_url(title_db))


def champions():
  """Every title match that was played, the last one first: dicts with the year, who had the
  title after it, who lost it and the score."""
  rows = []
  for title_db in reversed(chess_store.everything()):
    if title_db.demo or not title_db.winner_id:
      continue
    match = chess_title.title_match(chess_store.rounds(title_db))
    pair = [former.member(ndb.Key(model.User, user_id)) for user_id in match.players]
    rows.append(
      dict(
        year=title_db.year,
        winner=pair[match.winner],
        loser=pair[1 - match.winner],
        score='%s–%s' % (halves(match.score[match.winner]), halves(match.score[1 - match.winner])),
        note=note_of(match),
      )
    )
  return rows
