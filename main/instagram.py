"""The Instagram name of a member, and the one question about it (Lipis, 2026-12-30).

Everybody is asked once, and the answer counts for the whole site. A yes comes with their
name: everybody sees it on their page, and it is in the box of every picture for
Instagram that they are in, ready for a tag. After a no nobody is given a name to tag, and
the buttons for Instagram are gone for them. Until they answer all of it is as if there was
no question. The homepage asks (control/instagram.py), and /profile/ has the answer, for
whoever changes their mind.

Nothing here can look a name up on Instagram, so only its shape is checked. Poker has no
part in this: nothing of it ever goes out with a name.

Plain module: no App Engine imports.
"""

import re

PAGE = 'https://www.instagram.com/%s/'
LONGEST = 30  # letters, on Instagram too
# Capitals make no difference there. No dot at either end, and never two in a row.
NAME = re.compile(r'[a-z0-9_]+(?:\.[a-z0-9_]+)*')
LINK = re.compile(r'\binstagram\.com/(?:stories/|_u/)?@?([^\s/?#]+)', re.I)
# How an address there starts when it is of a photo or a film, not of somebody's page.
NOT_A_PAGE = ('p', 'reel', 'reels', 'tv', 'explore', 'accounts', 'direct', 'share', 's')


def clean(text):
  """'poures' from '@Poures', 'poures' or the address of that page, also in the middle of
  what the app copies with it. ValueError for what can't be a name."""
  text = (text or '').strip()
  link = LINK.search(text)
  name = (link.group(1) if link else text.lstrip('@').strip()).lower()
  if len(name) > LONGEST or not NAME.fullmatch(name) or (link and name in NOT_A_PAGE):
    raise ValueError('Not an Instagram name')
  return name


def url(name):
  """The page of this name on Instagram."""
  return PAGE % name


def tags(user_dbs, viewer_db=None):
  """['@poures', …]: whom to tag in a picture with these members in it, everybody who said
  yes. Whoever is looking doesn't tag themselves, and somebody who is gone is None."""
  me = viewer_db.key if viewer_db else None
  names = [db.instagram for db in user_dbs if db and db.instagram and db.key != me]
  return ['@' + name for name in dict.fromkeys(names)]
