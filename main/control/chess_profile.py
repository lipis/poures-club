"""The pages of the chess gods (chess_profile.py, chess_gods.py).

1. /clubs/chess/players/<username>/ is for everybody, as the chess page is: a poster of the
   player next to the god that they are, why, the nicest game they've won on the stage of the
   tour, and the numbers. Whoever is in the chess club finds there how it goes between the two
   of them, and how to beat them.
2. /profile/chess/ changes their flag and nothing else: their own, or for an admin anybody's
   (?of=<username>). Every tap is saved at once, and the top of the page is how they look on
   the broadcast (macro/chess.html), so it changes while they look. Their name on chess.com and
   the rest stay where they are, on /profile/.
3. The posters of all of us (roster()) hang on the chess page and at the end of every profile,
   the highest Elo first.
4. The games that are being played (stage()) are on both, as they were the last time that
   somebody looked. When that is more than five minutes ago the page asks chess.com once it is
   there (site/chess-now.ts), because it takes a second or two to answer."""

import collections

import flask
from google.appengine.ext import ndb
import markupsafe

import auth
import chess_club
import chess_community
import chess_gods
import chess_openings
import chess_profile
import chess_style
import chess_tour
import club_elo
import clubs
import flags
from i18n import format_date
from i18n import format_number
from i18n import gettext as _
from i18n import plural
import legends
import model

from main import app
from main import player_href
from .history import chess_known
from .history import chess_running
from .history import moved_ago
from .history import viewer
from .live import no_store
from .team import TeamTapForm
from .team import tapped_or_400
from .tennis import nation

flag_of = chess_profile.flag_of
app.jinja_env.globals['chess_flag'] = flag_of
app.jinja_env.globals['chess_board'] = chess_club.board

LAST = 6  # games on the page of a player

# Somebody on the posters: the member, their name on chess.com, their Elo there and their place
# (None before a daily game), and their chess_gods.School.
Poster = collections.namedtuple('Poster', 'user name elo peak place school')

# The games that are being played, for bit/chess_now.html. games: [(one of
# chess_club.running(), White, Black)]. elo_of: {username: Elo}. whose: the Poster of whoever
# the page is about, None on the page of the club. url: where to ask for them once more, None
# when they are as chess.com has them.
Stage = collections.namedtuple('Stage', 'games elo_of whose url')


###############################################################################
# In words
###############################################################################
@app.template_global('chess_material')
def material_bar(fen):
  """The bar next to a game that is still being played: what each of the two has on the
  board, which chess.com shows them too."""
  more = chess_club.material(fen)
  text = '%+d' % more if more else '='
  return {'white': chess_club.share(100 * more), 'text': text, 'title': _('Υλικό')}


def opening_name(found):
  """chess_openings.find(), in the language of the page."""
  name, ours = found
  return _(name) if ours else name


def time_text(seconds):
  """'45 λεπτά', '7 ώρες', '3 μέρες'."""
  number, what = chess_profile.span(seconds)
  one, many = {
    'minutes': ('{n} λεπτό', '{n} λεπτά'),
    'hours': ('{n} ώρα', '{n} ώρες'),
    'days': ('1 μέρα', '{n} μέρες'),
  }[what]
  return plural(number, one, many).format(n=number)


def clock_text(seconds):
  """'2 μέρες 04:12:05', as on the clocks that run (site/chess-clock.ts)."""
  if seconds is None:
    return ''
  days, rest = chess_profile.as_clock(seconds)
  if not days:
    return rest
  return '%s %s' % (_('1 μέρα') if days == 1 else _('{n} μέρες', n=days), rest)


def amount(unit, value, played):
  """A number of chess_style.TRAITS: value as chess_style.ratio() gives it."""
  if unit == 'share':
    return '%s%%' % format_number(100 * value)
  if unit == 'of100':
    return format_number(100 * value, 1)
  return format_number(value, 1) if unit == 'mean' else format_number(value * played)


def why_text(why):
  """A chess_gods.Why for the page: the number, what it is, and the same for all of us."""
  if not why:
    return None
  trait = chess_style.TRAITS.get(why.key)
  unit = trait.unit if trait else 'times'
  number = amount(unit, why.value, why.games)
  if not trait:
    text = _('παρτίδες με {opening}', n=number, opening=opening_name(why.opening))
  elif why.key == 'fights':
    text = plural(
      round(why.value * why.games), 'ισοπαλία σε {n} παρτίδες', 'ισοπαλίες σε {n} παρτίδες'
    ).format(n=format_number(why.games))
  else:
    text = _(trait.text, n=number)
  return {
    'number': number,
    'text': text,
    'crew': amount(unit, why.everybody, why.games),
    # What is counted, not measured, says so: the average one of us in as many games.
    'as_many': unit == 'times',
  }


