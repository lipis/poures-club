import datetime

from google.appengine.ext import ndb

from api import fields
import config
import model
import util

# Summer 2002; no exact day is known.
FOUNDED = datetime.date(2002, 7, 1)


class Config(model.Base, model.ConfigAuth):
  analytics_id = ndb.StringProperty(default='', verbose_name='Tracking ID')
  # Old raw-HTML announcement; moved to an Announcement once (control/announcement.py).
  announcement_html = ndb.TextProperty(default='', verbose_name='Announcement HTML')
  announcement_type = ndb.StringProperty(
    default='info', choices=['info', 'warning', 'success', 'danger']
  )
  brand_name = ndb.StringProperty(default=config.APPLICATION_ID)
  check_unique_email = ndb.BooleanProperty(
    default=True, verbose_name='One account per confirmed email'
  )
  feedback_email = ndb.StringProperty(default='', verbose_name='Admin email')
  # Random on the first run, so every install has its own and none is in git.
  flask_secret_key = ndb.StringProperty(default=util.uuid())
  notify_on_new_user = ndb.BooleanProperty(
    default=True, verbose_name='Email the admins when someone joins'
  )
  salt = ndb.StringProperty(default=util.uuid())
  trusted_hosts = ndb.StringProperty(repeated=True, verbose_name='Trusted Hosts')
  verify_email = ndb.BooleanProperty(
    default=True, verbose_name='Ask members to confirm their email'
  )
  # Tennis K factor: 32, the classic value of chess Elo, the same as our chess
  # and poker (it was 30 until issue 237; migrate.official_k moved the site).
  k = ndb.IntegerProperty(default=32, verbose_name='K factor')
  elo = ndb.IntegerProperty(default=1500, verbose_name='Starting Elo')
  days = ndb.IntegerProperty(default=60, verbose_name='Active days')
  edit_days = ndb.IntegerProperty(default=3, verbose_name='Edit days')
  # One-time Elo recalibration (Admin > Actions)
  elo_recalculate_started = ndb.DateTimeProperty(verbose_name='Elo recalibration started')
  elo_recalculate_done = ndb.DateTimeProperty(verbose_name='Elo recalibration done')
  # One-time move from the old 'player' permission to the Tennis club (migrate.py)
  tennis_from_player_done = ndb.BooleanProperty(default=False)
  # One-time move of the tennis K factor from 30 to 32 (migrate.py). Also set
  # when an admin saves the Config: the K factor there is theirs to choose.
  k_official_done = ndb.BooleanProperty(default=False)
  # Last time the ranking was recalculated (daily cron or Admin > Run now)
  rank_calculated = ndb.DateTimeProperty(verbose_name='Ranking calculated')
  # Members whose email is here get the Founder tag when they sign in.
  # Private: kept out of FIELDS (and the public repo).
  founder_emails = ndb.StringProperty(repeated=True, verbose_name='Founder emails')
  # Poures started at Dec, Navarinou, Thessaloniki during the Warcraft III
  # launch, summer 2002. No exact day is known; the year is what the site
  # shows ("since 2002") and the date counts the founders' years.
  founded = ndb.DateProperty(default=FOUNDED, verbose_name='Founding date')
  # The club's main activity: a key from clubs.CLUBS. It leads every list of
  # clubs. Tennis until further notice (Lipis, 2026-12-19).
  main_club = ndb.StringProperty(default='tennis', verbose_name='Main activity')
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

  @property
  def founded_year(self):
    return (self.founded or FOUNDED).year

  def founded_years(self, today):
    """Full years since the founding date."""
    founded = self.founded or FOUNDED
    return today.year - founded.year - ((today.month, today.day) < (founded.month, founded.day))

  # A single Config entity with the id 'master', as in every gae-init app.
  @classmethod
  def get_master_db(cls):
    return cls.get_or_insert('master')

  FIELDS = {
    'analytics_id': fields.String,
    'announcement_html': fields.String,
    'announcement_type': fields.String,
    'brand_name': fields.String,
    'check_unique_email': fields.Boolean,
    'feedback_email': fields.String,
    'flask_secret_key': fields.String,
    'notify_on_new_user': fields.Boolean,
    'salt': fields.String,
    'trusted_hosts': fields.List(fields.String),
    'verify_email': fields.Boolean,
  }

  FIELDS.update(model.Base.FIELDS)
  FIELDS.update(model.ConfigAuth.FIELDS)
