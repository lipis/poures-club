"""The page that an athlete gets for something good that they did (athlete_pages.py), its picture,
and the taps of whoever picks them: on the bench of the Academy, on the sheet of the athlete and
on top of the page itself.

Its address, its switch and who gets in are in control/secret_page.py. Everything on it is on the
pages of the two clubs too, and what those don't show any more isn't here either. Only what the
number was on the day of the page is kept, for whoever has done better since."""

from datetime import datetime
import math
import zlib

import flask
from google.appengine.ext import deferred

import academy
import academy_store
import animals
import athlete_pages
import avatars
import club_notify
import coach
import deeds
import garmin_club
import i18n
import invites
import model
import my_runs
import og_cards
import own_pages
import push
import secret_pages
import slam_store
import util

from i18n import gettext as _
from i18n import plural

from main import app
from .academy import may_or_404
from .academy import name_of
from .academy import SPORT_ICONS
from .academy import squad
from .academy import whatsapp
from .athletes import athlete_url
from .athletes import CLUBS
from .athletes import herd
from .athletes import is_athlete
from .athletes import records_of
from .athletes import why
from .history import viewer
from .og import brand
from .og import drawn
from .og import jpg
from .secret_page import endpoint_of
from .secret_page import is_open
from .secret_page import link_of
from .secret_page import may_open
from .secret_page import page_title
from .secret_page import save
from .secret_page import site_words
from .secret_page import taken_words
from .team import TeamTapForm
from .team import tapped_or_400

DAY = 24 * 3600
PICTURE = 1  # goes up when the picture of the page changes
FIRST = 3  # of those who could have one, next to a button. The rest are a tap further.
CHOICES = 4  # of what a page can be for, on the page itself: the best of them, and all the km
# In the code there are some about runs and rides already: whoever has one needs no other.
ROAD_PAGES = 'my_runs_page', 'road_page', 'duo_page', 'rafters_page'


###############################################################################
# What they did, in words
###############################################################################
def number_of(deed):
  """(the number, its unit or '') as they are written in the language of the page."""
  if deeds.is_time(deed):
    return garmin_club.format_time(deed.value), ''
  if deed.type_id == coach.CLIMB:
    return i18n.format_number(deed.value), _('μ.')
  return i18n.format_number(deed.value / 1000, 0 if deed.key == deeds.ALL else 1), _('χλμ.')


def text_of(deed):
  return ' '.join(number_of(deed)).strip()


def called(deed):
  return _(deeds.names()[deed.type_id])


def icon_of(deed):
  if deed.key == deeds.ALL:
    return 'speedometer2'
  if deed.type_id == coach.CLIMB:
    return 'graph-up-arrow'
  return SPORT_ICONS[garmin_club.SPORT[deed.type_id]]


def in_short(deed):
  """For a chip or a line of a list."""
  return {
    'key': deed.key,
    'icon': icon_of(deed),
    'name': called(deed),
    'shown': text_of(deed),
    'date': deed.date,
  }


def places_of(member_key, boards):
  """{the id of a record: their place among ours}."""
  places = {}
  for club, some in boards.items():
    for (type_id, *_rest), board in zip(garmin_club.RECORDS[club], some, strict=True):
      keys = [row['member'].key for row in board['rows']]
      if member_key in keys:
        places[type_id] = keys.index(member_key) + 1
  return places


def deeds_of(entry, boards, today):
  """Everything of theirs that a page can be for, the best first."""
  return deeds.deeds(entry.athlete, places_of(entry.member.key, boards), today)


###############################################################################
# The page
###############################################################################
def theirs_or_404(key):
  """(the file of the page, whose it is)."""
  page_db = model.SecretPage.get_by_id(key)
  user_db = page_db.user_key.get() if page_db and page_db.user_key else None
  return (page_db, user_db) if user_db and user_db.active else flask.abort(404)


def what_shows(page_db, user_db, today):
  """(the athletes.Athlete or None, the athletes.Herd, their deeds, the one that the page is for
  or None): only what the two clubs show today."""
  found = herd(today)
  one = next((one for one in found.athletes if one.member.key == user_db.key), None)
  theirs = deeds_of(one.entry, found.boards, today) if one and one.entry else []
  return one, found, theirs, next((deed for deed in theirs if deed.key == page_db.deed), None)


