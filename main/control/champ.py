"""The page of the champion (champ.py). A hidden page: only the list in the admin, their
own profile (own_pages.py) and the page of one match lead to it. Its address is a secret,
who gets in is in control/secret_page.py, and only the one who made it adds its file, with
the form at the bottom."""

import base64
from datetime import datetime
import io
import json
import re
import uuid

import flask
import flask_wtf
from google.appengine.ext import ndb
from PIL import Image

import avatars
import band
import bets
import champ
import config
import eggs
import former
import i18n
import match_cache
import model
import og_cards
import photo
import slam_store

from i18n import gettext as _

from main import app
from .bet import ticket_with
from .history import viewer
from .og import brand
from .og import drawn
from .og import jpg
from .road import hidden
from .secret_page import is_open
from .secret_page import may_open
from .secret_page import page_title

MOST_BYTES = 6 * 1024 * 1024  # of the file, which is saved in one go
FILE = 'champ'  # the model.RunLog with the words
PICTURE = 'champ-%s'  # the model.RunPicture of each picture
TYPES = {'jpg': 'image/jpeg', 'webp': 'image/webp', 'svg': 'image/svg+xml'}
DRAWING = re.compile(rb'\s*<svg [^>]*viewBox="0 0 (\d+) (\d+)"')
# Goes up with every change to what champ.clean() makes of a file. The page then waits
# for the file again, with the form there to add it.
EDITION = 1


class ChampForm(flask_wtf.FlaskForm):
  """Only for the CSRF token: the file is read as it is."""


def champ_or_404():
  champ_db = model.User.get_by('username', champ.CHAMP)
  if not champ_db or not champ_db.active:
    flask.abort(404)
  return champ_db


###############################################################################
# The file
###############################################################################
def saved():
  """What was in the file, or None."""
  file_db = model.RunLog.get_by_id(FILE)
  return file_db.data if file_db and file_db.data['edition'] == EDITION else None


def picture_of(raw, kind):
  """A picture of the file as the page shows it, and its size. ValueError if it isn't one
  of its kind."""
  if kind == 'jpg':
    full, _thumb, size = photo.full_and_thumb(raw)
    return full, size
  if kind == 'svg':
    size = DRAWING.match(raw)
    if not size:
      raise ValueError('Not a drawing')
    return raw, (int(size[1]), int(size[2]))
  try:
    with Image.open(io.BytesIO(raw), formats=[kind]) as image:
      image.load()
      return raw, image.size
  except OSError as error:
    raise ValueError('Not a %s' % kind) from error


def pictures_in(data):
  """The pictures of a file, in base64: {name: (data, (width, height))}."""
  found = {}
  for name, kind in champ.PICTURES.items():
    try:
      found[name] = picture_of(base64.b64decode(data['pictures'][name], validate=True), kind)
    except (LookupError, TypeError) as error:
      raise ValueError('No picture: %s' % name) from error
  return found


def picture_url(file, name):
  """The address of a picture of the file, with what it is at its end: the tags of a
  shared link go by that."""
  version = file['pictures'][name]['version']
  return flask.url_for('champ_picture', name=name, version=version, kind=champ.PICTURES[name])


def champ_share():
  """The picture of a link to the page: the one of its file, or og_champ() without it."""
  file = saved()
  return picture_url(file, 'share') if file else flask.url_for('og_champ')


@ndb.transactional(xg=True)
def save(data, found):
  """A new file in the place of the old one, with its pictures."""
  pictures = {}
  for name, (raw, (width, height)) in found.items():
    pictures[name] = {'version': uuid.uuid4().hex, 'width': width, 'height': height}
    model.RunPicture(id=PICTURE % name, version=pictures[name]['version'], data=raw).put()
  model.RunLog(id=FILE, data=data | {'edition': EDITION, 'pictures': pictures}).put()


###############################################################################
# What it says
###############################################################################
def match_url(match):
  """The page of a champ.Match."""
  match_db = match_cache.matches()[match.index]
  return flask.url_for('match_view', match_id=match_db.key.id())


