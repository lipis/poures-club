"""The pages made for one member, like /42195/, or for two, like /the-bet/. Whoever
has one finds a small bar that leads there on their own profile, right under their
photo (Lipis, 2026-12-26). It says the address of the page, so somebody with two can
tell them apart.

Most of these pages start private and have a switch (secret_pages.py). Once its member
makes one public, everybody sees the bar on that profile, and nothing else on the site
leads there but the easter eggs (Lipis, 2026-12-27), the sitemap, for search engines
(Lipis, 2026-12-28), and a billboard on Poures TV (Lipis, 2026-12-30: control/tv_figures.py).
Until then, and for those without a switch, only the admins who may open the page see it too.

A page whose member isn't in the code comes to the profile of whoever has it
(secret_pages.member_of()). The one of a band has a small stage there in place of the bar
(bit/band_stage.html).

And an athlete who did something good has one that is in no code at all (athlete_pages.py).

Each has a QR code on a card drawn for it, and only its member finds the button that opens
it (macro/qr_card.html).

A new one needs its line here, its name in control/hidden_page.py, for the list in the
admin, and its card."""

import athlete_pages
import bet
import champ
import duo
import foodie
import mentors
import my_runs
import rafters
import road
import secret_pages

# Not even the admins hear of these there: finding the way in is a game (band.py).
UNTOLD = ('band_bus',)
PAGES = {  # User.known_as: the endpoints of their pages
  my_runs.OWNER: ['my_runs_page', 'band_bus'],
  road.RIDER: ['road_page'],
  duo.RIDER: ['duo_page'],
  rafters.RIDER: ['rafters_page'],
  champ.CHAMP: ['champ_page'],
  foodie.FOODIE: ['foodie_page'],
}
for side in bet.SIDES:
  PAGES.setdefault(side.username, []).append('bet_page')
# Everybody that the code calls by name. They keep what is theirs when they pick another
# username (User.rename), because User.known() still finds them.
NAMES = {*PAGES, mentors.USERNAME}
GIVEN = {
  'band': 'band_page',
  'dj': 'dj_page',
  'radio': 'radio_page',
}  # and those whose member isn't in the code, by their key


def pages_of(user_db):
  """The endpoints of the pages of somebody."""
  secret_pages.look_up([*GIVEN, secret_pages.key_of_athlete(user_db.key)])
  given = [page for key, page in GIVEN.items() if secret_pages.is_about(key, user_db)]
  return PAGES.get(user_db.known_as, []) + given + athlete_pages.on_profile(user_db)


def on_profile(user_db, viewer_db, is_public):
  """The endpoints of the pages of user_db that may show there to viewer_db (None: a
  visitor), if they may open them. is_public(endpoint) is whether the page is."""
  if not user_db.active:
    return []
  pages = pages_of(user_db)
  me = viewer_db if viewer_db and viewer_db.active else None
  if me and me.key == user_db.key:
    return pages
  told = [page for page in pages if page not in UNTOLD]
  return told if me and me.admin else [page for page in told if is_public(page)]