def stage_of(deed):
  """What site/deed.ts plays. Everything that stands on the way is there in % of it."""
  one = deeds.stage(deed)
  in_metres = one.kind == 'climb' or one.to < 2000
  scale, unit = (1, _('μ.')) if in_metres else (1000, _('χλμ.'))
  decimals = 0 if in_metres or one.kind == 'all' else 1
  return {
    'kind': one.kind,
    'to': one.to / scale,
    'unit': unit,
    'decimals': decimals,
    'seconds': one.seconds,
    'signs': [
      {
        'at': round(100 * at / one.to, 2),
        'text': _(name) if name else i18n.format_number(at / scale),
        'is_wall': one.wall and at == deeds.WALL,
      }
      for at, name in one.signs
    ],
  }


def before(deed, was):
  """Whoever they were on the day of the page, for whoever has done better since: {at: how far
  on the way they get, in % of it, shown: their number}. None for the rest."""
  part = deeds.ghost(deed, was)
  shown = text_of(deed._replace(value=was)) if part else ''
  return {'at': round(100 * part, 2), 'shown': shown} if shown and shown != text_of(deed) else None


def totals(one, records):
  """[(a number, what it is, how it looks)] of everything they have done."""
  rows, km = [], one.entry.athlete.km
  if km:
    whole = i18n.format_number
    rows.append((whole(km), '%s, %s' % (_('χλμ.'), _('όλα τα αθλήματα, από την αρχή')), 'is-all'))
    around = 100 * km / garmin_club.EARTH
    rows.append(('%s%%' % whole(around), _('του γύρου της Γης'), ''))
    marathons = whole(km * 1000 / my_runs.MARATHON)
    rows.append((marathons, _('μαραθώνιοι στη σειρά', n=marathons), ''))
  firsts = sum(row['place'] == 1 for row in records)
  if firsts:
    rows.append((firsts, plural(firsts, 'πρώτη θέση', 'πρώτες θέσεις'), ''))
  return rows


def way_to(records, theirs):
  """Those of the records that have a day, in the order that they came. One run is there once,
  as it is among their deeds."""
  ids = {deed.type_id for deed in theirs}
  rows = [row for row in records if row['date'] and row['id'] in ids]
  return sorted(rows, key=lambda row: row['date'])


def scale_of(athlete):
  """The furthest that they went on foot and on wheels, for whoever did both: {run, ride: in km,
  marks: where in % of the ride another marathon is over, fits: how many are in it}."""
  run, ride = coach.furthest(athlete.records), athlete.records.get(coach.FAR_RIDE)
  if not run or not ride or ride.value <= run:
    return None
  fits = math.floor(10 * ride.value / my_runs.MARATHON) / 10
  part = 100 * my_runs.MARATHON / ride.value
  return {
    'run': run / 1000,
    'ride': ride.value / 1000,
    'marks': [round(part * n, 2) for n in range(1, math.floor(fits) + 1)],
    'fits': i18n.format_number(fits, 0 if fits == int(fits) else 1) if fits > 1 else '',
  }


def giver_of(page_db, user_db, theirs, deed, me):
  """What the strip on top has for whoever may pick, None for the rest."""
  if not may_give(me, user_db):
    return None
  by_db = page_db.by_key.get() if page_db.by_key else None
  what = '%s, %s' % (called(deed), text_of(deed)) if deed else ''
  line = _('Κάναμε μια σελίδα για σένα. Για κάτι καλό που έκανες.')
  if what:
    line = _('Κάναμε μια σελίδα για σένα. Για αυτό: {what}.', what=what)
  shown = [
    one for n, one in enumerate(theirs) if n < CHOICES or one == deed or one.key == deeds.ALL
  ]
  return {
    'user_id': user_db.key.id(),
    'by': name_of(by_db) if by_db else '',
    'deeds': [in_short(one) for one in shown],
    'deed': deed.key if deed else '',
    'said': page_db.said or '',
    'longest': deeds.LONGEST,
    'send': whatsapp(
      me, user_db, line, link_of(athlete_pages.endpoint_of(page_db)), 'Poures Academy'
    ),
    'form': TeamTapForm(),
  }


