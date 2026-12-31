"""The page of the last twelve months, /clubs/flow/ (flow.py), and the way in to it from the pages
of Marathon, Cycling and Trails (bit/flow_strip.html).

Whoever sees those sees this one: everybody. No number that isn't rounded is on it, nor in
anything that it sends to the browser."""

import flask

import clubs
import config
import flow as rivers
import flow_store
import garmin_club
import i18n
import og_cards
import summits

from i18n import gettext as _
from i18n import plural

from main import app
from .history import face_url
from .history import GARMIN_PAGES
from .history import viewer
from .og import brand
from .og import drawn
from .og import jpg

TITLE = 'Οι τελευταίοι 12 μήνες'
LINE = 'Όλοι μαζί σε ένα ποτάμι, ό,τι κι αν κάνει ο καθένας.'


def hours_text(seconds):
  """'περίπου 300 ώρες', and never how many exactly."""
  hours = rivers.about(seconds / rivers.HOUR)
  if hours:
    text = plural(hours, 'περίπου {n} ώρα', 'περίπου {n} ώρες')
    return text.format(n=i18n.format_number(hours))
  return _('λιγότερο από μία ώρα') if seconds else _('διάλειμμα')


def streams(people, me):
  """Everybody in the river (flow.river()), with who it is and what it says to whoever points at
  it: all of it together, and each of its twelve months."""
  return [
    stream
    | {
      'member': one.member,
      'mine': bool(me and me.key == one.member.key),
      'says': hours_text(rivers.seconds_of(one)),
      'months': [hours_text(pair[0]) if pair else _('δεν ξέρουμε ακόμα') for pair in one.lately],
    }
    for one, stream in zip(people, rivers.river(people), strict=True)
  ]


def way_in(found, me):
  """What whoever is looking has left to do to be in it: one of flow_store.OUT, 'door' for
  whoever is in none of the clubs, or '' once they are in."""
  if not me or not set(clubs.GARMIN) & set(me.club_tags_keys()):
    return 'door'
  return next((why for why, dbs in found.out.items() if me.key in [db.key for db in dbs]), '')


def month_of(span):
  """Which month most of it is in."""
  start, end = span
  return summits.MONTHS[(start + (end - start) / 2).month - 1]


@app.route('/clubs/flow/')
def club_flow():
  me, found = viewer(), flow_store.river()
  whole, spans = rivers.together(found.people), rivers.spans(found.now)
  short = i18n.months_short()
  return flask.render_template(
    'flow.html',
    html_class='clubs-page',
    title=TITLE,
    share_title='%s | %s' % (_(TITLE), config.BRAND_NAME),
    description=_(LINE),
    og_image=flask.url_for('og_flow', v=version_of(found)) if found.people else None,
    og_image_alt=_('Ένα ποτάμι με πολλά ρεύματα, ένα για τον καθένα μας, ανάμεσα σε δέντρα.'),
    pages=GARMIN_PAGES,
    now=found.now if flow_store.pulled() else None,
    streams=streams(found.people, me),
    out=found.out,
    # Whose file is from another month: the end of their stream is a guess of nobody.
    old=[one for one in found.people if None in one.lately],
    way=way_in(found, me),
    # What the script says next to the hours of a month.
    spans=[' – '.join(i18n.format_date(day, 'tiny') for day in span) for span in spans],
    months=[(short[month - 1], on) for month, on in rivers.month_marks(found.now)],
    today=100 * rivers.NOW / rivers.SIZE,
    trees=rivers.trees(found.people),
    whole=whole,
    most=month_of(spans[whole['most']]) if whole['most'] is not None else None,
    trip=rivers.trip(whole['metres']) if whole['metres'] else None,
    face_url=face_url,
    profile_url=garmin_club.profile_url,
  )


@app.template_global('flow_strip')
def flow_strip():
  """The river with nobody's name on it, for the pages that lead to it. [] while it is dry."""
  return streams(flow_store.river().people, viewer())


def version_of(found):
  """Another one for every pull and for every day, as the order in the river is."""
  return '%s-%d' % (found.now.isoformat(), len(found.people))


@app.route('/og/flow.jpg')
def og_flow():
  people = flow_store.river().people
  if not people:
    flask.abort(404)
  shapes = rivers.outlines(people), rivers.trees(people)
  return jpg(drawn(og_cards.flow_card, _(TITLE), _(LINE), *shapes, brand()), 86400)
