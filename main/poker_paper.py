"""The front pages of THE DAILY PEEL (poker_news.py) for whoever is reading: in their language,
with the characters of the night instead of its players, and nothing that is not for them.

papers() is all that a page needs. The club gets every big night, and everybody else the ones
that the owner of the place let out (PokerNight.leaked), with the month instead of the day. The
last one is always the first edition, about the pub itself."""

from collections import namedtuple
import re

import i18n
from i18n import gettext as _
from i18n import plural
import poker
import poker_club
import poker_news
import poker_stats
import poker_store
import poker_tour
import summits

PUB = 'pub'  # the ref of the first edition
FRONTS = 4  # on the bar, with the first one on top

# A front page. over: what it says next to its name. date: '' for the one about the pub. head,
# lead and text: its words, text in paragraphs. faces: who is on the photo, star: in front of
# the others. names: who they are, from the left. facts: [(number, what it is)]. quote: what
# the owner of the place has to say. lines and table: only on its own page, what happened as
# [Line] and how a tournament ended as [Row]. hours: when it began and when it was over.
Paper = namedtuple(
  'Paper', 'ref over date head lead text faces star names facts quote lines table hours leaked'
)
Line = namedtuple('Line', 'time kind faces text place')
Row = namedtuple('Row', 'place face name change')


###############################################################################
# Their names
###############################################################################
def _join(names):
  if len(names) < 2:
    return ''.join(names)
  first, last = ', '.join(names[:-1]), names[-1]
  if i18n.get_lang() == 'es' and re.match('h?[ií]', last, re.IGNORECASE):
    return '%s e %s' % (first, last)
  return _('{names} και {last}', names=first, last=last)


def _names(ids, personas, last=False):
  """Whoever these are in a sentence, the guests at the end. last: only their last names."""
  known = [personas[one] for one in ids if one in personas]
  names = [persona.last if last else persona.short for persona in known]
  others = len(ids) - len(known)
  if others:
    names.append(_('ένα άγνωστο πρόσωπο') if others == 1 else _('{n} άγνωστα πρόσωπα', n=others))
  return _join(names)


def _sentence(text, **words):
  """A name can be the first word, and an unknown face has a small letter."""
  text = _(text, **words)
  return text[:1].upper() + text[1:]


def _clock(at):
  return poker_store.to_local(at).strftime('%H:%M')


###############################################################################
# The front pages
###############################################################################
def _with_what_came_before(nights):
  """[(night, who won the tournament before it, {player id: their Elo as they sat down}, {the
  same: what it did to it})]. nights: poker_store.played()."""
  per_night = poker_store.elo(nights)[1]
  found, now, won = [], {}, ()
  for night_db in nights:
    changes = per_night.get(night_db.key.id(), {})
    found.append((night_db, won, {who: now.get(who, poker_tour.START) for who in changes}, changes))
    for player in night_db.players or []:
      who = player['id']
      if player['user'] and who in changes:
        now[who] = now.get(who, poker_tour.START) + changes[who]
    if night_db.tournament:
      won = tuple(poker_stats.winners(night_db))
  return found


def _facts(story):
  facts = [
    (len(story.who), plural(len(story.who), 'παίχτης', 'παίχτες')),
    (poker.time_text(story.seconds), _('ώρες στο τραπέζι', n=poker.time_text(story.seconds))),
  ]
  if story.duel >= 60:
    facts.append((story.duel // 60, _('λεπτά για τους δύο τελευταίους', n=story.duel // 60)))
  elif story.late:
    facts.append((story.late, plural(story.late, 'άργησε', 'άργησαν')))
  return facts


def _paper(n, night_db, before, elo, changes, personas, inside):
  """The front page of a night, the n-th big one."""
  story = poker_news.tell(night_db, before, elo)
  if not inside:
    story = poker_news.outside(story)
  over = poker_store.to_local(story.moments[-1].at)
  day = poker_store.day_text(night_db)
  if not inside:
    # Not the day it was: that is for whoever was there.
    day = '%s %d' % (_(summits.MONTHS[over.month - 1]), over.year)
  who = [one for one in dict.fromkeys(story.star + story.who) if one in personas]
  faces = [personas[one] for one in who]
  # Whoever is on the photo with no name to them is behind all the others.
  strangers = len(story.who) - len(faces)
  return Paper(
    ref=night_db.ref,
    over='EXTRA! EXTRA!' if night_db.special else 'LATE CITY FINAL',
    date=day,
    head=_sentence(poker_news.head(story), star=_names(story.star, personas, last=True)),
    lead=_(
      poker_news.lead(story),
      n=len(story.who),
      hours=poker.time_text(story.seconds),
      time=_clock(story.moments[-1].at),
    ),
    text=[],
    faces=faces,
    star=personas.get(story.star[0]) if len(story.star) == 1 else None,
    names=_names(who + [''] * strangers, personas),
    facts=_facts(story),
    quote=_(poker_news.QUOTES[n % len(poker_news.QUOTES)]),
    lines=[
      Line(
        time=_clock(moment.at),
        kind=moment.kind,
        faces=[personas[one] for one in moment.who if one in personas],
        text=_sentence(texts[len(moment.who) != 1], who=_names(moment.who, personas)),
        place=moment.place,
      )
      for moment, texts in poker_news.lines(story)
    ],
    table=[
      Row(place, personas.get(one), _names([one], personas), changes.get(one))
      for place, ids in story.standing
      for one in ids
    ],
    hours=(_clock(story.moments[0].at), _clock(story.moments[-1].at)),
    leaked=night_db.leaked,
  )


def _first():
  """The one about the pub, from before anything had happened."""
  return Paper(
    ref=PUB,
    over='FIRST EDITION',
    date='',
    head=_(poker_news.PUB_HEAD),
    lead=_(poker_news.PUB_LEAD, pub=poker_club.PUB),
    text=[_(text, owner='%s “%s” %s' % poker_club.OWNER) for text in poker_news.PUB_TEXT],
    faces=[],
    star=None,
    names='',
    facts=[],
    quote='',
    lines=[],
    table=[],
    hours=None,
    leaked=True,
  )


def papers(nights, among, inside, most=None):
  """[Paper] that somebody may read, the newest first. nights: poker_store.played(). among:
  poker_persona.players(), not masked yet. inside: whether they are in the club."""
  personas = {poker.member_id(one.user.key.id()): one.persona for one in among}
  big = [one for one in _with_what_came_before(nights) if poker_news.is_big(one[0])]
  mine = [(n, one) for n, one in enumerate(big) if inside or one[0].leaked]
  found = [_paper(n, *one, personas, inside) for n, one in reversed(mine)]
  return (found + [_first()])[:most]