@app.route('/@<given:key>/')
def athlete_page(key):
  page_db, user_db = theirs_or_404(key)
  today, me = slam_store.today(), viewer()
  one, found, theirs, deed = what_shows(page_db, user_db, today)
  records = records_of(one, found.boards) if one and one.entry else []
  by_db = page_db.by_key.get() if page_db.said and page_db.by_key else None
  line = page_db.said or _(deeds.line_of(deed))
  name = name_of(user_db)
  title = '%s: %s, %s' % (name, called(deed), text_of(deed)) if deed else name
  is_me = bool(me and me.key == user_db.key)
  number, unit = number_of(deed) if deed else ('', '')
  return flask.render_template(
    'athletes/page.html',
    html_class='deed-page',
    title=page_title(key),
    share_title=title,
    description=line,
    og_image=picture_url(page_db, user_db, deed),
    og_image_alt=title,
    member=user_db,
    is_me=is_me,
    giver=giver_of(page_db, user_db, theirs, deed, me),
    deed=deed and in_short(deed),
    number=number,
    unit=unit,
    record=next((row for row in records if deed and row['id'] == deed.type_id), None),
    on_wheels=bool(deed and deeds.is_ride(deed)),
    stage=stage_of(deed) if deed else None,
    before=before(deed, page_db.was) if deed else None,
    is_the_day=bool(deed and deeds.is_the_day(deed, today)),
    line=line,
    by=name_of(by_db) if by_db else 'Poures Academy',
    day=slam_store.local_date(page_db.given),
    way=way_to(records, theirs),
    records=records,
    scale=scale_of(one.entry.athlete) if one and one.entry else None,
    totals=totals(one, records) if records else [],
    animal=one.animal if one else animals.EGG,
    animal_why=why(one.claim) if one and one.claim else '',
    animal_url=athlete_url(user_db) if one else '',
    # Only for them, while nothing of theirs shows.
    join=way_in(user_db) if is_me and not records else '',
  )


def way_in(user_db):
  """Where the steps are for a watch to show here."""
  club = next((club for club in CLUBS if club in user_db.club_tags_keys()), None)
  return flask.url_for('club_%s' % club) + '#join' if club else ''


###############################################################################
# Its picture
###############################################################################
def picture_url(page_db, user_db, deed):
  """Another one for another number or another photo, so that chat apps ask for it again."""
  told = repr((deed and (deed.key, round(deed.value), deed.date), name_of(user_db)))
  version = '%d-%08x-%d' % (PICTURE, zlib.crc32(told.encode()), avatars.version(user_db))
  key = page_db.key.id()
  return flask.url_for('og_athlete_page', key=key, v=version)


def share_image(key):
  """The same, for whoever shows the page somewhere else (control/hidden_page.py)."""
  page_db, user_db = theirs_or_404(key)
  _one, _found, _theirs, deed = what_shows(page_db, user_db, slam_store.today())
  return picture_url(page_db, user_db, deed)


@app.route('/@<given:key>/link.jpg')
def og_athlete_page(key):
  """In Greek, like the others."""
  page_db, user_db = theirs_or_404(key)
  _one, _found, _theirs, deed = what_shows(page_db, user_db, slam_store.today())
  number, unit, what = '', '', page_db.said or deeds.line_of(None)
  if deed:
    with i18n.speaking('el'):
      (number, unit), what = number_of(deed), called(deed)
  card = drawn(
    og_cards.deed_card,
    name_of(user_db),
    number,
    unit,
    what,
    bool(deed and deeds.is_ride(deed)),
    avatars.one(user_db),
    brand(),
  )
  return jpg(card, DAY, private=True)


###############################################################################
# Who gets one
###############################################################################
def may_give(me, user_db):
  """Whether me picks user_db: nobody picks themselves."""
  return bool(
    academy.runs_garmin(me)
    and academy_store.branch()
    and user_db
    and user_db.active
    and user_db.key != me.key
    and (is_athlete(user_db) or athlete_pages.page_of(user_db))
  )


def has_another(me, user_db):
  """Whether somebody has a page about their runs that is in the code, as far as me knows."""
  pages = own_pages.pages_of(user_db)
  return any(page in ROAD_PAGES and may_open(page, me) for page in pages)


