"""What the desk of Poures TV (tv_desk.py) has on it, for the page that it stands on: every show,
ad, mood and old match, if it is in, if it has anything to tell now, how many have watched it and
who has turned it by hand.

There is no page here, and nobody is asked who they are: the room that has the desk does both.
What is on now and what comes next is in the list of the channels (tv/channels.html), which goes
by the clock of whoever looks at it."""

import collections
from datetime import datetime

import flask
import markupsafe

from i18n import format_date
from i18n import gettext as _
import live_store
import model
from once import asking_once
import replays
import seasons
import tv_desk
import tv_guide
import tv_ratings

from . import tv_programme
from . import tv_spots
from .live import show as show_of
from .tv_replay import cup_of
from .tv_shows import SHOWS

# How the moods are called. The four of the real Slams have the names of ours.
MOOD_NAMES = {seasons.FINALS: 'Finals', tv_desk.PLAIN: 'Χωρίς κύπελλο'} | {
  look: seasons.name_of(look) for look in seasons.LOOKS.values()
}

# kind and name: for tv_desk.turn(). tag: what kind of a show it is, or the sign of the ad.
# is_ready: it has something to tell now. turned: (who, when) somebody did it by hand, or None.
# channels: where a show can be. viewers: how many have watched it in the last seven days.
Item = collections.namedtuple(
  'Item', 'kind name title tag icon is_on is_ready turned channels viewers', defaults=(0,)
)


def turned(change):
  """(who, when) of a change on the desk, or None."""
  if not change:
    return None
  return model.User.get_by_id(change['by']), datetime.fromisoformat(change['at'])


@asking_once()
def channels():
  """[(a channel, its shows)], and a show that is on two of them is there twice."""
  viewer, out = tv_programme.viewer_of(True, True), tv_desk.changes().get(tv_desk.SHOW, {})
  seen, found = tv_ratings.seen(), []
  for channel in tv_guide.CHANNELS:
    names = dict.fromkeys(name for zone in channel.zones for name in zone.shows)
    shows = [show_item(SHOWS[name], out.get(name), viewer, seen) for name in names]
    found.append((channel, [one for one in shows if one.name not in tv_desk.ALWAYS]))
  return found


def show_item(one, change, viewer, seen):
  return Item(
    tv_desk.SHOW,
    one.name,
    _(one.title),
    one.tag,
    one.icon,
    not change,
    bool(tv_programme.ready_of(one, viewer)),
    turned(change),
    [
      channel
      for channel in tv_guide.CHANNELS
      if any(one.name in zone.shows for zone in channel.zones)
    ],
    seen.get((tv_desk.SHOW, one.name), 0),
  )


@asking_once()
def ads():
  """Every ad there is. The ones that are for one of us only are ready too, with values that
  could be theirs."""
  viewer, out = tv_spots.Viewer(all_of_them=True), tv_desk.changes().get(tv_desk.SPOT, {})
  viewer.sees_bets = viewer.in_crew = True
  seen = tv_ratings.seen()
  return [
    Item(
      tv_desk.SPOT,
      kind.name,
      _(kind.title),
      kind.sign,
      '',
      kind.name not in out,
      bool(tv_spots.spot_of(kind, viewer, anyway=True)),
      turned(out.get(kind.name)),
      [],
      seen.get((tv_desk.SPOT, kind.name), 0),
    )
    for kind in tv_spots.KINDS
  ]


def moods():
  """How the first channel can look, and before them all how it looks by itself."""
  change, chosen = tv_desk.changes().get('mood'), tv_desk.mood()
  names = [('', _('Μόνο του')), *((mood, _(MOOD_NAMES[mood])) for mood in tv_desk.MOODS)]
  return [
    Item(
      'mood',
      mood,
      name,
      '',
      '',
      mood == chosen,
      True,
      turned(change) if mood == chosen else None,
      [],
    )
    for mood, name in names
  ]


def repeats():
  """The matches that can be played again (replays.py), the finals of the Slams first, and before
  them all the one that the channel takes by itself. name: for tv_desk.pick_replay(). tag: what
  it was for, or when."""
  change, chosen = tv_desk.changes().get('replay'), tv_desk.replay()
  found = [('', _('Μόνο του'), '', '')]
  for one in replays.known():
    live_db = live_store.by_ref(one.ref)
    if live_db and replays.is_one(live_db):
      shown = show_of(live_db)
      cup = cup_of(shown, one.cup)
      tag = '%s · %s' % (cup['name'], cup['round']) if cup else format_date(one.day, 'long')
      icon = 'trophy-fill' if one.cup else 'rewind-fill'
      found.append((one.ref, ' – '.join(shown['names']), tag, icon))
  # It may have been a match that has every point no more.
  chosen = chosen if chosen in [name for name, *_rest in found] else ''
  return [
    Item(
      'replay',
      name,
      title,
      tag,
      icon,
      name == chosen,
      True,
      turned(change) if name and name == chosen else None,
      [],
    )
    for name, title, tag, icon in found
  ]


def preview(kind, name):
  """A show or an ad on a small screen of its own, whether it is in or not, as HTML. '' when it
  has nothing to tell."""
  viewer = tv_programme.viewer_of(True, True)
  if kind == tv_desk.SHOW:
    ready = tv_programme.ready_of(SHOWS[name], viewer)
    values = {'item': ready} if ready else {}
  else:
    viewer = tv_spots.Viewer(all_of_them=True)
    viewer.sees_bets = viewer.in_crew = True
    one = next(one for one in tv_spots.KINDS if one.name == name)
    spot = tv_spots.spot_of(one, viewer, anyway=True)
    values = {'spots': [spot]} if spot else {}
  return markupsafe.Markup(flask.render_template('tv/preview.html', **values)) if values else ''