def axe_says(numbers):
  """What the axe has to say, a number and its words each time: the second one comes with
  the first ball that it cuts."""
  number, day = i18n.format_number, i18n.format_date
  streak, quiet, (won, lost, _level) = numbers['streak'], numbers['unbeaten'], numbers['answers']
  says = [
    (
      number(numbers['won']),
      _('νίκες σε {n} αγώνες.', n=number(numbers['matches']), count=numbers['won']),
    ),
    ('2', _('μισά μπαλάκια. Και τα δύο μέσα.')),
    (
      number(numbers['clean_days']),
      _(
        'από τις {n} μέρες στο γήπεδο δεν με κέρδισε κανείς.',
        n=number(numbers['court_days']),
        count=numbers['clean_days'],
      ),
    ),
  ]
  if len(streak) > 1:
    says.append(
      (
        number(len(streak)),
        _(
          'νίκες στη σειρά, από τις {since} ως τις {until}.',
          since=day(streak[0].day),
          until=day(streak[-1].day),
          count=len(streak),
        ),
      )
    )
  if numbers['whitewashes']:
    count = numbers['whitewashes']
    says.append((number(count), _('φορές 3–0. Δεν το κάνω επίτηδες.', count=count)))
  if quiet['end']:
    count = quiet['days']
    says.append((number(count), _('μέρες χωρίς ήττα. Μετά αφαιρέθηκα.', count=count)))
  if won > lost:
    says.append(('%d–%d' % (won, lost), _('με όποιον μόλις με είχε κερδίσει. Δεν ξεχνάω.')))
  says.append(('1', _('ρακέτα. Την έχω στο σπίτι, για τα δύσκολα.')))
  says.append(('0', _('βήματα, παλμοί και watt. Τι είναι αυτά;')))
  return says


def told(stop, people):
  """The title and the words of a day on the mountain."""
  number, day, kind = i18n.format_number, i18n.format_date, stop['kind']
  if kind == 'first':
    if stop['won'] and not stop['match'].index:
      text = _('Ο πρώτος αγώνας της κατάταξης. Τον κέρδισε, και έγινε το πρώτο No. 1.')
    else:
      text = _('Ο πρώτος του αγώνας.')
    return _('Η πρώτη μέρα'), text
  if kind == 'streak':
    sets = '%d–%d' % stop['sets']
    title = _('{n} νίκες στη σειρά', n=stop['n'])
    return title, _('Ως τις {date}, με {sets} σετ.', date=day(stop['until']), sets=sets)
  if kind == 'worst':
    lost, sets = number(stop['n']), '%d–%d' % stop['sets']
    if stop['won']:
      text = _('Κέρδισε {sets} και έχασε {n} Elo, τα πιο πολλά σε μία μέρα.', sets=sets, n=lost)
    else:
      text = _('Έχασε {n} Elo, τα πιο πολλά σε μία μέρα.', n=lost)
    return _('Η χειρότερη μέρα του'), text
  if kind == 'away':
    title = _('{name} στο No. 1', name=people[stop['who']].nickname)
    return title, _('Για {n} μέρες. Κανείς άλλος δεν το κράτησε τόσο.', n=number(stop['n']))
  if kind == 'back':
    return _('Πάλι πάνω'), _('Από τότε δεν ξανακατέβηκε: {n} μέρες.', n=number(stop['n']))
  if kind == 'peak':
    title = _('Η κορυφή: {elo}', elo=number(stop['elo']))
    return title, _('Κανείς άλλος δεν πέρασε ποτέ τα {elo}.', elo=number(stop['others']))
  if kind == 'quiet':
    name = people[stop['who']].nickname
    title = _('{n} μέρες χωρίς ήττα', n=number(stop['n']))
    text = _('Από τις {date}. Τις σταμάτησε ο παίχτης {name}.', date=day(stop['since']), name=name)
    return title, text
  if stop['gap'] > 0:
    text = _('{n} Elo πάνω από τον επόμενο.', n=number(stop['gap']))
  else:
    text = _('{n} Elo από την κορυφή.', n=number(-stop['gap']))
  return _('Σήμερα: {elo}', elo=number(stop['elo'])), text


def page_data(champ_db, file, all_bets=()):
  """What the page has on it, or None before the first match."""
  today, key = slam_store.today(), champ_db.key
  numbers = match_cache.cached(
    'champ',
    lambda: champ.numbers(match_cache.rows(), key, today, config.ACTIVE_DAYS),
    extra=(key, today),
  )
  if not numbers:
    return None
  who = [row['who'] for row in numbers['rivals']]
  who += [stop['who'] for stop in numbers['moments'] if stop.get('who') not in (None, *who)]
  people = dict(zip(who, former.members(who)))
  match_db = model.Match.get_by_id(file['match']) if file else None
  sides = []
  if match_db:
    sides = [
      (match_db.player1_key, match_db.player1_sets, match_db.elo1, match_db.elo1_diff),
      (match_db.player2_key, match_db.player2_sets, match_db.elo2, match_db.elo2_diff),
    ]
  worst = next((stop for stop in numbers['moments'] if stop['kind'] == 'worst'), None)
  return {
    **numbers,
    'says': axe_says(numbers),
    'stops': [(stop, *told(stop, people)) for stop in numbers['moments']],
    'people': people,
    'photo_match': match_db,
    'photo_sides': [
      (champ_db if side_key == key else people.get(side_key) or former.member(side_key), *rest)
      for side_key, *rest in sides
    ],
    # The Elo of the day, if they won all of it and still never lost more on another one.
    'worst_day': (
      worst['n'] if match_db and worst and worst['won'] and worst['day'] == match_db.date else 0
    ),
    'bets': [
      (shown, [player_db.key for player_db in shown.players].index(key))
      for shown in all_bets
      if shown.stage in ('on', 'over') and key in [player_db.key for player_db in shown.players]
    ],
  }