def card_of(me, found, today):
  """What the bench shows (macro/deed.html). found: the academy.Squad. first: whoever has done
  something good, the newest and the best of them first. others: the rest of them, with whoever
  shows no records at the end. given: those who have one, me too once I have heard of mine."""
  pages = athlete_pages.everybody()
  could = [db for db in found.everybody if db.key not in pages and may_give(me, db)]
  could = [db for db in could if not has_another(me, db)]
  entries = {entry.member.key: entry for entry in found.entries}
  rows, given = [], []
  for db in could:
    entry = entries.get(db.key)
    theirs = deeds_of(entry, found.boards, today) if entry else []
    deed = theirs[0] if theirs else None
    place = places_of(db.key, found.boards).get(deed.type_id, 99) if deed else 99
    is_new = bool(deed and deeds.is_new(deed, today))
    rows.append((not deed, not is_new, place, len(rows), db, deed, is_new))
  people = [
    {'member': db, 'deed': deed and in_short(deed), 'is_new': is_new}
    for *_order, db, deed, is_new in sorted(rows, key=lambda row: row[:4])
  ]
  for user_key, page_db in pages.items():
    user_db, entry = user_key.get(), entries.get(user_key)
    if user_db and user_db.active and not athlete_pages.is_surprise(page_db.key.id(), me):
      theirs = deeds_of(entry, found.boards, today) if entry else []
      deed = next((deed for deed in theirs if deed.key == page_db.deed), None)
      given.append(
        {
          'member': user_db,
          'deed': deed and in_short(deed),
          'url': flask.url_for(athlete_pages.endpoint_of(page_db)),
          'is_open': is_open(page_db.key.id()),
          'is_known': athlete_pages.is_known(page_db),
        }
      )
  first = [row for row in people if row['deed']][:FIRST]
  return {
    'first': first,
    'others': [row for row in people if row not in first],
    'given': given,
    'form': TeamTapForm(),
  }


@app.template_global('deed_page')
def button_of(user_db):
  """For the sheet of an athlete: {url} of the page they have, {form} for whoever could get one,
  None for neither."""
  me = viewer()
  if not may_give(me, user_db):
    return None
  page_db = athlete_pages.page_of(user_db)
  if page_db:
    return {'url': flask.url_for(athlete_pages.endpoint_of(page_db))}
  return None if has_another(me, user_db) else {'form': TeamTapForm()}


###############################################################################
# The taps
###############################################################################
def picked_or_404(user_id):
  """(whoever is looking, whoever it is about), for a tap that is allowed."""
  me, user_db = may_or_404(academy.runs_garmin), model.User.get_by_id(user_id)
  if not may_give(me, user_db):
    flask.abort(404)
  tapped_or_400()
  return me, user_db


def new_words():
  """For an address that nobody had before."""
  taken = taken_words() | site_words()
  return next(words for words in secret_pages.some_words(1000) if words not in taken)


def back_to(page_db):
  return flask.redirect(flask.url_for(athlete_pages.endpoint_of(page_db)))


def for_what(user_db, wanted):
  """What is kept of it: {deed, was}. It is the one that was asked for, if it is one of theirs,
  else the best of them. None for whoever shows nothing."""
  today = slam_store.today()
  found = squad(today, logs=False)
  entry = next((entry for entry in found.entries if entry.member.key == user_db.key), None)
  theirs = deeds_of(entry, found.boards, today) if entry else []
  asked = [deed for deed in theirs if deed.key == wanted]
  deed = next(iter(asked or theirs), None)
  return {'deed': deed and deed.key, 'was': deed and deed.value}


@app.route('/academy/bench/page/<int:user_id>/', methods=['POST'])
def athlete_page_give(user_id):
  """Picks somebody, and opens their page to be seen first by whoever picked them."""
  me, user_db = picked_or_404(user_id)
  page_db, key = athlete_pages.page_of(user_db), secret_pages.key_of_athlete(user_db.key)
  if not page_db:  # else it was given in another tab
    old_db, now = model.SecretPage.get_by_id(key), datetime.utcnow()
    save(
      key,
      user_key=user_db.key,
      by_key=me.key,
      given=now,
      said=None,
      words=old_db and old_db.words or new_words(),
      open=False,
      opened=None,
      **for_what(user_db, flask.request.form.get('deed')),
    )
    seconds = int(invites.QUIET.total_seconds())
    deferred.defer(tell, user_db.key, me.key, now, _countdown=seconds)
    page_db = athlete_pages.page_of(user_db)
    text = _('Η σελίδα είναι έτοιμη. {name}: το μαθαίνει σε δέκα λεπτά.', name=name_of(user_db))
    util.flash_undo(text, _('Αναίρεση'), flask.url_for('athlete_page_back', user_id=user_id))
  return back_to(page_db)


