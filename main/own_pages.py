"""The pages made for one member, like /42195/. Whoever has one finds it on their
own profile, right under their photo, and nobody else sees it there, not even the
admins (Lipis, 2026-12-26). It shows as the picture that a link to it has in a chat.

This is only the way in: who may open the page itself is up to the page. A new one
needs its line here, and one in hidden_pages() in control/admin.py."""

import collections

import duo
import my_runs
import road

# The endpoints of the page and of its picture (1200 × 630).
OwnPage = collections.namedtuple('OwnPage', 'page picture')
PAGES = {
  my_runs.OWNER: OwnPage('my_runs_page', 'og_my_runs'),
  road.RIDER: OwnPage('road_page', 'og_road'),
  duo.RIDER: OwnPage('duo_page', 'og_duo'),
}


def on_profile(user_db, viewer_db):
  """The page to show on the profile of user_db to viewer_db (None: a visitor)."""
  if not viewer_db or not viewer_db.active or viewer_db.key != user_db.key:
    return None
  return PAGES.get(user_db.username)
