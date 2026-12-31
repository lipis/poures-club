"""The page of everybody who runs or rides (animals.py), and all of them together.

/athletes/ is the herd: one card for each of them. Whoever plays tennis has their own page for
that, so this one is at /athletes/<username>/, and theirs has a card for it. Everybody else has
it in the place of their own page (control/player.py). athlete_url() says which of the two.

There is nothing on them that isn't on the pages of the two clubs already (garmin_club.py), and
nothing leads to where it comes from: we stick to the club (Lipis, 2026-12-30). What the coach
says about them (coach.py) is only for themselves, and only while the Academy has a branch."""

import collections

import flask

import academy_store
import animals
import athlete_pages
import auth
import avatars
import coach
import garmin_club
import i18n
import match_cache
import model
import og_cards
import slam_store

from i18n import gettext as _
from i18n import plural
from once import once

from main import app
from .academy import SPORT_ICONS
from .academy import goal_of
from .academy import name_of
from .academy import record_text
from .academy import said
from .academy import squad
from .academy import told
from .academy import week_of
from .og import brand
from .og import drawn
from .og import jpg

HOUR = 3600
CLUBS = tuple(garmin_club.RECORDS)
WHAT = 'Όποιος τρέχει ή κάνει ποδήλατο έχει ένα ζώο μέσα του.'

# claim: which animal it is and why (animals.Claim), None for an egg, who has no entry either
# (control/academy.py). cracks: their records come with the next pull.
Athlete = collections.namedtuple('Athlete', 'member animal claim entry cracks')
# boards: {club: garmin_club.rankings()} of all of them.
Herd = collections.namedtuple('Herd', 'athletes boards')


@once
def herd(today):
  """Everybody in the two clubs, the eggs at the end."""
  found = squad(today)
  claims = animals.pick([entry.athlete for entry in found.entries], today)
  out = [
    Athlete(entry.member, claim.animal, claim, entry, False)
    for entry, claim in zip(found.entries, claims, strict=True)
  ]
  for member_dbs, cracks in ((found.pending, True), (found.hidden, False), (found.unlinked, False)):
    out += [Athlete(member_db, animals.EGG, None, None, cracks) for member_db in member_dbs]
  return Herd(out, found.boards)


def is_athlete(user_db):
  return bool(user_db.active and set(CLUBS) & set(user_db.club_tags_keys()))


def plays(user_db):
  """Whether their own page is about their tennis (control/player.py)."""
  return bool(user_db.plays_tennis or match_cache.player_matches(user_db.key))


@app.template_global('athlete_url')
def athlete_url(user_db):
  """Where the page of an athlete is."""
  endpoint = 'athlete' if plays(user_db) else 'player_profile'
  return flask.url_for(endpoint, username=user_db.username)


def why(claim):
  return told(claim.text, claim.values)


def line_of(one):
  if one.cracks:
    return _('Ραγίζει. Ό,τι είναι, βγαίνει με το επόμενο τράβηγμα.')
  return _(one.animal.line)


@app.template_global('athlete_card')
def card_of(user_db):
  """What the tennis page of somebody has about this one, None for whoever has no records."""
  if not is_athlete(user_db):
    return None
  for one in herd(slam_store.today()).athletes:
    if one.member.key == user_db.key and one.claim:
      return {'animal': one.animal, 'why': why(one.claim), 'url': athlete_url(user_db)}
  return None


@app.template_global('herd_animals')
def herd_animals():
  """What they all are, and nobody by name, for the pages that lead here."""
  return [one.animal for one in herd(slam_store.today()).athletes if one.claim]


###############################################################################
# One of them
###############################################################################
def records_of(one, boards):
  """Every record of theirs, with its place among ours."""
  rows = []
  for club, some in boards.items():
    page = flask.url_for('club_%s' % club)
    for (type_id, *_rest), board in zip(garmin_club.RECORDS[club], some, strict=True):
      for place, row in enumerate(board['rows'], 1):
        if row['member'].key == one.member.key:
          rows.append(
            {
              'id': type_id,
              'icon': SPORT_ICONS[club],
              'name': _(board['name']),
              'shown': record_text(type_id, row['value']),
              'pace': next((text for icon, text in row['stats'] if icon != 'heart-pulse'), ''),
              'date': row['date'],
              'race': row['race'],
              'activity': row['name'],
              'place': place,
              'of': len(board['rows']),
              'url': '%s#%s' % (page, board['key']),
            }
          )
  return rows


def numbers_of(one, records):
  """[(a number, what it is)] for under the name."""
  firsts = sum(row['place'] == 1 for row in records)
  years = [row['date'].year for row in records if row['date']]
  rows = []
  if one.entry.athlete.km:
    rows.append((i18n.format_number(one.entry.athlete.km), _('χλμ. στο κοντέρ')))
  if firsts:
    rows.append((firsts, plural(firsts, 'πρώτη θέση', 'πρώτες θέσεις')))
  if years:
    rows.append((min(years), _('το πιο παλιό ρεκόρ')))
  return rows