@app.route('/academy/bench/page/<int:user_id>/edit/', methods=['POST'])
def athlete_page_edit(user_id):
  """What it is for, or what the blackboard says. A tap on a deed leaves the words as they are,
  and the words leave the deed."""
  me, user_db = picked_or_404(user_id)
  page_db = athlete_pages.page_of(user_db) or flask.abort(404)
  form, values = flask.request.form, {}
  if form.get('deed', page_db.deed) != page_db.deed:
    values = for_what(user_db, form['deed'])
  if 'said' in form:
    values['said'] = deeds.clean(form['said']) or None
    values['by_key'] = me.key  # who signs under it
  save(page_db.key.id(), **values)
  return back_to(page_db)


@app.route('/academy/bench/page/<int:user_id>/back/', methods=['POST'])
def athlete_page_back(user_id):
  """Takes it back. Nobody hears of it."""
  _me, user_db = picked_or_404(user_id)
  page_db = athlete_pages.page_of(user_db)
  if page_db:
    save(page_db.key.id(), user_key=None)
    text = _('{name}: η σελίδα δεν υπάρχει πια.', name=name_of(user_db))
    util.flash_undo(text, _('Αναίρεση'), flask.url_for('athlete_page_again', user_id=user_id))
  return flask.redirect(flask.url_for('academy_bench', _anchor='pages'))


@app.route('/academy/bench/page/<int:user_id>/again/', methods=['POST'])
def athlete_page_again(user_id):
  """As it was, with whoever could see it."""
  _me, user_db = picked_or_404(user_id)
  key = secret_pages.key_of_athlete(user_db.key)
  page_db = model.SecretPage.get_by_id(key)
  if not page_db or not page_db.given:
    flask.abort(404)
  save(key, user_key=user_db.key)
  return back_to(page_db)


###############################################################################
# What the athlete hears
###############################################################################
def on_this_day():
  """Every morning (control/branch_desk.py): whoever has a page for something that they did on
  this day, some year ago, hears of it once more. Returns how many did."""
  today, heard = slam_store.today(), 0
  for user_key, page_db in athlete_pages.everybody().items():
    user_db = user_key.get()
    if not user_db or not user_db.active or not athlete_pages.is_known(page_db):
      continue
    _one, _found, _theirs, deed = what_shows(page_db, user_db, today)
    if deed and deeds.is_the_day(deed, today):
      with push.in_lang(user_db):
        title = _('Σαν σήμερα, {year}', year=deed.date.year)
        what = '%s, %s' % (called(deed), text_of(deed))
        body = _('{what}. Παίζει ξανά, στη σελίδα σου.', what=what)
        url = flask.url_for(endpoint_of(page_db.key.id()))
      heard += push.send(user_db, title, body, url, tag='athlete-page')
  return heard


def tell(user_key, by_key, given):
  """given: when they were picked. Taken back or given again since, it is no news any more."""
  club_notify.ensure_config()
  user_db = user_key.get()
  page_db = athlete_pages.page_of(user_db) if user_db and user_db.active else None
  if not page_db or page_db.given != given:
    return
  with push.in_lang(user_db):
    _one, _found, _theirs, deed = what_shows(page_db, user_db, slam_store.today())
    title = _('Έχεις δική σου σελίδα')
    body = _('Για κάτι καλό που έκανες. Τη δείχνεις στους άλλους μόνο αν θες.')
    if deed:
      what = '%s, %s' % (called(deed), text_of(deed))
      body = _('Για αυτό: {what}. Τη δείχνεις στους άλλους μόνο αν θες.', what=what)
    url = flask.url_for(endpoint_of(page_db.key.id()))
  push.send(user_db, title, body, url, tag='athlete-page', by=by_key)
