"""Tells whoever runs the Studio that a band has said yes to the deal by itself, with its pass
(control/studio.py). While nobody has the club the admins hear of it. What it brings after that is on
its page, and no phone hears of it from here."""

import flask
from google.appengine.ext import deferred

import branches
import club_notify
from i18n import gettext as _
import model
import push
import studio
import support


def queue(ref):
  deferred.defer(signed, ref)


def signed(ref):
  club_notify.ensure_config()
  row = model.MtvBand.get_by_id(ref)
  if not row or not studio.is_out(row):
    return
  user_db = branches.runner(studio.CLUB)
  push.send_all(
    [user_db] if user_db else support.admins(),
    lambda: (
      'Studio: %s' % row.name,
      _('Υπέγραψαν. Οι δίσκοι τους είναι στη σελίδα τους, και παίζουν στην TV και στο ραδιόφωνο.'),
      flask.url_for('studio_band', ref=ref),
    ),
  )
