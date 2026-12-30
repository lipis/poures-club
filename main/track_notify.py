"""Asks the music director for their yes to a song that somebody else has put in the room
(tracks.py). When there are more of them, their phone hears of all of them in one go."""

import flask
from google.appengine.ext import deferred

import club_notify
from i18n import gettext as _
import model
import push
import secret_pages
import tracks

KEY = 'band'  # of the page of the band, in secret_pages.PAGES
MORE = 2 * 60  # seconds, for as long the next song may still be on its way


def queue_asked(id):
  deferred.defer(asked, id, _countdown=MORE)


def asked(id):
  """id: the song that came in. The last one speaks for the others."""
  club_notify.ensure_config()
  room_db, username = model.Backstage.get_by_id(KEY), secret_pages.member_of(KEY)
  user_db = model.User.get_by('username', username) if username else None
  waiting = [one for one in tracks.there(room_db.tracks if room_db else []) if not one['on']]
  if not user_db or not waiting or waiting[0]['id'] != id:
    return
  with push.in_lang(user_db):
    title = _('Η μουσική σου περιμένει το ναι σου')
    body = waiting[0]['title']
    if len(waiting) > 1:
      body = _('{title} και άλλα {n}', title=body, n=len(waiting) - 1)
    url = flask.url_for('backstage', _anchor='tracks')
  push.send(user_db, title, body, url, tag='tracks')