def tip_text(tip):
  """A chess_profile.Tip as (icon, words)."""
  if tip.key == 'clock':
    return 'hourglass-split', _(
      'Υπομονή. {n} από τις {all} ήττες ήρθαν όταν έπεσε η σημαία.', n=tip.n, all=tip.out_of
    )
  if tip.key == 'closes':
    return 'shield-check', _(
      'Μην παραδίνεσαι. {n} από τις {all} κερδισμένες θέσεις δεν έγιναν νίκη.',
      n=tip.n,
      all=tip.out_of,
    )
  if tip.key == 'endings':
    return 'hourglass-bottom', _(
      'Άλλαξε κομμάτια. Στα φινάλε βγάζει {p}% των πόντων, σε {n} παρτίδες.',
      p=format_number(100 * tip.n / tip.out_of),
      n=tip.out_of,
    )
  text = (
    'Με τα μαύρα παίξε {opening}. Εκεί έχει πάρει {points} από τους {n} πόντους.'
    if tip.white
    else 'Με τα λευκά πήγαινέ το σε {opening}. Εκεί έχει πάρει {points} από τους {n} πόντους.'
  )
  points = format_number(tip.n, 0 if tip.n == int(tip.n) else 1)
  return 'book', _(text, opening=opening_name(tip.opening), points=points, n=tip.out_of)


def tagline(god):
  """What the poster says under the name."""
  return _('Ο {god} των Πουρέδων', god=god.short) if god else _('Παίζει σκάκι με τους Πουρέδες')


def years_text(god):
  since, until = god.years
  if not until:
    return _('Παγκόσμιος πρωταθλητής από το {year}', year=since)
  return _('Παγκόσμιος πρωταθλητής {years}', years='%d–%d' % (since, until))


app.jinja_env.globals['god_years'] = years_text


def said_text(said):
  """What there is to say about a move (chess_profile.said)."""
  if said is None:
    return ''
  if isinstance(said, str):
    return _(chess_profile.LINES[said])
  if isinstance(said, tuple):
    return opening_name(said)
  return _('Σκέφτηκε {time}.', time=time_text(said))


###############################################################################
# All of us
###############################################################################
@app.template_global('chess_roster')
def roster():
  """[Poster] of everybody in the chess club with a name on chess.com, once per request."""
  if 'chess_roster' not in flask.g:
    rows = chess_club.elo_table(chess_club.handles(club_elo.chess_members()), everyone=True)
    schools = chess_gods.of(tuple(row['username'] for row in rows))
    flask.g.chess_roster = [
      Poster(
        user=row['member'],
        name=row['handle'],
        elo=row['elo'],
        peak=row['peak'],
        place=place if row['games'] else None,
        school=schools[row['username']],
      )
      for place, row in enumerate(rows, 1)
    ]
  return flask.g.chess_roster


def crew_text(why):
  """The same number for all of us, next to one of why_text()."""
  text = _('η παρέα {n} σε τόσες παρτίδες') if why['as_many'] else _('η παρέα {n}')
  return text.format(n=why['crew'])


def waits_text(school):
  """How long until they are a god, for whoever isn't one yet."""
  return plural(school.more, 'Σε {n} παρτίδα μαθαίνουμε', 'Σε {n} παρτίδες μαθαίνουμε').format(
    n=school.more
  )


app.jinja_env.globals['chess_waits'] = waits_text


def poster_of(user_db):
  """The Poster of a member, or None for whoever has no chess profile."""
  if not chess_url(user_db):
    return None
  return next((one for one in roster() if one.user.key == user_db.key), None)


@app.template_global('chess_card')
def card_of(user_db):
  """What the page of a member says about this one (bit/chess_card.html), None for whoever has
  none."""
  one = poster_of(user_db)
  if not one:
    return None
  god = one.school.god
  if not god:
    text = waits_text(one.school) + '.'
  elif not one.school.why:
    text = _(god.school)
  else:
    why = why_text(one.school.why[0])
    text = '%s %s, %s.' % (why['number'], why['text'], crew_text(why))
  return {
    'photo': god and god.photo,
    'title': tagline(god),
    'why': text,
    'url': chess_url(user_db),
  }


@app.template_global('chess_photos')
def photos(*more):
  """The photos that the posters need a credit for, with those of the community."""
  gods = [one.school.god for one in roster() if one.school.god]
  return [god.photo for god in chess_gods.ALL.values() if god in gods] + [one.photo for one in more]


app.jinja_env.globals['photo_licences'] = legends.LICENCES
app.jinja_env.globals['chess_stars'] = chess_community.STARS


