from google.appengine.ext import ndb

from api import fields
import model
import util


class Config(model.Base, model.ConfigAuth):
  feedback_email = ndb.StringProperty(default='', verbose_name='Admin email')
  # Signs the sign-in cookies. Random on the first run, so every install has
  # its own and none is in git. Private, like salt: kept out of FIELDS and off
  # the Config page; changing it signs everyone out.
  flask_secret_key = ndb.StringProperty(default=util.uuid())
  notify_on_new_user = ndb.BooleanProperty(
    default=True, verbose_name='Notify the admins when someone joins'
  )
  # Signs the "turn these emails off" links (club_mail.py): a new one breaks
  # the links in emails already sent.
  salt = ndb.StringProperty(default=util.uuid())
  # One-time Elo recalibration (Admin > Actions)
  elo_recalculate_started = ndb.DateTimeProperty(verbose_name='Elo recalibration started')
  elo_recalculate_done = ndb.DateTimeProperty(verbose_name='Elo recalibration done')
  # One-time move from the old 'player' permission to the Tennis club (migrate.py)
  tennis_from_player_done = ndb.BooleanProperty(default=False)
  # The first summits of /summits/ were added once (migrate.py)
  summits_added = ndb.BooleanProperty(default=False)
  # Last time the ranking was recalculated (daily cron or Admin > Run now)
  rank_calculated = ndb.DateTimeProperty(verbose_name='Ranking calculated')
  # Phone notifications (push.py): the club's own VAPID key pair, made on the
  # first use so nothing has to be set up and none is in git. Private: kept
  # out of FIELDS.
  push_public_key = ndb.StringProperty(default='', indexed=False)
  push_private_key = ndb.StringProperty(default='', indexed=False)

  @property
  def elo_recalculate_status(self):
    if not self.elo_recalculate_started:
      return 'pending'
    if self.elo_recalculate_done and self.elo_recalculate_done >= self.elo_recalculate_started:
      return 'done'
    return 'running'

  # A single Config entity with the id 'master', as in every gae-init app.
  @classmethod
  def get_master_db(cls):
    return cls.get_or_insert('master')

  FIELDS = {
    'feedback_email': fields.String,
    'notify_on_new_user': fields.Boolean,
  }

  FIELDS.update(model.Base.FIELDS)
  FIELDS.update(model.ConfigAuth.FIELDS)
