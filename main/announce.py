# coding: utf-8
"""Site announcements: who sees them, when, and how their text turns into HTML.

Plain Python (no App Engine), so the rules are easy to test. The model lives
in model/announcement.py and the pages in control/announcement.py.

The text is plain words, not HTML. Two bits of markup:
  **bold**            -> <strong>bold</strong>
  [label](https://..) -> a link (also /relative/links)
A blank line or a new line is kept as a line break.
"""

import html
import re

from markupsafe import Markup

import clubs

# (key, Bootstrap icon, admin label). Colours are in announce.less.
STYLES = [
  ('news', 'megaphone', 'News'),
  ('event', 'calendar-event', 'Event'),
  ('good', 'trophy', 'Good news'),
  ('heads-up', 'exclamation-triangle', 'Heads-up'),
]
STYLE_KEYS = [key for key, _, _ in STYLES]
ICONS = {key: icon for key, icon, _ in STYLES}

# Who sees it. Clubs are 'club:<key>' from clubs.CLUBS.
AUDIENCES = [
  ('all', 'Everyone'),
  ('members', 'Signed-in members'),
  ('players', 'Ranked players'),
  ('founders', 'Founders'),
  ('visitors', 'Visitors (signed out)'),
] + [('club:%s' % key, 'Club: %s' % name) for key, _, name in clubs.CLUBS]
AUDIENCE_KEYS = [key for key, _ in AUDIENCES]

# Where it shows.
PLACES = [
  ('all', 'Every page'),
  ('home', 'Home page only'),
]
PLACE_KEYS = [key for key, _ in PLACES]

# At most this many banners on a page, newest first.
MAX_SHOWN = 3

_LINK = re.compile(r'\[([^\]\n]+)\]\(((?:https?://|/)[^\s()<>"]+)\)')
_BOLD = re.compile(r'\*\*(.+?)\*\*')


def render(text):
  """Announcement text -> safe HTML (see the module docstring)."""
  out = html.escape((text or '').strip(), quote=True)

  def link(match):
    label, url = match.group(1), match.group(2)
    attrs = ' target="_blank" rel="noopener"' if url.startswith('http') else ''
    return '<a href="%s"%s>%s</a>' % (url, attrs, label)

  out = _LINK.sub(link, out)
  out = _BOLD.sub(r'<strong>\1</strong>', out)
  out = re.sub(r'\r?\n', '<br>', out)
  return Markup(out)


def plain(text):
  """Text without the markup, for short admin summaries."""
  text = _LINK.sub(r'\1', text or '')
  return _BOLD.sub(r'\1', text).replace('\n', ' ').strip()


def status(active, starts, ends, today):
  """'off', 'scheduled', 'live' or 'ended' on the given day.

  starts and ends are dates, both included; either may be None."""
  if not active:
    return 'off'
  if ends and today > ends:
    return 'ended'
  if starts and today < starts:
    return 'scheduled'
  return 'live'


def for_user(audience, user):
  """Does this member (None when signed out) belong to the audience?"""
  if audience == 'all':
    return True
  if audience == 'visitors':
    return user is None
  if user is None:
    return False
  if audience == 'members':
    return True
  if audience == 'players':
    return 'player' in (user.permissions or [])
  if audience == 'founders':
    return bool(user.founder)
  if audience.startswith('club:'):
    return audience[5:] in user.club_tags_keys()
  return False


def for_place(place, is_home):
  return place != 'home' or is_home


def from_html(text):
  """Old raw-HTML announcement -> announcement text (links kept)."""
  text = text or ''
  text = re.sub(
    r'<a\s[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>',
    lambda m: '[%s](%s)' % (re.sub(r'<[^>]+>', '', m.group(2)).strip(), m.group(1)),
    text, flags=re.I | re.S,
  )
  text = re.sub(r'<\s*(strong|b)\s*>(.*?)<\s*/\s*\1\s*>', r'**\2**', text, flags=re.I | re.S)
  text = re.sub(r'<br\s*/?>', '\n', text, flags=re.I)
  text = re.sub(r'<[^>]+>', '', text)
  text = html.unescape(text)
  return re.sub(r'[ \t]+', ' ', text).strip()


def style_from_type(alert_type):
  """Old Bootstrap alert type -> style."""
  return {'success': 'good', 'warning': 'heads-up', 'danger': 'heads-up'}.get(alert_type, 'news')