def in_club(user_db):
  return bool(user_db) and not user_db.outsider and clubs.CHESS in user_db.club_tags_keys()


@app.template_global('chess_url')
def chess_url(user_db):
  """The chess profile of a member, or None for whoever has none."""
  if not (in_club(user_db) and user_db.active and (user_db.chess or '').strip()):
    return None
  return flask.url_for('chess_player', username=user_db.username) if user_db.username else None


@app.template_global('chess_href')
def chess_href(user_db):
  """As player_href(), to the chess profile of whoever has one."""
  url = chess_url(user_db) if user_db.username else None
  return markupsafe.Markup(' href="%s"') % url if url else player_href(user_db)


###############################################################################
# The page of one of us
###############################################################################
@app.route('/clubs/chess/players/<username>/')
def chess_player(username):
  user_db = model.User.get_by('username', username)
  mine = poster_of(user_db)
  if not mine:
    flask.abort(404)
  posters, name = roster(), mine.name.lower()
  book = chess_style.book(frozenset(one.name.lower() for one in posters))
  seats, god = book[name], mine.school.god
  user_of = {one.name.lower(): one.user for one in posters}
  elos = {one.name.lower(): one.elo for one in posters if one.elo}
  me = viewer()
  knows = in_club(me) or bool(me and me.admin)
  return flask.render_template(
    'player/chess.html',
    html_class='clubs-page',
    title='%s, %s' % (user_db.nickname, _('Σκάκι')),
    share_title='%s: %s' % (user_db.nickname, tagline(god)),
    description=_(
      '{name} στο σκάκι: {n} παρτίδες με την παρέα, και σε ποιον παγκόσμιο πρωταθλητή μοιάζει.'
      if god
      else '{name}, στο σκάκι με τους Πουρέδες.',
      name=user_db.nickname,
      n=len(seats),
    ),
    og_image=flask.url_for(
      'og_chess_player',
      username=username,
      v='%s-%s-%s' % (god.key if god else 'open', round(mine.elo or 0), user_db.photo or 0),
    ),
    og_image_alt=tagline(god),
    user_db=user_db,
    is_me=bool(me) and me.key == user_db.key,
    can_edit=bool(me) and (me.key == user_db.key or me.admin),
    mine=mine,
    tagline=tagline(god),
    nation=nation(flag_of(user_db)),
    why=[why_text(one) for one in mine.school.why],
    misses=why_text(mine.school.misses),
    crew_text=crew_text,
    ranked=sum(one.place is not None for one in posters),
    standing=chess_tour.of(user_db),
    tally=chess_profile.tally(seats),
    pace=chess_profile.pace(seats),
    first=seats[0].day if seats else None,
    bars=[(bar, amount(bar.trait.unit, bar.value, 0)) for bar in chess_profile.bars(name, book)]
    if len(seats) >= chess_style.FEW
    else [],
    books=[(white, chess_profile.openings(seats, white)) for white in (True, False)],
    opening_name=opening_name,
    rivals=[(one, user_of[one.username]) for one in chess_profile.rivals(seats)],
    last=[last_game(seat, user_of) for seat in reversed(seats[-LAST:])],
    immortal=immortal(seats, elos, user_of),
    stage=stage(mine),
    elo_of=elos,
    moved_ago=moved_ago,
    versus=versus(me, name, book),
    challenge=chess_club.CHALLENGE_URL % mine.name if knows else None,
    plan=plan_of(seats) if knows else None,
    others=[one for one in posters if one is not mine],
    time_text=time_text,
  )


@app.template_global('chess_stage')
def stage(whose=None, asks=False):
  """The Stage with up to four of the games that are on: the ones that started last, or on the
  page of a player only theirs, with those that wait for them to move first. asks: whether
  chess.com says how they stand now, which takes its time, or they are as we know them."""
  user_of = {one.name.lower(): one.user for one in roster()}
  names = list(user_of)
  games, is_old = (chess_running(names), False) if asks else chess_known(names)
  if whose:
    name = whose.name.lower()
    waits = lambda one: one['turn'] == ('white' if one['white'] == name else 'black')
    games = [one for one in games if name in (one['white'], one['black'])]
    games.sort(key=lambda one: (not waits(one), one['until'] or 0))
  return Stage(
    games=[(one, user_of[one['white']], user_of[one['black']]) for one in games[:4]],
    elo_of={one.name.lower(): one.elo for one in roster() if one.elo},
    whose=whose,
    url=flask.url_for('chess_now', username=whose and whose.user.username) if is_old else None,
  )