###############################################################################
# The page
###############################################################################
@app.route('/@champ/')
def champ_page():
  champ_db, me, file = champ_or_404(), viewer(), saved()
  all_bets = bets.everything() if bets.can_see(me) else []
  page = page_data(champ_db, file, all_bets)
  if not page:
    flask.abort(404)
  words = band.told(file['words'], i18n.get_lang()) if file else None
  days = i18n.format_number(page['days'])
  return hidden(
    flask.render_template(
      'champ.html',
      html_class='champ-page',
      title=page_title('champ'),
      share_title=_('{name}: {n} μέρες στο No. 1', name=champ_db.name, n=days),
      description=_('Για να γίνεις πρωταθλητής, πρέπει να κερδίσεις τον πρωταθλητή.'),
      og_image=champ_share(),
      og_image_alt=champ_db.name,
      champ=champ,
      champ_db=champ_db,
      match_url=match_url,
      picture_url=picture_url,
      page=page,
      file=file,
      taken=datetime.fromisoformat(file['at']) if file else None,
      today=slam_store.today(),
      words=words,
      me=me,
      bet_ticket=ticket_with(champ_db, me, all_bets),
      form=ChampForm() if champ.can_add(me) else None,
    )
  )


@app.route('/@champ/link.jpg')
def og_champ():
  """The picture of a link to the page, until it has the one of its file."""
  champ_db = champ_or_404()
  page = page_data(champ_db, None)
  if not page:
    flask.abort(404)
  days = i18n.format_number(page['days'])
  line = 'μέρα στην κορυφή' if page['days'] == 1 else 'μέρες στην κορυφή'
  photo = avatars.one(champ_db)
  card = drawn(og_cards.champ_card, champ_db.name, 'No. 1', days, line, photo, brand())
  return jpg(card, 3600, private=True)


@app.route('/@champ/<any(%s):name>-<version>.<kind>' % ', '.join(champ.PICTURES))
def champ_picture(name, version, kind):
  picture_db = model.RunPicture.get_by_id(PICTURE % name)
  if not picture_db or picture_db.version != version or kind != champ.PICTURES[name]:
    flask.abort(404)
  response = hidden(flask.Response(picture_db.data, mimetype=TYPES[kind]))
  # Every picture has its own address, and a drawing is only ever a picture.
  response.headers['Cache-Control'] = 'private, max-age=31536000, immutable'
  response.headers['Content-Security-Policy'] = "default-src 'none'; style-src 'unsafe-inline'"
  return response


@app.route('/@champ/', methods=['POST'])
def champ_save():
  champ_or_404()
  if not champ.can_add(viewer()):
    flask.abort(404)
  if not ChampForm().validate_on_submit():
    flask.abort(400)
  upload = flask.request.files.get('champ')
  raw = upload.read(MOST_BYTES + 1) if upload else b''
  try:
    if len(raw) > MOST_BYTES:
      raise ValueError('Too big')
    file = json.loads(raw)
    data, found = champ.clean(file), pictures_in(file)
  except ValueError:
    flask.flash('This is not a file of a champion.', category='danger')
  else:
    save(data, found)
    flask.flash('The champion is in.', category='success')
  return flask.redirect(flask.url_for('champ_page'))


###############################################################################
# The easter egg: the way back from the match of the photo
###############################################################################
def has_thumb_up(match_db, player_db):
  """Whether a player of a match has their thumb up on its page: the champion, on the
  match of the day of the photo, where they have it up too. Only for whoever gets into
  their page, because a tap on it leads there (script/site/eggs.ts)."""
  if getattr(player_db, 'username', None) != champ.CHAMP:
    return False  # nearly every time, and with nothing to read
  file, me = saved(), viewer()
  return bool(
    file and file['match'] == match_db.key.id() and eggs.is_on(me) and may_open('champ_page', me)
  )


app.jinja_env.globals['has_thumb_up'] = has_thumb_up


@app.route('/match/<int:match_id>/thumb/', methods=['POST'])
def champ_thumb(match_id):
  """Where it leads. The page of the match doesn't say it, so that nobody reads it there,
  as with the photo on a profile (control/secret_page.py)."""
  champ_db, match_db = champ_or_404(), model.Match.get_by_id(match_id)
  if (
    not match_db
    or champ_db.key not in (match_db.player1_key, match_db.player2_key)
    or not has_thumb_up(match_db, champ_db)
  ):
    flask.abort(404)
  me = viewer()
  if me and me.key != champ_db.key and is_open('champ'):
    eggs.found_page(me.key, 'champ', slam_store.today())
  return flask.jsonify({'url': flask.url_for('champ_page')})
