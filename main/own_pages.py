"""The pages made for one member, like /42195/, or for two, like /the-bet/. Whoever
has one finds a small bar that leads there on their own profile, right under their
photo, and nobody else sees it (Lipis, 2026-12-26). The bar says the address of the
page, so somebody with two can tell them apart. The admins have a small link instead,
next to the pencil (Lipis, 2026-12-27).

This is only the way in: who may open the page itself is up to the page. A new one
needs its line here, and one in hidden_pages() in control/admin.py. If not every
admin may open it, it goes in CLOSED too, so that the link doesn't give it away."""

import bet
import duo
import my_runs
import rafters
import road

PAGES = {  # username: the endpoints of their pages
  my_runs.OWNER: ['my_runs_page'],
  road.RIDER: ['road_page'],
  duo.RIDER: ['duo_page'],
  rafters.RIDER: ['rafters_page'],
}
for side in bet.SIDES:
  PAGES.setdefault(side.username, []).append('bet_page')

CLOSED = {'rafters_page': rafters.can_see}  # who may open those that aren't for all


def on_profile(user_db, viewer_db):
  """The endpoints of the pages to show on the profile of user_db to viewer_db (None: a visitor)."""
  if not viewer_db or not viewer_db.active or viewer_db.key != user_db.key:
    return []
  return PAGES.get(user_db.username, [])


def for_admin(user_db, viewer_db):
  """The endpoints of the pages of user_db that viewer_db, an admin, may look at."""
  if not viewer_db or not viewer_db.active or not viewer_db.admin:
    return []
  if viewer_db.key == user_db.key or not user_db.active:
    return []
  pages = PAGES.get(user_db.username, [])
  return [page for page in pages if page not in CLOSED or CLOSED[page](viewer_db)]