@app.route('/clubs/chess/now/')
@app.route('/clubs/chess/players/<username>/now/')
def chess_now(username=None):
  """The games that are on, for a page that is there already and has them as they were."""
  whose = poster_of(model.User.get_by('username', username)) if username else None
  if username and not whose:
    flask.abort(404)
  return no_store(
    flask.render_template('bit/chess_now.html', stage=stage(whose, asks=True), moved_ago=moved_ago)
  )


def versus(me, name, book):
  """The Rival that whoever looks has in this player, from the side of whoever looks: None
  when one of the two doesn't play, and with no games before they have met."""
  mine = (me.chess or '').strip().lower() if in_club(me) else ''
  if not mine or mine == name or mine not in book:
    return None
  for one in chess_profile.rivals(book[mine]):
    if one.username == name:
      return one
  return chess_profile.Rival(name, chess_profile.tally([]), None)


def last_game(seat, user_of):
  how = 'mate' if seat.mate else 'time' if seat.timeout else ''
  return {
    'other': user_of[seat.other],
    'white': seat.white,
    'point': {1: '1', 0: '0'}.get(seat.result, '½'),
    'opening': opening_name(chess_openings.find(seat.opening)),
    'moves': (seat.plies + 1) // 2,
    'how': {'mate': _('ματ'), 'time': _('στον χρόνο')}.get(how, ''),
    'gems': len(seat.gems),
    'day': format_date(seat.day, 'short'),
    'url': seat.game['Link'],
  }


def immortal(seats, elos, user_of):
  """Their nicest win for the stage (macro/chess.html, replay), or None."""
  seat = chess_profile.immortal(seats, elos)
  if not seat:
    return None
  positions = chess_profile.replay(seat)
  for one in positions:
    one['text'] = said_text(one.pop('say'))
    one['clocks'] = [clock_text(clock) for clock in one['clocks']]
  return {
    'white': user_of[seat.me if seat.white else seat.other],
    'black': user_of[seat.other if seat.white else seat.me],
    'side': 'white' if seat.white else 'black',
    'day': format_date(seat.day),
    'moves': (seat.plies + 1) // 2,
    'opening': opening_name(chess_openings.find(seat.opening)),
    'url': seat.game['Link'],
    'at': chess_profile.opens_at(seat),
    'positions': positions,
    'chances': [round(one, 1) for one in seat.chances],
    'gems': seat.gems,
    'daily': seat.daily,
    'timed': any(positions[-1]['clocks']),
    'accuracy': format_number(sum(seat.accuracy) / len(seat.accuracy)),
  }


def plan_of(seats):
  """How to beat them, for the club: the tips and the trap, or None for nothing yet."""
  if len(seats) < chess_style.FEW:
    return None
  trap = chess_profile.trap(seats)
  found = {
    'tips': [tip_text(tip) for tip in chess_profile.tips(seats)],
    'trap': trap,
    'moves': chess_profile.numbered(trap.sans) if trap else '',
  }
  return found if found['tips'] or trap else None


###############################################################################
# Their flag
###############################################################################
def whose():
  """Whose chess profile it is to change: their own, or anybody's for an admin. Only of
  whoever is in the chess club."""
  user_db, username = auth.current_user_db(), flask.request.args.get('of')
  if username and user_db.admin:
    user_db = model.User.get_by('username', username)
  if not in_club(user_db):
    flask.abort(404)
  return user_db


@app.route('/profile/chess/')
@auth.login_required
def chess_edit():
  user_db = whose()
  is_me = user_db.key == auth.current_user_key()
  mine = flag_of(user_db)
  return flask.render_template(
    'player/chess_edit.html',
    title='Το σκακιστικό σου προφίλ' if is_me else user_db.name,
    user_db=user_db,
    is_me=is_me,
    of=None if is_me else user_db.username,
    elo=club_elo.of(user_db).get(clubs.CHESS),
    mine=mine,
    nation=nation(mine),
    first=[(key, nation(key)) for key in chess_profile.FIRST],
    world=[(flags.OURS, nation(flags.OURS)), *flags.WORLD],
    tap=TeamTapForm(),
  )


@app.route('/profile/chess/save/', methods=['POST'])
@auth.login_required
def chess_save():
  """One tap on a flag."""
  tapped_or_400()
  user_db, form = whose(), flask.request.form
  flag = chess_profile.clean_flag(form.get('value') or '')
  if form.get('name') != 'flag' or not flag:
    flask.abort(400)
  save_flag(user_db.key, flag)
  return flask.jsonify(saved=True)


@ndb.transactional()
def save_flag(user_key, flag):
  user_db = user_key.get(use_cache=False)
  user_db.chess_flag = flag
  user_db.put()
