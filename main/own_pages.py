"""The pages made for one member, like /42195/, or for two, like /the-bet/. Whoever
has one finds a small bar that leads there on their own profile, right under their
photo (Lipis, 2026-12-26). The admins see it there too, if they may open the page
(Lipis, 2026-12-27), and nobody else does. It says the address of the page, so
somebody with two can tell them apart.

This is only the way in: who may open the page itself is up to the page, and most of
them have a secret address (secret_pages.py). A new one needs its line here, and its name
in control/hidden_page.py, for the list in the admin."""

import bet
import champ
import duo
import my_runs
import rafters
import road

# Not even the admins hear of these there: finding the way in is a game (band.py).
UNTOLD = ('band_bus',)
PAGES = {  # username: the endpoints of their pages
  my_runs.OWNER: ['my_runs_page', 'band_bus'],
  road.RIDER: ['road_page'],
  duo.RIDER: ['duo_page'],
  rafters.RIDER: ['rafters_page'],
  champ.CHAMP: ['champ_page'],
}
for side in bet.SIDES:
  PAGES.setdefault(side.username, []).append('bet_page')


def on_profile(user_db, viewer_db):
  """The endpoints of the pages of user_db that may show there to viewer_db (None: a
  visitor), if they may open them."""
  if not viewer_db or not viewer_db.active or not user_db.active:
    return []
  pages = PAGES.get(user_db.username, [])
  if viewer_db.key == user_db.key:
    return pages
  return [page for page in pages if page not in UNTOLD] if viewer_db.admin else []
