"""The shop of Poures TV: the things of the club and of its card table, the way that somebody
sells them on TV at three in the morning. They are ads like the rest, and together they are a
show of the second channel.

The club sells nothing, and gets nothing from the shops that do (poures_chips.py). So each thing
says what can be done about it: NOW somebody has it, SOON it isn't ready yet, and NEVER is for
what no money buys. A tap opens our own page about it, which has the shops and the day that we
saw the price, and never a shop.

What is for a card table is for us alone, like everything with cards in it. Of our own chips there
is a picture and that they are on their way: how many they are and who begins with which of them
is for their page to say. None of it is ever on the channel of the kids, which has no ads."""

import flask

import clubs
from i18n import format_date
from i18n import gettext as _
import poures_chips
import slam_store

from .band_tour import is_on as on_tour
from .tv_shows import from_spot
from .tv_shows import show
from .tv_shows import words
from .tv_spots import SALE
from .tv_spots import spot

NOW, SOON, NEVER = 'now', 'soon', 'never'
# For each of them the icon and the words on the bar along the bottom, and why it is on.
STATES = {
  NOW: ('cart-fill', 'Πάρ’ το τώρα', 'Το βλέπεις γιατί κάτι σου λείπει. Ίσως αυτό.'),
  SOON: ('hourglass-split', 'Σύντομα', 'Το βλέπεις γιατί ανυπομονούμε κι εμείς.'),
  NEVER: ('x-lg', 'Δεν πωλείται', 'Το βλέπεις γιατί δεν αγοράζονται όλα.'),
}
NAMES = 8  # on a poster, or else only the lines of the draw
# In the order that the show has them.
THINGS = ('crisps', 'case', 'deck', 'mat', 'spare', 'shirt', 'print')


def about(thing, state, url, name, line, word, note='', **shown):
  """An ad for one of them. name, line and note: next to its picture. word: on the bar, after
  what can be done about it."""
  icon, label, why = STATES[state]
  return dict(
    shown,
    near=SALE,
    url=url,
    why=_(why),
    news='%s: %s' % (_(label), name),
    thing=thing,
    state=state,
    icon=icon,
    label=_(label),
    name=name,
    line=line,
    note=note,
    word=word,
  )


def for_table(viewer, thing, key, state, *said, **shown):
  """Something for a card table, None for whoever isn't one of us. key: where it is on the page
  of our chips, which also has what it costs."""
  if not viewer.in_crew:
    return None
  found = next((one for one in poures_chips.MISSING if one.key == key), None)
  url = flask.url_for('poures_chips', _anchor=key or None)
  return about(thing, state, url, *said, euros=found and found.shop.euros, **shown)


@spot('crisps', clubs.POKER, 'POURES CHIPS', 'Τέσσερις γεύσεις')
def crisps(viewer):
  return for_table(
    viewer,
    'crisps',
    '',
    SOON,
    _('Τέσσερις γεύσεις'),
    _('Καμία δεν τρώγεται.'),
    _('Μην τηλεφωνείς ακόμα.'),
    ', '.join(map(_, poures_chips.FLAVOURS.values())).capitalize(),
  )


@spot('case', clubs.POKER, 'THE NEW SET', 'Το νέο σετ')
def case(viewer):
  name, line = _('Το νέο σετ'), _('Όλη η βραδιά σε μία βαλίτσα.')
  return for_table(viewer, 'case', 'case', SOON, name, line, _('Δεν είδες τίποτα.'))


@spot('deck', clubs.POKER, 'SUPER JUMBO', 'Η τράπουλα')
def deck(viewer):
  return for_table(
    viewer,
    'deck',
    'deck',
    NOW,
    _('Η τράπουλα'),
    _('Τη βλέπεις και χωρίς γυαλιά.'),
    _('Πάτα και σου λέμε πού.'),
    _('Πλένεται. Η μπλόφα σου όχι.'),
  )


@spot('mat', clubs.POKER, 'ALL IN GREEN', 'Η τσόχα')
def mat(viewer):
  return for_table(
    viewer,
    'mat',
    'mat',
    NOW,
    _('Η τσόχα'),
    _('Από κάτω είναι το τραπέζι της κουζίνας.'),
    _('Πάτα και σου λέμε πού.'),
    _('Δεν θα το μάθει κανείς.'),
  )


@spot('spare', clubs.POKER, 'NO NAME', 'Μάρκες')
def spare(viewer):
  return for_table(
    viewer,
    'spare',
    'chips',
    NOW,
    _('Μάρκες'),
    _('Χωρίς νούμερα. Χωρίς πατάτα. Υπάρχουν.'),
    _('Πάτα και σου λέμε πού.'),
    _('Μέχρι να έρθουν οι δικές μας.'),
  )


@spot('shirt', None, 'ONE NIGHT ONLY', 'Το T-shirt')
def shirt(viewer):
  """The T-shirt of the tour (band_tour.py). It has a page for as long as there is a concert."""
  if on_tour():
    url = flask.url_for('band_tour', _anchor='shirt')
    state, word = NEVER, _('Κοστίζει μία βραδιά.')
  else:
    url, state, word = '', SOON, _('Με την πρώτη συναυλία.')
  return about('shirt', state, url, _('Το T-shirt'), _('Το φοράς μόνο αν ήσουν εκεί.'), word)


@spot('print', clubs.TENNIS, 'FREE POSTER', 'Η αφίσα')
def print_of_draw(viewer):
  """The poster of the draw of a Slam: the next one, for as long as it hasn't been drawn, or else
  the last one that was."""
  slam_dbs = slam_store.real_slams()
  ahead = [db for db in slam_dbs if db.status == 'open' and db.draw_at and not db.draw_done]
  drawn = [db for db in slam_dbs if db.draw_done and db.draw]
  if ahead:
    slam_db = min(ahead, key=lambda db: db.draw_at)
    day = format_date(slam_store.local_date(slam_db.draw_at), 'day')
    state, word = SOON, _('{day}, μαζί με την κλήρωση.', day=day)
    lines = ['?'] * 4
  elif drawn:
    slam_db = max(drawn, key=lambda db: db.draw_done)
    state, word = NOW, _('Δωρεάν. Τον τοίχο τον βάζεις εσύ.')
    ids = [user_id for user_id in slam_db.draw['lines'] if user_id is not None]
    people = slam_store.people(ids) if len(ids) <= NAMES else {}
    lines = [people[user_id].nickname if people else '' for user_id in ids[:NAMES]]
  else:
    return None
  return about(
    'print',
    state,
    flask.url_for('slam_view', ref=slam_db.ref),
    _('Η αφίσα'),
    _('Εδώ πάνω δεν έχει χάσει κανείς ακόμα.'),
    word,
    slam=slam_db.name,
    lines=lines,
  )


@show('sale', 'Πάρ’ το τώρα', 'TELESHOPPING', 'telephone-fill')
def sale(viewer):
  """All of them one after the other, with what whoever sells them has to say."""
  yield words(
    _('Δεν πουλάμε τίποτα.'),
    _('Σου λέμε μόνο πού θα το βρεις.'),
    icon='telephone-fill',
    seconds=6,
  )
  for name in THINGS:
    yield from from_spot(name, viewer)
  yield words(_('Μα περιμένετε!'), _('Δεν έχει άλλο.'), icon='megaphone-fill', seconds=6)