def rival_of(one, boards):
  """(who it is, how close) of their natural enemy. Everybody needs one."""
  rival = animals.rival(boards, one.member.key)
  if not rival:
    return None, _('Κανένας. Ακόμα.')
  what = _(coach.NAMES[rival.type_id])
  if not rival.seconds:
    return rival.member, said('{what}: ο ίδιος χρόνος, στο δευτερόλεπτο.', what=what)
  apart = _('{n} δευτ.', n=rival.seconds)
  if rival.seconds >= 60:
    apart = garmin_club.format_time(rival.seconds)
  return rival.member, said('{what}: {apart} διαφορά.', what=what, apart=apart)


def coach_says(one, viewer_db, today):
  """The goal and the week of whoever is looking at their own page, None for anybody else."""
  if not viewer_db or viewer_db.key != one.member.key or not academy_store.branch():
    return None
  week, _url = week_of(viewer_db, one.entry, today)
  return {'goal': goal_of(one.entry, today), 'week': week}


def page_of(user_db, viewer_db):
  """What the page has for somebody who is in one of the two clubs, None for the others."""
  if not is_athlete(user_db):
    return None
  today = slam_store.today()
  found = herd(today)
  one = next((one for one in found.athletes if one.member.key == user_db.key), None)
  if not one:
    return None
  is_me = bool(viewer_db and viewer_db.key == user_db.key)
  context = {
    'animal': one.animal,
    'line': line_of(one),
    'herd': [(other, other is one) for other in found.athletes],
    'medals': athlete_pages.medals(),
    'is_me': is_me,
    'og_image': picture_url(one),
    'og_image_alt': '%s: %s' % (name_of(user_db), _(one.animal.name)),
    'share_title': '%s: %s' % (name_of(user_db), _(one.animal.name)),
    'description': line_of(one),
  }
  if not one.claim:
    # What it takes, for whoever is in there.
    club = next(club for club in CLUBS if club in user_db.club_tags_keys())
    hatch = flask.url_for('club_%s' % club) + '#join' if is_me and not one.cracks else ''
    return context | {'hatch': hatch}
  records = records_of(one, found.boards)
  under_three = garmin_club.sub_3(found.boards[garmin_club.MARATHON])
  return context | {
    'why': why(one.claim),
    'kinds': one.entry.kinds,
    'numbers': numbers_of(one, records),
    'guide': [
      (fact, told(fact.text, fact.values)) for fact in animals.guide(one.entry.athlete, one.animal)
    ],
    'rival': rival_of(one, found.boards),
    'records': records,
    'sub_3': next((row for row in under_three if row['member'].key == user_db.key), None),
    'sub_3_alone': len(under_three) == 1,
    'bench': coach_says(one, viewer_db, today),
    'description': '%s %s' % (line_of(one), why(one.claim)),
  }


@app.route('/athletes/<username>/')
def athlete(username):
  user_db = model.User.get_by('username', username)
  if not user_db or not is_athlete(user_db):
    flask.abort(404)
  if not plays(user_db):
    return flask.redirect(athlete_url(user_db))
  page = page_of(user_db, auth.current_user_db())
  return flask.render_template(
    'athletes/athlete.html',
    title=user_db.name,
    html_class='athlete-view',
    og_type='profile',
    user_db=user_db,
    plays=True,
    **page,
  )


###############################################################################
# All of them
###############################################################################
@app.route('/athletes/')
def athletes():
  found = herd(slam_store.today()).athletes
  taken = [one.animal.key for one in found if one.claim]
  what = _(WHAT)
  if len(set(taken)) == len(taken):
    what += ' ' + _('Και κανείς δεν έχει το ίδιο με άλλον.')
  return flask.render_template(
    'athletes/herd.html',
    title='Το κοπάδι',
    html_class='athlete-view',
    description=what,
    og_image=flask.url_for('og_herd', v=og_cards.ANIMALS),
    og_image_alt=_('Το κοπάδι'),
    herd=[(one, why(one.claim)) for one in found if one.claim],
    medals=athlete_pages.medals(),
    eggs=[one for one in found if not one.claim],
  )


###############################################################################
# Their pictures
###############################################################################
def picture_url(one):
  """Another one for another animal or another photo, so that chat apps ask for it again."""
  version = '%d-%s-%d' % (og_cards.ANIMALS, one.animal.key, avatars.version(one.member))
  return flask.url_for('og_athlete', username=one.member.username, v=version)


@app.route('/og/athlete/<username>.jpg')
def og_athlete(username):
  user_db = model.User.get_by('username', username)
  if not user_db or not is_athlete(user_db):
    flask.abort(404)
  everybody = herd(slam_store.today()).athletes
  one = next((one for one in everybody if one.member.key == user_db.key), None)
  if not one:
    flask.abort(404)
  animal = one.animal
  photo = avatars.one(user_db)
  name = name_of(user_db)
  card = drawn(og_cards.animal_card, animal.key, animal.name, animal.line, name, photo)
  return jpg(card, HOUR)


@app.route('/og/athletes.jpg')
def og_herd():
  return jpg(drawn(og_cards.herd_card, 'Το κοπάδι', WHAT, brand()), 24 * HOUR)
