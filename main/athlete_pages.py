"""The pages of the athletes: whoever runs the runners and the riders of the Academy picks who gets
one, for something good that they did (Lipis, 2026-12-31).

1. One tap picks somebody, with what they did next to it (deeds.py), and nothing has to be
   filled in: the page is made of what the site shows of them already, and it grows with them.
   What it is for and a word on the blackboard can change later, from the page.
2. It is one of the personal pages (secret_pages.py), so it starts private, at two funny words.
   The athlete sees it, and so do those who may pick and whoever gets a link from them. Only the
   athlete has the switch that shows it to everybody.
3. The athlete hears of it after the ten minutes that all such news wait (invites.QUIET), and it
   is on their profile from then on. Whoever picked them has that long to think again, and nobody
   hears anything.
4. It can be taken back at any time. The address is kept: with Undo the page is as it was, and
   whoever is picked again finds it there, private.
5. Whoever shows no records can have one too. It has the word on the blackboard, and the rest
   comes by itself once their watch does.
6. It remembers. Whoever has done better since then races whoever they were on that day, and on
   the same day of every year they hear of what they did once more. Whoever shows theirs to
   everybody has a medal in the herd (control/athletes.py).

What is in the datastore is in model/secret_page.py. The page, its picture and the taps are in
control/athlete_page.py."""

from datetime import datetime

import clubs
import deeds
import invites
import model
import secret_pages

ENDPOINT = 'athlete_page'


def page_of(user_db):
  """The file of theirs, None for whoever isn't picked."""
  key = secret_pages.key_of_athlete(user_db.key)
  page_db = model.SecretPage.get_by_id(key)
  return page_db if secret_pages.is_there(key, page_db) else None


def is_known(page_db):
  """Whether its member has heard of it."""
  return page_db.given <= datetime.utcnow() - invites.QUIET


def is_surprise(key, user_db):
  """Whether it is about them and they haven't heard of it yet, so no list has it for them."""
  page_db = model.SecretPage.get_by_id(key) if secret_pages.is_given(key) else None
  return bool(page_db and user_db and page_db.user_key == user_db.key and not is_known(page_db))


def endpoint_of(page_db):
  """The one that control/secret_page.py knows it by."""
  return '%s@%s' % (ENDPOINT, page_db.key.id())


def on_profile(user_db):
  """Its endpoint in a list, as own_pages.py has the others, once they have heard of it."""
  page_db = page_of(user_db)
  return [endpoint_of(page_db)] if page_db and is_known(page_db) else []


def everybody():
  """{the key of a member: the file of their page}, the last one first."""
  page_dbs = [db for key, db in secret_pages.saved().items() if secret_pages.is_given(key)]
  return {db.user_key: db for db in sorted(page_dbs, key=lambda db: db.given, reverse=True)}


def medals():
  """The keys of those who show theirs to everybody."""
  return {user_key for user_key, page_db in everybody().items() if page_db.open}


def club_of(key):
  """The club of what the page is for, '' for every page that isn't an athlete's."""
  page_db = model.SecretPage.get_by_id(key) if secret_pages.is_given(key) else None
  if not page_db:
    return ''
  return clubs.CYCLING if deeds.on_wheels(page_db.deed) else clubs.MARATHON
