"""Tells whoever runs Poures MTV that a band is on the air with what it has brought by itself, with
its pass (control/mtv_pass.py). While nobody has the channel the admins hear of it.

A band brings a whole record at once, and then it writes a word about itself. So their phone hears
of all of it in one go, MORE after the last thing that the band has touched, and only when there is
something new to listen to."""

import flask
from google.appengine.ext import deferred
from google.appengine.ext import ndb

import branches
import club_notify
from i18n import plural
import model
import mtv_bands
import push
import support

MORE = 5 * 60  # seconds, for as long they may still be at it


def queue(row):
  """row: a model.MtvBand that the band itself has just changed."""
  deferred.defer(came, row.key.id(), row.came, _countdown=MORE)


@ndb.transactional()
def _hear(ref, at):
  """(the band, how many songs it had when somebody heard of it, how many it has now), or None when
  there is nothing to say, or when it has done something more since then and that one speaks."""
  row = model.MtvBand.get_by_id(ref)
  if not row or row.gone or row.came != at:
    return None
  before, now = row.heard, mtv_bands.on_air(row)
  if now != before:
    row.heard = now
    row.put()
  return (row, before, now) if now > before else None


def text(row, before, now):
  """(the title, the line under it). The name of a band stands alone, because nobody knows whether
  it is one or many."""
  if not before and row.yes and row.yes['by'] == mtv_bands.BAND:
    n, one, many = (
      now,
      'Είπαν το ναι, και το τραγούδι τους παίζει ήδη.',
      'Είπαν το ναι, και τα {n} τραγούδια τους παίζουν ήδη.',
    )
  else:
    n, one, many = (
      now - before,
      'Έφεραν ένα τραγούδι, και παίζει ήδη.',
      'Έφεραν {n} τραγούδια, και παίζουν ήδη.',
    )
  return 'Poures MTV: %s' % row.name, plural(n, one, many).format(n=n)


def came(ref, at):
  club_notify.ensure_config()
  found = _hear(ref, at)
  if not found:
    return
  user_db = branches.runner('mtv')
  push.send_all(
    [user_db] if user_db else support.admins(),
    lambda: (*text(*found), flask.url_for('mtv_studio_band', ref=ref)),
  )
